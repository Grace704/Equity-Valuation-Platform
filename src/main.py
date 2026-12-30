"""Analyze one company: price statistics, financial ratios and an estimated value.

Run from the main project folder:
    python src/main.py
"""
import math
from dataclasses import dataclass

import pandas as pd

import monte_carlo
import price_statistics
import ratios
import valuation
from data_loader import (
    check_currencies_match,
    download_financial_statements,
    download_price_data,
    download_quarterly_statements,
    get_currencies,
    get_latest_figures,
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

    @property
    def current_price(self):
        return self.price["Close"].dropna().iloc[-1]


def load_company(ticker):
    price, file_path = download_price_data(ticker)

    # Ratios and valuations are wrong if the price and statements use different currencies
    check_currencies_match(ticker, *get_currencies(ticker))
    print(f"Saved price data to {file_path}")

    statements = download_financial_statements(ticker)
    newest_date = statements[0].columns[0]
    yearly = use_complete_years(*statements)
    latest = get_latest_figures(*download_quarterly_statements(ticker), *yearly)
    skipped_year = newest_date if yearly[0].columns[0] != newest_date else None
    return Company(price, *yearly, *latest, skipped_year)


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


def describe_price(company, results, fair_pe, required_return):
    """Say what today's price assumes. These are facts, not a prediction."""
    price, method = company.current_price, results["Method"]
    lines = []
    if method == valuation.DCF:
        average_fcf = valuation.calculate_average_fcf_per_share(company.cashflow, company.latest_balance)
        needed = valuation.calculate_implied_growth(price, average_fcf, required_return)
        if math.isnan(needed):
            lines.append("Today's price needs yearly growth outside -50% to 100%.")
        else:
            lines.append(f"Today's price needs free cash flow to grow {needed:.1%} a year for 5 years.")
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


def print_simulation(average_fcf, latest_fcf, growth_rate, required_return, current_price):
    values = monte_carlo.simulate_dcf(average_fcf, latest_fcf, growth_rate, required_return)
    result = monte_carlo.summarize_simulation(values, current_price)
    low, middle, high, below = result.values()
    print(f"\nMonte Carlo simulation ({len(values):,} runs of the DCF with varied inputs):")
    print(f"Middle value: {middle:.2f}")
    print(f"80% of results are between {low:.2f} and {high:.2f}.")
    print(f"Today's price is higher than {below:.1%} of the results. This is not the chance "
          "that the price will fall.")


def ask_percent(question):
    return float(input(question)) / 100


def run_valuation(company):
    """Ask for the inputs the chosen method needs, then print the estimate."""
    income, balance, cashflow = company.latest_income, company.latest_balance, company.cashflow
    pe = ratios.calculate_price_to_earnings_ratio(company.price, income, balance)
    pb = ratios.calculate_price_to_book_ratio(company.price, balance)
    print(f"\nToday's P/E is {pe:.1f} and P/B is {pb:.1f}.")
    fair_pe = float(input("Enter a fair P/E ratio for this stock (e.g. 15): "))
    fair_pb = float(input("Enter a fair P/B ratio for this stock (e.g. 1.5): "))

    eps = ratios.calculate_earnings_per_share(income, balance)
    average_fcf = valuation.calculate_average_fcf_per_share(cashflow, balance)
    has_current_assets = not math.isnan(ratios.calculate_current_ratio(company.balance))
    method, reason = valuation.choose_method(eps, average_fcf, has_current_assets)
    print(f"\nMethod: {method}, because {reason}.")

    growth_rate = required_return = warning = None
    if method == valuation.DCF:
        latest_fcf = valuation.calculate_average_fcf_per_share(company.latest_cashflow, balance, years=1)
        print(f"Average free cash flow per share (3 years): {average_fcf:.2f}")
        print(f"Free cash flow per share ({company.latest_period}): {latest_fcf:.2f}")
        print(describe_past_growth("Revenue", company.income, "Total Revenue"))
        print(describe_past_growth("Free cash flow", cashflow, "Free Cash Flow"))
        growth_rate = ask_percent("Enter yearly growth for the next 5 years in % (e.g. 5): ")
    if method in (valuation.DCF, valuation.BANK):
        required_return = ask_percent("Enter the yearly return you want in % (e.g. 10): ")
    if method == valuation.DCF:
        print()
        for name, value in valuation.calculate_dcf_range(
                average_fcf, growth_rate, required_return).items():
            print(f"{name}: {value:.2f}")
        print_simulation(average_fcf, latest_fcf, growth_rate, required_return, company.current_price)
        warning = valuation.get_cash_flow_warning(average_fcf, latest_fcf)
        if warning:
            other = valuation.calculate_dcf_value(latest_fcf, growth_rate, required_return)
            warning += "." if math.isnan(other) else f". Starting from the latest one gives {other:.2f}."

    results = valuation.value_company(income, balance, cashflow, has_current_assets,
                                      fair_pe, fair_pb, growth_rate, required_return)
    if warning:
        results["Warning"] = warning
    results["Current Price"] = company.current_price

    print("\nValuation Summary:")
    for name, value in results.items():
        print(f"{name}: {value:.2f}" if isinstance(value, float) else f"{name}: {value}")
    print("\nWhat today's price means:")
    for line in describe_price(company, results, fair_pe, required_return):
        print(f"- {line}")
    print("\nThe estimate depends on your inputs and is not a prediction. In a test on 2010-2025 "
          "data,\nestimates like this did not reliably show which shares would do better. "
          "See the README.")


def main():
    ticker = input("Enter the stock ticker symbol: ").upper()
    try:
        company = load_company(ticker)
        print(company.price.head())
        print(company.price.describe())
        print_results(calculate_price_statistics(company.price))
        print_data_used(company)
        print("\nRatios:")
        print_results(calculate_ratios(company))
        run_valuation(company)
    except ValueError as error:
        print(error)


if __name__ == "__main__":
    main()
