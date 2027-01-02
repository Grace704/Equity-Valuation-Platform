"""Web page for the growth check. It uses the same calculations as main.py.

Run from the main project folder:
    python -m streamlit run src/app.py
"""
import math
import os
import re

import altair as alt
import pandas as pd
import streamlit as st

import growth_check
import main
import monte_carlo
import ratios
import valuation

# Orange is always what the price needs. Blue is always what usually happens.
BLUE, ORANGE = "#257de0", "#f47230"
INK, GRID = "#16202e", "#e3e8ee"
EXAMPLES = ["AAPL", "KO", "JPM", "NVDA"]
DASHBOARD = os.path.abspath("dashboard/backtest_dashboard.pbip")
RULE_COLORS = {"Buy and hold": "#257de0", "SMA 50/200": "#00b894", "RSI 30/70": "#6a4ce2"}

STYLE = """<style>
.stApp {background: #eaeff4;}
[data-testid="stHeader"] {background: transparent;}
.block-container {max-width: 1120px; padding-top: 0; padding-bottom: 3rem;}

/* The dark top, stretched to the edges of the window */
.st-key-top {background: #14233b; padding: 3.25rem 0 2.25rem; margin-bottom: 1rem;
             box-shadow: 0 0 0 100vmax #14233b; clip-path: inset(0 -100vmax);}
.st-key-top p, .st-key-top label {color: #d3dcea;}
.top-title {font-size: clamp(2rem, 4.6vw, 3.3rem); line-height: 1.12; font-weight: 700;
            letter-spacing: -.025em; color: #fff; margin: 0; padding: 0; max-width: 17em; text-wrap: balance;}
.top-text {font-size: 1.1rem; line-height: 1.5; color: #d3dcea; max-width: 38em; margin-top: .9rem;}
.st-key-examples button {background: transparent; color: #fff; border-color: #51627f;}
.st-key-examples button:hover, .st-key-examples button:focus-visible {border-color: #fff; color: #fff;}

/* White panels */
.st-key-answer, .st-key-value, .st-key-past, .st-key-guess {
    background: #fff; border-radius: 14px; padding: clamp(1.1rem, 3vw, 2.25rem);}
.st-key-value h3, .st-key-past h3 {padding-top: 0; text-wrap: balance;}
.stApp [data-testid="stCaptionContainer"], .stApp [data-testid="stCaptionContainer"] p {
    color: #55606e; opacity: 1;}
.st-key-guess {background: #f1f5f9; padding: 1.1rem 1.4rem 2.1rem;}
.result {font-size: 1.25rem; line-height: 1.45;}
.company {font-size: 1.05rem; color: #55606e; margin-bottom: .75rem;}
.company b {color: #16202e; font-size: 1.35rem; margin-right: .35rem;}
.facts {display: grid; grid-template-columns: repeat(auto-fit, minmax(8.5rem, 1fr)); gap: 1rem 1.5rem;
        border-block: 1px solid #dbe2ea; padding: 1rem 0; margin: .25rem 0 1.5rem;}
.facts div {color: #55606e; font-size: .95rem; line-height: 1.35;}
.facts b {display: block; color: #16202e; font-size: 1.6rem; letter-spacing: -.02em;}
.answer {font-size: clamp(1.6rem, 3.3vw, 2.35rem); line-height: 1.32; font-weight: 600;
         letter-spacing: -.02em; margin: 0 0 1rem; text-wrap: balance;}
.price, .usual {white-space: nowrap; text-decoration: underline; text-decoration-thickness: .13em;
                text-underline-offset: .16em; text-decoration-skip-ink: none;}
.price {text-decoration-color: #f47230;}
.usual {text-decoration-color: #257de0;}
.top-title .usual {text-decoration-color: #4b9bf5;}
.dots {display: grid; grid-template-columns: repeat(10, 1fr); gap: 7px; max-width: 260px;
       margin-bottom: 2rem;}
.dots i {aspect-ratio: 1; border-radius: 50%; background: #dbe2ea;}
.dots i.on {background: #257de0;}
.count {font-size: 1.05rem; line-height: 1.4; margin: 0 0 1rem; max-width: 260px;}
.count b {display: block; font-size: 2.35rem; line-height: 1.2; letter-spacing: -.02em;}
[data-testid="stMetricValue"] {font-weight: 600; letter-spacing: -.02em;}
</style>"""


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


@st.cache_data(ttl=60)
def load_report():
    return growth_check.load_report()


@st.cache_data(ttl=60)
def load_trading_rules():
    return pd.read_csv("reports/backtest.csv")


def write_html(text):
    st.markdown(text, unsafe_allow_html=True)


def draw_line(usual, price, low=None, high=None, number_format=",.2f", title=""):
    """Two dots on one line, with a range behind them. `usual` and `price` are (name, value)."""
    points = pd.DataFrame([{"name": name, "value": value} for name, value in (usual, price)])
    # Start at zero, so a small gap does not look large
    top = 1.15 * max(value for value in (usual[1], price[1], high) if value is not None)
    x = {"axis": alt.Axis(title=title, format=number_format.replace(".1", ".0").replace(".2", ".0"),
                          gridColor=GRID, domain=False, ticks=False, tickCount=6),
         "scale": alt.Scale(domain=[0, top], nice=False)}
    middle = alt.value(48)
    base = alt.Chart(points).encode(
        x=alt.X("value:Q", **x), y=middle,
        tooltip=[alt.Tooltip("name:N", title="What"),
                 alt.Tooltip("value:Q", format=number_format, title="Value")])
    layers = []
    if low is not None:
        layers.append(alt.Chart(pd.DataFrame([{"low": low, "high": high}])).mark_bar(
            color=BLUE, opacity=0.16, height=24, cornerRadius=4).encode(
            x=alt.X("low:Q", **x), x2="high:Q", y=middle,
            tooltip=[alt.Tooltip("low:Q", format=number_format, title="Range from"),
                     alt.Tooltip("high:Q", format=number_format, title="Range to")]))
    # One label above and one below, so they cannot overlap
    for (name, value), color, dy in ((usual, BLUE, 28), (price, ORANGE, -26)):
        one = base.transform_filter(alt.datum.name == name)
        layers.append(one.mark_circle(size=230, opacity=1, color=color, stroke="white", strokeWidth=2))
        # Keep the labels of dots near the ends inside the chart
        align, dx = "center", 0
        if value < 0.15 * top:
            align, dx = "left", -8
        elif value > 0.75 * top:
            align, dx = "right", 8
        layers.append(one.transform_calculate(
            label=f"datum.name + '  ' + format(datum.value, '{number_format}')").mark_text(
            align=align, dx=dx, dy=dy, fontSize=15, fontWeight=600, color=INK).encode(text="label:N"))
    return alt.layer(*layers).properties(height=185)


def draw_paths(paths, needed, realistic, years=growth_check.YEARS):
    """Many possible or real profits, with the needed and realistic growth on top."""
    needed_end, realistic_end = (1 + needed) ** years, (1 + realistic) ** years
    top = max(1.35 * needed_end, 1.35 * realistic_end, 3)
    is_close = abs(needed_end - realistic_end) < 0.15 * top  # then move the two names apart
    bottom = -0.5 if paths["multiple"].min() < 0 else 0  # real companies can make a loss
    # Room on the right for the names of the two lines
    x = alt.X("year:Q", scale=alt.Scale(domain=[0, years * 1.38], nice=False), axis=alt.Axis(
        title=None, values=list(range(years + 1)), grid=False, domain=False, ticks=False,
        labelExpr="datum.value == 0 ? 'Start' : 'Year ' + datum.value"))
    y = alt.Y("multiple:Q", scale=alt.Scale(domain=[bottom, top], nice=False), axis=alt.Axis(
        title="Profit, compared with the start", labelExpr="datum.label + 'x'", format="~g",
        gridColor=GRID, domain=False, ticks=False, tickCount=5))
    cases = alt.Chart(paths).mark_line(color=BLUE, strokeWidth=1.3, clip=True).encode(
        x=x, y=y, detail="case:N",
        opacity=alt.condition("datum.reached", alt.value(0.7), alt.value(0.17)),
        tooltip=[*([alt.Tooltip("ticker:N", title="Company"),
                    alt.Tooltip("start:Q", title="From June", format="d")] if "ticker" in paths else []),
                 alt.Tooltip("multiple:Q", title="Times its first profit", format=".1f")])
    layers = [cases]
    for name, growth, end, color, is_upper in (
            ("Realistic", realistic, realistic_end, BLUE, realistic > needed),
            ("Needed", needed, needed_end, ORANGE, realistic <= needed)):
        line = alt.Chart(pd.DataFrame({
            "year": range(years + 1), "multiple": [(1 + growth) ** year for year in range(years + 1)]}))
        # A white edge keeps the line readable on top of the others
        layers += [line.mark_line(color="white", strokeWidth=7).encode(x=x, y=y),
                   line.mark_line(color=color, strokeWidth=3.5).encode(x=x, y=y)]
        label = alt.Chart(pd.DataFrame([{"year": years, "multiple": end, "label": f"{name}|{end:.{1 if end >= 1.5 else 2}f}x"}]))
        layers.append(label.mark_text(
            align="left", dx=8, dy=-6 if not is_close else -28 if is_upper else 10, baseline="middle", lineBreak="|", fontSize=14,
            fontWeight=600, color=INK).encode(x=x, y=y, text="label:N"))
    return alt.layer(*layers).properties(height=330)


def draw_past(groups, chosen):
    """One bar for each group. The chosen group is darker; all are dark if none is chosen."""
    groups = groups.assign(on=(groups["group"] == chosen) | (chosen == "All"))
    base = alt.Chart(groups).encode(
        x=alt.X("reached:Q", axis=None, scale=alt.Scale(domain=[0, 1.25 * groups["reached"].max()])),
        y=alt.Y("group:N", sort=growth_check.GROUPS, axis=alt.Axis(
            title=None, domain=False, ticks=False, labelFontSize=15, labelColor=INK, labelPadding=10)),
        tooltip=[alt.Tooltip("group:N", title="Growth needed"),
                 alt.Tooltip("reached:Q", format=".0%", title="Reached it"),
                 alt.Tooltip("needed:Q", format=".1%", title="Middle growth needed"),
                 alt.Tooltip("actual:Q", format=".1%", title="Middle real growth"),
                 alt.Tooltip("earned:Q", format=".1%", title="Shares earned a year"),
                 alt.Tooltip("cases:Q", format=",", title="Cases")])
    bars = base.mark_bar(color=BLUE, size=22, cornerRadiusEnd=4).encode(
        opacity=alt.condition("datum.on", alt.value(1), alt.value(0.25)))
    labels = base.mark_text(align="left", dx=8, fontSize=15, fontWeight=600, color=INK).encode(
        text=alt.Text("reached:Q", format=".0%"))
    return (bars + labels).properties(height=330)


def draw_cases(rows, ticker):
    """Every past case: the growth its price needed, and the growth that really happened."""
    rows = rows.assign(Result=rows["Reached"].map({1: "Reached it", 0: "Missed it"}))
    # The few cases outside these limits are not drawn
    x = alt.X("Needed growth:Q", scale=alt.Scale(domain=[-0.15, 0.45], nice=False), axis=alt.Axis(
        title="Growth the price needed, a year", format=".0%", gridColor=GRID, domain=False, ticks=False))
    y = alt.Y("Actual growth:Q", scale=alt.Scale(domain=[-0.65, 0.8], nice=False), axis=alt.Axis(
        title="Growth that really happened, a year", format=".0%", gridColor=GRID, domain=False,
        ticks=False))
    tooltip = [alt.Tooltip("Ticker:N", title="Company"), alt.Tooltip("Year:Q", title="Price in June", format="d"),
               alt.Tooltip("Needed growth:Q", format=".1%"), alt.Tooltip("Actual growth:Q", format=".1%"),
               alt.Tooltip("Earned:Q", title="Shares earned a year", format=".1%")]
    dots = alt.Chart(rows).mark_circle(size=45, clip=True).encode(
        x=x, y=y, tooltip=tooltip, opacity=alt.value(0.18 if ticker else 0.45),
        color=alt.Color("Result:N", scale=alt.Scale(
            domain=["Reached it", "Missed it"], range=[BLUE, "#8a97a8"]),
            legend=alt.Legend(title=None, orient="top", symbolOpacity=1)))
    line = alt.Chart(pd.DataFrame({"Needed growth": [-0.15, 0.45], "Actual growth": [-0.15, 0.45]})).mark_line(
        color=ORANGE, strokeWidth=2.5).encode(x=x, y=y)
    layers = [dots, line]
    if ticker:
        layers.append(alt.Chart(rows[rows["Ticker"] == ticker]).mark_circle(
            size=130, opacity=1, color=INK, stroke="white", strokeWidth=2, clip=True).encode(
                x=x, y=y, tooltip=tooltip))
    return alt.layer(*layers).properties(height=360)


def draw_rules(rows, measure, number_format):
    strategies = list(RULE_COLORS)
    return alt.Chart(rows).mark_bar(cornerRadiusEnd=4).encode(
        x=alt.X("Ticker:N", sort=None, axis=alt.Axis(
            title=None, labelAngle=0, domain=False, ticks=False, labelFontSize=14, labelColor=INK)),
        xOffset=alt.XOffset("Strategy:N", sort=strategies, scale=alt.Scale(paddingInner=0.12)),
        y=alt.Y(f"{measure}:Q", axis=alt.Axis(
            title=None, format=number_format, gridColor=GRID, domain=False, ticks=False)),
        color=alt.Color("Strategy:N", sort=strategies, scale=alt.Scale(
            domain=strategies, range=list(RULE_COLORS.values())),
            legend=alt.Legend(title=None, orient="top")),
        tooltip=["Ticker:N", "Strategy:N", alt.Tooltip(f"{measure}:Q", format=number_format),
                 alt.Tooltip("Trades:Q", format=".0f"),
                 alt.Tooltip("Time invested:Q", format=".0%", title="Time in the market")],
    ).properties(height=340)


def draw_dots(reached, text):
    """100 dots, with one coloured for each case in 100 that grew fast enough."""
    count = round(reached * 100)
    dots = "".join(f'<i class="{"on" if number < count else ""}"></i>' for number in range(100))
    return (f'<div class="count"><b>{count} of 100</b>{text}</div>'
            f'<div class="dots" role="img" aria-label="{count} of 100 dots are coloured">{dots}</div>')


def show_pe(company):
    """Today's P/E next to the usual ones, because the growth check starts from it."""
    income, balance = company.latest_income, company.latest_balance
    pe = ratios.calculate_price_to_earnings_ratio(company.price, income, balance)
    eps = ratios.calculate_earnings_per_share(income, balance)
    meaning = ""
    facts = [("P/E today", "None" if math.isnan(pe) else f"{pe:.1f}")]
    note = "P/E is the price divided by one year of profit per share. "
    if math.isnan(pe):
        note += "Without a profit, there is no P/E. "
    try:
        typical = main.get_typical_pe(company)
    except FileNotFoundError:
        pass
    else:
        if typical["industry"] is not None:
            facts.append(("Middle P/E in its industry", f"{typical['industry']:.1f}"))
            note += (f"Its industry is a broad group of {typical['industry_companies']} other "
                     "US companies. ")
        facts.append(("Middle P/E of all companies", f"{typical['all']:.1f}"))
        note += f"The middle P/Es are from {typical['date'].date()}. "
        if not math.isnan(pe):
            meaning = main.describe_pe(pe, typical["all"])
    facts.append((f"Profit per share ({company.currency})",
                  "Unknown" if math.isnan(eps) else f"{eps:,.2f}"))
    for row, text in ((facts, meaning), (main.get_key_ratios(company).items(), "")):
        write_html('<div class="facts">' + "".join(
            f"<div><b>{value}</b>{name}</div>" for name, value in row) + "</div>")
        if text:
            st.markdown(text)
    return note + "The second row uses the last full year."


def describe_growth(check):
    needed, realistic = check["needed"], check["realistic"]
    start = "The price needs profit to grow" if needed >= 0 else "The price still works if profit shrinks"
    usual = f"{abs(realistic):.1%} {'growth' if realistic >= 0 else 'shrinking'}"
    return (f'{start} <span class="price">{abs(needed):.1%} a year</span> for 5 years. '
            f'Realistic is about <span class="usual">{usual}</span>.')


@st.fragment  # moving the slider only redraws this part
def show_guess(ticker, check, growth, required_return):
    """Turn the user's own growth guess into a yearly return."""
    with st.container(key="guess"):
        start = min(max(round(check["realistic"] * 200) / 2, -20.0), 60.0)
        guess = st.slider(f"Try your own guess: how fast will {ticker}'s profit grow a year?",
                          -20.0, 60.0, start, 0.5, format="%.1f%%", key=f"guess {ticker}") / 100
        earned = growth_check.calculate_return(guess, check["needed"], required_return)
        place = "more" if earned > required_return else "less"
        write_html(
            f'<div class="result">You would earn about <b>{earned:.1%} a year</b>, {place} than the '
            f'{required_return:.1%} you want. {(growth >= guess).mean() * 100:.0f} of 100 possible '
            'situations grow at least this fast.</div>')


def show_growth_check(ticker, company, required_return):
    """Returns the realistic growth, or None."""
    try:
        check = main.get_growth_check(company, required_return)
    except FileNotFoundError:
        st.warning("The past data is missing. Run `python research/build_peers.py` to create it.")
        return None
    if check is None:
        st.info("This check needs a company that makes a profit.")
        return None
    write_html(f'<div class="answer">{describe_growth(check)}</div>')
    simulated, past = f"{ticker} in many situations", "Similar companies in the past"
    view = st.segmented_control("Show", [simulated, past], default=simulated, required=True,
                                label_visibility="collapsed")
    left, right = st.columns([2.4, 1], gap="large")
    growth, summary = main.simulate_growth(check, required_return)
    if view == past:
        paths = main.get_growth_paths(check["needed"], required_return)
        dots = draw_dots(check["reached"], "similar companies in the past grew at least that fast")
        note = ("Each thin line is the real profit of a past company whose price needed similar growth. "
                f"They are 100 of {check['similar']} cases, spread evenly from worst to best.")
    else:
        paths = monte_carlo.draw_growth_paths(growth, check["needed"])
        dots = draw_dots(summary["reached"], f"possible situations for {ticker} grow at least that fast")
        note = (f"A Monte Carlo simulation of {ticker}. Each thin line is one possible situation: the "
                "realistic growth plus an error this tool really made in the past. The ups and downs in "
                f"between are random. The chart shows 100 of {len(growth):,}, spread evenly from worst "
                "to best.")
    with left:
        st.altair_chart(draw_paths(paths, check["needed"], check["realistic"]))
        if view != past:
            write_html(
                f'<div class="facts"><div><b>{summary["average"]:.1%}</b>Average growth a year '
                f'(sample mean)</div><div><b>{summary["middle"]:.1%}</b>Middle growth a year</div></div>')
            if summary["average"] < summary["middle"]:
                note += (" The average is lower than the middle, because a few very bad situations "
                         "pull it down.")
    with right:
        write_html(dots)
    show_guess(ticker, check, growth, required_return)
    st.caption(f"{note} The darker lines reach the growth needed, and some lines leave the chart. "
               "This is not a prediction.")
    st.caption(
        f"The needed growth would earn you {required_return:.1%} a year. It expects a P/E of about "
        f"{check['later_pe']:.0f} after 5 years, because in the past most of the gap to the usual P/E "
        f"closed, and {growth_check.PAID_OUT:.0%} a year from dividends and share buybacks. "
        "The realistic growth has a wide "
        f"range: {check['low']:.1%} to {check['high']:.1%} a year, which held about 80% of past results. "
        "It is probably a little too high, because companies that stopped trading are missing.")
    return check["realistic"]


def ask_inputs(ticker, company, method, realistic):
    """Show only the inputs this method needs."""
    if method == valuation.DCF:
        growth = st.number_input(
            "Yearly growth for 5 years, in %", -50.0, 100.0,
            min(max(5.0 if realistic is None else realistic * 100, -50.0), 100.0), 0.5, format="%.1f",
            help="Starts at the realistic growth from the check above.")
        return {"growth_rate": growth / 100}
    if method == valuation.AVERAGE:
        comparison = get_comparison(ticker, company)
        return {
            "fair_pe": st.number_input(
                "Fair P/E", 0.1, None, comparison["estimate"] if comparison else 15.0, 0.5, format="%.1f",
                help="Starts at the estimate from similar companies, or 15 if there is none."),
            "fair_pb": st.number_input(
                "Fair P/B", 0.1, None, 1.5, 0.1, format="%.1f",
                help="1.5 is only an example. Choose your own.")}
    return {}


def show_estimate(ticker, company, currency, required_return, realistic):
    """Returns the inputs that were used."""
    st.subheader("What could one share be worth?")
    method, reason = main.choose_method(company)
    if method == valuation.NO_ESTIMATE:
        st.info(f"There is no estimate, because {reason}.")
        return {}
    left, right = st.columns([1, 2.4], gap="large")
    with left:
        inputs = ask_inputs(ticker, company, method, realistic)
        results = main.calculate_estimate(company, required_return, **inputs)
        value, price = results["Estimated Value"], company.current_price
        st.metric(f"Estimated value ({currency})", "None" if math.isnan(value) else f"{value:,.2f}")
    with right:
        if not math.isnan(value):
            gap = price / value - 1
            st.markdown(f"**Today's price is {abs(gap):.0%} {'above' if gap > 0 else 'below'} "
                        "the estimate.**")
            st.altair_chart(draw_line(
                ("Estimate", value), ("Price today", price), results.get("Low"), results.get("High"),
                number_format=",.2f", title=f"Value of one share ({currency})"))
    if results["Warning"] != "None":
        st.warning(results["Warning"])
    st.caption(f"Method: {method}, because {reason}. "
               "The estimate depends on your inputs and is not a prediction. In a test on 2010-2025 "
               "data, estimates like this did not reliably show which shares would do better.")
    return inputs


def format_number(name, value):
    is_percent = any(word in name for word in ("Margin", "Return", "Growth", "Volatility"))
    if math.isnan(value):
        return "not available"
    return f"{value:.1%}" if is_percent else f"{value:,.2f}"


def shorten(value):
    """Write a large number in billions or millions, such as 18.7B."""
    if pd.isna(value):
        return ""
    for size, unit in ((1e9, "B"), (1e6, "M")):
        if abs(value) >= size:
            return f"{value / size:,.1f}{unit}"
    return f"{value:,.2f}"


def show_comparison(ticker, company):
    comparison = get_comparison(ticker, company)
    if comparison is None:
        st.write("Not available. It needs the company data, a profit and positive equity.")
        return
    pe = ratios.calculate_price_to_earnings_ratio(
        company.price, company.latest_income, company.latest_balance)
    st.write(f"Similar companies suggest a P/E of {comparison['estimate']:.1f}. The 80% range is a "
             f"price of {comparison['low_price']:,.2f} to {comparison['high_price']:,.2f}.")
    st.altair_chart(draw_line(
        ("Similar companies", comparison["estimate"]), ("P/E today", pe),
        comparison["low"], comparison["high"], number_format=".1f", title="P/E"))
    st.write("Closest: " + ", ".join(
        f"{name} (P/E {value:.1f})" for name, value in comparison["closest"]))
    if comparison["is_old"]:
        st.warning("This data is more than 6 months old. Run `python research/build_peers.py`.")


def show_simulation(company, required_return, growth_rate):
    if growth_rate is None:
        st.write("Not available. It is only used with the discounted cash flow method.")
        return
    values = monte_carlo.simulate_dcf(*main.get_cash_flows(company), growth_rate, required_return)
    low, middle, high, _ = monte_carlo.summarize_simulation(values, company.current_price).values()
    st.write(f"In {len(values):,} runs with varied inputs, 80% of results were between "
             f"{low:,.2f} and {high:,.2f}.")
    st.altair_chart(draw_line(
        ("Middle result", middle), ("Price today", company.current_price), low, high,
        number_format=",.2f", title="Value of one share"))


def show_details(ticker, company, required_return, growth_rate=None, **_):
    similar, simulation, numbers, statements = st.tabs(
        ["Similar companies", "Simulation", "Ratios", "Statements"])
    with similar:
        show_comparison(ticker, company)
    with simulation:
        show_simulation(company, required_return, growth_rate)
    with numbers:
        tables = main.calculate_ratios(company), main.calculate_price_statistics(company.price)
        for column, title, table in zip(st.columns(2, gap="large"), ("Ratios", "Share price"), tables):
            column.dataframe(
                pd.DataFrame({title: table.keys(), "Value": [
                    format_number(name, value) for name, value in table.items()]}),
                hide_index=True, height="content")
    with statements:
        for name, statement in [("Income statement", company.income), ("Balance sheet", company.balance),
                                ("Cash flow statement", company.cashflow)]:
            st.markdown(f"**{name}**")
            st.dataframe(statement.rename(columns=lambda date: str(date.date())).map(shorten))


def write_facts(facts):
    write_html('<div class="facts">' + "".join(
        f"<div><b>{value}</b>{name}</div>" for name, value in facts.items()) + "</div>")


def show_past_growth(searched):
    """The growth page of the Power BI dashboard, with the same data and filters."""
    try:
        report = load_report()
    except FileNotFoundError:
        st.warning("The results are missing. Run `python src/growth_check.py` to create them.")
        return
    left, middle, right = st.columns([1, 2, 1], gap="medium")
    years = left.slider("Years of the prices", int(report["Year"].min()), int(report["Year"].max()),
                        (int(report["Year"].min()), int(report["Year"].max())))
    chosen = middle.segmented_control("Growth the price needed", ["All", *growth_check.GROUPS],
                                      default="All", required=True)
    tickers = sorted(report["Ticker"].unique())
    ticker = right.selectbox("Find a company", tickers, placeholder="Any company",
                             index=tickers.index(searched) if searched in tickers else None)

    period = report[report["Year"].between(*years)]
    rows = period if chosen == "All" else period[period["Group"] == chosen]
    total = growth_check.summarize_report(rows)
    write_facts({
        "Past cases": f"{total['cases']:,}", "Growth needed a year": f"{total['needed']:.1%}",
        "Growth that happened": f"{total['actual']:.1%}", "Reached what was needed": f"{total['reached']:.0%}",
        "Shares earned a year": f"{total['earned']:.1%}"})

    left, right = st.columns([1, 1.6], gap="large")
    with left:
        st.markdown("**Companies that reached the growth their price needed**")
        groups = pd.DataFrame([{"group": name, **growth_check.summarize_report(part)}
                               for name, part in period.groupby("Group")])
        st.altair_chart(draw_past(groups, chosen))
    with right:
        st.markdown("**Every past case.** Above the orange line, the company grew faster than its price needed")
        if ticker is not None and (rows["Ticker"] == ticker).any():
            own = growth_check.summarize_report(rows[rows["Ticker"] == ticker])
            st.write(f"{ticker} (dark dots) reached what its price needed in {own['reached'] * own['cases']:.0f} of "
                     f"{own['cases']} past case{'s' if own['cases'] > 1 else ''}. Its middle growth was {own['actual']:.1%} a year, and "
                     f"its price needed {own['needed']:.1%}.")
        elif ticker is not None:
            st.write(f"{ticker} has no cases with these filters.")
        st.altair_chart(draw_cases(rows, ticker))
    st.caption(
        "US companies, with results 5 years later, assuming a 10% yearly return. Companies that later "
        "stopped trading are missing. Counting them, the highest group over all years could be anywhere "
        "from 32% to 57%. In the second chart, the row at -60% is companies that ended with a loss. "
        "A few extreme cases are outside it.")


def show_trading_rules():
    """The trading rules page of the Power BI dashboard."""
    try:
        report = load_trading_rules()
    except FileNotFoundError:
        st.warning("The results are missing. Run `python research/backtest.py` to create them.")
        return
    measures = {"Return a year": ("Annual return", ".1%"), "Largest fall": ("Max drawdown", ".0%"),
                "Return for the risk (Sharpe)": ("Sharpe", ".2f")}
    left, right = st.columns(2)
    period = left.segmented_control("Period", list(report["Period"].unique()),
                                    default=report["Period"].iloc[0], required=True)
    name = right.segmented_control("Compare", list(measures), default="Return a year", required=True)
    measure, number_format = measures[name]
    rows = report[report["Period"] == period]
    table = rows.pivot(index="Ticker", columns="Strategy", values=measure)
    better = {rule: int((table[rule] > table["Buy and hold"]).sum())
              for rule in RULE_COLORS if rule != "Buy and hold"}
    st.markdown(f"**Do simple trading rules beat buying and holding?** On {name[0].lower() + name[1:]}, " +
                " and ".join(f"{rule} did better on {count} of {len(table)} funds"
                             for rule, count in better.items()) + ".")
    st.altair_chart(draw_rules(rows, measure, number_format))
    with st.expander("Show the numbers"):
        st.dataframe(rows[["Ticker", "Strategy", "Annual return", "Max drawdown", "Sharpe", "Trades",
                           "Time invested"]].style.format({
            "Annual return": "{:.1%}", "Max drawdown": "{:.1%}", "Sharpe": "{:.2f}", "Trades": "{:.0f}",
            "Time invested": "{:.0%}"}), hide_index=True)
    st.caption("A side project. SMA 50/200 follows moving averages, and RSI 30/70 buys after falls. Each "
               "trade costs 0.1%, and cash earns nothing. One period only, so this is not a prediction.")


def show_past(searched):
    title, button = st.columns([3, 1], vertical_alignment="center")
    title.subheader("Explore the past results")
    # Only possible when the page runs on the user's own Windows computer
    if os.name == "nt" and os.path.exists(DASHBOARD):
        if button.button("Open in Power BI", icon=":material/open_in_new:", width="stretch",
                         help="Opens the dashboard in Power BI Desktop on this computer. It reads the "
                              "same result files as this page. Press Refresh there after new results."):
            try:
                os.startfile(DASHBOARD)
            except OSError:
                st.error("Could not open the dashboard. Is Power BI Desktop installed?")
    growth, rules = st.tabs(["Growth check", "Trading rules"])
    with growth:
        show_past_growth(searched)
    with rules:
        show_trading_rules()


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
    with st.container(key="answer"):
        write_html(f'<div class="company"><b>{ticker}</b> {company.current_price:,.2f} {currency}, '
                   f'using the {company.latest_period}</div>')
        note = show_pe(company)
        realistic = show_growth_check(ticker, company, required_return)
        st.caption(note)
    with st.container(key="value"):
        inputs = show_estimate(ticker, company, currency, required_return, realistic)
        # A switch, not a fold-out section, so the slower parts only run when they are wanted
        if st.toggle("Show details: similar companies, simulation, ratios and statements"):
            show_details(ticker, company, required_return, **inputs)


def choose_example(ticker):
    st.session_state["ticker"] = ticker
    st.session_state["request"] = ticker, st.session_state["return"] / 100


def run():
    st.set_page_config(page_title="Is the growth realistic?", page_icon=":material/trending_up:",
                       layout="wide")
    st.html(STYLE)
    with st.container(key="top"):
        # The title also explains the two colours
        st.html('<h1 class="top-title">Is the growth behind this <span class="price">price</span> '
                '<span class="usual">realistic</span>?</h1>'
                '<div class="top-text">Enter a stock '
                'to see how fast its profit must grow, and how often similar companies managed it.</div>')
        with st.form("company", border=False):
            left, middle, right = st.columns([2, 2, 1], vertical_alignment="bottom")
            ticker = left.text_input("Ticker symbol", placeholder="Such as AAPL", key="ticker")
            # The DCF assumes 3% growth forever and also tries a return 1 point lower
            required = middle.number_input("Yearly return you want, in %", 4.5, 50.0, 10.0, 0.5,
                                           format="%.1f", key="return")
            if right.form_submit_button("Check this stock", type="primary", width="stretch"):
                st.session_state["request"] = ticker.strip().upper(), required / 100
        with st.container(key="examples", horizontal=True, vertical_alignment="center"):
            st.markdown("Or try one:", width="content")
            for example in EXAMPLES:
                st.button(example, on_click=choose_example, args=[example])
    if "request" in st.session_state:
        show_company(*st.session_state["request"])
    with st.container(key="past"):
        show_past(st.session_state.get("request", [None])[0])
    st.caption("A learning project, not investment advice.")


run()
