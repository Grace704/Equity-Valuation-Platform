import os
import pandas as pd
import yfinance as yf

def download_price_data(ticker): 
    """Downloads historical stock price data for a given ticker symbol and saves it as a CSV file."""
    stock = yf.Ticker(ticker)
    price = stock.history(period="5y")
    if price.empty:
        raise ValueError(f"No data found for ticker symbol: {ticker}")
    os.makedirs("data/raw", exist_ok=True)
    file_path = f"data/raw/{ticker}_price.csv"
    price.to_csv(file_path, index_label="Date")
    return price, file_path

def load_price_data(ticker):
    """Loads historical stock price data for a given ticker symbol from a CSV file."""
    file_path = f"data/raw/{ticker}_price.csv"
    price = pd.read_csv(file_path, index_col="Date", parse_dates=True)
    return price

def download_financial_statements(ticker):
    """Downloads financial statements for a given ticker symbol and saves them as CSV files."""
    stock = yf.Ticker(ticker)
    income_statement = stock.financials
    balance_sheet = stock.balance_sheet
    cashflow = stock.cashflow
    if income_statement.empty or balance_sheet.empty or cashflow.empty:
        raise ValueError(f"No financial statements found for ticker symbol: {ticker}")
    os.makedirs("data/raw", exist_ok=True)
    income_statement.to_csv(f"data/raw/{ticker}_income_statement.csv")
    balance_sheet.to_csv(f"data/raw/{ticker}_balance_sheet.csv")
    cashflow.to_csv(f"data/raw/{ticker}_cashflow.csv")
    return income_statement, balance_sheet, cashflow

def get_currencies(ticker):
    """Return (currency the stock trades in, currency the statements are reported in)."""
    info = yf.Ticker(ticker).info
    return info.get("currency"), info.get("financialCurrency")

def check_currencies_match(ticker, traded, reported):
    """Raise ValueError unless the price and the statements use the same currency."""
    if not traded or not reported:
        raise ValueError(f"Cannot value {ticker}: could not confirm which currencies it uses.")
    if traded != reported:
        raise ValueError(
            f"Cannot value {ticker}: the price is in {traded} but the "
            f"financial statements are in {reported}.")

def download_quarterly_statements(ticker):
    """Download quarterly statements. They can be empty: some companies only report twice a year."""
    stock = yf.Ticker(ticker)
    return stock.quarterly_income_stmt, stock.quarterly_balance_sheet, stock.quarterly_cashflow

def find_complete_dates(statement, rows):
    """Return the dates, newest first, where every one of these rows has a number."""
    if any(row not in statement.index for row in rows):
        return []
    complete = statement.loc[rows].notna().all()
    return sorted(complete[complete].index, reverse=True)

INCOME_ROWS = ["Net Income", "Total Revenue"]
BALANCE_ROWS = ["Stockholders Equity", "Ordinary Shares Number"]

def use_complete_years(income_statement, balance_sheet, cashflow):
    """Start all three statements at the newest year that has the main numbers.

    This also lines the years up, so a ratio never mixes two different years.
    """
    balance_dates = find_complete_dates(balance_sheet, BALANCE_ROWS)
    complete = [date for date in find_complete_dates(income_statement, INCOME_ROWS)
                if date in balance_dates]
    if not complete:
        raise ValueError("No year has complete earnings and balance sheet data.")
    years = [date for date in sorted(income_statement.columns, reverse=True) if date <= complete[0]]
    return tuple(statement.reindex(columns=years)
                 for statement in (income_statement, balance_sheet, cashflow))

def get_latest_figures(quarterly_income, quarterly_balance, quarterly_cashflow,
                       income_statement, balance_sheet, cashflow):
    """Return (income, balance, cashflow, description) for the newest 12 months available.

    Adds up the last four complete quarters. Uses the last year if that is not possible.
    """
    newest_year = income_statement.columns[0]
    dates = find_complete_dates(quarterly_income, INCOME_ROWS)
    balance_dates = find_complete_dates(quarterly_balance, BALANCE_ROWS)
    for start in range(len(dates) - 3):
        quarters = dates[start:start + 4]
        end = quarters[0]
        in_a_row = 260 <= (end - quarters[3]).days <= 290  # no quarter missing in between
        if in_a_row and end in balance_dates and end >= newest_year:
            # min_count=4: a row with a missing quarter stays empty, not too small
            income = quarterly_income[quarters].sum(axis=1, min_count=4).to_frame(end)
            cash = (quarterly_cashflow.reindex(columns=quarters)
                    .sum(axis=1, min_count=4).to_frame(end))
            return income, quarterly_balance[[end]], cash, f"four quarters to {end.date()}"
    return (income_statement.iloc[:, [0]], balance_sheet.iloc[:, [0]], cashflow.iloc[:, [0]],
            f"year to {newest_year.date()}")

def get_market_shares(ticker):
    """Number of shares implied by the company's market value and share price, or None."""
    info = yf.Ticker(ticker).info
    price = info.get("currentPrice") or info.get("regularMarketPrice")
    value = info.get("marketCap")
    return value / price if value and price else None

def check_share_count(ticker, statement_shares, market_shares, limit=1.5):
    """Raise ValueError if the statements count a different kind of share than the price.

    For example, Berkshire Hathaway's statements count A shares, each worth 1,500 B shares.
    """
    if not market_shares or not statement_shares > 0:
        print("NOTE: could not check the number of shares, so check the EPS yourself.")
        return
    if not 1 / limit <= statement_shares / market_shares <= limit:
        raise ValueError(
            f"Cannot value {ticker}: the statements count {statement_shares / 1e6:,.1f} million "
            f"shares, but the market value implies {market_shares / 1e6:,.1f} million. This happens "
            "with several share classes, foreign shares or a very recent share split.")
