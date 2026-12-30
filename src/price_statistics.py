def calculate_daily_returns(price_data):
    daily_returns = price_data["Close"].pct_change()
    return daily_returns

def calculate_average_daily_return(daily_returns):
    average_daily_return = daily_returns.mean()
    return average_daily_return

def calculate_annalized_return(daily_returns, trading_days=252):
    """Yearly growth rate that turns the first price into the last price."""
    daily_returns = daily_returns.dropna()
    total_growth = (1 + daily_returns).prod()
    years = len(daily_returns) / trading_days
    annualized_return = total_growth ** (1 / years) - 1
    return annualized_return

def calculate_annualized_volatility(daily_returns, trading_days=252):
    daily_volatility = daily_returns.std()
    annualized_volatility = daily_volatility * (trading_days ** 0.5)
    return annualized_volatility

def calculate_sharpe_ratio(daily_returns, risk_free_rate=0.01, trading_days=252):
    """Uses the simple average return, which is the usual definition of Sharpe."""
    average_annual_return = calculate_average_daily_return(daily_returns) * trading_days
    annualized_volatility = calculate_annualized_volatility(daily_returns, trading_days)
    sharpe_ratio = (average_annual_return - risk_free_rate) / annualized_volatility
    return sharpe_ratio

def calculate_max_drawdown(price_data):
    """Biggest fall from a previous high, e.g. -0.30 means a 30% fall."""
    close = price_data["Close"].dropna()
    drawdown = close / close.cummax() - 1
    return drawdown.min()
