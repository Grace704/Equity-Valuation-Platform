"""Monte Carlo simulations: the same company in many possible situations.

simulate_dcf runs the DCF many times with slightly different inputs. simulate_growth draws many
possible profits for the next 5 years. They show how uncertain an estimate is. They do not make it
more accurate, and the results are not real-world odds: they depend on the choices made here.
"""
import math

import numpy as np
import pandas as pd

from valuation import LONG_TERM_GROWTH, calculate_dcf_value

SIMULATIONS = 10_000
GROWTH_SPREAD = 0.05  # growth can be up to 5 points above or below the user's number
RETURN_SPREAD = 0.02  # the return wanted can be up to 2 points above or below
# How much profit moves around a steady path in one year, on a log scale. Measured on about 3,000
# real cases in data/peers.csv, where it was 0.46 to 0.53 in every year.
PROFIT_SWING = 0.5
LOWEST_GROWTH = -0.60  # the same limit as in growth_check.py, for companies that end with a loss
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


def simulate_growth(realistic, errors, simulations=SIMULATIONS, seed=SEED):
    """Possible profit growth a year of one company, as an array.

    Each situation is the realistic growth plus one real error the growth check made in the past.
    """
    random = np.random.default_rng(seed)
    growth = np.expm1(math.log1p(realistic) + random.choice(errors, simulations))
    return growth.clip(min=LOWEST_GROWTH)


def summarize_growth(growth, needed):
    return {"average": float(growth.mean()), "middle": float(np.median(growth)),
            "reached": float((growth >= needed).mean())}


def draw_growth_paths(growth, needed, count=100, years=5, seed=SEED):
    """Yearly profits for `count` of the situations, as a multiple of today's profit.

    They are spread evenly from the worst to the best, so they show the same share of successes as
    all the situations. The end of each path comes from the simulation. The years in between are a
    random walk that is tied to that end.
    """
    random = np.random.default_rng(seed)
    ordered = np.sort(growth)
    picked = ordered[((np.arange(count) + 0.5) * len(ordered) / count).astype(int)]
    steps = np.arange(years + 1)
    walk = np.zeros((count, years + 1))
    walk[:, 1:] = random.normal(0, PROFIT_SWING, (count, years)).cumsum(axis=1)
    bridge = walk - walk[:, [-1]] * steps / years  # back to zero at the end
    multiples = np.exp(np.log1p(picked)[:, None] * steps + bridge)
    return pd.DataFrame({
        "case": np.repeat(np.arange(count), years + 1), "year": np.tile(steps, count),
        "multiple": multiples.ravel(), "reached": np.repeat(picked >= needed, years + 1)})
