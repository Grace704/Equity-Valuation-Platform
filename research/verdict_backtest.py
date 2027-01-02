"""Test whether the valuation verdicts were right in the past.

Run from the main project folder (needs internet, takes about a minute):
    python research/verdict_backtest.py
Results are printed and saved to reports/verdict_backtest.csv

Rules used to keep the test fair:
- The companies are the Dow Jones 30 as it was in June 2010, not today's winners.
- Each 30 June, the tool only sees yearly reports already filed with the US SEC.
- The estimates come from the same function main.py uses.
- The inputs are the example values in main.py. They were chosen before seeing any results.
- Each return (with dividends) is compared with the average of all tested companies
  over the same days, so a rising market does not make every verdict look good.
"""
import gzip
import json
import math
import os
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import pandas as pd

sys.path.append(os.path.join(os.path.dirname(__file__), "..", "src"))
from valuation import (
    calculate_expected_upside,
    calculate_target_buy_price,
    get_verdict,
    value_company)

FAIR_PE, FAIR_PB, GROWTH, REQUIRED_RETURN = 15, 1.5, 0.05, 0.10
FIRST_YEAR, LAST_YEAR = 2010, 2025

# Today's ticker: SEC company numbers (Disney changed its number in 2019).
# Not included: the original DuPont, because Yahoo no longer has its prices.
COMPANIES = {
    "MMM": [66740], "HWM": [4281], "AXP": [4962], "T": [732717], "BAC": [70858],
    "BA": [12927], "CAT": [18230], "CVX": [93410], "CSCO": [858877], "KO": [21344],
    "DIS": [1001039, 1744489], "XOM": [34088], "GE": [40545], "HPQ": [47217],
    "HD": [354950], "INTC": [50863], "IBM": [51143], "JNJ": [200406], "JPM": [19617],
    "MDLZ": [1103982], "MCD": [63908], "MRK": [310158], "MSFT": [789019], "PFE": [78003],
    "PG": [80424], "TRV": [86312], "RTX": [101829], "VZ": [732712], "WMT": [104169],
}

# Companies file the same number under different names. The first one found is used.
NET_INCOME = ["NetIncomeLoss", "NetIncomeLossAvailableToCommonStockholdersBasic", "ProfitLoss"]
OPERATING_CASH = ["NetCashProvidedByUsedInOperatingActivities",
                  "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations"]
CAPITAL_SPENDING = ["PaymentsToAcquirePropertyPlantAndEquipment",
                    "PaymentsToAcquireProductiveAssets",
                    "PaymentsToAcquireOtherProductiveAssets"]
AVERAGE_SHARES = ["WeightedAverageNumberOfDilutedSharesOutstanding"]
TOTAL_EQUITY = "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest"


def download_filings(company_number, cache_folder=None):
    """Return every number a company has filed with the SEC."""
    path = cache_folder and os.path.join(cache_folder, f"{company_number}.json")
    if path and os.path.exists(path):
        with open(path, encoding="utf-8") as file:
            return json.load(file)["facts"]
    url = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{company_number:010d}.json"
    request = urllib.request.Request(
        url, headers={"User-Agent": "equity-valuation-study/1.0", "Accept-Encoding": "gzip"})
    data = urllib.request.urlopen(request, timeout=60).read()
    if data[:2] == b"\x1f\x8b":
        data = gzip.decompress(data)
    if path:
        with open(path, "wb") as file:
            file.write(data)
    time.sleep(0.5)  # be polite to the SEC's free service
    return json.loads(data)["facts"]


def get_known_values(facts, names, date, group="us-gaap"):
    """Return {period end: value} from yearly reports filed on or before `date`."""
    known = {}
    for name in names:
        values, filed = {}, {}
        for unit_rows in facts.get(group, {}).get(name, {}).get("units", {}).values():
            for row in unit_rows:
                if not row["form"].startswith("10-K") or pd.Timestamp(row["filed"]) > date:
                    continue
                end = pd.Timestamp(row["end"])
                if "start" in row and not 340 <= (end - pd.Timestamp(row["start"])).days <= 380:
                    continue  # not a full year
                if end not in filed or row["filed"] >= filed[end]:  # keep the newest correction
                    values[end], filed[end] = row["val"], row["filed"]
        for end, value in values.items():
            known.setdefault(end, value)
    return known


def get_shares(facts, date):
    """Newest share count. Uses the yearly average if the count is clearly a filing mistake.

    For example, HP's 2017 report lists 165 million shares instead of about 1.65 billion.
    """
    counts = get_known_values(facts, ["EntityCommonStockSharesOutstanding"], date, group="dei")
    averages = get_known_values(facts, AVERAGE_SHARES, date)
    if not counts:
        return math.nan
    newest = counts[max(counts)]
    average = averages[max(averages)] if averages else 0
    return average if newest < average / 3 else newest


def build_statements(facts, date):
    """Return (income, balance, cashflow, reports_current_assets) as known on `date`, or None."""
    net_income = get_known_values(facts, NET_INCOME, date)
    equity = get_known_values(facts, ["StockholdersEquity"], date)
    minority = get_known_values(facts, ["MinorityInterest"], date)
    for end, value in get_known_values(facts, [TOTAL_EQUITY], date).items():
        equity.setdefault(end, value - minority.get(end, 0))
    shares = get_shares(facts, date)
    ends = sorted(set(net_income) & set(equity), reverse=True)
    if not ends or math.isnan(shares) or (date - ends[0]).days > 460:
        return None

    operating = get_known_values(facts, OPERATING_CASH, date)
    spending = get_known_values(facts, CAPITAL_SPENDING, date)
    years = sorted((end for end in operating if end <= ends[0]), reverse=True)[:3]
    free_cash = [operating[end] - spending.get(end, math.nan) for end in years]

    income = pd.DataFrame([[net_income[ends[0]]]], index=["Net Income"])
    balance = pd.DataFrame([[equity[ends[0]]], [shares]],
                           index=["Stockholders Equity", "Ordinary Shares Number"])
    cashflow = pd.DataFrame([free_cash], index=["Free Cash Flow"])
    reports_current_assets = ends[0] in get_known_values(facts, ["AssetsCurrent"], date)
    return income, balance, cashflow, reports_current_assets


def get_return(adjusted_close, date, years):
    """Return with dividends from `date`, or NaN if that much time has not passed."""
    end = date + pd.DateOffset(years=years)
    if end > adjusted_close.index[-1]:
        return math.nan
    return adjusted_close.asof(end) / adjusted_close.asof(date) - 1


def run_test(filings, prices):
    """Return one row per company per year, with the verdict and what happened next."""
    rows = []
    for year in range(FIRST_YEAR, LAST_YEAR + 1):
        date = pd.Timestamp(year=year, month=6, day=30)
        for ticker, facts in filings.items():
            close = prices["Close"][ticker].dropna()
            if close.empty or close.index[0] > date:
                continue
            statements = build_statements(facts, date)
            if statements is None:
                continue
            # Yahoo changes old prices after a share split. Undo that to get the real price.
            splits = prices["Stock Splits"][ticker]
            later_splits = splits[(splits.index > date) & (splits > 0)].prod()
            price = close.asof(date) * later_splits
            results = value_company(*statements, FAIR_PE, FAIR_PB, GROWTH, REQUIRED_RETURN)
            value = results["Estimated Value"]
            adjusted = prices["Adj Close"][ticker].dropna()
            rows.append({
                "Date": date.date(), "Ticker": ticker, "Price": price,
                "Estimated Value": value, "Method": results["Method"],
                "Upside": calculate_expected_upside(value, price),
                "Verdict": get_verdict(price, calculate_target_buy_price(value), value),
                "1y return": get_return(adjusted, date, 1),
                "3y return": get_return(adjusted, date, 3)})
    table = pd.DataFrame(rows)
    for period in ("1y", "3y"):
        average = table.groupby("Date")[f"{period} return"].transform("mean")
        table[f"{period} vs group"] = table[f"{period} return"] - average
    return table


def compare_verdicts(table, period):
    """Average result for each verdict."""
    known = table.dropna(subset=[f"{period} return"])
    groups = known.groupby("Verdict")
    return pd.DataFrame({
        "Verdicts": groups.size(),
        "Average return": groups[f"{period} return"].mean(),
        "Compared with group": groups[f"{period} vs group"].mean(),
        "Beat the group": groups[f"{period} vs group"].agg(lambda gaps: (gaps > 0).mean())})


def compare_yearly(table, period):
    """Cheapest third minus most expensive third for each start date, by the tool's upside."""
    gaps = {}
    for date, group in table.dropna(subset=[f"{period} return", "Upside"]).groupby("Date"):
        ranked = group.sort_values("Upside")
        third = len(ranked) // 3
        if third:
            returns = ranked[f"{period} return"]
            gaps[date] = returns.iloc[-third:].mean() - returns.iloc[:third].mean()
    return pd.Series(gaps, dtype=float)


def main():
    import yfinance as yf

    cache_folder = sys.argv[1] if len(sys.argv) > 1 else None  # optional: reuse downloads
    prices = yf.download(list(COMPANIES), start="2010-01-01", auto_adjust=False,
                         actions=True, progress=False)
    numbers = [number for group in COMPANIES.values() for number in group]
    with ThreadPoolExecutor(4) as pool:
        downloads = dict(zip(numbers, pool.map(lambda n: download_filings(n, cache_folder), numbers)))
    filings = {}
    for ticker, group in COMPANIES.items():
        filings[ticker] = {}
        for number in group:  # join the filings of a company that changed its number
            for kind, names in downloads[number].items():
                for name, content in names.items():
                    units = filings[ticker].setdefault(kind, {}).setdefault(name, {"units": {}})["units"]
                    for unit, values in content["units"].items():
                        units.setdefault(unit, []).extend(values)

    table = run_test(filings, prices)
    print(f"{len(table)} verdicts on {table['Ticker'].nunique()} companies, "
          f"30 June {FIRST_YEAR} to {LAST_YEAR}")
    for period in ("1y", "3y"):
        print(f"\nAfter {period}:")
        print(compare_verdicts(table, period).round(3).to_string())
        gaps = compare_yearly(table, period)
        print(f"Cheapest third minus most expensive third: {gaps.mean():+.1%} on average, "
              f"ahead in {(gaps > 0).sum()} of {len(gaps)} start years")
    os.makedirs("reports", exist_ok=True)
    table.to_csv("reports/verdict_backtest.csv", index=False)
    print("\nSaved to reports/verdict_backtest.csv")


if __name__ == "__main__":
    main()
