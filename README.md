# Equity Valuation Platform

### Is the growth behind this stock's price realistic?

Every stock price is a bet on future profit. This Python tool works out **how fast a company's profit must grow** to be worth today's price, then checks it against **what similar companies really achieved**.

> **Main finding:** of the stocks that needed the most growth, only **about 4 in 10 reached it**.
>
> *457 US companies, prices from 2012 to 2021, assuming a 10% yearly return*

<p align="center">
  <img src="docs/app.png" width="680" alt="The web page for AAPL: the price needs 15.2% profit growth a year, and about 11.2% is realistic">
</p>

## How it works

Example: Apple on 1 January 2027, for someone who wants to earn 10% a year.

| Step | Question | Apple |
|---|---|---|
| 1 | How expensive is the stock? | P/E of 37, against 29 in its industry |
| 2 | How fast must profit grow? | **15.2% a year** for 5 years |
| 3 | What is realistic, based on past companies? | **About 11.2% a year**, with a wide range |
| 4 | How often does it work out? | In **45 of 100** simulated situations |

You can then move a slider to try your own growth guess, and see an estimated value for one share.

## Try it

You need Python 3.11 or newer and an internet connection.

```
git clone https://github.com/Grace704/Equity-Valuation-Platform.git
cd Equity-Valuation-Platform
python -m pip install -r requirements.txt
python -m streamlit run src/app.py
```

The page opens in your browser. Type a ticker such as `AAPL`. If you prefer the terminal, run `python src/main.py`.

## What I found

| | Shares earned a year (middle value) |
|---|---|
| Companies that reached the growth they needed | **15.4%** |
| Companies that missed it | **7.3%** |

- **Growth matters.** Shares earned about twice as much when the growth happened.
- **But there is no easy trick.** Stocks that needed a lot of growth earned about as much as the others, so avoiding them would not have helped.
- **My first formula was wrong.** It said only 20% of the highest group reached their growth. Checking it against real share returns showed the mistake, and I fixed it. [Read how](docs/details.md#how-the-needed-growth-is-calculated)

You can explore all 3,540 past cases on the web page, or in the Power BI dashboard, which reads the same files:

<p align="center">
  <img src="docs/past_results.png" width="680" alt="Past results: the share of companies that reached the growth they needed, and a chart of every past case">
</p>

## What it can't do

- **It does not pick winning stocks.** In a test on past data, its estimated values did not reliably show which shares would do better.
- **Its growth numbers are rough.** The typical error is about 10 points a year, no better than the growth the price itself needs. The range around them is more useful: it held 79% of the time, close to the 80% it aims for.
- **Some companies are missing.** Counting those that stopped trading, the "4 in 10" could be anywhere from 32% to 57%.

This is a learning project, not investment advice.

## Built with

**Python** (pandas, NumPy, scikit-learn), **Streamlit** and **Altair** for the web page, **Power BI** for the dashboard, and **pytest** for 199 automated tests. The data comes from Yahoo Finance and US SEC filings.

| Folder | What is inside |
|---|---|
| [`src/`](src) | The tool and the web page |
| [`research/`](research) | Scripts that build the data and test the tool |
| [`reports/`](reports) | Saved test results |
| [`dashboard/`](dashboard) | Power BI dashboard. On another computer, change its `ReportsFolder` parameter to your `reports` folder |
| [`tests/`](tests) | Automated tests. Run them with `python -m pytest` |

**Want more?** [How it works, in detail](docs/details.md) has the methods, all the test results, the five main papers used, and the limits.
