"""Test the return and missing-company data on made-up numbers, without the internet."""
import os
import sys

import numpy as np
import pandas as pd

sys.path.append(os.path.join(os.path.dirname(__file__), "..", "src"))
import build_checks


def test_june_price_is_the_last_one_before_30_june():
    close = pd.DataFrame({"A": [1.0, 2.0, 3.0], "OLD": [5.0, np.nan, np.nan]},
                         index=pd.to_datetime(["2019-06-03", "2019-06-28", "2019-07-01"]))
    prices = build_checks.get_june_prices(close, [2019])
    assert prices.values.tolist() == [[2019, "A", 2.0]]  # OLD stopped trading weeks before


def test_status():
    def details(**changes):
        return {"tickers": ["A"], "exchanges": ["NYSE"],
                "filings": {"recent": {"form": ["10-K"]}}, **changes}
    assert build_checks.get_status(details()) == "still trades"
    assert build_checks.get_status(details(tickers=[])) == "stopped trading"
    assert build_checks.get_status(details(exchanges=["OTC"])) == "not on a main exchange"
    assert build_checks.get_status(details(filings={"recent": {"form": ["20-F"]}})) == "foreign"
    assert build_checks.get_status(None) == "unknown"


def test_companies_that_stop_reporting_stay_in_the_list():
    fundamentals = pd.DataFrame({
        "cik": [1, 1, 2, 3], "net_income": [100.0, 300.0, 50.0, -10.0],
        "end": pd.to_datetime(["2014-12-31", "2019-12-31", "2014-12-31", "2014-12-31"])})
    table = build_checks.list_companies(
        fundamentals, {1: "still trades", 2: "stopped trading", 3: "still trades"}, [2015])
    assert table["sec_number"].tolist() == [1, 2]  # company 3 made a loss
    assert table["later_income"].iloc[0] == 300 and np.isnan(table["later_income"].iloc[1])
