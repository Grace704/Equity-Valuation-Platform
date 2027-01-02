"""Build data/peers.csv: the P/E and fundamentals of large US companies on past dates.

Run from the main project folder (needs internet, takes a few minutes):
    python research/build_peers.py
Run it again every few months, so that company comparisons use recent prices.

Sources: yearly reports from the US SEC, and prices from Yahoo Finance.
"""
import gzip
import json
import math
import os
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction

import pandas as pd

FIRST_YEAR = 2012
COMPANIES_PER_YEAR = 500  # the largest by revenue, in each of the years below
SIZE_YEARS = (2011, 2017, 2024)  # includes companies that were large in the past
REPORT_DELAY = 90  # days a company may take to publish its yearly report

# SEC names for each item. The first one a company uses is taken.
YEARLY_ITEMS = {
    "net_income": ["NetIncomeLoss"],
    "eps": ["EarningsPerShareDiluted", "EarningsPerShareBasicAndDiluted"],
    "revenue": ["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax",
                "SalesRevenueNet", "SalesRevenueGoodsNet",
                "RevenueFromContractWithCustomerIncludingAssessedTax"],
    "research": ["ResearchAndDevelopmentExpense"],
}
BALANCE_ITEMS = {
    "equity": ["StockholdersEquity",
               "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest"],
    "assets": ["Assets"],
    "long_term_debt": ["LongTermDebtNoncurrent", "LongTermDebtAndCapitalLeaseObligations",
                       "LongTermDebt"],
}


def download(url, cache_folder=None):
    """Return JSON from the SEC, or None if it does not exist."""
    path = cache_folder and os.path.join(cache_folder, url.split("//")[1].replace("/", "_"))
    if path and os.path.exists(path):
        with open(path, encoding="utf-8") as file:
            return json.load(file)
    request = urllib.request.Request(
        url, headers={"User-Agent": "equity-valuation-study/1.0", "Accept-Encoding": "gzip"})
    try:
        data = urllib.request.urlopen(request, timeout=60).read()
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return None
        raise
    finally:
        time.sleep(0.5)  # with 4 downloads at a time, stays below the SEC's limit of 10 a second
    if data[:2] == b"\x1f\x8b":
        data = gzip.decompress(data)
    if path:
        with open(path, "wb") as file:
            file.write(data)
    return json.loads(data)


def download_item(item, names, periods, unit, cache_folder):
    """Return a table of one item for every company and every period."""
    rows = []
    for rank, name in enumerate(names):
        for period in periods:
            url = f"https://data.sec.gov/api/xbrl/frames/us-gaap/{name}/{unit}/{period}.json"
            content = download(url, cache_folder)
            for row in (content or {}).get("data", []):
                # The report number contains the year it was filed: 0000021344-13-000007
                filed_year = 2000 + int(row["accn"].split("-")[1])
                rows.append((row["cik"], row["end"], row["val"], filed_year, rank))
    table = pd.DataFrame(rows, columns=["cik", "end", item, f"{item}_filed", "rank"])
    table["end"] = pd.to_datetime(table["end"])
    return (table.sort_values("rank").drop_duplicates(["cik", "end"])
            .drop(columns="rank").set_index(["cik", "end"]))


def download_fundamentals(today, cache_folder):
    """Return one row per company per financial year."""
    years = [f"CY{year}" for year in range(FIRST_YEAR - 3, today.year + 1)]
    quarters = [f"CY{year}Q{quarter}I" for year in range(FIRST_YEAR - 1, today.year + 1)
                for quarter in range(1, 5)
                if pd.Timestamp(year, quarter * 3, 28) < today]
    jobs = [(item, [name], years, "USD-per-shares" if item == "eps" else "USD")
            for item, names in YEARLY_ITEMS.items() for name in names]
    jobs += [(item, [name], quarters, "USD") for item, names in BALANCE_ITEMS.items() for name in names]
    with ThreadPoolExecutor(4) as pool:
        tables = list(pool.map(lambda job: download_item(*job, cache_folder), jobs))
    combined = {}
    for (item, *_), table in zip(jobs, tables):
        combined[item] = combined[item].combine_first(table) if item in combined else table
    # Only keep dates that end a financial year, which are the ones with yearly earnings
    result = combined.pop("eps")
    for table in combined.values():
        result = result.join(table)
    return result.reset_index().sort_values(["cik", "end"])


def choose_companies(fundamentals):
    """Return the SEC numbers of companies that were among the largest in any size year."""
    chosen = set()
    for year in SIZE_YEARS:
        rows = fundamentals[fundamentals["end"].dt.year == year]
        chosen |= set(rows.nlargest(COMPANIES_PER_YEAR, "revenue")["cik"])
    return sorted(chosen)


def download_company_details(numbers, cache_folder):
    """Return {SEC number: (ticker, industry)} for companies that still trade."""
    def get_details(number):
        content = download(f"https://data.sec.gov/submissions/CIK{number:010d}.json", cache_folder)
        if not content or not content["tickers"] or not content["sic"]:
            return None
        if not set(content["exchanges"]) & {"NYSE", "Nasdaq"}:
            return None
        if "10-K" not in content["filings"]["recent"]["form"]:
            return None  # foreign company: one US-listed share can stand for several shares
        return content["tickers"][0], content["sic"][:2]  # 2 digits: the broad industry
    with ThreadPoolExecutor(4) as pool:
        details = dict(zip(numbers, pool.map(get_details, numbers)))
    return {number: value for number, value in details.items() if value}


def is_share_split(ratio):
    """True for 2-for-1 and similar. Yahoo also records spin-offs, with ratios like 1.324."""
    size = max(ratio, 1 / ratio)
    simple = float(Fraction(size).limit_denominator(5))
    return size >= 1.2 and abs(simple / size - 1) < 0.0008


def get_price_and_eps(close, splits, date, year_end, eps, filed_year):
    """Return the real price on `date` and EPS for the same number of shares.

    Yahoo changes old prices after a split, and companies restate old EPS after one.
    """
    price = close.asof(date) * splits[splits.index > date].prod()
    for split_date, ratio in splits[splits.index > year_end].items():
        if not is_share_split(ratio):
            continue
        if split_date.year == filed_year:
            return price, math.nan  # cannot tell if this EPS was already restated
        is_restated = split_date.year < filed_year
        if is_restated and split_date > date:
            eps *= ratio  # undo it, because the split had not happened yet
        elif not is_restated and split_date <= date:
            eps /= ratio  # the price already includes the split, but this EPS does not
    return price, eps


def build_table(fundamentals, details, prices, dates):
    """Return one row per company per date, using only years that had been reported."""
    fundamentals = fundamentals[fundamentals["cik"].isin(details)]
    rows = []
    for number, years in fundamentals.groupby("cik"):
        ticker, industry = details[number]
        if ticker not in prices["Close"]:
            continue
        close = prices["Close"][ticker].dropna()
        splits = prices["Stock Splits"][ticker]
        splits = splits[splits > 0]
        years = years.set_index("end")
        for date in dates:
            if close.empty or close.index[0] > date or close.index[-1] < date - pd.Timedelta(days=10):
                continue
            age = (date - years.index).days
            recent = years[(age >= REPORT_DELAY) & (age <= REPORT_DELAY + 365)]
            if recent.empty:
                continue
            year = recent.iloc[-1]
            gap = (year.name - years.index).days
            previous = years[(gap >= 355) & (gap <= 375)]
            last_three = years[(gap >= 0) & (gap <= 740)]["net_income"].dropna()
            price, eps = get_price_and_eps(
                close, splits, date, year.name, year["eps"], year["eps_filed"])
            rows.append({
                "date": date.date(), "ticker": ticker, "industry": industry,
                "price": price, "eps": eps,
                "previous_revenue": previous["revenue"].iloc[-1] if len(previous) else math.nan,
                "average_net_income": last_three.mean() if len(last_three) >= 2 else math.nan,
                **{item: year[item] for item in
                   ("revenue", "net_income", "equity", "assets", "long_term_debt", "research")}})
    return pd.DataFrame(rows)


def main():
    import yfinance as yf

    cache_folder = sys.argv[1] if len(sys.argv) > 1 else None  # optional: reuse downloads
    today = pd.Timestamp.today().normalize()
    print("Downloading yearly reports from the SEC...")
    fundamentals = download_fundamentals(today, cache_folder)
    details = download_company_details(choose_companies(fundamentals), cache_folder)
    print(f"Downloading prices of {len(details)} companies...")
    tickers = sorted({ticker for ticker, _ in details.values()})
    prices = yf.download(tickers, start=f"{FIRST_YEAR}-01-01", auto_adjust=False,
                         actions=True, progress=False)
    dates = [pd.Timestamp(year, 6, 30) for year in range(FIRST_YEAR, today.year + 1)]
    dates = [date for date in dates if date < today - pd.Timedelta(days=30)] + [today]
    table = build_table(fundamentals, details, prices, dates)
    os.makedirs("data", exist_ok=True)
    table.to_csv("data/peers.csv", index=False, float_format="%.6g")
    print(f"Saved {len(table)} rows on {table['ticker'].nunique()} companies to data/peers.csv")


if __name__ == "__main__":
    main()
