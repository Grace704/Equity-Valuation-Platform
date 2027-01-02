"""Check if the growth behind a share price is realistic, then estimate the share's value.

Price statistics, ratios and the other valuation methods are shown only if you ask for details.

Run from the main project folder:
    python src/main.py
"""
import math
from dataclasses import dataclass

import pandas as pd

import comparables
import growth_check
import monte_carlo
import price_statistics
import ratios
import valuation
from data_loader import (
    check_currencies_match,
    check_share_count,
    download_financial_statements,
    download_price_data,
    download_quarterly_statements,
    get_currencies,
    get_latest_figures,
    get_market_shares,
    use_complete_years)


@dataclass
class Company:
    """Everything downloaded for one company."""
    price: pd.DataFrame
    income: pd.DataFrame  # one column for each year, newest first
    balance: pd.DataFrame
    cashflow: pd.DataFrame
    latest_income: pd.DataFrame  # the newest 12 months
    latest_balance: pd.DataFrame
    latest_cashflow: pd.DataFrame
    latest_period: str
    skipped_year: object = None  # date of a newest year that was incomplete
    ticker: str = ""
    currency: str = "USD"

    @property
    def current_price(self):
        return self.price["Close"].dropna().iloc[-1]


def load_company(ticker):
    price, file_path = download_price_data(ticker)

    # Ratios and valuations are wrong if the price and statements use different currencies
    traded, reported = get_currencies(ticker)
    check_currencies_match(ticker, traded, reported)
    print(f"Saved price data to {file_path}")

    statements = download_financial_statements(ticker)
    newest_date = statements[0].columns[0]
    yearly = use_complete_years(*statements)
    latest = get_latest_figures(*download_quarterly_statements(ticker), *yearly)
    check_share_count(ticker, ratios.get_value(latest[1], "Ordinary Shares Number"),
                      get_market_shares(ticker))
    skipped_year = newest_date if yearly[0].columns[0] != newest_date else None
    return Company(price, *yearly, *latest, skipped_year, ticker, reported)


def calculate_price_statistics(price):
    returns = price_statistics.calculate_daily_returns(price)
    return {
        "Average Daily Return": price_statistics.calculate_average_daily_return(returns),
        "Annualized Return": price_statistics.calculate_annalized_return(returns),
        "Annualized Volatility": price_statistics.calculate_annualized_volatility(returns),
        "Sharpe Ratio": price_statistics.calculate_sharpe_ratio(returns),
    }


def calculate_ratios(company):
    income, balance = company.income, company.balance
    latest_income, latest_balance = company.latest_income, company.latest_balance
    return {
        "Net Profit Margin": ratios.calculate_net_profit_margin(income),
        "Current Ratio": ratios.calculate_current_ratio(balance),
        "Debt-to-Assets Ratio": ratios.calculate_debt_to_assets_ratio(balance),
        "Return on Assets": ratios.calculate_return_on_assets(income, balance),
        "Earnings Per Share": ratios.calculate_earnings_per_share(latest_income, latest_balance),
        "Price-to-Earnings Ratio": ratios.calculate_price_to_earnings_ratio(
            company.price, latest_income, latest_balance),
        "Price-to-Book Ratio": ratios.calculate_price_to_book_ratio(company.price, latest_balance),
        "Return on Equity": ratios.calculate_return_on_equity(income, balance),
        "Debt-to-Equity Ratio": ratios.calculate_debt_to_equity_ratio(balance),
        "Operating Margin": ratios.calculate_operating_margin(income),
        "Asset Turnover Ratio": ratios.calculate_asset_turnover_ratio(income, balance),
        "Revenue Growth": ratios.calculate_revenue_growth(income),
        "Net Income Growth": ratios.calculate_net_income_growth(income),
        "Free Cash Flow Growth": ratios.calculate_free_cash_flow_growth(company.cashflow),
    }


def print_results(results):
    for name, value in results.items():
        print(f"{name}: {value:.4f}" if isinstance(value, float) else f"{name}: {value}")


def print_data_used(company):
    if company.skipped_year is not None:
        print(f"NOTE: data for the year to {company.skipped_year.date()} is incomplete, "
              "so it is not used.")
    print(f"Yearly ratios use the year to {company.income.columns[0].date()}.")
    print(f"EPS, P/E, P/B and the valuation use the {company.latest_period}.")


def print_statements(company):
    for name, statement in [("Income Statement", company.income),
                            ("Balance Sheet", company.balance),
                            ("Cash Flow Statement", company.cashflow)]:
        print(f"\n{name}:")
        print(statement.head())


def describe_past_growth(name, statement, row_name):
    growth, years = valuation.calculate_past_growth(statement, row_name)
    if math.isnan(growth):
        return f"{name} growth in the past: not available"
    return f"{name} growth in the past: {growth:.1%} a year over {years} years"


def describe_needed_cash_flow(company, average_fcf, required_return):
    needed = valuation.calculate_implied_growth(company.current_price, average_fcf, required_return)
    if math.isnan(needed):
        return "Today's price needs yearly free cash flow growth outside -50% to 100%."
    return f"Today's price needs free cash flow to grow {needed:.1%} a year for 5 years."


def describe_price(company, results, fair_pe, required_return):
    """Say what today's price assumes. These are facts, not a prediction."""
    price, method = company.current_price, results["Method"]
    lines = []
    if method == valuation.DCF:
        lines.append(describe_past_growth("Free cash flow", company.cashflow, "Free Cash Flow") + ".")
    elif method == valuation.BANK:
        needed = valuation.calculate_implied_return_on_equity(
            price, valuation.calculate_book_value_per_share(company.latest_balance), required_return)
        actual = ratios.calculate_return_on_equity(company.latest_income, company.latest_balance)
        lines.append(f"Today's price needs a return on equity of {needed:.1%}. It is now {actual:.1%}.")
    elif method == valuation.AVERAGE:
        pe = ratios.calculate_price_to_earnings_ratio(
            company.price, company.latest_income, company.latest_balance)
        lines.append(f"Today's P/E is {pe:.1f}. You entered {fair_pe:.1f} as fair.")
    else:
        lines.append(f"There is no estimate, because {results['Why This Method']}.")
    if not math.isnan(results["Estimated Value"]):
        gap = price / results["Estimated Value"] - 1
        lines.append(f"Today's price is {abs(gap):.0%} {'above' if gap > 0 else 'below'} the estimate.")
    return lines


def build_comparison_row(company, peers):
    """Put the company's numbers in the same form as the peer data."""
    income, balance = company.latest_income, company.latest_balance
    revenue = ratios.get_value(income, "Total Revenue")
    industry = peers.loc[peers["ticker"] == company.ticker, "industry"]
    return comparables.add_features(pd.DataFrame([{
        "ticker": company.ticker,
        "industry": industry.iloc[-1] if len(industry) else None,
        "price": company.current_price,
        "eps": ratios.calculate_earnings_per_share(income, balance),
        "revenue": revenue,
        # Growth comes from the last two full years
        "previous_revenue": revenue / (1 + ratios.calculate_revenue_growth(company.income)),
        "net_income": ratios.get_value(income, "Net Income"),
        "average_net_income": company.income.loc["Net Income"].iloc[:3].mean(),
        "equity": ratios.get_value(balance, "Stockholders Equity"),
        "assets": ratios.get_value(balance, "Total Assets"),
        "long_term_debt": ratios.get_value(balance, "Long Term Debt"),
        "research": ratios.get_value(income, "Research And Development")}]))


def get_typical_pe(company):
    """Middle P/E of the other US companies: in the same broad industry, and of all of them.

    The industry is None if it is unknown or has too few companies.
    """
    peers = comparables.load_peers()
    newest = peers[peers["date"] == peers["date"].max()]
    industry = newest.loc[newest["ticker"] == company.ticker, "industry"]
    others = newest[(newest["ticker"] != company.ticker) & newest["pe"].notna()]
    same = others[others["industry"].isin(industry)]
    return {
        "industry": float(same["pe"].median()) if len(same) >= comparables.MIN_INDUSTRY_SIZE else None,
        "industry_companies": len(same),
        "all": float(others["pe"].median()),
        "date": newest["date"].iloc[0]}


def print_pe(company):
    pe = ratios.calculate_price_to_earnings_ratio(
        company.price, company.latest_income, company.latest_balance)
    print("\nToday's P/E: " + ("none, because there is no profit" if math.isnan(pe) else f"{pe:.1f}"))
    try:
        typical = get_typical_pe(company)
    except FileNotFoundError:
        return  # the growth check explains what to do
    if typical["industry"] is not None:
        print(f"Middle P/E of {typical['industry_companies']} companies in its broad industry: "
              f"{typical['industry']:.1f}")
    print(f"Middle P/E of all US companies in the data: {typical['all']:.1f}")
    if not math.isnan(pe):
        print(describe_pe(pe, typical["all"]))


def describe_pe(pe, usual_pe):
    if pe > usual_pe * 1.1:
        return "Higher than usual: the price expects more growth than for most companies."
    if pe < usual_pe * 0.9:
        return "Lower than usual: the price expects less growth than for most companies."
    return "Close to usual: the price expects about the same growth as for most companies."


def get_key_ratios(company):
    """The few ratios to look at first, as text.

    Banks and insurers have no current ratio. Debt and free cash flow say little about them,
    so they get price-to-book instead.
    """
    income, balance = company.income, company.balance
    growth = ratios.calculate_revenue_growth(income)
    margin = ratios.calculate_net_profit_margin(income)
    key = {"Revenue growth": f"{growth:.1%}", "Net profit margin": f"{margin:.1%}"}
    if math.isnan(ratios.calculate_current_ratio(balance)):
        pb = ratios.calculate_price_to_book_ratio(company.price, company.latest_balance)
        key["Price-to-book"] = f"{pb:.2f}"
    else:
        key["Debt-to-equity"] = f"{ratios.calculate_debt_to_equity_ratio(balance):.2f}"
        cash = ratios.calculate_cash_conversion(company.cashflow, income)
        key["Free cash flow / net income"] = f"{cash:.2f}"
    return {name: "Unknown" if value.startswith("nan") else value for name, value in key.items()}


def get_comparison(company):
    """Estimate the P/E from similar companies, or None if this company can't be compared."""
    peers = comparables.load_peers()
    row = build_comparison_row(company, peers)
    result = comparables.estimate_pe(peers, row, pd.Timestamp.today())
    if result is None:
        return None
    eps = row["eps"].iloc[0]
    return {**result, "low_price": result["low"] * eps, "high_price": result["high"] * eps}


def print_comparison(company):
    """Estimate the P/E from similar companies. Returns the estimate, or None."""
    print("\nComparison with similar companies:")
    try:
        result = get_comparison(company)
    except FileNotFoundError:
        print("Skipped: data/peers.csv is missing. Run python research/build_peers.py to create it.")
        return None
    if result is None:
        print("Skipped: needs a profit, positive equity and two years of revenue.")
        return None
    price, low, high = company.current_price, result["low_price"], result["high_price"]
    place = "inside" if low <= price <= high else "above" if price > high else "below"
    print(f"Estimated P/E: {result['estimate']:.1f}, from {result['companies']} US companies "
          f"on {result['date'].date()}")
    print(f"80% range: P/E {result['low']:.1f} to {result['high']:.1f}, "
          f"or a price of {low:.2f} to {high:.2f}")
    print(f"Today's price is {place} the range.")
    print("Closest companies:",
          ", ".join(f"{ticker} (P/E {pe:.1f})" for ticker, pe in result["closest"]))
    if result["is_old"]:
        print("WARNING: this data is more than 6 months old, so the range may hold less than 80% "
              "of the time. Run python research/build_peers.py to update it.")
    return result["estimate"]


def get_growth_check(company, required_return):
    """Compare the growth today's price needs with the past, or None if there is no profit."""
    pe = ratios.calculate_price_to_earnings_ratio(
        company.price, company.latest_income, company.latest_balance)
    if math.isnan(pe):
        return None
    history = growth_check.load_history(required_return=required_return)
    # The profit shows how large the company is compared with the US companies in the data
    profit = ratios.get_value(company.latest_income, "Net Income")
    return growth_check.check_company(
        history, pe, get_typical_pe(company)["all"], pd.Timestamp.today().year, required_return,
        net_income=profit if company.currency == "USD" else None)


def simulate_growth(check, required_return):
    """The same company in many situations. Returns (growth in each one, summary)."""
    history = growth_check.load_history(required_return=required_return)
    errors = growth_check.get_tested_errors(history, pd.Timestamp.today().year)
    growth = monte_carlo.simulate_growth(check["realistic"], errors)
    return growth, monte_carlo.summarize_growth(growth, check["needed"])


def get_growth_paths(needed, required_return):
    """What really happened to the profit of 100 past companies that needed similar growth."""
    history = growth_check.load_history(required_return=required_return)
    similar = growth_check.find_similar(history, needed, pd.Timestamp.today().year)
    return growth_check.get_paths(similar, growth_check.load_profits(), needed)


def print_growth_check(company, required_return):
    """Say if the growth behind today's price is realistic. Returns the realistic growth, or None."""
    print("\nIs the growth behind this price realistic?")
    try:
        result = get_growth_check(company, required_return)
    except FileNotFoundError:
        print("Skipped: data/peers.csv is missing. Run python research/build_peers.py to create it.")
        return None
    if result is None:
        print("Skipped: the company needs to make a profit.")
        return None
    print(f"Needed: profit must grow {result['needed']:.1%} a year for 5 years "
          f"to earn you {required_return:.0%} a year. This expects a P/E of about "
          f"{result['later_pe']:.0f} by then.")
    print(f"Past: {result['reached']:.0%} of {result['similar']} similar cases grew that fast.")
    print(f"Realistic: about {result['realistic']:.1%} a year. Most similar companies grew between "
          f"{result['low']:.1%} and {result['high']:.1%}.")
    growth, summary = simulate_growth(result, required_return)
    print(f"Simulation: in {len(growth):,} situations, growth was {summary['average']:.1%} a year on "
          f"average (the sample mean) and {summary['middle']:.1%} in the middle. "
          f"{summary['reached']:.0%} reached the growth needed.")
    return result["realistic"]


def ask_growth(realistic):
    if realistic is None:
        return ask_percent("Enter yearly growth for the next 5 years in % (e.g. 5): ")
    return ask_number(f"Enter yearly growth for the next 5 years in %, "
                      f"or press Enter to use {realistic:.1%}: ", default=realistic * 100) / 100


def ask_number(question, default=None, above=None):
    """Ask until the answer is a number. Enter gives the default, if there is one."""
    while True:
        answer = input(question).strip().rstrip("%")
        if not answer and default is not None:
            return default
        try:
            number = float(answer)
        except ValueError:
            number = math.nan
        if not math.isfinite(number):
            print("Please enter a number, such as 10.")
        elif above is not None and number <= above:
            print(f"Please enter a number above {above}.")
        else:
            return number


def ask_fair_pe(estimate):
    if estimate is None:
        return ask_number("Enter a fair P/E ratio for this stock (e.g. 15): ", above=0)
    return ask_number(f"Enter a fair P/E ratio, or press Enter to use {estimate:.1f}: ",
                      default=estimate, above=0)


def print_simulation(average_fcf, latest_fcf, growth_rate, required_return, current_price):
    values = monte_carlo.simulate_dcf(average_fcf, latest_fcf, growth_rate, required_return)
    result = monte_carlo.summarize_simulation(values, current_price)
    low, middle, high, below = result.values()
    print(f"\nMonte Carlo simulation ({len(values):,} runs of the DCF with varied inputs):")
    print(f"Middle value: {middle:.2f}")
    print(f"80% of results are between {low:.2f} and {high:.2f}.")
    print(f"Today's price is higher than {below:.1%} of the results. This is not the chance "
          "that the price will fall.")


def ask_percent(question, default=None, above=None):
    return ask_number(question, default=default, above=above) / 100


def ask_fair_ratios(company):
    """Ask for a fair P/E and P/B, after showing today's and those of similar companies."""
    income, balance = company.latest_income, company.latest_balance
    pe = ratios.calculate_price_to_earnings_ratio(company.price, income, balance)
    pb = ratios.calculate_price_to_book_ratio(company.price, balance)
    estimate = print_comparison(company)
    print(f"Today's P/E is {pe:.1f} and P/B is {pb:.1f}.")
    return ask_fair_pe(estimate), ask_number(
        "Enter a fair P/B ratio for this stock (e.g. 1.5): ", above=0)


def get_cash_flows(company):
    """Free cash flow per share: (3-year average, latest)."""
    balance = company.latest_balance
    return (valuation.calculate_average_fcf_per_share(company.cashflow, balance),
            valuation.calculate_average_fcf_per_share(company.latest_cashflow, balance, years=1))


def choose_method(company):
    """Pick the valuation method that suits the company. Returns (method, reason)."""
    return valuation.choose_method(
        ratios.calculate_earnings_per_share(company.latest_income, company.latest_balance),
        get_cash_flows(company)[0],
        not math.isnan(ratios.calculate_current_ratio(company.balance)))


def calculate_estimate(company, required_return, growth_rate=None, fair_pe=math.nan, fair_pb=math.nan):
    """Value the company. For the DCF, also give a low and high value and check the cash flow."""
    results = valuation.value_company(
        company.latest_income, company.latest_balance, company.cashflow,
        not math.isnan(ratios.calculate_current_ratio(company.balance)),
        fair_pe, fair_pb, growth_rate, required_return)
    if results["Method"] == valuation.DCF:
        average_fcf, latest_fcf = get_cash_flows(company)
        results["Low"], _, results["High"] = valuation.calculate_dcf_range(
            average_fcf, growth_rate, required_return).values()
        warning = valuation.get_cash_flow_warning(average_fcf, latest_fcf)
        if warning:
            other = valuation.calculate_dcf_value(latest_fcf, growth_rate, required_return)
            results["Warning"] = warning + (
                "." if math.isnan(other) else f". Starting from the latest one gives {other:.2f}.")
    return results


def print_estimate(company, required_return, realistic):
    """Estimate the value with the one method that suits the company.

    Asks only for the inputs that method needs. Returns (fair P/E, fair P/B, growth);
    the ones that were not needed are None.
    """
    method, reason = choose_method(company)
    print("\nEstimated value:")
    print(f"Method: {method}, because {reason}.")

    fair_pe = fair_pb = growth_rate = None
    if method == valuation.DCF:
        growth_rate = ask_growth(realistic)
        results = calculate_estimate(company, required_return, growth_rate)
    elif method == valuation.AVERAGE:
        fair_pe, fair_pb = ask_fair_ratios(company)
        results = calculate_estimate(company, required_return, fair_pe=fair_pe, fair_pb=fair_pb)
    else:
        results = calculate_estimate(company, required_return)

    print()
    if method == valuation.DCF:
        print(f"Estimated value: {results['Estimated Value']:.2f} (from {results['Low']:.2f} to "
              f"{results['High']:.2f} with slightly different inputs)")
    elif not math.isnan(results["Estimated Value"]):
        print(f"Estimated value: {results['Estimated Value']:.2f}")
    print(f"Current price: {company.current_price:.2f}")
    if results["Warning"] != "None":
        print(f"Warning: {results['Warning']}")
    for line in describe_price(company, results, fair_pe, required_return):
        print(f"- {line}")
    print("\nThe estimate depends on your inputs and is not a prediction. In a test on 2010-2025 "
          "data,\nestimates like this did not reliably show which shares would do better. "
          "See docs/details.md.")
    return fair_pe, fair_pb, growth_rate


def print_details(company, required_return, fair_pe, fair_pb, growth_rate):
    """Show the statements, ratios and other valuation methods."""
    print("\nPrices:")
    print(company.price.describe())
    print_results(calculate_price_statistics(company.price))
    print_statements(company)
    print("\nRatios:")
    print_results(calculate_ratios(company))

    if growth_rate is not None:
        average_fcf, latest_fcf = get_cash_flows(company)
        print("\nMore about the DCF:")
        print(f"Average free cash flow per share (3 years): {average_fcf:.2f}")
        print(f"Free cash flow per share ({company.latest_period}): {latest_fcf:.2f}")
        print(describe_past_growth("Revenue", company.income, "Total Revenue"))
        print(describe_needed_cash_flow(company, average_fcf, required_return))
        print_simulation(average_fcf, latest_fcf, growth_rate, required_return, company.current_price)

    if fair_pe is None:
        fair_pe, fair_pb = ask_fair_ratios(company)
    eps = ratios.calculate_earnings_per_share(company.latest_income, company.latest_balance)
    book_value = valuation.calculate_book_value_per_share(company.latest_balance)
    print("\nOther methods:")
    print_results({
        "PE Valuation": valuation.calculate_pe_valuation(eps, fair_pe),
        "PB Valuation": valuation.calculate_pb_valuation(book_value, fair_pb),
        "Graham Value": valuation.calculate_graham_value(eps, book_value)})


def analyze(company):
    print_data_used(company)
    print_pe(company)
    print("\nKey ratios (last full year):")
    for name, value in get_key_ratios(company).items():
        print(f"{name}: {value}")
    # The DCF assumes 3% growth forever and also tries a return 1 point lower
    default = growth_check.REQUIRED_RETURN * 100
    required_return = ask_percent(
        f"\nEnter the yearly return you want in %, or press Enter to use {default:.0f}%: ",
        default=default, above=4)
    realistic = print_growth_check(company, required_return)
    used = print_estimate(company, required_return, realistic)
    answer = input("\nType y to see the statements, ratios and other methods, "
                   "or press Enter to finish: ")
    if answer.strip().lower() in ("y", "yes"):
        print_details(company, required_return, *used)


def main():
    ticker = input("Enter the stock ticker symbol: ").upper()
    try:
        analyze(load_company(ticker))
    except ValueError as error:
        print(error)


if __name__ == "__main__":
    main()
