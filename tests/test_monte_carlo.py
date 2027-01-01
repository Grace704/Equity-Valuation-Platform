import math
import os
import sys

import numpy as np
import pytest

sys.path.append(os.path.join(os.path.dirname(__file__), "..", "src"))
import growth_check
import monte_carlo
from monte_carlo import simulate_dcf, summarize_simulation
from valuation import calculate_dcf_value


def test_same_inputs_give_the_same_results():
    assert np.array_equal(simulate_dcf(5, 6, 0.05, 0.10), simulate_dcf(5, 6, 0.05, 0.10))


def test_another_seed_gives_nearly_the_same_middle():
    first, second = (np.median(simulate_dcf(5, 6, 0.05, 0.10, seed=seed)) for seed in (1, 2))
    assert math.isclose(first, second, rel_tol=0.02)


def test_results_stay_inside_the_worst_and_best_case():
    values = simulate_dcf(5, 8, 0.05, 0.10)
    assert len(values) == 10_000
    assert values.min() >= calculate_dcf_value(5, 0.00, 0.12)
    assert values.max() <= calculate_dcf_value(8, 0.10, 0.08)


def test_middle_is_close_to_the_normal_dcf():
    middle = np.median(simulate_dcf(5, 5, 0.05, 0.10))
    assert math.isclose(middle, calculate_dcf_value(5, 0.05, 0.10), rel_tol=0.03)


@pytest.mark.parametrize("latest", [math.nan, -3, 0])
def test_unusable_latest_cash_flow_starts_from_the_average(latest):
    assert np.array_equal(simulate_dcf(5, latest, 0.05, 0.10), simulate_dcf(5, 5, 0.05, 0.10))


def test_low_return_never_breaks_the_dcf():
    values = simulate_dcf(5, 6, 0.05, 0.045)
    assert np.isfinite(values).all() and (values > 0).all()


def test_too_low_return_is_refused():
    with pytest.raises(ValueError, match="at least 4%"):
        simulate_dcf(5, 6, 0.05, 0.035)


def test_summary():
    result = list(summarize_simulation(np.arange(101.0), current_price=75).values())
    assert result == pytest.approx([10, 50, 90, 75 / 101])


def test_growth_sample_mean_matches_the_expected_mean():
    errors = np.log([0.5, 1.0, 1.0, 1.1])
    growth = monte_carlo.simulate_growth(0.10, errors)
    # 1.1 times each error: -45%, 10%, 10% and 21%, so the mean is -1%
    assert growth.mean() == pytest.approx(-0.01, abs=0.01)
    summary = monte_carlo.summarize_growth(growth, needed=0.20)
    assert summary["average"] == growth.mean()
    assert summary["middle"] == pytest.approx(0.10)
    assert summary["reached"] == pytest.approx(0.25, abs=0.02)


def test_growth_is_never_below_the_lowest():
    assert monte_carlo.simulate_growth(0.0, np.array([-5.0])).min() == monte_carlo.LOWEST_GROWTH


def test_growth_paths_end_at_the_simulated_growth():
    growth = monte_carlo.simulate_growth(0.10, np.random.default_rng(0).normal(0, 0.2, 500))
    paths = monte_carlo.draw_growth_paths(growth, needed=0.20)
    start, end = paths[paths["year"] == 0], paths[paths["year"] == 5]
    assert np.allclose(start["multiple"], 1)
    assert (end["reached"] == (end["multiple"] >= 1.2 ** 5)).all()
    assert abs(end["reached"].mean() - (growth >= 0.20).mean()) <= 0.01
    middle = np.sort(growth)[len(growth) // 2]
    assert end["multiple"].median() == pytest.approx((1 + middle) ** 5, rel=0.05)


def test_lowest_growth_is_the_same_as_in_the_growth_check():
    assert monte_carlo.LOWEST_GROWTH == growth_check.LOWEST_GROWTH
