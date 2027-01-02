"""Test the P/E estimates and their 80% ranges on past data.

Run from the main project folder (no internet needed):
    python research/range_backtest.py
Results are printed and saved to reports/range_backtest.csv

Test 1: hide a fifth of the companies, estimate their P/E from the others on the same day.
Test 2: use last year's data for this year's prices, when the market may have changed.
"""
import os
import sys

import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from sklearn.ensemble import GradientBoostingRegressor

sys.path.append(os.path.join(os.path.dirname(__file__), "..", "src"))
from comparables import (
    COVERAGE,
    FEATURES,
    MIN_INDUSTRY_SIZE,
    build_inputs,
    fit_model,
    fit_with_range,
    get_error_limit,
    get_errors,
    get_industry_pe,
    load_peers,
    predict_log_pe,
    predict_spread)

FOLDS = 5
YEARLY_WEIGHT = 0.5  # each year further back counts half as much


def get_industry_median(rows, fit_rows):
    """Median P/E of each row's industry, or of all companies if the industry is small."""
    groups = fit_rows.groupby("industry")["pe"]
    medians = groups.median()[groups.size() >= MIN_INDUSTRY_SIZE]
    return rows["industry"].map(medians).fillna(fit_rows["pe"].median()).to_numpy(float)


def predict_with_boosting(train, test):
    """A more advanced model with the same inputs, as in Geertsema and Lu (2023)."""
    model = GradientBoostingRegressor(
        n_estimators=200, max_depth=3, learning_rate=0.05, subsample=0.7,
        loss="huber", random_state=0)
    model.fit(build_inputs(train, train), np.log(train["pe"]))
    return model.predict(build_inputs(test, train))


def check_one_date(date, rows):
    """Return one row per company, each estimated without using its own P/E."""
    results = []
    fold = np.random.default_rng(date.year).permutation(len(rows)) % FOLDS
    for number in range(FOLDS):
        test, train = rows[fold == number], rows[fold != number]
        model, limit = fit_with_range(train, seed=number)
        results.append(pd.DataFrame({
            "date": str(date.date()), "ticker": test["ticker"], "pe": test["pe"],
            "Industry average": np.exp(get_industry_pe(test, train)),
            "Industry median": get_industry_median(test, train),
            "Regression": np.exp(predict_log_pe(model, test)),
            "Boosting": np.exp(predict_with_boosting(train, test)),
            "range_factor": np.exp(limit * predict_spread(model, test)),
            "inside": get_errors(model, test) <= limit}))
    return pd.concat(results)


def check_same_day(peers):
    """Return every company's estimates and range, for every date."""
    return pd.concat(Parallel(n_jobs=4)(
        delayed(check_one_date)(date, rows) for date, rows in peers.groupby("date")))


METHODS = ["Industry average", "Industry median", "Regression", "Boosting"]


def compare_methods(results):
    """Pricing errors as in Liu, Nissim and Thomas (2002): (price - estimate) / price."""
    table = {}
    for method in METHODS:
        errors = 1 - results[method] / results["pe"]
        table[method] = {
            "Middle half of errors (width)": errors.quantile(0.75) - errors.quantile(0.25),
            "Typical error": errors.abs().median(),
            "Within 15%": (errors.abs() <= 0.15).mean()}
    return pd.DataFrame(table).T


def get_typical_errors(results):
    """Median error of each method on each date."""
    errors = (1 - results[METHODS].div(results["pe"], axis=0)).abs()
    return errors.groupby(results["date"]).median()


def predict_from_last_year(peers):
    """Estimate each year's P/Es with models that only know the year before."""
    snapshots = [group for date, group in peers.groupby("date") if date.month == 6]
    return pd.concat(pd.DataFrame({
        "date": str(test["date"].iloc[0].date()), "pe": test["pe"],
        "Industry average": np.exp(get_industry_pe(test, train)),
        "Industry median": get_industry_median(test, train),
        "Regression": np.exp(predict_log_pe(fit_model(train), test)),
        "Boosting": np.exp(predict_with_boosting(train, test))})
        for train, test in zip(snapshots, snapshots[1:]))


def print_wins(errors):
    for simple in ("Industry average", "Industry median"):
        wins = (errors["Regression"] < errors[simple]).sum()
        print(f"The regression had a smaller typical error than the {simple.lower()} "
              f"on {wins} of {len(errors)} dates.")


def describe_effects(model):
    """How much higher the P/E is when an input is 10 points higher and the others are equal."""
    names = ["growth", "margin", "return_on_equity", "leverage", "research"]
    weights = dict(zip(FEATURES, model["weights"][1:]))
    return {name: np.exp(0.10 * weights[name]) - 1 for name in names}


def get_year_ahead_errors(snapshots):
    """Errors made when each year's model is used one year later. Newest last."""
    return [get_errors(fit_model(before), after)
            for before, after in zip(snapshots, snapshots[1:])]


def get_weighted_limit(year_ahead_errors, coverage=COVERAGE, yearly_weight=YEARLY_WEIGHT):
    ages = range(len(year_ahead_errors), 0, -1)
    weights = [np.full(len(errors), yearly_weight ** age)
               for age, errors in zip(ages, year_ahead_errors)]
    return get_error_limit(np.concatenate(year_ahead_errors), coverage, np.concatenate(weights))


def check_one_year_later(peers):
    """Return how often each kind of range held when it was built from last year's data."""
    snapshots = [group for date, group in peers.groupby("date") if date.month == 6]
    rows = []
    for number in range(4, len(snapshots)):
        test = snapshots[number]
        past = snapshots[:number]
        model, limit_now = fit_with_range(past[-1])
        past_errors = get_year_ahead_errors(past)
        limits = {
            "Ignores change": limit_now,
            "Past changes, equal weights": get_error_limit(np.concatenate(past_errors)),
            "Past changes, recent count more": get_weighted_limit(past_errors)}
        row = {"date": test["date"].iloc[0].date()}
        for name, limit in limits.items():
            row[name] = (get_errors(model, test) <= limit).mean()
            row[f"{name}: range"] = np.exp(np.median(limit * predict_spread(model, test)))
        rows.append(row)
    return pd.DataFrame(rows).set_index("date")


def main():
    peers = load_peers()
    results = check_same_day(peers)
    print(f"{len(results)} estimates for {results['ticker'].nunique()} companies on "
          f"{results['date'].nunique()} dates")
    print("\nHow close are the P/E estimates?")
    print(compare_methods(results).round(3).to_string())
    print_wins(get_typical_errors(results))

    last_year = predict_from_last_year(peers)
    print("\nHow close are they when the models only know last year's prices?")
    print(compare_methods(last_year).round(3).to_string())
    print_wins(get_typical_errors(last_year))

    newest = peers[peers["date"] == peers["date"].max()]
    print("\nOn the newest date, a company with one input 10 points higher had:")
    for name, change in describe_effects(fit_model(newest)).items():
        print(f"  {name}: P/E {abs(change):.0%} {'higher' if change > 0 else 'lower'}")

    print(f"\nTest 1: ranges for the same day (target {COVERAGE:.0%})")
    by_date = results.groupby("date")["inside"].mean()
    print(f"Actual P/E inside the range: {results['inside'].mean():.1%} overall, "
          f"{by_date.min():.1%} to {by_date.max():.1%} on single dates")
    narrow, typical, wide = results["range_factor"].quantile([0.1, 0.5, 0.9])
    print(f"Typical range: estimate divided or multiplied by {typical:.2f} "
          f"(from {narrow:.2f} for predictable companies to {wide:.2f} for others)")
    thirds = pd.qcut(results["Regression"], 3, labels=["Low", "Middle", "High"])
    print("Inside, by estimated P/E:",
          results.groupby(thirds, observed=True)["inside"].mean().round(3).to_dict())

    later = check_one_year_later(peers)
    print(f"\nTest 2: ranges built from last year's data (target {COVERAGE:.0%})")
    print(later.round(3).to_string())
    print("\nAverage:")
    print(later.mean().round(3).to_string())
    shares = later[[name for name in later if not name.endswith("range")]]
    print("\nAverage distance from the target:")
    print((shares - COVERAGE).abs().mean().round(3).to_string())

    os.makedirs("reports", exist_ok=True)
    results.round(4).to_csv("reports/range_backtest.csv", index=False)
    later.round(4).to_csv("reports/range_backtest_one_year_later.csv")
    print("\nSaved to reports/range_backtest.csv and reports/range_backtest_one_year_later.csv")


if __name__ == "__main__":
    main()
