import math
import os
import sys

import numpy as np
import pandas as pd

# Our statistics.py shares its name with a built-in Python module, so make
# sure backtest.py finds ours.
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
sys.modules.pop("statistics", None)
from backtest import buy_and_hold, rsi_reversal, run_backtest, sma_crossover, summarize


def make_prices(days=600, seed=1):
    rng = np.random.default_rng(seed)
    return pd.Series(100 * np.cumprod(1 + rng.normal(0, 0.01, days)))


def test_buy_and_hold_matches_the_price_change():
    close = make_prices()
    returns, _ = run_backtest(close, buy_and_hold, cost=0, warm_up=200)
    assert math.isclose((1 + returns).prod(), close.iloc[-1] / close.iloc[199])


def test_signal_is_used_the_next_day():
    close = pd.Series([100.0, 100.0, 200.0, 200.0])
    buy_on_day_2 = lambda prices: pd.Series([0.0, 0.0, 1.0, 1.0])
    returns, _ = run_backtest(close, buy_on_day_2, cost=0, warm_up=1)
    assert returns.sum() == 0  # the jump on day 2 must not be earned


def test_future_prices_do_not_change_past_positions():
    close = make_prices()
    changed = close.copy()
    changed.iloc[400:] *= 3
    for strategy in (sma_crossover, rsi_reversal):
        _, before = run_backtest(close, strategy)
        _, after = run_backtest(changed, strategy)
        assert before.loc[:400].equals(after.loc[:400])


def test_costs_reduce_returns():
    close = make_prices()
    free, _ = run_backtest(close, sma_crossover, cost=0)
    paid, _ = run_backtest(close, sma_crossover, cost=0.01)
    assert paid.sum() < free.sum()


def test_drawdown_counts_a_fall_on_the_first_day():
    returns = pd.Series([-0.5, 0.1])
    position = pd.Series([1.0, 1.0])
    results = summarize(returns, position, trades=pd.Series([1.0, 0.0]))
    assert math.isclose(results["Max drawdown"], -0.5)
