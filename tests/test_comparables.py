import math
import os
import sys

import numpy as np
import pandas as pd
import pytest

sys.path.append(os.path.join(os.path.dirname(__file__), "..", "src"))
from build_peers import get_price_and_eps, is_share_split
from comparables import (
    add_features,
    estimate_pe,
    fit_model,
    fit_with_range,
    get_error_limit,
    get_errors,
    get_industry_pe,
    harmonic_mean,
    predict_spread)

from range_backtest import describe_effects, get_industry_median, predict_from_last_year

TODAY = pd.Timestamp("2026-12-30")


def make_rows(count, seed=0, noise=0.3, date=TODAY):
    """Made-up companies whose P/E really does depend on growth."""
    random = np.random.default_rng(seed)
    growth = random.uniform(0, 0.3, count)
    pe = np.exp(2.5 + 3 * growth + random.normal(0, noise, count))
    return add_features(pd.DataFrame({
        "date": date, "ticker": [f"T{seed}_{i}" for i in range(count)], "industry": "28",
        "price": pe * 2, "eps": 2.0, "revenue": 100 * (1 + growth), "previous_revenue": 100.0,
        "net_income": 10.0, "average_net_income": random.uniform(5, 15, count), "equity": random.uniform(50, 150, count),
        "assets": random.uniform(100, 300, count), "long_term_debt": random.uniform(0, 50, count),
        "research": random.uniform(0, 10, count)}))


def test_error_limit_is_the_kth_smallest_error():
    # Lei et al.: k = ceil((9 + 1) * 0.8) = 8
    assert get_error_limit(np.array([9, 1, 8, 2, 7, 3, 6, 4, 5.0]), 0.8) == 8


def test_too_few_errors_give_an_unlimited_range():
    assert get_error_limit(np.array([1.0, 2.0]), 0.8) == math.inf


def test_weights_make_recent_errors_count_more():
    errors = np.concatenate([np.full(50, 5.0), np.full(50, 1.0)])  # old, then recent
    assert get_error_limit(errors, 0.8) == 5
    assert get_error_limit(errors, 0.8, np.repeat([0.05, 1.0], 50)) == 1


def test_range_holds_about_80_percent_of_the_time():
    inside = []
    for seed in range(20):
        model, limit = fit_with_range(make_rows(300, seed))
        new = make_rows(200, seed + 100)
        inside.append((get_errors(model, new) <= limit).mean())
    assert 0.77 < np.mean(inside) < 0.84


def test_harmonic_mean():
    assert math.isclose(harmonic_mean(pd.Series([10.0, 40.0])), 16)


def test_small_industries_use_the_whole_market():
    rows = make_rows(20)
    rows.loc[:2, "industry"] = "99"
    result = get_industry_pe(rows, rows)
    assert math.isclose(result[0], math.log(harmonic_mean(rows["pe"])))
    assert math.isclose(result[5], math.log(harmonic_mean(rows["pe"][3:])))


def test_faster_growth_gives_a_higher_estimate():
    peers = make_rows(400)
    slow, fast = make_rows(1, 7), make_rows(1, 7)
    slow["growth"], fast["growth"] = 0.02, 0.25
    slow, fast = (estimate_pe(peers, row, TODAY) for row in (slow, fast))
    assert fast["estimate"] > 1.5 * slow["estimate"]
    assert slow["low"] < slow["estimate"] < slow["high"]


def test_own_price_does_not_change_the_estimate():
    peers = make_rows(400)
    company = peers.iloc[[5]].copy()
    before = estimate_pe(peers, company, TODAY)["estimate"]
    peers.loc[5, "pe"] = 9999
    assert math.isclose(before, estimate_pe(peers, company, TODAY)["estimate"])


def test_old_data_is_flagged():
    peers, company = make_rows(400), make_rows(1, 7)
    assert not estimate_pe(peers, company, TODAY)["is_old"]
    assert estimate_pe(peers, company, TODAY + pd.Timedelta(days=200))["is_old"]


def test_loss_is_not_estimated():
    company = make_rows(1, 7)
    company["eps"] = -1
    assert estimate_pe(make_rows(400), add_features(company), TODAY) is None


@pytest.mark.parametrize("ratio, expected", [
    (2, True), (1.5, True), (0.125, True), (20, True), (1.324, False), (1.046, False), (2.202, False)])
def test_share_splits_and_spin_offs(ratio, expected):
    assert is_share_split(ratio) == expected


def test_price_and_eps_use_the_same_shares():
    # 2-for-1 split in 2014. Yahoo shows 50 for a share that cost 100 in 2013
    close = pd.Series([50.0, 60.0], index=pd.to_datetime(["2013-06-28", "2015-06-30"]))
    splits = pd.Series([2.0], index=pd.to_datetime(["2014-06-09"]))
    date, year_end = pd.Timestamp("2013-06-30"), pd.Timestamp("2012-12-31")
    assert get_price_and_eps(close, splits, date, year_end, 5, 2013) == (100, 5)  # not restated
    assert get_price_and_eps(close, splits, date, year_end, 2.5, 2015) == (100, 5)  # restated
    assert math.isnan(get_price_and_eps(close, splits, date, year_end, 5, 2014)[1])  # unclear


def test_split_between_the_report_and_the_price():
    # Like Booking in 2026: the report came first, then the split, then the price date
    close = pd.Series([50.0], index=pd.to_datetime(["2015-06-30"]))
    splits = pd.Series([2.0], index=pd.to_datetime(["2015-04-01"]))
    date, year_end = pd.Timestamp("2015-06-30"), pd.Timestamp("2014-12-31")
    assert get_price_and_eps(close, splits, date, year_end, 5, 2014) == (50, 2.5)
    assert math.isnan(get_price_and_eps(close, splits, date, year_end, 5, 2015)[1])  # unclear
    assert get_price_and_eps(close, splits, date, year_end, 2.5, 2016) == (50, 2.5)  # restated
    # A split before the year ended is already in the EPS
    old = pd.Series([2.0], index=pd.to_datetime(["2014-04-01"]))
    assert get_price_and_eps(close, old, date, year_end, 5, 2014) == (50, 5)


def test_finds_the_true_effect_of_growth():
    model = fit_model(make_rows(2000, noise=0.01))
    assert math.isclose(describe_effects(model)["growth"], math.exp(0.10 * 3) - 1, abs_tol=0.02)


def test_range_fails_when_the_market_changes():
    model, limit = fit_with_range(make_rows(400))
    after = make_rows(400, 1)
    after["pe"] *= 1.5
    assert (get_errors(model, after) <= limit).mean() < 0.60


def test_last_year_estimates_never_use_this_year():
    before = make_rows(100, 1, date=pd.Timestamp("2025-06-30"))
    after = make_rows(100, 2, date=pd.Timestamp("2026-06-30"))
    changed = after.assign(pe=after["pe"] * 5)
    columns = ["Industry average", "Industry median", "Regression", "Boosting"]
    first, second = (predict_from_last_year(pd.concat([before, rows], ignore_index=True))[columns]
                     for rows in (after, changed))
    pd.testing.assert_frame_equal(first, second)


def test_industry_median():
    rows = pd.DataFrame({"industry": ["10"] * 7 + ["20"] * 2, "pe": [30.0] * 7 + [5.0] * 2})
    # Industry 20 is too small, so it uses all companies
    assert list(get_industry_median(pd.DataFrame({"industry": ["10", "20"]}), rows)) == [30, 30]


def test_unpredictable_companies_get_a_wider_range():
    rows = make_rows(2000)
    # Make the P/E of companies with a lot of debt much harder to predict
    noise = np.random.default_rng(5).normal(0, 1, len(rows))
    rows["pe"] *= np.exp(noise * (rows["leverage"] > rows["leverage"].median()))
    model = fit_model(rows)
    spread = predict_spread(model, rows)
    high_debt = rows["leverage"] > rows["leverage"].quantile(0.8)
    low_debt = rows["leverage"] < rows["leverage"].quantile(0.2)
    assert spread[high_debt].mean() > 1.5 * spread[low_debt].mean()


def test_one_bad_year_of_profit_does_not_change_margin():
    rows = make_rows(3)
    bad_year = add_features(rows.assign(net_income=2.0))
    assert list(bad_year["margin"]) == list(rows["margin"])
    assert (bad_year["normal_profit"] > rows["normal_profit"]).all()
