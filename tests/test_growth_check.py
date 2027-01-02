"""Test the growth check on made-up companies, where the right answer is known."""

import numpy as np
import pandas as pd
import pytest

import growth_check


def make_history(years=range(2005, 2022), companies=200, seed=0):
    """Profit really grows by 2% plus half of what the price needs, plus luck.

    The largest companies grow 4 points less than the smallest.
    """
    random = np.random.default_rng(seed)
    count = len(years) * companies
    needed = random.uniform(-0.05, 0.35, count)
    size = np.tile(np.arange(companies) / (companies - 1) - 0.5, len(years))
    actual = 0.02 + needed / 2 - 0.04 * size + random.normal(0, 0.05, count)
    return pd.DataFrame({"year": np.repeat(list(years), companies), "ticker": "X", "industry": "1",
                         "net_income": size + 1, "size": size, "needed": needed, "actual": actual,
                         "reached": (actual >= needed).astype(float)})


def make_peers(**changes):
    peers = pd.DataFrame({
        "date": pd.to_datetime(["2015-06-30", "2020-06-30"]), "ticker": "A", "industry": "1",
        "price": 100.0, "eps": 5.0, "net_income": [100.0, 200.0]})
    for name, values in changes.items():
        peers[name] = values
    return peers


def get_pe(needed):
    """The P/E that needs this growth when the usual P/E is 20."""
    price_growth = 1.10 - growth_check.PAID_OUT
    return 20 * ((1 + needed) / price_growth) ** (5 / (1 - growth_check.GAP_LEFT))


def test_needed_growth_earns_the_required_return():
    for pe in (8, 20, 45):
        profit = (1 + growth_check.calculate_needed_growth(pe, 20)) ** 5
        price = profit * growth_check.predict_later_pe(pe, 20)  # the first profit is 1
        assert (price / pe) ** (1 / 5) - 1 + growth_check.PAID_OUT == pytest.approx(0.10)


def test_pe_moves_most_of_the_way_to_the_usual_one():
    assert growth_check.predict_later_pe(20, 20) == pytest.approx(20)
    assert 20 < growth_check.predict_later_pe(40, 20) < 30
    assert 15 < growth_check.predict_later_pe(10, 20) < 20


def test_usual_pe_is_the_middle_one_of_the_same_year():
    peers = pd.concat([make_peers(ticker=name, price=price)
                       for name, price in (("A", 50.0), ("B", 100.0), ("C", 400.0))])
    assert (growth_check.build_history(peers)["usual_pe"] == 20).all()


def test_actual_growth_uses_profit_five_years_later():
    history = growth_check.build_history(make_peers())
    assert history["actual"].iloc[0] == pytest.approx(2 ** (1 / 5) - 1)
    assert np.isnan(history["actual"].iloc[1])  # 2025 is not in the data
    assert np.isnan(history["reached"].iloc[1])


def test_a_later_loss_counts_as_a_large_fall():
    history = growth_check.build_history(make_peers(net_income=[100.0, -50.0], eps=[5.0, -2.0]))
    assert list(history["actual"]) == [growth_check.LOWEST_GROWTH]
    assert history["reached"].iloc[0] == 0


def test_learns_the_true_line():
    line = growth_check.fit_line(make_history())
    assert growth_check.predict(line, np.array([0.0, 0.2]), 0) == pytest.approx([0.02, 0.12], abs=0.01)
    largest, smallest = (growth_check.predict(line, 0.1, size)[0] for size in (0.5, -0.5))
    assert smallest - largest == pytest.approx(0.04, abs=0.01)


def test_never_uses_results_from_the_future():
    history = make_history()
    changed = history.copy()
    changed.loc[changed["year"] > 2011, "actual"] = 0.9  # not known until after 2016
    before = growth_check.make_predictor(history, 2016)
    after = growth_check.make_predictor(changed, 2016)
    assert list(before[0]["weights"]) == list(after[0]["weights"]) and before[1:] == after[1:]


def test_self_check_uses_the_errors_of_real_old_predictions():
    history = make_history()
    # In 2015, only the predictions of 2010 have a result and enough data before them
    known = growth_check.known_results(history, 2010)
    rows = history[history["year"] == 2010]
    expected = growth_check.get_errors(
        rows, growth_check.predict_rows(growth_check.fit_line(known), rows))
    assert growth_check.errors_of_old_predictions(history, 2015) == pytest.approx(expected)
    assert len(growth_check.errors_of_old_predictions(history, 2014)) == 0


def test_ranges_hold_at_least_80_percent_and_correction_beats_the_price():
    result = growth_check.summarize_test(growth_check.test_predictions(make_history()))
    assert result["Inside the 80% range"].mean() == pytest.approx(0.84, abs=0.03)  # wider, as few years are known
    assert (result["Learned correction"] < result["Trust the price"]).all()


def test_groups_are_equal_and_in_order():
    groups = growth_check.summarize_groups(make_history())
    assert list(groups.index) == growth_check.GROUPS
    assert groups["companies"].nunique() == 1
    assert groups["needed"].is_monotonic_increasing and groups["reached"].is_monotonic_decreasing


def test_check_company():
    history = make_history()
    result = growth_check.check_company(history, get_pe(0.30), 20, 2026)
    assert result["needed"] == pytest.approx(0.30, abs=0.001)
    assert result["realistic"] == pytest.approx(0.17, abs=0.01)
    assert result["low"] < result["realistic"] < result["high"]
    assert result["reached"] < 0.1
    assert growth_check.check_company(history, float("nan"), 20, 2026) is None


def test_check_company_uses_its_size():
    history, pe = make_history(), get_pe(0.20)
    middle, large = (growth_check.check_company(history, pe, 20, 2026, net_income=income)["realistic"]
                     for income in (None, 100))
    assert middle - large == pytest.approx(0.02, abs=0.01)


def test_size_is_compared_within_the_year():
    peers = pd.concat([make_peers(ticker=name, net_income=income)
                       for name, income in (("A", 10.0), ("B", 20.0), ("C", 30.0), ("D", 40.0))])
    history = growth_check.build_history(peers)
    assert list(history.loc[history["year"] == 2015, "size"]) == [-0.25, 0, 0.25, 0.5]


def test_range_is_wider_when_few_years_are_known():
    history = make_history()
    known = growth_check.known_results(history, 2010)  # only the results of 2005
    low, high = growth_check.get_range(growth_check.errors_of_hidden_years(known))
    assert growth_check.make_predictor(history, 2010)[1:] == pytest.approx(
        (low * 2 ** 0.5, high * 2 ** 0.5))


def test_returns_by_group():
    rows = pd.DataFrame({"year": 2015, "ticker": ["A", "B", "C"], "group": ["Low", "High", "High"]})
    prices = pd.DataFrame(
        [(2015, "A", 10), (2020, "A", 20), (2015, "B", 10), (2020, "B", 10), (2015, "C", 10),
         (2015, "SPY", 100), (2020, "SPY", 150)],
        columns=["year", "ticker", "price_with_dividends"])
    result = growth_check.summarize_returns(growth_check.add_returns(rows, prices))
    assert result.loc["Low", "earned"] == pytest.approx(2 ** (1 / 5) - 1)
    assert result.loc["High", "companies"] == 1  # C has no later price
    assert list(result["beat"]) == [0, 1]


def test_too_little_data_is_explained():
    with pytest.raises(ValueError, match="results were known"):
        growth_check.make_predictor(make_history(), 2006)


def test_missing_companies():
    companies = pd.DataFrame({
        "status": ["still trades", "still trades", "stopped trading", "stopped trading"],
        "net_income": 100.0, "later_income": [200.0, 200.0, 100.0, np.nan]})
    result = growth_check.summarize_missing(companies, 3, 0.20)
    assert result["none_reached"] == pytest.approx(0.15)
    assert result["all_reached"] == pytest.approx(0.40)
    assert result["growth_still_trades"] == pytest.approx(2 ** (1 / 5) - 1)
    assert result["growth_stopped"] == 0


def test_return_of_a_growth_guess():
    needed = float(growth_check.calculate_needed_growth(40, 20, 0.10))
    assert growth_check.calculate_return(needed, needed, 0.10) == pytest.approx(0.10)
    # Work out the return from the profit and the later P/E
    price = 1.05 ** 5 * growth_check.predict_later_pe(40, 20)
    assert growth_check.calculate_return(0.05, needed, 0.10) == pytest.approx(
        (price / 40) ** (1 / 5) - 1 + growth_check.PAID_OUT)


def test_report_summary():
    rows = pd.DataFrame({"Needed growth": [0.1, 0.2, 0.3], "Actual growth": [0.0, 0.3, 0.1],
                         "Reached": [0, 1, 0], "Earned": [0.05, 0.2, float("nan")]})
    result = growth_check.summarize_report(rows)
    assert result == {"cases": 3, "needed": 0.2, "actual": 0.1, "reached": 1 / 3, "earned": 0.125}
