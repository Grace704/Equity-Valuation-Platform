"""Web page for the growth check. It uses the same calculations as main.py.

Run from the main project folder:
    python -m streamlit run src/app.py
"""
import math
import re

import altair as alt
import pandas as pd
import streamlit as st

import growth_check
import main
import monte_carlo
import valuation

BLUE, ORANGE = "#257de0", "#f47230"
GRAY, GRID = "#666666", "#e6e6e6"


@st.cache_data(ttl=3600, show_spinner="Downloading from Yahoo Finance...")
def load_company(ticker):
    return main.load_company(ticker)


@st.cache_data(ttl=3600, show_spinner="Comparing with similar companies...")
def get_comparison(ticker, _company):
    """None if the company can't be compared."""
    try:
        return main.get_comparison(_company)
    except FileNotFoundError:
        return None


@st.cache_data(ttl=3600)
def summarize_past():
    return growth_check.summarize_groups(growth_check.load_history()).reset_index()


def percent_axis(title):
    return alt.Axis(title=title, format=".0%", gridColor=GRID, domain=False, ticks=False,
                    tickCount=7)


def draw_growth(check):
    """Needed and realistic growth on one line, with the 80% range behind them."""
    points = pd.DataFrame({
        "name": ["Realistic", "Needed by the price"],
        "growth": [check["realistic"], check["needed"]],
        "side": ["bottom", "top"]})
    middle = alt.value(45)  # leaves room for a label above and below the dots
    band = alt.Chart(pd.DataFrame([{"low": check["low"], "high": check["high"]}])).mark_bar(
        color=BLUE, opacity=0.15, height=24, cornerRadius=4).encode(
        x=alt.X("low:Q", axis=percent_axis("Profit growth a year, for 5 years")), x2="high:Q", y=middle,
        tooltip=[alt.Tooltip("low:Q", format=".1%", title="Range from"),
                 alt.Tooltip("high:Q", format=".1%", title="Range to")])
    base = alt.Chart(points).encode(x="growth:Q", y=middle)
    dots = base.mark_circle(size=200, opacity=1, stroke="white", strokeWidth=2).encode(
        color=alt.Color("name:N", scale=alt.Scale(
            domain=list(points["name"]), range=[BLUE, ORANGE]),
            legend=alt.Legend(title=None, orient="top")),
        tooltip=[alt.Tooltip("name:N", title="Growth"), alt.Tooltip("growth:Q", format=".1%", title="A year")])
    # One label above and one below, so they cannot overlap
    labels = [base.transform_filter(alt.datum.side == side).mark_text(
        dy=dy, fontSize=14, color="#191919").encode(text=alt.Text("growth:Q", format=".1%"))
        for side, dy in (("top", -24), ("bottom", 26))]
    return alt.layer(band, dots, *labels).properties(height=215)


def draw_past(groups):
    base = alt.Chart(groups).encode(
        x=alt.X("reached:Q", axis=percent_axis("Companies that reached the growth they needed"),
                scale=alt.Scale(domain=[0, 0.7])),
        y=alt.Y("group:N", sort=growth_check.GROUPS,
                axis=alt.Axis(title="Growth the price needed", domain=False, ticks=False)),
        tooltip=[alt.Tooltip("group:N", title="Growth needed"),
                 alt.Tooltip("reached:Q", format=".0%", title="Reached it"),
                 alt.Tooltip("needed:Q", format=".1%", title="Middle growth needed"),
                 alt.Tooltip("actual:Q", format=".1%", title="Middle real growth"),
                 alt.Tooltip("companies:Q", format=",", title="Cases")])
    bars = base.mark_bar(color=BLUE, size=22, cornerRadiusEnd=4)
    labels = base.mark_text(align="left", dx=6, fontSize=14, color="#191919").encode(
        text=alt.Text("reached:Q", format=".0%"))
    return (bars + labels).properties(height=220)


def show_growth_check(company, required_return):
    """Returns the realistic growth, or None."""
    st.subheader("Growth check")
    try:
        check = main.get_growth_check(company, required_return)
    except FileNotFoundError:
        st.warning("The past data is missing. Run `python src/build_peers.py` to create it.")
        return None
    if check is None:
        st.info("This check needs a company that makes a profit.")
        return None
    needed, reached, realistic = st.columns(3)
    needed.metric("Growth the price needs", f"{check['needed']:.1%}")
    reached.metric("Similar cases that grew that fast", f"{check['reached']:.0%}")
    realistic.metric("Realistic growth", f"{check['realistic']:.1%}")
    st.altair_chart(draw_growth(check))
    st.caption(
        f"Growth is per year, for 5 years. The price needs this growth to earn you "
        f"{required_return:.1%} a year. The shaded range held about 80% of past results. "
        f"Similar cases: {check['similar']} from the past. Companies that stopped trading are missing "
        "from the data, so the realistic number is probably a little too high.")
    return check["realistic"]


def ask_inputs(ticker, company, method, realistic):
    """Show only the inputs this method needs."""
    if method == valuation.DCF:
        growth = st.number_input(
            "Yearly growth for the next 5 years, in %", -50.0, 100.0,
            min(max(5.0 if realistic is None else realistic * 100, -50.0), 100.0), 0.5, format="%.1f",
            help="Starts at the realistic growth from the check above.")
        return {"growth_rate": growth / 100}
    if method == valuation.AVERAGE:
        comparison = get_comparison(ticker, company)
        left, right = st.columns(2)
        return {
            "fair_pe": left.number_input(
                "Fair P/E", 0.1, None, comparison["estimate"] if comparison else 15.0, 0.5, format="%.1f",
                help="Starts at the estimate from similar companies, or 15 if there is none."),
            "fair_pb": right.number_input(
                "Fair P/B", 0.1, None, 1.5, 0.1, format="%.1f",
                help="1.5 is only an example. Choose your own.")}
    return {}


def show_estimate(ticker, company, currency, required_return, realistic):
    """Returns the inputs that were used."""
    st.subheader("Estimated value")
    method, reason = main.choose_method(company)
    if method == valuation.NO_ESTIMATE:
        st.info(f"There is no estimate, because {reason}.")
        return {}
    st.write(f"Method: **{method}**, because {reason}.")
    inputs = ask_inputs(ticker, company, method, realistic)
    results = main.calculate_estimate(company, required_return, **inputs)
    value, price = results["Estimated Value"], company.current_price
    left, middle, right = st.columns(3)
    left.metric(f"Estimated value ({currency})", "None" if math.isnan(value) else f"{value:,.2f}")
    middle.metric(f"Current price ({currency})", f"{price:,.2f}")
    if not math.isnan(value):
        gap = price / value - 1
        right.metric("Price compared with the estimate",
                     f"{abs(gap):.0%} {'above' if gap > 0 else 'below'}")
    if "Low" in results:
        st.write(f"With slightly different inputs, the estimate goes from {results['Low']:,.2f} "
                 f"to {results['High']:,.2f}.")
    if results["Warning"] != "None":
        st.warning(results["Warning"])
    st.caption("The estimate depends on your inputs and is not a prediction. In a test on 2010-2025 "
               "data, estimates like this did not reliably show which shares would do better.")
    return inputs


def show_details(ticker, company, required_return, growth_rate=None, **_):
    st.markdown("**Ratios**")
    numbers = {**main.calculate_ratios(company), **main.calculate_price_statistics(company.price)}
    st.dataframe(pd.DataFrame({"Name": numbers.keys(), "Value": numbers.values()}),
                 hide_index=True, column_config={"Value": st.column_config.NumberColumn(format="%.4f")})

    st.markdown("**P/E compared with similar companies**")
    comparison = get_comparison(ticker, company)
    if comparison is None:
        st.write("Not available. It needs the company data, a profit and positive equity.")
    else:
        st.write(f"Similar companies suggest a P/E of {comparison['estimate']:.1f}. The 80% range is "
                 f"{comparison['low']:.1f} to {comparison['high']:.1f}, or a price of "
                 f"{comparison['low_price']:,.2f} to {comparison['high_price']:,.2f}.")
        st.write("Closest: " + ", ".join(
            f"{ticker} (P/E {pe:.1f})" for ticker, pe in comparison["closest"]))
        if comparison["is_old"]:
            st.warning("This data is more than 6 months old. Run `python src/build_peers.py`.")

    if growth_rate is not None:
        st.markdown("**Monte Carlo simulation**")
        values = monte_carlo.simulate_dcf(
            *main.get_cash_flows(company), growth_rate, required_return)
        low, middle, high, _ = monte_carlo.summarize_simulation(
            values, company.current_price).values()
        st.write(f"In {len(values):,} runs with varied inputs, the middle value was {middle:,.2f}, "
                 f"and 80% of results were between {low:,.2f} and {high:,.2f}.")

    for name, statement in [("Income statement", company.income), ("Balance sheet", company.balance),
                            ("Cash flow statement", company.cashflow)]:
        st.markdown(f"**{name}**")
        st.dataframe(statement.rename(columns=lambda date: str(date.date())))


def show_past():
    st.subheader("How often did companies reach the growth they needed?")
    try:
        groups = summarize_past()
    except FileNotFoundError:
        st.warning("The past data is missing. Run `python src/build_peers.py` to create it.")
        return
    st.altair_chart(draw_past(groups))
    st.caption(
        f"{groups['companies'].sum():,} past cases of US companies, assuming a 10% yearly return, split "
        "into five groups by the growth their price needed. Companies that later stopped trading are "
        "missing. Counting them, the highest group could be anywhere from 15% to 40%.")


def show_company(ticker, required_return):
    if not re.fullmatch(r"[A-Z0-9][A-Z0-9.\-]{0,14}", ticker):
        st.error("Enter a ticker symbol, such as AAPL.")
        return
    try:
        company = load_company(ticker)
    except ValueError as error:
        st.error(str(error))
        return
    except Exception as error:  # no internet, or Yahoo refused the download
        st.error(f"Could not download {ticker} from Yahoo Finance ({type(error).__name__}). "
                 "Try again in a few minutes.")
        return
    currency = company.currency  # load_company checks that the price uses it too
    st.header(f"{ticker}: {company.current_price:,.2f} {currency}")
    st.caption(f"Uses the {company.latest_period}.")
    realistic = show_growth_check(company, required_return)
    inputs = show_estimate(ticker, company, currency, required_return, realistic)
    # A switch, not a fold-out section, so the slower parts only run when they are wanted
    if st.toggle("Show details: ratios, similar companies, simulation and statements"):
        show_details(ticker, company, required_return, **inputs)


def run():
    st.set_page_config(page_title="Is the growth realistic?", page_icon=":material/trending_up:")
    st.title("Is the growth behind this stock's price realistic?")
    st.write("Investors often pay for growth that never happens. Enter a stock to see how much its "
             "profit must grow, and how often similar companies managed it.")
    with st.form("company"):
        left, right = st.columns(2)
        ticker = left.text_input("Ticker symbol", placeholder="AAPL")
        # The DCF assumes 3% growth forever and also tries a return 1 point lower
        required = right.number_input("Yearly return you want, in %", 4.5, 50.0, 10.0, 0.5, format="%.1f")
        if st.form_submit_button("Check this stock", type="primary"):
            st.session_state["request"] = ticker.strip().upper(), required / 100
    if "request" in st.session_state:
        show_company(*st.session_state["request"])
    show_past()
    st.caption("A learning project, not investment advice.")


run()
