"""Check if the growth behind a stock's price is realistic, and learn from past mistakes.

Run from the main project folder (no internet needed):
    python src/growth_check.py
Results are printed and saved to reports/growth_check.csv and reports/growth_test.csv

How it works:
1. Read the price: how fast must profit grow for 5 years to earn the return you want?
2. Check the past: how fast did the profit of companies like this really grow?
3. Correct: fit a line from needed growth and company size to actual growth, and use it
   to predict.
4. Self-check: compare old predictions with what happened, and use those errors
   to set the 80% range of new predictions.

A prediction only ever uses results that were already known on its date.
"""
import math
import os

import numpy as np
import pandas as pd

YEARS = 5  # years of growth that are predicted, the same as in the DCF
REQUIRED_RETURN = 0.10
# After 5 years, about 30% of the gap between a P/E and the usual P/E was left. Measured on all
# past cases. Using only the cases known in each year from 2017 to 2021 gives 26% to 33%.
GAP_LEFT = 0.30
PAID_OUT = 0.02  # dividends and share buybacks a year, as a share of the price (an assumption)
COVERAGE = 0.80
LOWEST_GROWTH = -0.60  # a company that ends with a loss counts as falling this much a year
OTHER_RETURNS = (0.08, 0.09, 0.10, 0.11, 0.12)
GROUPS = ["Lowest", "Low", "Middle", "High", "Highest"]
MIN_COMPANIES = 100  # results needed before the line is fitted
MARKET = "SPY"  # a fund that follows the 500 largest US companies


def predict_later_pe(pe, usual_pe):
    """The P/E to expect after 5 years: closer to the usual P/E than today."""
    return usual_pe * (pe / usual_pe) ** GAP_LEFT


def calculate_needed_growth(pe, usual_pe, required_return=REQUIRED_RETURN, years=YEARS):
    """Yearly profit growth that would earn an investor the required return.

    The return comes from cash paid out and from a higher price, and price = profit x P/E.
    So if the P/E is expected to fall, profit must grow faster than the price.
    """
    price_growth = 1 + required_return - PAID_OUT
    return price_growth * (pe / predict_later_pe(pe, usual_pe)) ** (1 / years) - 1


def calculate_return(growth, needed, required_return=REQUIRED_RETURN):
    """Yearly return if profit grows by `growth`. Growing by `needed` earns the required return."""
    return (1 + growth) / (1 + needed) * (1 + required_return - PAID_OUT) - 1 + PAID_OUT


def get_actual_growth(income, later_income, years=YEARS):
    """Yearly profit growth. A later loss counts as LOWEST_GROWTH."""
    ratio = later_income.clip(lower=0) / income
    return (ratio ** (1 / years) - 1).clip(lower=LOWEST_GROWTH)


def load_history(path="data/peers.csv", required_return=REQUIRED_RETURN, years=YEARS):
    peers = pd.read_csv(path, dtype={"industry": str}, parse_dates=["date"])
    return build_history(peers, required_return, years)


def build_history(peers, required_return=REQUIRED_RETURN, years=YEARS):
    """One row per company per 30 June: needed growth, and actual growth once it is known."""
    rows = peers[peers["date"].dt.month == 6].copy()
    rows["year"] = rows["date"].dt.year
    later = rows[["ticker", "year", "net_income"]].rename(columns={"net_income": "later_income"})
    later["year"] -= years
    rows = rows[(rows["eps"] > 0) & (rows["net_income"] > 0) & (rows["price"] > 0)]
    rows = rows.merge(later, on=["ticker", "year"], how="left", validate="one_to_one")
    rows["pe"] = rows["price"] / rows["eps"]
    rows["usual_pe"] = rows.groupby("year")["pe"].transform("median")
    rows["needed"] = calculate_needed_growth(rows["pe"], rows["usual_pe"], required_return, years)
    rows["actual"] = get_actual_growth(rows["net_income"], rows["later_income"], years)
    rows["reached"] = (rows["actual"] >= rows["needed"]).astype(float).where(rows["actual"].notna())
    # Size compared with the other companies of that year: -0.5 is the smallest, 0.5 the largest
    rows["size"] = rows.groupby("year")["net_income"].rank(pct=True) - 0.5
    return rows[["year", "ticker", "industry", "net_income", "size", "pe", "usual_pe", "needed",
                 "actual", "reached"]].reset_index(drop=True)


def known_results(history, year, years=YEARS):
    """Only the rows whose actual growth was already known in `year`."""
    return history[(history["year"] <= year - years) & history["actual"].notna()]


def get_inputs(needed, size, limits):
    needed = np.log1p(np.clip(np.atleast_1d(needed), *limits))
    return np.column_stack([np.ones(len(needed)), needed, np.broadcast_to(size, len(needed))])


def fit_line(known):
    """Least squares from needed growth and size to actual growth, with growth as log(1 + growth).

    The line is then moved so that half of the companies are above it. Without this,
    a few very bad results would pull every prediction down.
    """
    limits = known["needed"].quantile([0.02, 0.98]).to_numpy()
    inputs = get_inputs(known["needed"], known["size"], limits)
    actual = np.log1p(known["actual"].to_numpy())
    weights = np.linalg.lstsq(inputs, actual, rcond=None)[0]
    weights[0] += np.median(actual - inputs @ weights)
    return {"weights": weights, "limits": limits}


def predict(line, needed, size):
    return np.expm1(get_inputs(needed, size, line["limits"]) @ line["weights"])


def predict_rows(line, rows):
    return predict(line, rows["needed"], rows["size"])


def get_errors(rows, predicted):
    """Actual compared with predicted growth. Below 0 means it grew less than predicted."""
    return (np.log1p(rows["actual"]) - np.log1p(predicted)).to_numpy()


def errors_of_hidden_years(known):
    """Errors when each year is predicted by a line that has not seen that year."""
    years = known["year"].unique()
    if len(years) < 2:
        return get_errors(known, predict_rows(fit_line(known), known))
    return np.concatenate([
        get_errors(rows, predict_rows(fit_line(known[known["year"] != year]), rows))
        for year, rows in known.groupby("year")])


def errors_of_old_predictions(history, year, years=YEARS):
    """Errors of the real predictions made in earlier years, if results are known by `year`."""
    known = known_results(history, year, years)
    errors = []
    for past_year, rows in known.groupby("year"):
        before = known_results(history, past_year, years)
        if len(before) >= MIN_COMPANIES:
            errors.append(get_errors(rows, predict_rows(fit_line(before), rows)))
    return np.concatenate(errors) if errors else np.array([])


def get_range(errors, coverage=COVERAGE):
    """The low and high error that leave out an equal share at each end."""
    share = (1 - coverage) / 2
    return np.quantile(errors, share), np.quantile(errors, 1 - share)


def get_tested_errors(history, year, years=YEARS, self_check=True):
    """The errors to expect from a new prediction, using only what was known in `year`."""
    known = known_results(history, year, years)
    if len(known) < MIN_COMPANIES:
        raise ValueError(f"Only {len(known)} results were known in {year}.")
    errors = errors_of_old_predictions(history, year, years) if self_check else np.array([])
    if len(errors) < MIN_COMPANIES:
        errors = errors_of_hidden_years(known)
    # Companies of one year share the same economy, so few years say little about the next one.
    # The errors are made larger when few years are known: 41% with 1 year, 5% with 10 years.
    return errors * math.sqrt(1 + 1 / known["year"].nunique())


def make_predictor(history, year, years=YEARS, self_check=True):
    """Return (line, low error, high error) using only what was known in `year`."""
    low, high = get_range(get_tested_errors(history, year, years, self_check))
    return fit_line(known_results(history, year, years)), low, high


def test_predictions(history, years=YEARS, self_check=True):
    """Predict every past year that can be tested. Returns one row per company per year."""
    tables = []
    for year in sorted(history["year"].unique()):
        rows = history[(history["year"] == year) & history["actual"].notna()]
        known = known_results(history, year, years)
        if rows.empty or len(known) < MIN_COMPANIES:
            continue
        line, low, high = make_predictor(history, year, years, self_check)
        predicted = predict_rows(line, rows)
        tables.append(rows.assign(
            same_for_all=known["actual"].median(), predicted=predicted,
            low=(1 + predicted) * np.exp(low) - 1, high=(1 + predicted) * np.exp(high) - 1))
    if not tables:
        raise ValueError("There are not enough years of data to test.")
    return pd.concat(tables, ignore_index=True)


def summarize_test(tested):
    """Typical error of each way to predict growth, and how often the range held, by year."""
    def summarize(rows):
        return pd.Series({
            "Companies": len(rows),
            "Trust the price": (rows["actual"] - rows["needed"]).abs().median(),
            "Same growth for everyone": (rows["actual"] - rows["same_for_all"]).abs().median(),
            "Learned correction": (rows["actual"] - rows["predicted"]).abs().median(),
            "Inside the 80% range": rows["actual"].between(rows["low"], rows["high"]).mean()})
    return tested.groupby("year")[
        ["actual", "needed", "same_for_all", "predicted", "low", "high"]].apply(summarize)


def add_groups(history):
    """Split the companies of each year into five groups by needed growth."""
    rank = history.groupby("year")["needed"].rank(pct=True, method="first")
    group = np.ceil(rank * len(GROUPS)).clip(1, len(GROUPS)).astype(int)
    return history.assign(group=pd.Categorical.from_codes(group - 1, GROUPS, ordered=True))


def summarize_groups(history):
    known = add_groups(history[history["actual"].notna()])
    return known.groupby("group", observed=True).agg(
        companies=("actual", "size"), needed=("needed", "median"),
        actual=("actual", "median"), reached=("reached", "mean"))


def add_returns(rows, prices, years=YEARS):
    """Add what each share, and the market, earned a year with dividends over the next years."""
    price = prices.set_index(["ticker", "year"])["price_with_dividends"]

    def get_return(tickers):
        before, after = (price.reindex(pd.MultiIndex.from_arrays([tickers, year])).to_numpy()
                         for year in (rows["year"], rows["year"] + years))
        return (after / before) ** (1 / years) - 1
    return rows.assign(earned=get_return(rows["ticker"]),
                       market=get_return(pd.Series(MARKET, rows.index)))


def summarize_returns(rows):
    """Did shares that needed more growth earn less? `rows` needs groups and returns."""
    rows = rows.dropna(subset=["earned", "market"])
    rows = rows.assign(beat=rows["earned"] > rows["market"])
    return rows.groupby("group", observed=True).agg(
        companies=("earned", "size"), earned=("earned", "median"), beat=("beat", "mean"))


def summarize_missing(companies, results, reached):
    """How much could the companies without a result change the share that reached the growth?

    `companies` is every profitable large company, `results` is how many have a result.
    Assumes the missing ones are spread equally over the five groups.
    """
    known = results / len(companies)
    actual = get_actual_growth(companies["net_income"], companies["later_income"])
    growth = actual.groupby(companies["status"]).median()
    return {
        "known": known, "none_reached": reached * known, "all_reached": reached * known + 1 - known,
        "growth_still_trades": growth["still trades"], "growth_stopped": growth["stopped trading"]}


def find_similar(history, needed, year):
    """The fifth of past cases whose needed growth was the closest."""
    known = known_results(history, year)
    return known.iloc[np.argsort((known["needed"] - needed).abs())[:len(known) // 5]]


def load_profits(path="data/peers.csv"):
    """Yearly profit of every company on each 30 June, by ticker and year."""
    peers = pd.read_csv(path, usecols=["date", "ticker", "net_income"], parse_dates=["date"])
    peers = peers[peers["date"].dt.month == 6]
    return peers.set_index(["ticker", peers["date"].dt.year.rename("year")])["net_income"]


def get_paths(similar, profits, needed, count=100, years=YEARS):
    """Real yearly profits of `count` similar cases, as a multiple of their first profit.

    The cases are spread evenly from the worst to the best result, so they show the same share
    of successes as all the similar cases.
    """
    ordered = similar.sort_values("actual", kind="stable")
    count = min(count, len(ordered))
    picked = ordered.iloc[((np.arange(count) + 0.5) * len(ordered) / count).astype(int)]
    rows = [{"case": case, "ticker": row.ticker, "start": row.year, "year": step,
             "multiple": profits.get((row.ticker, row.year + step), math.nan) / row.net_income,
             "reached": bool(row.actual >= needed)}
            for case, row in enumerate(picked.itertuples()) for step in range(years + 1)]
    return pd.DataFrame(rows).dropna(subset="multiple")


def check_company(history, pe, usual_pe, year, required_return=REQUIRED_RETURN, net_income=None):
    """Compare the growth one company needs with what happened to companies like it.

    `usual_pe` is the middle P/E of all companies today. `history` must be built with the same
    required_return. Without net_income (in US dollars), the company is treated as middle-sized.
    """
    if not pe > 0:
        return None
    needed = float(calculate_needed_growth(pe, usual_pe, required_return))
    line, low, high = make_predictor(history, year)
    newest = history.loc[history["year"] == history["year"].max(), "net_income"]
    size = 0.0 if net_income is None else float((newest <= net_income).mean()) - 0.5
    predicted = float(predict(line, needed, size)[0])
    similar = find_similar(history, needed, year)
    return {
        "needed": needed, "realistic": predicted, "later_pe": predict_later_pe(pe, usual_pe),
        "low": (1 + predicted) * math.exp(low) - 1, "high": (1 + predicted) * math.exp(high) - 1,
        "similar": len(similar), "similar_needed": float(similar["needed"].median()),
        "reached": float((similar["actual"] >= needed).mean())}


def load_report(path="reports/growth_check.csv"):
    """The saved past cases. The web page and the Power BI dashboard both read this file."""
    return pd.read_csv(path)


def summarize_report(rows):
    """The same numbers as the measures in the Power BI dashboard."""
    return {"cases": len(rows), "needed": rows["Needed growth"].median(),
            "actual": rows["Actual growth"].median(), "reached": rows["Reached"].mean(),
            "earned": rows["Earned"].median()}


def main():
    history = load_history()
    known = history[history["actual"].notna()]
    print(f"{len(known)} results for {known['ticker'].nunique()} companies, "
          f"prices from {known['year'].min()} to {known['year'].max()}")
    print(f"\nDid companies grow as fast as their price needed? ({REQUIRED_RETURN:.0%} return)")
    print(summarize_groups(history).round(3).to_string())
    print("\nShare that reached it, for other yearly returns:")
    print(pd.DataFrame({
        f"{rate:.0%}": summarize_groups(load_history(required_return=rate))["reached"]
        for rate in OTHER_RETURNS}).round(3).to_string())

    table = add_groups(known)
    table["earned"] = np.nan
    if os.path.exists("data/returns.csv") and os.path.exists("data/missing.csv"):
        table = add_returns(table, pd.read_csv("data/returns.csv"))
        print("\nDid shares that needed more growth earn less? (a year with dividends, for 5 years)")
        print(summarize_returns(table).round(3).to_string())
        top = table[table["group"] == GROUPS[-1]]
        by_result = top.groupby("reached")["earned"].median()
        print(f"In the highest group, shares earned {by_result[1]:.1%} a year if the growth "
              f"happened and {by_result[0]:.1%} if it did not.")
        missing = summarize_missing(
            pd.read_csv("data/missing.csv"), len(known), top["reached"].mean())
        print(f"\n{missing['known']:.0%} of the large profitable companies have a result. With the "
              f"missing ones, the highest group would have reached it between "
              f"{missing['none_reached']:.0%} and {missing['all_reached']:.0%} of the time.")
        print(f"Middle growth: {missing['growth_still_trades']:.1%} a year for companies that still "
              f"trade, {missing['growth_stopped']:.1%} for those that later stopped trading.")
    else:
        print("\nRun python research/build_checks.py to also test share returns and missing companies.")

    tested = test_predictions(history)
    by_year = summarize_test(tested)
    print("\nTypical error of each growth prediction, using only what was known at the time:")
    print(by_year.round(3).to_string())
    print("\nAverage:")
    print(by_year.drop(columns="Companies").mean().round(3).to_string())

    # With 5-year results, no prediction had been graded in time to help a later tested one.
    # 3-year results come back sooner, so they can show if the self-check helps the range.
    short = load_history(years=3)
    print("\nDoes the self-check help? (predictions over 3 years, share inside the 80% range)")
    print(pd.DataFrame({
        name: summarize_test(test_predictions(short, 3, use))["Inside the 80% range"]
        for name, use in (("Without", False), ("With", True))}).round(3).to_string())

    os.makedirs("reports", exist_ok=True)
    names = {"year": "Year", "ticker": "Ticker", "needed": "Needed growth", "actual": "Actual growth",
             "reached": "Reached", "group": "Group", "earned": "Earned"}
    table = table.rename(columns=names)[list(names.values())]
    table["Reached"] = table["Reached"].astype(int)
    table.round(4).to_csv("reports/growth_check.csv", index=False)
    methods = ["Trust the price", "Same growth for everyone", "Learned correction"]
    by_year.reset_index().melt(["year", "Inside the 80% range"], methods, "Method", "Typical error") \
        .rename(columns={"year": "Year"}).round(4).to_csv("reports/growth_test.csv", index=False)
    print("\nSaved to reports/growth_check.csv and reports/growth_test.csv")


if __name__ == "__main__":
    main()
