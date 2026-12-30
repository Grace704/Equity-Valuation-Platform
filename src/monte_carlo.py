"""Monte Carlo simulation: run the DCF many times with slightly different inputs.

It shows how uncertain the estimate is. It does not make the estimate more accurate,
and the results are not real-world odds: they depend on the ranges chosen below.
"""
import math

import numpy as np

from valuation import LONG_TERM_GROWTH, calculate_dcf_value

SIMULATIONS = 10_000
GROWTH_SPREAD = 0.05  # growth can be up to 5 points above or below the user's number
RETURN_SPREAD = 0.02  # the return wanted can be up to 2 points above or below
SEED = 42  # the same inputs always give the same results


def simulate_dcf(average_fcf, latest_fcf, growth_rate, required_return,
                 simulations=SIMULATIONS, seed=SEED):
    """Return an array of possible values per share."""
    random = np.random.default_rng(seed)

    # Triangular: the user's number is the most likely, and the ends are the least likely
    growth = random.triangular(
        growth_rate - GROWTH_SPREAD, growth_rate, growth_rate + GROWTH_SPREAD, simulations)
    # The DCF grows without limit as the return gets close to long-term growth, so stay above it
    lowest_return = max(required_return - RETURN_SPREAD, LONG_TERM_GROWTH + 0.01)
    if required_return < lowest_return:
        raise ValueError(f"The yearly return must be at least {lowest_return:.0%} to simulate.")
    returns = random.triangular(
        lowest_return, required_return, required_return + RETURN_SPREAD, simulations)

    # Start anywhere between the 3-year average and the latest free cash flow
    if math.isnan(latest_fcf) or latest_fcf <= 0:
        latest_fcf = average_fcf
    starting_fcf = random.uniform(
        min(average_fcf, latest_fcf), max(average_fcf, latest_fcf), simulations)

    return np.array([calculate_dcf_value(fcf, g, r)
                     for fcf, g, r in zip(starting_fcf, growth, returns)])


def summarize_simulation(values, current_price):
    """Return the middle value, the range holding 80% of results, and where the price sits."""
    low, middle, high = np.percentile(values, [10, 50, 90])
    return {
        "Low (10% of results are below)": float(low),
        "Middle": float(middle),
        "High (10% of results are above)": float(high),
        "Share of results below today's price": float(np.mean(values < current_price)),
    }
