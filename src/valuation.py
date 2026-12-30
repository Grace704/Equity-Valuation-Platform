import math
from ratios import get_value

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

def choose_intrinsic_value(earnings_per_share, average_value, dcf_value):
    """Pick the value the verdict should use. Returns (value, what it is based on, warning)."""
    if math.isnan(earnings_per_share):
        return math.nan, "None", "Earnings data is missing, so there is no verdict"
    if earnings_per_share <= 0:
        return math.nan, "None", "The company is not making a profit, so there is no verdict"
    if not math.isnan(dcf_value):
        return dcf_value, "DCF Middle", "None"
    return average_value, "Average of P/E, P/B and Graham", None

def summarize_valuation(pe_valuation, pb_valuation, graham_value, dcf_value,
                        earnings_per_share, current_price, margin_of_safety=0.25):
    methods_used = get_methods_used(pe_valuation, pb_valuation, graham_value)
    average_value = calculate_intrinsic_value(pe_valuation, pb_valuation, graham_value)
    intrinsic_value, based_on, warning = choose_intrinsic_value(
        earnings_per_share, average_value, dcf_value)
    if warning is None:
        warning = get_warning(methods_used)
    target_buy_price = calculate_target_buy_price(intrinsic_value, margin_of_safety)
    return {
        "PE Valuation": pe_valuation,
        "PB Valuation": pb_valuation,
        "Graham Value": graham_value,
        "Average of P/E, P/B and Graham": average_value,
        "DCF Middle": dcf_value,
        "Intrinsic Value": intrinsic_value,
        "Based On": based_on,
        f"Target Buy Price ({margin_of_safety:.0%} MoS)": target_buy_price,
        "Current Price": current_price,
        "Expected Upside": calculate_expected_upside(intrinsic_value, current_price),
        "Verdict": get_verdict(current_price, target_buy_price, intrinsic_value),
        "Warning": warning
    }

def calculate_average_fcf_per_share(cashflow, balance_sheet, years=3):
    """Average free cash flow per share, so one unusual year matters less."""
    shares = get_value(balance_sheet, "Ordinary Shares Number")
    if shares == 0:
        return math.nan
    total = sum(get_value(cashflow, "Free Cash Flow", year) for year in range(years))
    return total / years / shares

def calculate_dcf_value(fcf_per_share, growth_rate, required_return,
                        long_term_growth=0.03, years=5):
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
