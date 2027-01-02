"""Estimate a fair P/E from similar companies, with a range that should hold 80% of the time.

The estimate follows Bhojraj and Lee (2002): a regression turns a company's growth,
profitability and risk into the P/E that companies like it have. The range follows the
conformal method of Lei et al. (2018), with a width that depends on the company. See docs/details.md for what was taken from each paper.
"""
import math

import numpy as np
import pandas as pd

COVERAGE = 0.80
FEATURES = ["industry_pe", "growth", "margin", "return_on_equity", "leverage",
            "research", "asset_turnover", "normal_profit"]
MIN_INDUSTRY_SIZE = 5
FOLDS = 10  # groups of companies hidden in turn to measure the errors
TRIM = 0.03  # ignore the most extreme 3% at each end when fitting
MAX_AGE_DAYS = 183  # warn if the peer data is older than this


def load_peers(path="data/peers.csv"):
    return add_features(pd.read_csv(path, dtype={"industry": str}, parse_dates=["date"]))


def add_features(rows):
    """Add the P/E and the inputs of the model. Keeps only companies the model can handle."""
    rows = rows.copy()
    rows["pe"] = rows["price"] / rows["eps"]
    rows["growth"] = rows["revenue"] / rows["previous_revenue"] - 1
    # A 3-year average, because one unusual year of profit distorts these and the P/E itself
    rows["margin"] = rows["average_net_income"] / rows["revenue"]
    rows["return_on_equity"] = rows["average_net_income"] / rows["equity"]
    # Above 1 means this year's profit is lower than usual, which makes the P/E look high
    rows["normal_profit"] = rows["average_net_income"] / rows["net_income"]
    # Companies with no debt or research often leave the line out, so missing means zero
    rows["leverage"] = rows["long_term_debt"].fillna(0) / rows["equity"]
    rows["research"] = rows["research"].fillna(0) / rows["revenue"]
    rows["asset_turnover"] = rows["revenue"] / rows["assets"]
    usable = ((rows["eps"] > 0) & (rows["net_income"] > 0) & (rows["equity"] > 0)
              & (rows["revenue"] > 0) & (rows["previous_revenue"] > 0) & (rows["assets"] > 0)
              & rows["average_net_income"].notna())
    return rows[usable].reset_index(drop=True)


def harmonic_mean(values):
    return len(values) / (1 / values).sum()


def get_industry_pe(rows, fit_rows):
    """Log of the harmonic mean P/E of each row's industry, or of all companies if it is small."""
    groups = fit_rows.groupby("industry")["pe"]
    industries = {name: math.log(harmonic_mean(values)) for name, values in groups
                  if len(values) >= MIN_INDUSTRY_SIZE}
    market = math.log(harmonic_mean(fit_rows["pe"]))
    return np.array([industries.get(industry, market) for industry in rows["industry"]])


def build_inputs(rows, fit_rows):
    inputs = rows.reindex(columns=FEATURES).astype(float)
    inputs["industry_pe"] = get_industry_pe(rows, fit_rows)
    return inputs


def build_matrix(model, rows):
    inputs = build_inputs(rows, model["fit_rows"])
    inputs = inputs.clip(model["limits"].iloc[0], model["limits"].iloc[1], axis=1)
    return np.column_stack([np.ones(len(inputs)), inputs])


def fit_model(fit_rows):
    """Fit log(P/E) with ordinary least squares, then fit how large the errors usually are."""
    low, high = fit_rows["pe"].quantile([TRIM, 1 - TRIM])
    typical = fit_rows[fit_rows["pe"].between(low, high)]
    limits = build_inputs(typical, typical).quantile([TRIM, 1 - TRIM])
    model = {"fit_rows": typical, "limits": limits}
    model["weights"] = np.linalg.lstsq(
        build_matrix(model, typical), np.log(typical["pe"]), rcond=None)[0]

    # Second regression: the size of the error, from the same inputs (Lei et al., Section 5.2)
    errors = np.abs(np.log(fit_rows["pe"]) - predict_log_pe(model, fit_rows))
    model["spread_weights"] = np.linalg.lstsq(build_matrix(model, fit_rows), errors, rcond=None)[0]
    model["smallest_spread"] = errors.mean() / 2  # so no range becomes unrealistically narrow
    return model


def predict_log_pe(model, rows):
    return build_matrix(model, rows) @ model["weights"]


def predict_spread(model, rows):
    """How large the error in log(P/E) usually is for companies like these."""
    return np.maximum(build_matrix(model, rows) @ model["spread_weights"], model["smallest_spread"])


def get_errors(model, rows):
    """Size of each error in log(P/E), compared with what is usual for such a company."""
    errors = np.abs(np.log(rows["pe"]) - predict_log_pe(model, rows))
    return (errors / predict_spread(model, rows)).to_numpy()


def fit_with_range(rows, coverage=COVERAGE, seed=0):
    """Return (model, limit). The model uses every company.

    The limit comes from hiding a tenth of the companies at a time. The range of a company
    is its estimate plus or minus limit * predict_spread, in log(P/E).
    """
    fold = np.random.default_rng(seed).permutation(len(rows)) % FOLDS
    errors = [get_errors(fit_model(rows[fold != number]), rows[fold == number])
              for number in range(FOLDS)]
    return fit_model(rows), get_error_limit(np.concatenate(errors), coverage)


def get_error_limit(errors, coverage=COVERAGE, weights=None):
    """How large an error to allow for, so that a new company is inside `coverage` of the time.

    With equal weights this is step k = ceil((n + 1) * coverage) of Lei et al., Algorithm 2.
    With weights it is the weighted quantile of Barber et al., where the new company
    has weight 1 and could have an error of any size.
    """
    order = np.argsort(errors)
    weights = np.ones(len(errors)) if weights is None else np.asarray(weights, dtype=float)
    share = np.cumsum(weights[order]) / (weights.sum() + 1)
    position = np.searchsorted(share, coverage - 1e-12)
    return errors[order][position] if position < len(errors) else math.inf


def estimate_pe(peers, company, today, coverage=COVERAGE):
    """Estimate the P/E of `company`, a one-row table from add_features.

    Returns None if the model cannot handle the company, for example if it makes a loss.
    """
    if company.empty or company[["growth", "margin"]].isna().any(axis=None):
        return None
    peers = peers[peers["ticker"] != company["ticker"].iloc[0]]  # never compare it with itself
    newest = peers["date"].max()
    current = peers[peers["date"] == newest]
    model, limit = fit_with_range(current, coverage)

    prediction = predict_log_pe(model, company)[0]
    width = limit * predict_spread(model, company)[0]
    distance = np.abs(predict_log_pe(model, current) - prediction)
    closest = current.iloc[np.argsort(distance)[:5]]
    return {
        "estimate": math.exp(prediction),
        "low": math.exp(prediction - width),
        "high": math.exp(prediction + width),
        "closest": list(zip(closest["ticker"], closest["pe"])),
        "companies": len(current),
        "date": newest,
        "is_old": (pd.Timestamp(today) - newest).days > MAX_AGE_DAYS,
    }
