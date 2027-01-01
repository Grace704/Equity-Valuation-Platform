import math


def get_value(statement, row_name, year=0):
    """Return one number from a statement, or NaN if it is missing."""
    if row_name not in statement.index:
        return math.nan
    if year >= statement.shape[1]:
        return math.nan
    return statement.loc[row_name].iloc[year]


def calculate_net_profit_margin(income_statement):
   revenue = get_value(income_statement, "Total Revenue")
   net_income = get_value(income_statement, "Net Income")
   if revenue == 0:
        return math.nan
   net_profit_margin = net_income / revenue
   return net_profit_margin

def calculate_current_ratio(balance_sheet):
    current_assets = get_value(balance_sheet, "Current Assets")
    current_liabilities = get_value(balance_sheet, "Current Liabilities")
    if current_liabilities == 0:
          return math.nan
    current_ratio = current_assets / current_liabilities
    return current_ratio

def calculate_debt_to_equity_ratio(balance_sheet):
    total_debt = get_value(balance_sheet, "Total Debt")
    total_equity = get_value(balance_sheet, "Stockholders Equity")
    if total_equity <= 0:
        return math.nan
    debt_to_equity_ratio = total_debt / total_equity
    return debt_to_equity_ratio

def calculate_debt_to_assets_ratio(balance_sheet):
    total_debt = get_value(balance_sheet, "Total Debt")
    total_assets = get_value(balance_sheet, "Total Assets")
    if total_assets == 0:
        return math.nan
    debt_to_assets_ratio = total_debt / total_assets
    return debt_to_assets_ratio

def calculate_return_on_equity(income_statement, balance_sheet):
    net_income = get_value(income_statement, "Net Income")
    total_equity = get_value(balance_sheet, "Stockholders Equity")
    if total_equity <= 0:
        return math.nan
    return_on_equity = net_income / total_equity
    return return_on_equity

def calculate_return_on_assets(income_statement, balance_sheet):
    net_income = get_value(income_statement, "Net Income")
    total_assets = get_value(balance_sheet, "Total Assets")
    if total_assets == 0:
        return math.nan
    return_on_assets = net_income / total_assets
    return return_on_assets

def calculate_operating_margin(income_statement):
    operating_income = get_value(income_statement, "Operating Income")
    revenue = get_value(income_statement, "Total Revenue")
    if revenue == 0:
        return math.nan
    operating_margin = operating_income / revenue
    return operating_margin

def calculate_asset_turnover_ratio(income_statement, balance_sheet):
    revenue = get_value(income_statement, "Total Revenue")
    total_assets = get_value(balance_sheet, "Total Assets")
    if total_assets == 0:
        return math.nan
    asset_turnover_ratio = revenue / total_assets
    return asset_turnover_ratio

def calculate_earnings_per_share(income_statement, balance_sheet):
    net_income = get_value(income_statement, "Net Income")
    total_shares_outstanding = get_value(balance_sheet, "Ordinary Shares Number")
    if total_shares_outstanding == 0:
        return math.nan
    earnings_per_share = net_income / total_shares_outstanding
    return earnings_per_share

def calculate_price_to_earnings_ratio(price_data, income_statement, balance_sheet):
    earnings_per_share = calculate_earnings_per_share(income_statement, balance_sheet)
    if earnings_per_share <= 0:
        return math.nan
    latest_price = price_data["Close"].dropna().iloc[-1]
    price_to_earnings_ratio = latest_price / earnings_per_share
    return price_to_earnings_ratio

def calculate_price_to_book_ratio(price_data, balance_sheet):
    total_equity = get_value(balance_sheet, "Stockholders Equity")
    total_shares_outstanding = get_value(balance_sheet, "Ordinary Shares Number")
    if total_shares_outstanding == 0:
        return math.nan
    book_value_per_share = total_equity / total_shares_outstanding
    latest_price = price_data["Close"].dropna().iloc[-1]
    if book_value_per_share <= 0:
        return math.nan
    price_to_book_ratio = latest_price / book_value_per_share
    return price_to_book_ratio

def calculate_price_to_sales_ratio(price_data, income_statement, balance_sheet):
    revenue = get_value(income_statement, "Total Revenue")
    total_shares_outstanding = get_value(balance_sheet, "Ordinary Shares Number")
    if total_shares_outstanding == 0:
        return math.nan
    sales_per_share = revenue / total_shares_outstanding
    latest_price = price_data["Close"].dropna().iloc[-1]
    if sales_per_share == 0:
        return math.nan
    price_to_sales_ratio = latest_price / sales_per_share
    return price_to_sales_ratio

def calculate_revenue_growth(income_statement):
    recent_revenue = get_value(income_statement, "Total Revenue")
    previous_revenue = get_value(income_statement, "Total Revenue", year=1)
    if previous_revenue == 0:
        return math.nan
    revenue_growth = (recent_revenue - previous_revenue) / previous_revenue
    return revenue_growth

def calculate_net_income_growth(income_statement):
    recent_net_income = get_value(income_statement, "Net Income")
    previous_net_income = get_value(income_statement, "Net Income", year=1)
    if previous_net_income <= 0:
        return math.nan
    net_income_growth = (recent_net_income - previous_net_income) / previous_net_income
    return net_income_growth

def calculate_free_cash_flow_growth(cashflow_statement):
    recent_free_cash_flow = get_value(cashflow_statement, "Free Cash Flow")
    previous_free_cash_flow = get_value(cashflow_statement, "Free Cash Flow", year=1)
    if previous_free_cash_flow <= 0:
        return math.nan
    free_cash_flow_growth = (recent_free_cash_flow - previous_free_cash_flow) / previous_free_cash_flow
    return free_cash_flow_growth


def calculate_cash_conversion(cashflow_statement, income_statement):
    """Free cash flow for each 1 of net income. Far below 1 means the profit is not turning into cash."""
    free_cash_flow = get_value(cashflow_statement, "Free Cash Flow")
    net_income = get_value(income_statement, "Net Income")
    if not net_income > 0:
        return math.nan
    return free_cash_flow / net_income
