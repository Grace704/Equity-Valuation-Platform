import math
from ratios import calculate_earnings_per_share, calculate_return_on_equity, get_value

LONG_TERM_GROWTH = 0.03

# The ways a company can be valued. choose_method picks one.
DCF = "Discounted cash flow"
BANK = "Return on equity (banks and insurers)"
AVERAGE = "Average of P/E, P/B and Graham"
NO_ESTIMATE = "No estimate"

def calculate_book_value_per_share(balance_sheet):
    total_equity = get_value(balance_sheet, "Stockholders Equity")
    total_shares_outstanding = get_value(balance_sheet, "Ordinary Shares Number")
    if total_shares_outstanding == 0:
        return math.nan
    return total_equity / total_shares_outstanding

def calculate_pe_valuation(earnings_per_share, fair_pe_ratio):
    return earnings_per_share * fair_pe_ratio

def calculate_pb_valuation(book_value_per_share, fair_pb_ratio):
    return book_value_per_share * fair_pb_ratio

def calculate_graham_value(earnings_per_share, book_value_per_share):
    if earnings_per_share <= 0 or book_value_per_share <= 0:
        return math.nan
    return (22.5 * earnings_per_share * book_value_per_share) ** 0.5

def calculate_intrinsic_value(pe_valuation, pb_valuation, graham_value):
    """Average the valid (positive) estimates into one intrinsic value per share."""
    estimates = [v for v in (pe_valuation, pb_valuation, graham_value) if v > 0]
    if not estimates:
        return math.nan
    return sum(estimates) / len(estimates)

def calculate_target_buy_price(intrinsic_value, margin_of_safety=0.25):
    """Price you'd want to pay to have your chosen safety buffer, e.g. 25%."""
    return intrinsic_value * (1 - margin_of_safety)

def calculate_expected_upside(intrinsic_value, current_price):
    """How far the current price sits below (or above) intrinsic value."""
    if current_price == 0:
        return math.nan
    return (intrinsic_value - current_price) / current_price

def get_verdict(current_price, target_buy_price, intrinsic_value):
    """Used only by verdict_backtest.py. The tool does not show verdicts, because
    that test found they did not reliably predict returns."""
    if math.isnan(intrinsic_value):
        return "Not enough data"
    if current_price <= target_buy_price:
        return "Undervalued"
    if current_price <= intrinsic_value:
        return "Fair/Watch"
    return "Overvalued"

def get_methods_used(pe_valuation, pb_valuation, graham_value):
    """List the methods that gave a usable (positive) value."""
    methods = {"P/E": pe_valuation, "P/B": pb_valuation, "Graham": graham_value}
    return [name for name, value in methods.items() if value > 0]

def get_warning(methods_used):
    if len(methods_used) == 3:
        return "None"
    if not methods_used:
        return "No method gave a usable value"
    return (f"Only {len(methods_used)} of 3 methods worked (earnings or book value is "
            "negative or missing), so treat the verdict with caution")

def choose_method(earnings_per_share, fcf_per_share, reports_current_assets):
    """Pick the method that suits the company. Returns (method, reason)."""
    if math.isnan(earnings_per_share):
        return NO_ESTIMATE, "earnings data is missing"
    if earnings_per_share <= 0:
        return NO_ESTIMATE, "the company is not making a profit"
    if not reports_current_assets:
        return BANK, "no current assets are reported, which is typical of banks and insurers"
    if math.isnan(fcf_per_share):
        return AVERAGE, "3 years of free cash flow data are not available"
    if fcf_per_share <= 0:
        return AVERAGE, "average free cash flow is zero or negative"
    return DCF, "the company makes a profit and has positive free cash flow"

def calculate_bank_value(book_value_per_share, return_on_equity, required_return,
                         long_term_growth=LONG_TERM_GROWTH):
    """Value per share of a bank or insurer, from the profit it earns on its equity.

    A bank that earns exactly the return you want is worth its book value.
    One that earns more is worth more than its book value.
    """
    if required_return <= long_term_growth:
        raise ValueError(
            f"The yearly return must be above the long-term growth of {long_term_growth:.0%}.")
    if not (book_value_per_share > 0 and return_on_equity > long_term_growth):
        return math.nan
    return (book_value_per_share * (return_on_equity - long_term_growth)
            / (required_return - long_term_growth))

def calculate_implied_return_on_equity(current_price, book_value_per_share, required_return,
                                       long_term_growth=LONG_TERM_GROWTH):
    """Return on equity that would make calculate_bank_value equal today's price."""
    if not book_value_per_share > 0:
        return math.nan
    return (current_price / book_value_per_share * (required_return - long_term_growth)
            + long_term_growth)

def value_company(income, balance, cashflow, reports_current_assets,
                  fair_pe, fair_pb, growth_rate, required_return):
    """Value a company with the method that suits it.

    main.py and verdict_backtest.py both use this, so the test always checks the real tool.
    growth_rate is only used by the DCF, and required_return by the DCF and bank methods.
    """
    eps = calculate_earnings_per_share(income, balance)
    book_value = calculate_book_value_per_share(balance)
    fcf_per_share = calculate_average_fcf_per_share(cashflow, balance)
    pe_value = calculate_pe_valuation(eps, fair_pe)
    pb_value = calculate_pb_valuation(book_value, fair_pb)
    graham_value = calculate_graham_value(eps, book_value)
    average_value = calculate_intrinsic_value(pe_value, pb_value, graham_value)

    method, reason = choose_method(eps, fcf_per_share, reports_current_assets)
    warning = "None"
    estimate = math.nan
    if method == DCF:
        estimate = calculate_dcf_value(fcf_per_share, growth_rate, required_return)
    elif method == BANK:
        return_on_equity = calculate_return_on_equity(income, balance)
        estimate = calculate_bank_value(book_value, return_on_equity, required_return)
        if math.isnan(estimate):
            warning = "Return on equity is missing or too low for this method"
    elif method == AVERAGE:
        estimate = average_value
        warning = get_warning(get_methods_used(pe_value, pb_value, graham_value))
    return {
        "PE Valuation": pe_value,
        "PB Valuation": pb_value,
        "Graham Value": graham_value,
        "Average of P/E, P/B and Graham": average_value,
        "Method": method,
        "Why This Method": reason,
        "Estimated Value": estimate,
        "Warning": warning,
    }

def get_cash_flow_warning(average_fcf, latest_fcf, limit=1.5):
    """Warn if the latest free cash flow is far from the average the DCF starts from."""
    if math.isnan(average_fcf) or math.isnan(latest_fcf) or average_fcf <= 0:
        return None
    if average_fcf / limit <= latest_fcf <= average_fcf * limit:
        return None
    return (f"The latest free cash flow per share ({latest_fcf:.2f}) is very different from the "
            f"3-year average ({average_fcf:.2f}), so the estimate may be misleading")

def calculate_average_fcf_per_share(cashflow, balance_sheet, years=3):
    """Average free cash flow per share, so one unusual year matters less."""
    shares = get_value(balance_sheet, "Ordinary Shares Number")
    if shares == 0:
        return math.nan
    total = sum(get_value(cashflow, "Free Cash Flow", year) for year in range(years))
    return total / years / shares

def calculate_dcf_value(fcf_per_share, growth_rate, required_return,
                        long_term_growth=LONG_TERM_GROWTH, years=5):
    """Value per share today of all the free cash flow expected in the future.

    Yahoo's free cash flow is usually after interest payments, so debt is not
    subtracted again here.
    """
    if required_return <= long_term_growth:
        raise ValueError(
            f"The yearly return must be above the long-term growth of {long_term_growth:.0%}.")
    if math.isnan(fcf_per_share) or fcf_per_share <= 0:
        return math.nan
    value = 0
    cash = fcf_per_share
    for year in range(1, years + 1):
        cash *= 1 + growth_rate
        value += cash / (1 + required_return) ** year
    value_after = cash * (1 + long_term_growth) / (required_return - long_term_growth)
    return value + value_after / (1 + required_return) ** years

def calculate_dcf_range(fcf_per_share, growth_rate, required_return):
    """Low, middle and high values: growth 2 points and return 1 point either way."""
    return {
        "DCF Low": calculate_dcf_value(fcf_per_share, growth_rate - 0.02, required_return + 0.01),
        "DCF Middle": calculate_dcf_value(fcf_per_share, growth_rate, required_return),
        "DCF High": calculate_dcf_value(fcf_per_share, growth_rate + 0.02, required_return - 0.01),
    }

def calculate_past_growth(statement, row_name):
    """Return (average yearly growth, number of years) from the oldest to the newest year."""
    if row_name not in statement.index:
        return math.nan, 0
    values = [get_value(statement, row_name, year) for year in range(statement.shape[1])]
    while values and math.isnan(values[-1]):
        values.pop()  # Yahoo often adds an empty oldest year
    years = len(values) - 1
    if years < 1 or not (values[0] > 0 and values[-1] > 0):
        return math.nan, max(years, 0)
    return (values[0] / values[-1]) ** (1 / years) - 1, years

def calculate_implied_growth(current_price, fcf_per_share, required_return):
    """Yearly growth for 5 years that would make the DCF equal today's price.

    Returns NaN if the answer is outside -50% to 100% a year.
    """
    low, high = -0.5, 1.0
    if not (calculate_dcf_value(fcf_per_share, low, required_return) <= current_price
            <= calculate_dcf_value(fcf_per_share, high, required_return)):
        return math.nan
    for _ in range(60):  # keep halving the gap until it is tiny
        middle = (low + high) / 2
        if calculate_dcf_value(fcf_per_share, middle, required_return) < current_price:
            low = middle
        else:
            high = middle
    return (low + high) / 2
