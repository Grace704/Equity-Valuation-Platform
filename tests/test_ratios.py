import math
import os
import sys

import pandas as pd
import pytest

sys.path.append(os.path.join(os.path.dirname(__file__), "..", "src"))
from data_loader import check_currencies_match
from ratios import (
    calculate_debt_to_assets_ratio,
    calculate_debt_to_equity_ratio,
    calculate_net_income_growth,
    get_value)
from valuation import calculate_intrinsic_value, get_methods_used, get_verdict, get_warning


def make_income(*net_income):
    return pd.DataFrame([net_income], index=["Net Income"])


def test_missing_row_gives_nan():
    assert math.isnan(get_value(make_income(100, 80), "Operating Income"))


def test_missing_year_gives_nan():
    assert math.isnan(get_value(make_income(100), "Net Income", year=1))


def test_normal_growth():
    assert math.isclose(calculate_net_income_growth(make_income(120, 100)), 0.20)


def test_growth_after_a_loss_gives_nan():
    assert math.isnan(calculate_net_income_growth(make_income(50, -100)))


def test_no_estimates_is_not_overvalued():
    value = calculate_intrinsic_value(-5, -2, math.nan)
    assert get_verdict(100, value * 0.75, value) == "Not enough data"


def test_losing_money_gives_a_warning():
    methods = get_methods_used(-50, 20, math.nan)
    assert methods == ["P/B"]
    assert "Only 1 of 3" in get_warning(methods)


def test_no_warning_when_all_methods_work():
    assert get_warning(get_methods_used(50, 20, 30)) == "None"


def make_balance():
    return pd.DataFrame(
        [[50], [300], [100], [400]],
        index=["Total Debt", "Total Liabilities Net Minority Interest",
               "Stockholders Equity", "Total Assets"])


def test_debt_to_equity_uses_total_debt():
    assert math.isclose(calculate_debt_to_equity_ratio(make_balance()), 0.5)


def test_debt_to_assets_uses_total_debt():
    assert math.isclose(calculate_debt_to_assets_ratio(make_balance()), 0.125)


def test_same_currency_is_allowed():
    check_currencies_match("AAPL", "USD", "USD")


def test_different_currencies_are_refused():
    with pytest.raises(ValueError, match="USD.*TWD"):
        check_currencies_match("TSM", "USD", "TWD")


def test_unknown_currency_is_refused():
    with pytest.raises(ValueError, match="could not confirm"):
        check_currencies_match("XYZ", "USD", None)
