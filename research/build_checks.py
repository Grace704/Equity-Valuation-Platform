"""Build the data that tests the growth check: share returns, and the companies that are missing.

Run from the main project folder after build_peers.py (needs internet, takes a few minutes):
    python research/build_checks.py
Saves data/returns.csv and data/missing.csv

Sources: yearly reports from the US SEC, and prices from Yahoo Finance.
"""
import math
import os
import sys
from concurrent.futures import ThreadPoolExecutor

import pandas as pd

from build_peers import (FIRST_YEAR, REPORT_DELAY, choose_companies, download,
                         download_fundamentals)

MARKET = "SPY"  # a fund that follows the 500 largest US companies


def get_june_prices(close, years):
    """Price of each share on 30 June, or on the last trading day before it.

    `close` must include dividends and splits, so that price changes are total returns.
    """
    rows = []
    for ticker in close:
        prices = close[ticker].dropna()
        for year in years:
            date = pd.Timestamp(year, 6, 30)
            recent = prices[(prices.index <= date) & (prices.index > date - pd.Timedelta(days=10))]
            if len(recent):
                rows.append((year, ticker, recent.iloc[-1]))
    return pd.DataFrame(rows, columns=["year", "ticker", "price_with_dividends"])


def get_status(details):
    """Why a company is or is not in data/peers.csv. Follows the rules in build_peers.py."""
    if not details:
        return "unknown"
    if not details["tickers"]:
        return "stopped trading"
    if not set(details["exchanges"]) & {"NYSE", "Nasdaq"}:
        return "not on a main exchange"
    if "10-K" not in details["filings"]["recent"]["form"]:
        return "foreign"
    return "still trades"


def list_companies(fundamentals, status, years):
    """One row per profitable company per 30 June, with its profit then and 5 years later."""
    def latest(rows, date):
        age = (date - rows["end"]).dt.days
        rows = rows[(age >= REPORT_DELAY) & (age <= REPORT_DELAY + 365)]
        return rows["net_income"].iloc[-1] if len(rows) else math.nan
    table = []
    for number, rows in fundamentals[fundamentals["cik"].isin(status)].groupby("cik"):
        for year in years:
            income = latest(rows, pd.Timestamp(year, 6, 30))
            if income > 0:
                table.append((year, number, status[number], income,
                              latest(rows, pd.Timestamp(year + 5, 6, 30))))
    return pd.DataFrame(table, columns=["year", "sec_number", "status", "net_income", "later_income"])


def main():
    import yfinance as yf

    cache_folder = sys.argv[1] if len(sys.argv) > 1 else None  # optional: reuse downloads
    today = pd.Timestamp.today().normalize()
    years = [year for year in range(FIRST_YEAR, today.year + 1) if pd.Timestamp(year, 6, 30) < today]
    tickers = sorted(pd.read_csv("data/peers.csv")["ticker"].unique())
    print(f"Downloading prices of {len(tickers)} companies...")
    close = yf.download([*tickers, MARKET], start=f"{FIRST_YEAR}-06-01", auto_adjust=True,
                        progress=False)["Close"]
    prices = get_june_prices(close, years)
    prices.to_csv("data/returns.csv", index=False, float_format="%.6g")
    print(f"Saved {len(prices)} prices of {prices['ticker'].nunique()} companies to data/returns.csv")

    print("Downloading yearly reports from the SEC...")
    if cache_folder:
        os.makedirs(cache_folder, exist_ok=True)
    fundamentals = download_fundamentals(today, cache_folder)
    numbers = choose_companies(fundamentals)
    with ThreadPoolExecutor(4) as pool:
        details = pool.map(lambda number: download(
            f"https://data.sec.gov/submissions/CIK{number:010d}.json", cache_folder), numbers)
        status = {number: get_status(content) for number, content in zip(numbers, details)}
    table = list_companies(fundamentals, status, [year for year in years if year + 5 <= today.year])
    table.to_csv("data/missing.csv", index=False, float_format="%.6g")
    print(pd.Series(status).value_counts().to_string())
    print(f"Saved {len(table)} rows to data/missing.csv")


if __name__ == "__main__":
    main()
