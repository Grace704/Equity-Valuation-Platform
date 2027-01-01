"""Run the main program on made-up companies, without the internet."""
import os
import sys

import numpy as np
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


def make_peers(count=100):
    random = np.random.default_rng(0)
    peers = pd.DataFrame({
        "date": pd.Timestamp.today().normalize(), "ticker": [f"P{i}" for i in range(count)],
        "industry": "28", "price": random.uniform(40, 120, count), "eps": 5.0,
        "revenue": random.uniform(100, 300, count), "previous_revenue": 100.0,
        "net_income": random.uniform(10, 50, count), "equity": 300.0, "assets": 400.0,
        "average_net_income": random.uniform(10, 50, count),
        "long_term_debt": 50.0, "research": 0.0})
    return main.comparables.add_features(peers)


def make_history(required_return=0.10):
    """Companies whose profit really grew half as fast as their price needed."""
    random = np.random.default_rng(0)
    needed = random.uniform(-0.05, 0.4, 600)
    actual = needed / 2 + random.normal(0, 0.05, 600)
    return pd.DataFrame({"year": np.repeat([2018, 2019, 2020], 200), "ticker": [f"X{i}" for i in range(600)],
                         "industry": "28", "net_income": np.tile(np.arange(1, 201.0), 3),
                         "size": np.tile(np.arange(200) / 199 - 0.5, 3), "needed": needed, "actual": actual,
                         "reached": (actual >= needed).astype(float)})


def make_profits():
    """Yearly profits that end at the real growth in make_history."""
    return pd.Series({(row.ticker, row.year + step): row.net_income * (1 + row.actual) ** step
                      for row in make_history().itertuples() for step in range(6)})


@pytest.fixture
def run(monkeypatch, capsys):
    def run_program(company, *answers):
        replies = iter(["TEST", *answers])
        monkeypatch.setattr(main, "load_company", lambda ticker: company)
        monkeypatch.setattr(main.comparables, "load_peers", make_peers)
        monkeypatch.setattr(main.growth_check, "load_history", make_history)
        monkeypatch.setattr("builtins.input", lambda question: next(replies))
        main.main()
        assert next(replies, None) is None, "the program did not ask every expected question"
        return capsys.readouterr().out
    return run_program


def test_growth_check_comes_first_and_details_are_hidden(run):
    output = run(make_company(), "10", "5", "")
    assert output.index("Is the growth behind this price realistic?") < output.index("Estimated value:")
    assert "Method: Discounted cash flow" in output
    for detail in ("Net Profit Margin", "Monte Carlo", "Graham", "Balance Sheet:"):
        assert detail not in output


def test_details_show_everything_else(run):
    output = run(make_company(), "10", "5", "y", "15", "1.5")
    assert "Net Profit Margin: 0.2500" in output
    assert "Monte Carlo simulation (10,000 runs" in output
    assert "Today's price needs free cash flow" in output
    assert "Balance Sheet:" in output
    # EPS is 5 and book value is 30
    assert "PE Valuation: 75.0000" in output and "PB Valuation: 45.0000" in output
    assert "Graham Value: 58.0948" in output


def test_enter_uses_a_return_of_10_percent(run):
    assert run(make_company(), "", "5", "") == run(make_company(), "10", "5", "")


def test_bank(run):
    output = run(make_company(current_assets=float("nan")), "10", "y", "15", "1.5")
    # Book value is 30 and the price is 100: 100 / 30 * 7% + 3% = 26.3%
    assert "needs a return on equity of 26.3%. It is now 16.7%" in output
    assert "Monte Carlo" not in output


def test_company_losing_money_gets_no_estimate(run):
    output = run(make_company(profit=-50), "10", "")
    assert "There is no estimate, because the company is not making a profit" in output
    assert "nan" not in output


def test_negative_cash_flow_uses_the_average(run):
    # The P/E and P/B are asked once, even with the details
    output = run(make_company(fcf=-40), "10", "15", "1.5", "y")
    assert "Method: Average of P/E" in output
    # (75 + 45 + 58.09) / 3
    assert "Estimated value: 59.36" in output


def test_unusual_cash_flow_gives_a_warning(run):
    output = run(make_company(latest_fcf=100), "10", "5", "")
    assert "may be misleading" in output
    assert "Starting from the latest one gives" in output


def test_no_buy_or_sell_verdicts_are_shown(run):
    output = run(make_company(), "10", "5", "y", "15", "1.5")
    assert "Undervalued" not in output and "Overvalued" not in output


def test_errors_are_explained(monkeypatch, capsys):
    def refuse(ticker):
        raise ValueError(f"Cannot value {ticker}")
    monkeypatch.setattr(main, "load_company", refuse)
    monkeypatch.setattr("builtins.input", lambda question: "tsm")
    main.main()
    assert "Cannot value TSM" in capsys.readouterr().out


def test_enter_uses_the_estimated_pe(run):
    output = run(make_company(), "10", "5", "y", "", "1.5")
    estimate = float(output.split("Estimated P/E: ")[1].split(",")[0])
    value = float(output.split("PE Valuation: ")[1].split()[0])
    assert abs(value - estimate * 5) < 0.3  # EPS is 5, and the printed P/E is rounded
    assert "80% range" in output


def test_company_losing_money_is_not_compared(run):
    assert "Skipped: needs a profit" in run(make_company(profit=-50), "10", "y", "15", "1.5")


def test_missing_peer_data_is_explained(monkeypatch, capsys):
    def missing():
        raise FileNotFoundError
    monkeypatch.setattr(main.comparables, "load_peers", missing)
    assert main.print_comparison(make_company()) is None
    assert "build_peers.py" in capsys.readouterr().out


def test_growth_check_is_shown(run):
    output = run(make_company(), "10", "5", "")
    # The P/E is 100 / 5 = 20
    usual_pe = make_peers()["pe"].median()
    needed = main.growth_check.calculate_needed_growth(20, usual_pe, 0.10)
    assert f"profit must grow {needed:.1%} a year" in output
    assert "similar cases grew that fast" in output


def test_enter_uses_the_realistic_growth(run):
    output = run(make_company(), "10", "", "")
    growth = float(output.split("Realistic: about ")[1].split("%")[0]) / 100
    value = float(output.split("\nEstimated value: ")[1].split()[0])
    assert value == pytest.approx(main.valuation.calculate_dcf_value(4, growth, 0.10), rel=0.01)


def test_growth_check_needs_a_profit(run):
    assert "Skipped: the company needs to make a profit" in run(make_company(profit=-50), "10", "")


def test_missing_growth_data_is_explained(monkeypatch, capsys):
    def missing(required_return):
        raise FileNotFoundError
    monkeypatch.setattr(main.growth_check, "load_history", missing)
    assert main.print_growth_check(make_company(), 0.10) is None
    assert "build_peers.py" in capsys.readouterr().out


def test_typing_mistakes_are_asked_again(monkeypatch, capsys):
    replies = iter(["abc", "", "nan", "-5", "12%"])
    monkeypatch.setattr("builtins.input", lambda question: next(replies))
    assert main.ask_number("?", above=0) == 12
    assert capsys.readouterr().out.count("Please enter") == 4


def test_enter_gives_the_default(monkeypatch):
    monkeypatch.setattr("builtins.input", lambda question: "")
    assert main.ask_number("?", default=7.5) == 7.5


def test_pe_is_shown_next_to_the_usual_ones(run):
    output = run(make_company(), "10", "5", "")
    assert "Today's P/E: 20.0" in output  # 100 / 5
    assert output.index("Today's P/E") < output.index("Is the growth behind")
    assert f"all US companies in the data: {make_peers()['pe'].median():.1f}" in output
    assert "broad industry" not in output  # this company is not in the data


def test_company_is_not_part_of_its_own_usual_pe(monkeypatch):
    peers = make_peers(7)
    peers["pe"] = [500.0, 10, 11, 12, 13, 14, 90]
    peers.loc[6, "industry"] = "35"
    monkeypatch.setattr(main.comparables, "load_peers", lambda: peers)
    company = make_company()
    company.ticker = "P0"
    typical = main.get_typical_pe(company)
    assert (typical["industry"], typical["industry_companies"], typical["all"]) == (12, 5, 12.5)
    company.ticker = "P6"  # the only company in its industry
    assert main.get_typical_pe(company)["industry"] is None


def test_loss_has_no_pe(run):
    assert "Today's P/E: none, because there is no profit" in run(make_company(profit=-50), "10", "")


def test_paths_match_the_share_that_reached_the_growth(monkeypatch):
    monkeypatch.setattr(main.growth_check, "load_history", make_history)
    monkeypatch.setattr(main.growth_check, "load_profits", make_profits)
    check = main.get_growth_check(make_company(), 0.10)
    paths = main.get_growth_paths(check["needed"], 0.10)
    ends = paths[paths["year"] == 5]
    assert len(ends) == 100
    assert abs(ends["reached"].mean() - check["reached"]) <= 0.01
    # A case is marked only if its line really ends at or above the needed line
    assert (ends["reached"] == (ends["multiple"] >= (1 + check["needed"]) ** 5)).all()
    assert (paths.loc[paths["year"] == 0, "multiple"] == 1).all()


def test_missing_years_are_left_out_of_a_path():
    similar = pd.DataFrame({"ticker": ["A"], "year": [2015], "net_income": [10.0], "actual": [0.1]})
    profits = pd.Series({("A", 2015): 10.0, ("A", 2017): -5.0, ("A", 2020): 16.0})
    paths = main.growth_check.get_paths(similar, profits, needed=0.05)
    assert list(paths["year"]) == [0, 2, 5]
    assert list(paths["multiple"]) == [1, -0.5, 1.6]


def test_simulation_is_shown(run):
    output = run(make_company(), "10", "5", "")
    assert "Simulation: in 10,000 situations" in output and "(the sample mean)" in output


def test_key_ratios_are_shown_first(run):
    output = run(make_company(), "10", "5", "").split("Is the growth behind")[0]
    assert "Net profit margin" in output and "Price-to-book" not in output
    assert "Free cash flow / net income: 0.80" in output  # 40 of cash from a profit of 50


def test_banks_get_price_to_book_instead():
    key = main.get_key_ratios(make_company(current_assets=float("nan")))
    assert "Price-to-book" in key and "Debt-to-equity" not in key
    assert "Free cash flow / net income" not in key


def test_pe_is_explained():
    assert main.describe_pe(40, 20).startswith("Higher")
    assert main.describe_pe(10, 20).startswith("Lower")
    assert main.describe_pe(21, 20).startswith("Close")
