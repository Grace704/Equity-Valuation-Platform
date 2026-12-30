# Equity Valuation Platform

A Python command-line tool that downloads a company's prices and financial statements from Yahoo Finance, calculates its main financial ratios, and estimates what a share is worth.

This is a learning project, not investment advice. **In a test on past data, the estimates did not reliably show which shares would do better** (see [Do the estimates work?](#do-the-estimates-work)).

## What it does

- **Ratios:** profitability, debt, efficiency, growth, P/E and P/B
- **Price statistics:** annual return, volatility and Sharpe ratio
- **Valuation:** P/E, P/B, Graham value and discounted cash flow (DCF)
- **Monte Carlo simulation:** runs the DCF 10,000 times with varied inputs to show how uncertain the estimate is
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
| `python src/verdict_backtest.py` | Tests past estimates against what prices did next |
| `python -m pytest` | Runs the tests |

`main.py` asks for:

1. A ticker, such as `AAPL`
2. A fair P/E and a fair P/B
3. The yearly return you want in %, and for the DCF also the yearly growth you expect for 5 years

## Example

Part of the output for AAPL on 30 December 2026, using P/E 15, P/B 1.5, 5% growth and a 10% return (rounded):

```
Revenue growth in the past: 7.7% a year over 3 years
Free cash flow growth in the past: 11.0% a year over 3 years
DCF Low: 101.48
DCF Middle: 126.26
DCF High: 160.63

Monte Carlo simulation (10,000 runs of the DCF with varied inputs):
Middle value: 138.12
80% of results are between 113.31 and 170.30.
Today's price is higher than 100.0% of the results. This is not the chance that the price will fall.
Growth needed to justify today's price: 30.4% a year for 5 years (you entered 5.0%)

Method: Discounted cash flow
Estimated Value: 126.26
Current Price: 339.02

What today's price means:
- Today's price needs free cash flow to grow 30.4% a year for 5 years.
- Free cash flow growth in the past: 11.0% a year over 3 years.
- Today's price is 169% above the estimate.
```

These inputs are only examples. Different inputs can change the result a lot.

## How the valuation works

- **Dates:** EPS, P/E, P/B and book value use the last four complete quarters, or the last complete year if those are not available. The other ratios use the last complete year. The tool prints the dates it used.
- **DCF** adds up the cash the company is expected to produce, reduced to today's value. It starts from average free cash flow over 3 years and assumes 3% yearly growth after year 5.
- **Help choosing growth:** the tool shows past growth before asking for yours, then shows the growth that would justify today's price. If that is far above past growth, the price assumes a lot.

The tool picks one method for each company and says why:

| Company | Method |
|---|---|
| Makes a profit and has positive free cash flow | DCF |
| Reports no current assets, which is typical of banks and insurers | Return on equity |
| Makes a profit, but free cash flow is negative or missing | Average of P/E, P/B and Graham |
| Makes no profit, or earnings are missing | No estimate |

- **Return on equity method:** value = book value x (return on equity - 3%) / (return you want - 3%). A bank that earns exactly the return you want is worth its book value.
- **Monte Carlo simulation** (DCF companies only): each run picks growth up to 5 points from your number, a return up to 2 points from your number, and a starting cash flow between the 3-year average and the latest figure. Its middle value can differ from the main estimate, which always starts from the average.
- **Cash flow warning:** the tool warns you if the latest free cash flow is very different from the 3-year average the DCF starts from.

## Do the estimates work?

Not reliably, based on `src/verdict_backtest.py`. It gives 29 large US companies a verdict every 30 June from 2010 to 2025, using only reports already filed with the US SEC, then checks the return over the next 1 and 3 years.

| Verdict | Average return after 1 year | Average return after 3 years |
|---|---|---|
| Undervalued (price at least 25% below the estimate) | 15.5% (74 verdicts) | 47.0% (62 verdicts) |
| Overvalued (price above the estimate) | 13.8% (274 verdicts) | 46.7% (235 verdicts) |

The small gap comes from which years had more of each verdict. Comparing the two within the same year, "Undervalued" was ahead in only 7 of 16 years after 1 year, and 6 of 14 after 3 years. This is why the tool shows an estimate and what the price assumes, but no verdict. Trying other growth and return inputs gave the same conclusion.

Limits of this test:

- It covers one group of large US companies (the Dow Jones 30 as of June 2010), so a small advantage could be missed.
- The original DuPont, and Alcoa before 2017, are left out because their old prices are not available.
- It uses yearly reports and the same inputs for every company. `main.py` uses recent quarters, and you choose the inputs.
- General Electric did not report current assets before 2021, so the test values it like a bank in those years.
- The 3-year periods overlap, so they are not fully independent.

## Known limits

- The Monte Carlo percentages are not real-world odds. They depend on the ranges set in `src/monte_carlo.py`, and it varies each input separately, although in reality they can move together.
- The results depend heavily on the numbers you enter.
- The DCF starts from a 3-year average, so unusual years can distort it. Compare it with the latest free cash flow, which the tool also prints.
- P/B and Graham often give values that are too low for companies with few physical assets, such as software companies.
- The return on equity method assumes that today's profitability lasts, so it can mislead after an unusually good or bad year.
- A few other companies also report no current assets and are valued like a bank. Check the method shown.
- Yahoo Finance data can be missing or late, which leaves some results blank (`nan`).

## Project structure

```
src/main.py           Asks for a ticker and prints the full analysis
src/data_loader.py    Downloads data, picks complete periods and checks currencies
src/ratios.py         Financial ratios
src/valuation.py      Valuation methods
src/monte_carlo.py    Monte Carlo simulation of the DCF
src/price_statistics.py  Return and risk calculations
src/indicators.py     Moving average and RSI
src/backtest.py       Trading rule backtest
src/verdict_backtest.py  Tests past verdicts using SEC filings
check_tickers.py      Checks 10 different companies
tests/                Automated tests
data/raw/             Downloaded data
reports/              Saved results
```

## Planned

- Test the estimates on more companies
- Compare P/E with similar companies
- Add charts and a dashboard
