"""Run the main program on made-up companies, without the internet."""
import os
import sys

import pandas as pd
import pytest

sys.path.append(os.path.join(os.path.dirname(__file__), "..", "src"))
import main

YEARS = pd.to_datetime(["2025-12-31", "2024-12-31", "2023-12-31"])


def make_company(profit=50, fcf=40, latest_fcf=40, current_assets=120):
    income = pd.DataFrame([[200] * 3, [profit] * 3, [60] * 3],
                          index=["Total Revenue", "Net Income", "Operating Income"], columns=YEARS)
    balance = pd.DataFrame(
        [[400] * 3, [300] * 3, [current_assets] * 3, [80] * 3, [50] * 3, [10] * 3],
        index=["Total Assets", "Stockholders Equity", "Current Assets", "Current Liabilities",
               "Total Debt", "Ordinary Shares Number"], columns=YEARS)
    cashflow = pd.DataFrame([[fcf] * 3], index=["Free Cash Flow"], columns=YEARS)
    latest_cashflow = pd.DataFrame([[latest_fcf]], index=["Free Cash Flow"], columns=YEARS[:1])
    price = pd.DataFrame({"Close": [90.0, 95.0, 100.0]})
    return main.Company(price, income, balance, cashflow, income.iloc[:, [0]],
                        balance.iloc[:, [0]], latest_cashflow, "year to 2025-12-31")


@pytest.fixture
def run(monkeypatch, capsys):
    def run_program(company, *answers):
        replies = iter(["TEST", *answers])
        monkeypatch.setattr(main, "load_company", lambda ticker: company)
        monkeypatch.setattr("builtins.input", lambda question: next(replies))
        main.main()
        assert next(replies, None) is None, "the program did not ask every expected question"
        return capsys.readouterr().out
    return run_program


def test_normal_company(run):
    output = run(make_company(), "15", "1.5", "5", "10")
    assert "Method: Discounted cash flow" in output
    assert "Today's price needs free cash flow" in output
    assert "Net Profit Margin: 0.2500" in output
    assert "Monte Carlo simulation (10,000 runs" in output


def test_bank_is_only_asked_for_the_return(run):
    output = run(make_company(current_assets=float("nan")), "15", "1.5", "10")
    # Book value is 30 and the price is 100: 100 / 30 * 7% + 3% = 26.3%
    assert "needs a return on equity of 26.3%. It is now 16.7%" in output
    assert "Monte Carlo" not in output


def test_company_losing_money_gets_no_estimate(run):
    output = run(make_company(profit=-50), "15", "1.5")
    assert "There is no estimate, because the company is not making a profit" in output


def test_negative_cash_flow_uses_the_average(run):
    assert "Method: Average of P/E" in run(make_company(fcf=-40), "15", "1.5")


def test_unusual_cash_flow_gives_a_warning(run):
    output = run(make_company(latest_fcf=100), "15", "1.5", "5", "10")
    assert "may be misleading" in output
    assert "Starting from the latest one gives" in output


def test_no_buy_or_sell_verdicts_are_shown(run):
    output = run(make_company(), "15", "1.5", "5", "10")
    assert "Undervalued" not in output and "Overvalued" not in output


def test_errors_are_explained(monkeypatch, capsys):
    def refuse(ticker):
        raise ValueError(f"Cannot value {ticker}")
    monkeypatch.setattr(main, "load_company", refuse)
    monkeypatch.setattr("builtins.input", lambda question: "tsm")
    main.main()
    assert "Cannot value TSM" in capsys.readouterr().out
