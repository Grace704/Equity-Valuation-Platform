"""Run the web page on made-up companies, without a browser or the internet."""
import os

import pandas as pd
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from test_main import main, make_company, make_history, make_peers, make_profits

APP = os.path.join(os.path.dirname(__file__), "..", "src", "app.py")


def make_report():
    """Two companies over two years. AAA always reaches its growth, and BBB never does."""
    return pd.DataFrame({
        "Year": [2015, 2016, 2015, 2016], "Ticker": ["AAA", "AAA", "BBB", "BBB"],
        "Needed growth": [0.05, 0.05, 0.20, 0.30], "Actual growth": [0.10, 0.10, 0.0, 0.0],
        "Reached": [1, 1, 0, 0], "Group": ["Lowest", "Lowest", "Highest", "Highest"],
        "Earned": [0.12, 0.12, 0.03, 0.03]})


@pytest.fixture
def open_page(monkeypatch):
    def open_with(company, ticker="TEST"):
        def load(ticker):
            if isinstance(company, Exception):
                raise company
            return company
        st.cache_data.clear()
        monkeypatch.setattr(main, "load_company", load)
        monkeypatch.setattr(main.comparables, "load_peers", make_peers)
        monkeypatch.setattr(main.growth_check, "load_history", make_history)
        monkeypatch.setattr(main.growth_check, "load_profits", make_profits)
        monkeypatch.setattr(main.growth_check, "load_report", make_report)
        page = AppTest.from_file(APP, default_timeout=60).run()
        page.text_input[0].set_value(ticker)
        page.button[0].click().run()
        assert not page.exception
        return page
    yield open_with
    st.cache_data.clear()


def get_text(page):
    return " ".join(item.value for item in page.markdown)


def get_metrics(page):
    return {metric.label: metric.value for metric in page.metric}


def test_page_shows_the_same_numbers_as_main(open_page):
    page = open_page(make_company())
    check = main.get_growth_check(make_company(), 0.10)
    value = main.calculate_estimate(make_company(), 0.10, check["realistic"])["Estimated Value"]
    assert f"{check['needed']:.1%} a year" in get_text(page)
    assert f"{check['realistic']:.1%} growth</span>" in get_text(page)
    assert get_text(page).count('<i class="on">') == round(
        main.simulate_growth(check, 0.10)[1]["reached"] * 100)
    assert get_metrics(page)["Estimated value (USD)"] == f"{value:,.2f}"


def test_changing_the_growth_changes_the_estimate(open_page):
    page = open_page(make_company())
    page.number_input[1].set_value(5.0).run()
    value = main.calculate_estimate(make_company(), 0.10, 0.05)["Estimated Value"]
    assert get_metrics(page)["Estimated value (USD)"] == f"{value:,.2f}"


def test_new_company_starts_from_its_own_realistic_growth(open_page, monkeypatch):
    page = open_page(make_company())
    page.number_input[1].set_value(5.0).run()
    monkeypatch.setattr(main, "load_company", lambda ticker: make_company(profit=30))
    page.text_input[0].set_value("OTHER")
    page.button[0].click().run()
    realistic = main.get_growth_check(make_company(profit=30), 0.10)["realistic"]
    assert page.number_input[1].value == pytest.approx(realistic * 100)


def test_details_are_shown_only_when_asked(open_page):
    page = open_page(make_company())
    before = len(page.dataframe)  # the trading rules table is always there
    page.toggle[0].set_value(True).run()
    assert not page.exception
    assert before == 1
    assert len(page.dataframe) == before + 5  # ratios, price statistics and three statements
    text = get_text(page)
    assert "Similar companies suggest a P/E of" in text and "In 10,000 runs" in text


def test_details_work_for_a_company_losing_money(open_page):
    page = open_page(make_company(profit=-50))
    page.toggle[0].set_value(True).run()
    assert not page.exception
    assert any("Not available" in item.value for item in page.markdown)


def test_company_losing_money_is_explained(open_page):
    page = open_page(make_company(profit=-50))
    assert "Estimated value (USD)" not in get_metrics(page)
    assert any("not making a profit" in info.value for info in page.info)


def test_negative_cash_flow_asks_for_fair_ratios(open_page):
    page = open_page(make_company(fcf=-40))
    page.number_input[1].set_value(15.0)
    page.number_input[2].set_value(1.5).run()
    assert get_metrics(page)["Estimated value (USD)"] == "59.36"


def test_bank_needs_no_extra_input(open_page):
    page = open_page(make_company(current_assets=float("nan")))
    assert len(page.number_input) == 1
    assert "Estimated value (USD)" in get_metrics(page)


@pytest.mark.parametrize("error, message", [
    (ValueError("Cannot value TSM"), "Cannot value TSM"),
    (ConnectionError(), "Could not download")])
def test_errors_are_explained(open_page, error, message):
    assert message in open_page(error).error[0].value


@pytest.mark.parametrize("ticker", ["", "../secret", "a b"])
def test_bad_ticker_is_refused(open_page, ticker):
    assert "Enter a ticker" in open_page(make_company(), ticker).error[0].value


def test_example_button_opens_the_company(open_page):
    open_page(make_company())  # sets up the made-up data
    page = AppTest.from_file(APP, default_timeout=60).run()
    next(button for button in page.button if button.label == "KO").click().run()
    assert not page.exception
    assert page.text_input[0].value == "KO"
    assert "<b>KO</b>" in get_text(page)


def test_a_low_price_can_allow_profit_to_shrink(open_page):
    company = make_company()
    company.price["Close"] = 20.0  # a P/E of 4
    assert "still works if profit shrinks" in get_text(open_page(company))


def test_pe_is_shown_at_the_top(open_page):
    text = get_text(open_page(make_company()))
    assert "<b>20.0</b>P/E today" in text
    assert text.index("P/E today") < text.index("The price needs profit")


def test_loss_shows_no_pe(open_page):
    assert "<b>None</b>P/E today" in get_text(open_page(make_company(profit=-50)))


def test_similar_companies_can_be_shown_instead(open_page):
    page = open_page(make_company())
    assert "Average growth a year (sample mean)" in get_text(page)
    page.button_group[0].set_value("Similar companies in the past").run()
    assert not page.exception
    check = main.get_growth_check(make_company(), 0.10)
    assert get_text(page).count('<i class="on">') == round(check["reached"] * 100)
    assert "sample mean" not in get_text(page)


def test_key_ratios_are_shown(open_page):
    text = get_text(open_page(make_company()))
    assert "<b>0.80</b>Free cash flow / net income" in text
    assert "than usual:" in text or "Close to usual:" in text


def get_control(items, label):
    return next(item for item in items if item.label == label)


def test_growth_guess_changes_the_return(open_page):
    page = open_page(make_company())
    check = main.get_growth_check(make_company(), 0.10)
    slider = next(item for item in page.slider if item.label.startswith("Try your own guess"))
    for guess in (0.0, 30.0):
        slider.set_value(guess).run()
        earned = main.growth_check.calculate_return(guess / 100, check["needed"], 0.10)
        assert f"<b>{earned:.1%} a year</b>" in get_text(page)


def test_past_results_can_be_filtered(open_page):
    page = open_page(make_company())
    assert "<b>4</b>Past cases" in get_text(page) and "<b>50%</b>Reached" in get_text(page)
    get_control(page.slider, "Years of the prices").set_value((2016, 2016)).run()
    assert "<b>2</b>Past cases" in get_text(page)
    get_control(page.button_group, "Growth the price needed").set_value("Highest").run()
    assert "<b>1</b>Past cases" in get_text(page) and "<b>0%</b>Reached" in get_text(page)
    get_control(page.button_group, "Growth the price needed").set_value("Middle").run()
    assert not page.exception  # no cases at all


def test_searched_company_is_found_in_the_past_results(open_page):
    page = open_page(make_company(), "AAA")
    assert page.selectbox[0].value == "AAA"
    assert "AAA (dark dots) reached what its price needed in 2 of 2 past cases" in get_text(page)
    page.selectbox[0].set_value("BBB").run()
    assert "BBB (dark dots) reached what its price needed in 0 of 2 past cases" in get_text(page)


def test_trading_rules_can_be_compared(open_page):
    page = open_page(make_company())
    for name in ("Largest fall", "Return for the risk (Sharpe)"):
        get_control(page.button_group, "Compare").set_value(name).run()
        assert not page.exception
        assert f"On {name[0].lower() + name[1:]}" in get_text(page)


def test_power_bi_button_opens_the_dashboard(open_page, monkeypatch):
    opened = []
    monkeypatch.setattr(os, "name", "nt")
    monkeypatch.setattr(os, "startfile", opened.append, raising=False)
    page = open_page(make_company())
    get_control(page.button, "Open in Power BI").click().run()
    assert not page.exception
    assert len(opened) == 1 and opened[0].endswith("backtest_dashboard.pbip")
