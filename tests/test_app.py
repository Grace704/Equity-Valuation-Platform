"""Run the web page on made-up companies, without a browser or the internet."""
import os

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from test_main import main, make_company, make_history, make_peers

APP = os.path.join(os.path.dirname(__file__), "..", "src", "app.py")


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
        page = AppTest.from_file(APP, default_timeout=60).run()
        page.text_input[0].set_value(ticker)
        page.button[0].click().run()
        assert not page.exception
        return page
    yield open_with
    st.cache_data.clear()


def get_metrics(page):
    return {metric.label: metric.value for metric in page.metric}


def test_page_shows_the_same_numbers_as_main(open_page):
    metrics = get_metrics(open_page(make_company()))
    check = main.get_growth_check(make_company(), 0.10)
    value = main.calculate_estimate(make_company(), 0.10, check["realistic"])["Estimated Value"]
    assert metrics["Growth the price needs"] == f"{check['needed']:.1%}"
    assert metrics["Realistic growth"] == f"{check['realistic']:.1%}"
    assert metrics["Estimated value (USD)"] == f"{value:,.2f}"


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
    assert not page.dataframe
    page.toggle[0].set_value(True).run()
    assert not page.exception
    assert len(page.dataframe) == 4  # ratios and three statements
    text = " ".join(item.value for item in page.markdown)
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
