"""Run every ratio and valuation function on 10 different companies and list what breaks.

Put this file in the main project folder (next to README.md), then run:
    python check_tickers.py
Results are printed and saved to reports/ticker_check.csv
"""
import math
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.join(ROOT, "src"))

import pandas as pd
import data_loader
import ratios
import valuation

# Each ticker is here to test something different.
TICKERS = {
    "AAPL": "normal large company",
    "KO": "stable dividend company",
    "JPM": "bank",
    "PGR": "insurer",
    "RIVN": "losing money",
    "SBUX": "negative equity",
    "O": "real estate trust",
    "SHOP": "software, uneven earnings",
    "TSM": "reports in TWD, trades in USD",
    "RY.TO": "Canadian bank",
}

FAIR_PE, FAIR_PB = 15, 1.5  # placeholders, only used to test the code


def build_checks(price, income, balance, cashflow, latest_income, latest_balance):
    """Map each result name to a function that calculates it."""
    return {
        "net_margin": lambda: ratios.calculate_net_profit_margin(income),
        "current_ratio": lambda: ratios.calculate_current_ratio(balance),
        "debt_to_assets": lambda: ratios.calculate_debt_to_assets_ratio(balance),
        "debt_to_equity": lambda: ratios.calculate_debt_to_equity_ratio(balance),
        "roa": lambda: ratios.calculate_return_on_assets(income, balance),
        "roe": lambda: ratios.calculate_return_on_equity(income, balance),
        "operating_margin": lambda: ratios.calculate_operating_margin(income),
        "asset_turnover": lambda: ratios.calculate_asset_turnover_ratio(income, balance),
        "eps": lambda: ratios.calculate_earnings_per_share(latest_income, latest_balance),
        "pe": lambda: ratios.calculate_price_to_earnings_ratio(price, latest_income, latest_balance),
        "pb": lambda: ratios.calculate_price_to_book_ratio(price, latest_balance),
        "revenue_growth": lambda: ratios.calculate_revenue_growth(income),
        "net_income_growth": lambda: ratios.calculate_net_income_growth(income),
        "fcf_growth": lambda: ratios.calculate_free_cash_flow_growth(cashflow),
        "book_value_ps": lambda: valuation.calculate_book_value_per_share(latest_balance),
    }


def check_company(price, income, balance, cashflow, latest_income, latest_balance):
    """Return (results, problems) for one company."""
    results, problems = {}, []
    for name, calculate in build_checks(
            price, income, balance, cashflow, latest_income, latest_balance).items():
        try:
            results[name] = float(calculate())
        except Exception as error:
            results[name] = math.nan
            problems.append(f"CRASH {name}: {type(error).__name__} {error}")
            continue
        if math.isnan(results[name]):
            problems.append(f"EMPTY {name}: the data is missing (NaN)")

    # Results that calculate without an error but should not be trusted
    if results["eps"] <= 0:
        problems.append("MEANING pe: EPS is zero or negative, so P/E has no meaning")
    if results["book_value_ps"] <= 0:
        problems.append("MEANING roe, pb, debt_to_equity: equity is zero or negative")
    if "Net Income" in income.index and income.shape[1] > 1:
        if income.loc["Net Income"].iloc[1] < 0:
            problems.append("MEANING net_income_growth: last year was a loss")

    pe_value = valuation.calculate_pe_valuation(results["eps"], FAIR_PE)
    pb_value = valuation.calculate_pb_valuation(results["book_value_ps"], FAIR_PB)
    graham = valuation.calculate_graham_value(results["eps"], results["book_value_ps"])
    used = [n for n, v in [("PE", pe_value), ("PB", pb_value), ("Graham", graham)] if v > 0]
    if len(used) < 3:
        problems.append(f"MEANING intrinsic_value: average uses only {used or 'nothing'}")
    return results, problems


def main():
    import yfinance as yf

    rows = []
    for ticker, why in TICKERS.items():
        print(f"\n{ticker} ({why})")
        try:
            stock = yf.Ticker(ticker)
            price = stock.history(period="5y")
            statements = stock.financials, stock.balance_sheet, stock.cashflow
            if price.empty or any(s.empty for s in statements):
                raise ValueError("price or statement data came back empty")
            newest_date = statements[0].columns[0]
            statements = data_loader.use_complete_years(*statements)
            latest_income, latest_balance, _, _ = data_loader.get_latest_figures(
                *data_loader.download_quarterly_statements(ticker), *statements)
            results, problems = check_company(price, *statements, latest_income, latest_balance)
            if statements[0].columns[0] != newest_date:
                problems.append(f"NOTE: the year to {newest_date.date()} is incomplete, "
                                f"so {statements[0].columns[0].date()} was used")
        except Exception as error:
            results, problems = {}, [f"DOWNLOAD {type(error).__name__}: {error}"]
        else:
            try:
                info = stock.info
                traded, reported = info.get("currency"), info.get("financialCurrency")
                if traded != reported:
                    problems.append(f"MEANING pe, pb: price in {traded}, statements in {reported}")
                data_loader.check_share_count(
                    ticker, ratios.get_value(latest_balance, "Ordinary Shares Number"),
                    data_loader.get_market_shares(ticker))
            except ValueError as error:
                problems.append(f"MEANING eps, pe, pb: {error}")
            except Exception as error:
                problems.append(f"CHECK currency: could not compare ({type(error).__name__})")
        for problem in problems or ["no problems found"]:
            print("  -", problem)
        rows.append({"ticker": ticker, "why": why, **results, "problems": " | ".join(problems)})

    table = pd.DataFrame(rows)
    for name in table.columns.drop(["ticker", "why", "problems"]):
        if table[name].isna().all():
            print(f"\nWARNING {name}: empty for EVERY company, so the data source "
                  "probably changed. Try: python -m pip install --upgrade yfinance")

    os.makedirs(os.path.join(ROOT, "reports"), exist_ok=True)
    out = os.path.join(ROOT, "reports", "ticker_check.csv")
    table.to_csv(out, index=False)
    print(f"\nSaved to {out}")


if __name__ == "__main__":
    main()
