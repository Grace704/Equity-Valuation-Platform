import math
import os
import sys

import pandas as pd
import pytest

sys.path.append(os.path.join(os.path.dirname(__file__), "..", "src"))
from data_loader import check_share_count, get_latest_figures, use_complete_years

YEARS = pd.to_datetime(["2026-10-31", "2025-10-31", "2024-10-31"])
QUARTERS = pd.to_datetime(["2026-10-31", "2026-07-31", "2026-04-30", "2026-01-31", "2025-10-31"])
NAN = math.nan


def income(profit, dates):
    return pd.DataFrame([profit, [100] * len(dates)],
                        index=["Net Income", "Total Revenue"], columns=dates)


def balance(dates):
    return pd.DataFrame([[50] * len(dates), [10] * len(dates)],
                        index=["Stockholders Equity", "Ordinary Shares Number"], columns=dates)


def cash(dates):
    return pd.DataFrame([[7] * len(dates)], index=["Free Cash Flow"], columns=dates)


def yearly():
    return income([20, 16, 14], YEARS), balance(YEARS), cash(YEARS)


def test_incomplete_newest_year_is_skipped():
    statements = use_complete_years(income([NAN, 20, 16], YEARS), balance(YEARS[1:]), cash(YEARS[1:]))
    assert [s.columns[0] for s in statements] == [YEARS[1]] * 3


def test_complete_newest_year_is_kept():
    assert use_complete_years(*yearly())[0].columns[0] == YEARS[0]


def test_no_complete_year_is_refused():
    with pytest.raises(ValueError, match="No year"):
        use_complete_years(income([NAN] * 3, YEARS), balance(YEARS), cash(YEARS))


def test_last_four_quarters_are_added_up():
    latest, _, latest_cash, _ = get_latest_figures(
        income([1, 2, 3, 4, 5], QUARTERS), balance(QUARTERS), cash(QUARTERS), *yearly())
    assert latest.loc["Net Income"].iloc[0] == 1 + 2 + 3 + 4
    assert latest_cash.loc["Free Cash Flow"].iloc[0] == 28


def test_incomplete_newest_quarter_uses_the_four_before_it():
    years = tuple(s[YEARS[1:]] for s in yearly())
    latest, sheet, _, period = get_latest_figures(
        income([NAN, 2, 3, 4, 5], QUARTERS), balance(QUARTERS[1:]), cash(QUARTERS), *years)
    assert latest.loc["Net Income"].iloc[0] == 2 + 3 + 4 + 5
    assert sheet.columns[0] == QUARTERS[1]
    assert "2026-07-31" in period


def test_gap_between_quarters_uses_the_year():
    gap = income([1, NAN, 3, 4, 5], QUARTERS)
    latest, _, _, period = get_latest_figures(gap, balance(QUARTERS), cash(QUARTERS), *yearly())
    assert latest.loc["Net Income"].iloc[0] == 20
    assert period.startswith("year to")


def test_no_quarterly_data_uses_the_year():
    empty = pd.DataFrame()
    latest, _, _, _ = get_latest_figures(empty, empty, empty, *yearly())
    assert latest.loc["Net Income"].iloc[0] == 20


def test_wrong_kind_of_share_is_refused():
    with pytest.raises(ValueError, match="1.4 million shares"):
        check_share_count("BRK-B", 1.4e6, 2124.5e6)


@pytest.mark.parametrize("market_shares", [98e6, 104e6, None])
def test_normal_share_count_is_allowed(market_shares):
    check_share_count("AAPL", 100e6, market_shares)
