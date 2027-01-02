"""Test two simple trading rules against buying and holding.

Run from the main project folder:
    python research/backtest.py
Results are printed and saved to reports/backtest.csv

Rules used to keep the test fair:
- A signal from today's close only earns returns from tomorrow.
- Every trade costs 0.1% of the money traded.
- The settings (50/200 days, RSI 30/70) are common defaults, not tuned.
- All strategies are compared over exactly the same days.
"""
import math
import os
import sys

import pandas as pd

sys.path.append(os.path.join(os.path.dirname(__file__), "..", "src"))
from price_statistics import (
    calculate_annalized_return,
    calculate_annualized_volatility,
    calculate_max_drawdown,
    calculate_sharpe_ratio)

# Broad funds, so we are not picking stocks we already know did well.
TICKERS = ["SPY", "EFA", "EEM", "TLT", "GLD"]
COST_PER_TRADE = 0.001
WARM_UP_DAYS = 200  # the 200-day average needs this many days first


def calculate_sma(close, window):
    """Simple moving average: the mean of the last `window` closing prices."""
    return close.rolling(window).mean()


def calculate_rsi(close, window=14):
    """RSI from 0 to 100. Low means recent falls, high means recent rises."""
    change = close.diff()
    gains = change.clip(lower=0)
    losses = -change.clip(upper=0)
    average_gain = gains.ewm(alpha=1 / window, min_periods=window).mean()
    average_loss = losses.ewm(alpha=1 / window, min_periods=window).mean()
    return 100 * average_gain / (average_gain + average_loss)


# Each strategy returns 1 (own the fund) or 0 (hold cash) for every day.

def buy_and_hold(close):
    return pd.Series(1.0, index=close.index)


def sma_crossover(close, short=50, long=200):
    """Own it while the short-term average is above the long-term average."""
    return (calculate_sma(close, short) > calculate_sma(close, long)).astype(float)


def rsi_reversal(close, buy_below=30, sell_above=70):
    """Buy after a sharp fall, then hold until it has risen a lot."""
    rsi = calculate_rsi(close)
    signal = pd.Series(math.nan, index=close.index)
    signal[rsi < buy_below] = 1.0
    signal[rsi > sell_above] = 0.0
    return signal.ffill().fillna(0.0)


STRATEGIES = {
    "Buy and hold": buy_and_hold,
    "SMA 50/200": sma_crossover,
    "RSI 30/70": rsi_reversal,
}


def find_trades(position):
    """Return 1 on days with a buy or sell, otherwise 0."""
    trades = position.diff().abs()
    trades.iloc[0] = position.iloc[0]  # the first purchase is a trade too
    return trades


def run_backtest(close, strategy, cost=COST_PER_TRADE, warm_up=WARM_UP_DAYS):
    """Return the daily returns after costs, and the position held each day."""
    signal = strategy(close)
    position = signal.shift(1)  # act the day after the signal: no looking ahead
    daily_returns = close.pct_change()

    position = position.iloc[warm_up:]
    daily_returns = daily_returns.iloc[warm_up:]
    return position * daily_returns - find_trades(position) * cost, position


def summarize(returns, position, trades):
    growth = pd.concat([pd.Series([1.0]), (1 + returns).cumprod()])
    return {
        "Total return": growth.iloc[-1] - 1,
        "Annual return": calculate_annalized_return(returns),
        "Volatility": calculate_annualized_volatility(returns),
        "Sharpe": calculate_sharpe_ratio(returns) if returns.std() > 0 else math.nan,
        "Max drawdown": calculate_max_drawdown(pd.DataFrame({"Close": growth})),
        "Trades": int(trades.sum()),
        "Time invested": position.mean(),
    }


def compare_strategies(close):
    """Test every strategy on the full period and on each half."""
    rows = []
    for name, strategy in STRATEGIES.items():
        returns, position = run_backtest(close, strategy)
        trades = find_trades(position)
        middle = len(returns) // 2
        periods = {
            "Full": slice(None),
            "First half": slice(None, middle),
            "Second half": slice(middle, None),
        }
        for period, days in periods.items():
            results = summarize(returns.iloc[days], position.iloc[days], trades.iloc[days])
            rows.append({"Strategy": name, "Period": period, **results})
    return pd.DataFrame(rows)


def main():
    import yfinance as yf

    tables = []
    for ticker in TICKERS:
        close = yf.Ticker(ticker).history(period="10y")["Close"].dropna()
        if len(close) < 2 * WARM_UP_DAYS:
            print(f"{ticker}: not enough price data, skipped")
            continue
        table = compare_strategies(close)
        table.insert(0, "Ticker", ticker)
        tables.append(table)
        print(f"\n{ticker}: {close.index[WARM_UP_DAYS].date()} to {close.index[-1].date()}")
        print(table.drop(columns="Ticker").round(3).to_string(index=False))

    if tables:
        os.makedirs("reports", exist_ok=True)
        pd.concat(tables).to_csv("reports/backtest.csv", index=False)
        print("\nSaved to reports/backtest.csv")


if __name__ == "__main__":
    main()
