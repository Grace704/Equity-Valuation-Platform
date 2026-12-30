# Equity Valuation Platform

A Python command-line tool that downloads a company's prices and financial statements from Yahoo Finance, calculates its main financial ratios, and estimates what a share is worth.

This is a learning project, not investment advice. **The verdicts have not been tested against what prices did later.**

## What it does

- **Ratios:** profitability, debt, efficiency, growth, P/E and P/B
- **Price statistics:** annual return, volatility and Sharpe ratio
- **Valuation:** P/E, P/B, Graham value and discounted cash flow (DCF)
- **Safety checks:** refuses to value a company if its share price and financial statements use different currencies, and warns when a valuation method can't be used
- **Backtest:** compares two simple trading rules with buying and holding

## Setup

You need Python 3.11 or newer. From the main project folder, run:

```
python -m pip install -r requirements.txt
```

## How to use it

Run every command from the main project folder. All except the tests need an internet connection.

| Command | What it does |
|---|---|
| `python src/main.py` | Analyzes and values one company |
| `python check_tickers.py` | Runs the calculations on 10 different companies and lists any problems |
| `python src/backtest.py` | Tests the trading rules on 5 funds |
| `python -m pytest` | Runs the tests |

`main.py` asks for:

1. A ticker, such as `AAPL`
2. A fair P/E and a fair P/B
3. For the DCF, the yearly growth you expect for 5 years and the yearly return you want, both in %

## Example

Part of the output for AAPL on 30 December 2026, using P/E 15, P/B 1.5, 5% growth and a 10% return (rounded):

```
Revenue growth in the past: 7.7% a year over 3 years
Free cash flow growth in the past: 11.0% a year over 3 years
DCF Low: 101.48
DCF Middle: 126.26
DCF High: 160.63
Growth needed to justify today's price: 30.4% a year for 5 years (you entered 5.0%)

Average of P/E, P/B and Graham: 62.58
DCF Middle: 126.26
Intrinsic Value: 126.26
Based On: DCF Middle
Target Buy Price (25% MoS): 94.69
Current Price: 338.67
Expected Upside: -0.63
Verdict: Overvalued
```

These inputs are only examples. Different inputs can change the result a lot.

## How the valuation works

- **Dates:** EPS, P/E, P/B and book value use the last four complete quarters, or the last complete year if those are not available. The other ratios use the last complete year. The tool prints the dates it used.
- **DCF** adds up the cash the company is expected to produce, reduced to today's value. It starts from average free cash flow over 3 years and assumes 3% yearly growth after year 5.
- **Help choosing growth:** the tool shows past growth before asking for yours, then shows the growth that would justify today's price. If that is far above past growth, the price assumes a lot.
- **Intrinsic Value** is the middle DCF value. If the DCF is skipped, it is the average of the P/E, P/B and Graham values, leaving out any that are negative or missing. "Based On" shows which one was used.
- **Verdict** compares the current price with the Intrinsic Value. "Undervalued" means the price is at least 25% below it.
- **No verdict** is given ("Not enough data") if the company is not making a profit or its earnings are missing.

## Known limits

- The verdicts are untested. `backtest.py` tests two trading rules on funds, not this valuation method. A fair test needs many years of financial data as it was known at the time, and Yahoo only gives about 4 years.
- The results depend heavily on the numbers you enter.
- The DCF starts from a 3-year average, so unusual years can distort it. Compare it with the latest free cash flow, which the tool also prints.
- P/B and Graham often give values that are too low for companies with few physical assets, such as software companies.
- The DCF is skipped for banks, insurers and companies with negative average free cash flow.
- Yahoo Finance data can be missing or late, which leaves some results blank (`nan`).

## Project structure

```
src/main.py           Asks for a ticker and prints the full analysis
src/data_loader.py    Downloads data, picks complete periods and checks currencies
src/ratios.py         Financial ratios
src/valuation.py      Valuation methods
src/statistics.py     Return and risk calculations
src/indicators.py     Moving average and RSI
src/backtest.py       Trading rule backtest
check_tickers.py      Checks 10 different companies
tests/                Automated tests
data/raw/             Downloaded data
reports/              Saved results
```

## Planned

- Test past verdicts against later prices, using a better data source
- Add a valuation method designed for banks and insurers
- Compare P/E with similar companies
- Add charts and a dashboard
