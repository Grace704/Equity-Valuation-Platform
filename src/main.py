import math

from data_loader import (
    download_price_data,
    download_financial_statements,
    download_quarterly_statements,
    use_complete_years,
    get_latest_figures,
    get_currencies,
    check_currencies_match)

from statistics import (
    calculate_daily_returns, 
    calculate_average_daily_return, 
    calculate_annalized_return, 
    calculate_annualized_volatility, 
    calculate_sharpe_ratio)

from ratios import (
    calculate_net_profit_margin,
    calculate_current_ratio,
    calculate_debt_to_assets_ratio,
    calculate_return_on_assets,
    calculate_earnings_per_share,
    calculate_price_to_earnings_ratio,
    calculate_price_to_book_ratio,
    calculate_return_on_equity,
    calculate_debt_to_equity_ratio,
    calculate_operating_margin,
    calculate_asset_turnover_ratio,
    calculate_revenue_growth,
    calculate_net_income_growth,
    calculate_free_cash_flow_growth)

from valuation import (
    calculate_book_value_per_share,
    calculate_pe_valuation,
    calculate_pb_valuation,
    calculate_graham_value,
    summarize_valuation,
    calculate_average_fcf_per_share,
    calculate_dcf_range,
    calculate_past_growth,
    calculate_implied_growth)

ticker = input("Enter the stock ticker symbol: ").upper()

try:
    price, file_path = download_price_data(ticker)

    # Ratios and valuations are wrong if the price and statements use different currencies
    traded, reported = get_currencies(ticker)
    check_currencies_match(ticker, traded, reported)

    print(f"Saved price data to {file_path}")
    print(price.head())
    print(price.describe())

    daily_returns = calculate_daily_returns(price)
    print("Daily Returns:")
    print(daily_returns.head())

    average_daily_return = calculate_average_daily_return(daily_returns)
    print("Average Daily Return:")
    print(average_daily_return)

    annualized_return = calculate_annalized_return(daily_returns)
    print("Annualized Return:")
    print(annualized_return)

    annualized_volatility = calculate_annualized_volatility(daily_returns)
    print("Annualized Volatility:")
    print(annualized_volatility)

    sharpe_ratio = calculate_sharpe_ratio(daily_returns)
    print("Sharpe Ratio:")
    print(sharpe_ratio)

    statements = download_financial_statements(ticker)
    newest_date = statements[0].columns[0]
    income_statement, balance_sheet, cashflow = use_complete_years(*statements)
    latest_income, latest_balance, latest_cashflow, latest_period = get_latest_figures(
        *download_quarterly_statements(ticker), income_statement, balance_sheet, cashflow)

    year_used = income_statement.columns[0]
    if year_used != newest_date:
        print(f"NOTE: data for the year to {newest_date.date()} is incomplete, so it is not used.")
    print(f"Yearly ratios use the year to {year_used.date()}.")
    print(f"EPS, P/E, P/B and the valuation use the {latest_period}.")
    
    print("Income Statement:")
    print(income_statement.head())

    print("\nBalance Sheet:")
    print(balance_sheet.head())

    print("\nCash Flow Statement:")
    print(cashflow.head())
    
    net_profit_margin = calculate_net_profit_margin(income_statement)
    print("Net Profit Margin:")
    print(net_profit_margin)

    current_ratio = calculate_current_ratio(balance_sheet)
    print("Current Ratio:")
    print(current_ratio)

    debt_to_assets = calculate_debt_to_assets_ratio(balance_sheet)
    print("Debt-to-Assets Ratio:")
    print(debt_to_assets)

    return_on_assets = calculate_return_on_assets(income_statement, balance_sheet)
    print("Return on Assets:")
    print(return_on_assets)

    earnings_per_share = calculate_earnings_per_share(latest_income, latest_balance)
    print("Earnings Per Share:")
    print(earnings_per_share)

    price_to_earnings = calculate_price_to_earnings_ratio(price, latest_income, latest_balance)
    print("Price-to-Earnings Ratio:")
    print(price_to_earnings)
    
    price_to_book = calculate_price_to_book_ratio(price, latest_balance)
    print("Price-to-Book Ratio:")
    print(price_to_book)

    return_on_equity = calculate_return_on_equity(income_statement, balance_sheet)
    print("Return on Equity:")
    print(return_on_equity)

    debt_to_equity = calculate_debt_to_equity_ratio(balance_sheet)
    print("Debt-to-Equity Ratio:")
    print(debt_to_equity)

    operating_margin = calculate_operating_margin(income_statement)
    print("Operating Margin:")
    print(operating_margin)
    
    asset_turnover = calculate_asset_turnover_ratio(income_statement, balance_sheet)
    print("Asset Turnover Ratio:")
    print(asset_turnover)
    
    revenue_growth = calculate_revenue_growth(income_statement)
    print("Revenue Growth:")
    print(revenue_growth)

    net_income_growth = calculate_net_income_growth(income_statement)
    print("Net Income Growth:")
    print(net_income_growth)

    free_cash_flow_growth = calculate_free_cash_flow_growth(cashflow)
    print("Free Cash Flow Growth:")
    print(free_cash_flow_growth)

    book_value_per_share = calculate_book_value_per_share(latest_balance)
    current_price = price["Close"].dropna().iloc[-1]

    print(f"\nToday's P/E is {price_to_earnings:.1f} and P/B is {price_to_book:.1f}.")
    fair_pe_ratio = float(input("Enter a fair P/E ratio for this stock (e.g. 15): "))
    fair_pb_ratio = float(input("Enter a fair P/B ratio for this stock (e.g. 1.5): "))

    pe_valuation = calculate_pe_valuation(earnings_per_share, fair_pe_ratio)
    pb_valuation = calculate_pb_valuation(book_value_per_share, fair_pb_ratio)
    graham_value = calculate_graham_value(earnings_per_share, book_value_per_share)

    print("\nDiscounted Cash Flow (DCF):")
    dcf_value = math.nan  # stays empty if the DCF is skipped
    fcf_per_share = calculate_average_fcf_per_share(cashflow, latest_balance)
    if math.isnan(current_ratio):
        print("Skipped: no current assets or liabilities reported, which is typical of "
              "banks and insurers. DCF does not suit them.")
    elif math.isnan(fcf_per_share):
        print("Skipped: needs 3 years of free cash flow data.")
    elif fcf_per_share <= 0:
        print("Skipped: average free cash flow is zero or negative.")
    else:
        print(f"Average free cash flow per share (3 years): {fcf_per_share:.2f}")
        latest_fcf = calculate_average_fcf_per_share(latest_cashflow, latest_balance, years=1)
        print(f"Free cash flow per share ({latest_period}): {latest_fcf:.2f}")
        for name, statement, row in [("Revenue", income_statement, "Total Revenue"),
                                     ("Free cash flow", cashflow, "Free Cash Flow")]:
            past_growth, years = calculate_past_growth(statement, row)
            if math.isnan(past_growth):
                print(f"{name} growth in the past: not available")
            else:
                print(f"{name} growth in the past: {past_growth:.1%} a year over {years} years")
        growth_rate = float(input("Enter yearly growth for the next 5 years in % (e.g. 5): ")) / 100
        required_return = float(input("Enter the yearly return you want in % (e.g. 10): ")) / 100
        dcf_range = calculate_dcf_range(fcf_per_share, growth_rate, required_return)
        for key, value in dcf_range.items():
            print(f"{key}: {value:.2f}")
        dcf_value = dcf_range["DCF Middle"]
        implied_growth = calculate_implied_growth(current_price, fcf_per_share, required_return)
        if math.isnan(implied_growth):
            print("Growth needed to justify today's price: outside -50% to 100% a year")
        else:
            print(f"Growth needed to justify today's price: {implied_growth:.1%} a year for 5 years "
                  f"(you entered {growth_rate:.1%})")

    valuation_summary = summarize_valuation(
        pe_valuation, pb_valuation, graham_value, dcf_value,
        earnings_per_share, current_price)

    print("\nValuation Summary:")
    for key, value in valuation_summary.items():
        print(f"{key}: {value}")
    print("Note: these verdicts have not been tested against what prices did later.")

except ValueError as error:
    print(error)

