import math
import os
import sys

import pandas as pd

sys.path.append(os.path.join(os.path.dirname(__file__), "..", "src"))
from verdict_backtest import build_statements, get_known_values, get_return, get_shares


def row(end, value, filed, start=None, form="10-K"):
    result = {"end": end, "val": value, "filed": filed, "form": form}
    return {**result, "start": start} if start else result


def facts(name, *rows, group="us-gaap"):
    return {group: {name: {"units": {"USD": list(rows)}}}}


def test_reports_filed_later_are_not_used():
    data = facts("NetIncomeLoss",
                 row("2011-12-31", 10, "2012-02-20", "2011-01-01"),
                 row("2012-12-31", 99, "2013-02-20", "2012-01-01"))
    known = get_known_values(data, ["NetIncomeLoss"], pd.Timestamp("2012-06-30"))
    assert known == {pd.Timestamp("2011-12-31"): 10}


def test_later_corrections_are_not_used_early():
    data = facts("NetIncomeLoss",
                 row("2011-12-31", 10, "2012-02-20", "2011-01-01"),
                 row("2011-12-31", 7, "2013-02-20", "2011-01-01"))
    end = pd.Timestamp("2011-12-31")
    assert get_known_values(data, ["NetIncomeLoss"], pd.Timestamp("2012-06-30"))[end] == 10
    assert get_known_values(data, ["NetIncomeLoss"], pd.Timestamp("2013-06-30"))[end] == 7


def test_quarterly_numbers_are_ignored():
    data = facts("NetIncomeLoss", row("2011-12-31", 3, "2012-02-20", "2011-10-01"))
    assert get_known_values(data, ["NetIncomeLoss"], pd.Timestamp("2012-06-30")) == {}


def test_company_without_reports_is_skipped():
    assert build_statements({}, pd.Timestamp("2012-06-30")) is None


def test_return_needs_enough_time():
    prices = pd.Series([100.0, 110.0], index=pd.to_datetime(["2012-06-30", "2013-06-30"]))
    assert math.isclose(get_return(prices, pd.Timestamp("2012-06-30"), 1), 0.10)
    assert math.isnan(get_return(prices, pd.Timestamp("2012-06-30"), 3))


def test_impossible_share_count_uses_the_average():
    count = facts("EntityCommonStockSharesOutstanding", row("2017-11-30", 165, "2017-12-14"), group="dei")
    average = facts("WeightedAverageNumberOfDilutedSharesOutstanding",
                    row("2017-10-31", 1702, "2017-12-14", "2016-11-01"))
    date = pd.Timestamp("2018-06-30")
    assert get_shares({**count, **average}, date) == 1702
    assert get_shares(count, date) == 165
