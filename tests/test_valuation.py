import math
import os
import sys

import pandas as pd
import pytest

sys.path.append(os.path.join(os.path.dirname(__file__), "..", "src"))
from valuation import (
    calculate_average_fcf_per_share,
    calculate_dcf_range,
    calculate_dcf_value,
    calculate_implied_growth,
    calculate_past_growth,
    summarize_valuation)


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


def summarize(eps=5, dcf=200, price=100, pb=30):
    return summarize_valuation(50, pb, 40, dcf, eps, price)


def test_verdict_uses_dcf_when_it_works():
    result = summarize()  # the old average is 40, which would say Overvalued
    assert result["Verdict"] == "Undervalued"
    assert result["Based On"] == "DCF Middle"
    assert result["Target Buy Price (25% MoS)"] == 150
    assert result["Expected Upside"] == 1


def test_verdict_uses_average_when_dcf_is_skipped():
    result = summarize(dcf=math.nan)
    assert result["Intrinsic Value"] == 40
    assert result["Verdict"] == "Overvalued"


def test_average_still_warns_when_a_method_fails():
    assert "Only 2 of 3" in summarize(dcf=math.nan, pb=-1)["Warning"]


@pytest.mark.parametrize("eps", [-5, 0, math.nan])
def test_no_verdict_without_a_profit(eps):
    result = summarize(eps=eps)
    assert result["Verdict"] == "Not enough data"
    assert result["Warning"] != "None"


def test_past_growth_ignores_an_empty_oldest_year():
    cashflow, _ = make_statements(121, 110, 100, math.nan)
    growth, years = calculate_past_growth(cashflow, "Free Cash Flow")
    assert math.isclose(growth, 0.10) and years == 2


def test_past_growth_from_a_negative_year_gives_nan():
    cashflow, _ = make_statements(100, -50)
    assert math.isnan(calculate_past_growth(cashflow, "Free Cash Flow")[0])


def test_implied_growth_reverses_the_dcf():
    price = calculate_dcf_value(10, 0.08, 0.10)
    assert math.isclose(calculate_implied_growth(price, 10, 0.10), 0.08, abs_tol=1e-9)


def test_implied_growth_out_of_range_gives_nan():
    assert math.isnan(calculate_implied_growth(1_000_000, 1, 0.10))
