import math
import os
import sys

import pandas as pd
import pytest

sys.path.append(os.path.join(os.path.dirname(__file__), "..", "src"))
from valuation import (
    AVERAGE,
    BANK,
    DCF,
    NO_ESTIMATE,
    calculate_average_fcf_per_share,
    calculate_bank_value,
    calculate_dcf_range,
    calculate_dcf_value,
    calculate_implied_growth,
    calculate_implied_return_on_equity,
    calculate_past_growth,
    choose_method,
    get_cash_flow_warning,
    value_company)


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


@pytest.mark.parametrize("eps, fcf, current_assets, expected", [
    (5, 4, True, DCF),
    (5, 4, False, BANK),
    (5, -1, True, AVERAGE),
    (5, math.nan, True, AVERAGE),
    (-5, 4, True, NO_ESTIMATE),
    (0, 4, True, NO_ESTIMATE),
    (math.nan, 4, False, NO_ESTIMATE),
])
def test_method_suits_the_company(eps, fcf, current_assets, expected):
    assert choose_method(eps, fcf, current_assets)[0] == expected


def value(profit=50, equity=300, fcf=40, current_assets=True):
    """Value a company with 10 shares."""
    income = pd.DataFrame([[profit]], index=["Net Income"])
    balance = pd.DataFrame([[equity], [10]], index=["Stockholders Equity", "Ordinary Shares Number"])
    cashflow = pd.DataFrame([[fcf] * 3], index=["Free Cash Flow"])
    return value_company(income, balance, cashflow, current_assets, 15, 1.5, 0.05, 0.10)


def test_estimate_uses_the_dcf():
    assert math.isclose(value()["Estimated Value"], calculate_dcf_value(4, 0.05, 0.10))


def test_estimate_uses_the_bank_method():
    result = value(profit=30, current_assets=False)  # earns exactly the 10% wanted
    assert result["Method"] == BANK
    assert math.isclose(result["Estimated Value"], 30)  # so it is worth its book value


def test_estimate_uses_the_average_without_cash_flow():
    result = value(fcf=-40)
    assert math.isclose(result["Estimated Value"], (75 + 45 + (22.5 * 5 * 30) ** 0.5) / 3)


def test_average_warns_when_a_method_fails():
    assert "Only 1 of 3" in value(equity=-300, fcf=-40)["Warning"]


def test_no_estimate_for_a_loss():
    assert math.isnan(value(profit=-50)["Estimated Value"])


def test_bank_that_earns_more_is_worth_more():
    assert math.isclose(calculate_bank_value(100, 0.17, 0.10), 200)


@pytest.mark.parametrize("book, roe", [(100, 0.02), (-100, 0.15), (100, math.nan)])
def test_bank_value_needs_enough_profit_and_equity(book, roe):
    assert math.isnan(calculate_bank_value(book, roe, 0.10))


def test_implied_return_on_equity_reverses_the_bank_value():
    assert math.isclose(calculate_implied_return_on_equity(200, 100, 0.10), 0.17)


def test_cash_flow_warning():
    assert get_cash_flow_warning(1.53, 3.32)  # like Coca-Cola in 2026
    assert get_cash_flow_warning(5, -1)
    assert get_cash_flow_warning(7.88, 9.36) is None
    assert get_cash_flow_warning(5, math.nan) is None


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
