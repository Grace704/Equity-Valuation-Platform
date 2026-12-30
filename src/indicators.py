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
