import math
import os
import sys

import pandas as pd
import pytest

sys.path.append(os.path.join(os.path.dirname(__file__), "..", "src"))
from valuation import (
    calculate_average_fcf_per_share,
    calculate_dcf_range,
    calculate_dcf_value)


def make_statements(*free_cash_flow):
    cashflow = pd.DataFrame([free_cash_flow], index=["Free Cash Flow"])
    balance = pd.DataFrame([[10]], index=["Ordinary Shares Number"])
    return cashflow, balance


def test_average_uses_the_newest_three_years():
    assert math.isclose(calculate_average_fcf_per_share(*make_statements(300, 200, 100, 9999)), 20)


def test_average_needs_three_years():
    assert math.isnan(calculate_average_fcf_per_share(*make_statements(300, 200)))


def test_constant_growth_matches_the_simple_formula():
    # If growth never changes, DCF equals next year's cash / (return - growth)
    assert math.isclose(calculate_dcf_value(10, 0.03, 0.10), 10 * 1.03 / 0.07)


def test_dcf_worked_example():
    # One year: (10 * 1.10) / 1.10 = 10, then (11 * 1.03 / 0.07) / 1.10 = 147.14
    assert math.isclose(calculate_dcf_value(10, 0.10, 0.10, years=1), 157.142857, rel_tol=1e-6)


def test_negative_cash_flow_gives_nan():
    assert math.isnan(calculate_dcf_value(-5, 0.05, 0.10))


def test_return_must_be_above_long_term_growth():
    with pytest.raises(ValueError, match="must be above"):
        calculate_dcf_value(10, 0.05, 0.03)


def test_range_is_in_order():
    low, middle, high = calculate_dcf_range(10, 0.05, 0.10).values()
    assert low < middle < high
