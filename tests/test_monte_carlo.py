import math
import os
import sys

import numpy as np
import pytest

sys.path.append(os.path.join(os.path.dirname(__file__), "..", "src"))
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
