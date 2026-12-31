# Equity Valuation Platform

**Problem:** investors often pay for growth that never happens.

**Solution:** this Python tool shows how much growth a stock's price needs, checks how often companies really achieve it, and learns from past mistakes to suggest a more realistic number.

**Main result:** of the stocks that needed the most growth, **only 1 in 5 reached it** (457 US companies, prices from 2012 to 2021, assuming a 10% yearly return). See [Is the growth realistic?](#is-the-growth-realistic)

This is a learning project, not investment advice. It does not predict which shares will do better: shares that needed the most growth earned about as much as the others.

## What it does

- **Growth check (the main part):** turns today's price into the profit growth it needs, compares that with similar companies in the past, and gives a realistic growth number with a range
- **Valuation:** discounted cash flow (DCF), which can use the realistic growth, plus P/E, P/B and Graham value
- **Monte Carlo simulation:** runs the DCF 10,000 times with varied inputs to show how uncertain the estimate is
- **Safety checks:** refuses to value a company if its share price and financial statements use different currencies, and warns when a valuation method can't be used
- **Financial ratios and price statistics:** profitability, debt, efficiency, growth, volatility and Sharpe ratio

Supporting tests and side projects:

- **Company comparison:** estimates a fair P/E from about 400 US companies, with a range tested to hold about 80% of the time
- **Trading rules backtest:** compares two simple trading rules with buying and holding
- **Power BI dashboard:** `dashboard/backtest_dashboard.pbip` shows the growth check, with the trading rules on a second page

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
| `python src/growth_check.py` | Tests the growth check on past data (no internet needed) |
| `python check_tickers.py` | Runs the calculations on 10 different companies and lists any problems |
| `python src/backtest.py` | Tests the trading rules on 5 funds |
| `python src/verdict_backtest.py` | Tests past estimates against what prices did next |
| `python src/range_backtest.py` | Tests the P/E estimates and their 80% ranges (no internet needed) |
| `python src/build_peers.py` | Updates the company data in `data/peers.csv`. Run it every few months |
| `python src/build_checks.py` | Updates the share returns and missing companies used to test the growth check. Run it after `build_peers.py` |
| `python -m pytest` | Runs the tests |

`main.py` asks for:

1. A ticker, such as `AAPL`
2. A fair P/E (press Enter to use the estimate from similar companies) and a fair P/B
3. The yearly return you want in %, and for the DCF also the yearly growth you expect for 5 years (press Enter to use the realistic growth from the growth check)

## Example

Part of the valuation output for AAPL on 30 December 2026, before the growth check was added, using P/E 15, P/B 1.5, 5% growth and a 10% return (rounded):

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

## Is the growth realistic?

`src/growth_check.py` does this in four steps:

1. **Read the price.** It runs the DCF backwards to find how fast profit must grow for 5 years to justify the P/E.
2. **Check the past.** It finds how fast profit really grew over the next 5 years.
3. **Correct.** Least squares learns how needed growth and company size relate to actual growth, and gives a more realistic number. It is fitted again each year, when new results are known.
4. **Self-check.** It compares its old predictions with what happened, and uses those errors to set the range around new ones.

Every prediction in the test only uses results that were already known at the time.

For example, for a middle-sized company with a P/E of 30 and a 10% yearly return, `main.py` shows:

```
Needed: profit must grow 20.6% a year for 5 years to earn you 10% a year.
Past: 20% of 708 similar cases grew that fast.
Realistic: about 13.2% a year. Most similar companies grew between -28.0% and 36.9%.
```

### Did the growth happen?

3,540 cases from 457 companies, with prices on 30 June from 2012 to 2021. Each year's companies are split into five equal groups by the growth their price needed.

| Growth needed | Needed (middle value) | Really happened | Share that reached it |
|---|---|---|---|
| Lowest | -5.7% | -3.1% | 56% |
| Low | 3.8% | 4.7% | 52% |
| Middle | 10.1% | 5.8% | 35% |
| High | 16.0% | 9.1% | 27% |
| Highest | 32.2% | 18.3% | **20%** |

- **The more growth a price needed, the less often it happened.**
- **Expensive companies did grow faster.** They just did not grow as fast as their price needed.

The needed growth depends on the yearly return you want. The share that reached it changes a lot, but the highest group is always the least likely to reach it:

| Growth needed | 8% return | 9% | 10% | 11% | 12% |
|---|---|---|---|---|---|
| Lowest | 69% | 63% | 56% | 51% | 44% |
| Low | 74% | 65% | 52% | 42% | 33% |
| Middle | 63% | 49% | 35% | 25% | 19% |
| High | 53% | 40% | 27% | 18% | 12% |
| Highest | 40% | 27% | 20% | 14% | 11% |

### Can you earn more by avoiding these shares?

**No, not in this test.** This is what the shares earned a year over the next 5 years, with dividends:

| Growth needed | Earned a year (middle value) | Beat the market (SPY) |
|---|---|---|
| Lowest | 10.4% | 41% |
| Low | 11.2% | 44% |
| Middle | 10.4% | 37% |
| High | 10.7% | 41% |
| Highest | 10.6% | 41% |

- **All five groups earned about the same.** So needing a lot of growth did not make a share a bad investment on average.
- **The growth still mattered.** In the highest group, shares earned 17.8% a year when the growth happened, and 9.0% when it did not. You only know which one it was afterwards.

The tool is for checking if your growth number is realistic, not for choosing shares.

### How good are the predictions?

This is the typical error in points of yearly growth, averaged over 5 test years (2017 to 2021):

| Prediction | Typical error |
|---|---|
| Trust the price | 12.4 points |
| Same growth for every company | 11.5 points |
| **Learned correction (used by the tool)** | **9.7 points** |

- **The correction was better than trusting the price in 4 of 5 years,** and better than using the same growth for everyone in all 5.
- **Using company size removed most of the error for very large companies.** Without it, predictions for the largest fifth were about 4 points too high. With it, the average is about 0.
- **The 80% range held 82% of the time** (78% to 87% by year). It is made wider when only a few past years are known, because all companies in one year share the same economy. Before this change, it held 77%.
- **The self-check did not clearly improve the range.** In a separate test on 3-year growth, where results come back sooner, the range held 79% of the time with it and 78% without it.

The size and range changes were made after seeing the first test results, so these numbers may be a little too good. The 3-year test uses more years, and there the range still missed in some: it held only 68% of the time for 2018 prices.

### What about companies that no longer trade?

Prices of these companies are not freely available, but their old SEC reports are. `src/build_checks.py` uses them to measure how much they could change the result:

- Of 759 large companies, 198 later stopped trading. Some failed, but others were bought or became private.
- **They grew much less:** -1.0% a year (middle value), compared with 7.1% for companies that still trade. This only counts those that still reported results 5 years later.
- Only 75% of the large profitable companies have a full result. If none of the missing ones reached their growth, the share for the highest group would be 15%. If all of them did, it would be 40%. So **even in the most positive case, less than half reached it.** This assumes the missing companies are spread equally over the groups.

### Limits

- The missing companies are only estimated, not included in the tables above. The share returns may be too high for every group.
- Needed growth treats all profit as cash for the owners, and assumes 3% yearly growth after year 5. Companies must keep some profit to grow, so the real need is often higher.
- An unusually bad year makes both the needed and the later growth look high.
- The range is wide, so treat the realistic growth as a rough guide.
- The test years overlap, and 5 test years are few.

## How the valuation works

- **Dates:** EPS, P/E, P/B and book value use the last four complete quarters, or the last complete year if those are not available. The other ratios use the last complete year. The tool prints the dates it used.
- **DCF** adds up the cash the company is expected to produce, reduced to today's value. It starts from average free cash flow over 3 years and assumes 3% yearly growth after year 5.
- **Help choosing growth:** the tool shows past growth and the growth check before asking for yours, then shows the growth that would justify today's price. If that is far above past growth, the price assumes a lot.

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

## Supporting test: company comparison and the papers behind it

The tool estimates what P/E a company would have if it were priced like similar companies, then gives a range around it. `src/comparables.py` does this in three steps:

1. Fit a regression on all the other companies. It explains P/E using the industry average, revenue growth, profit margin, return on equity, debt, research spending, asset turnover, and how this year's profit compares with the 3-year average.
2. Hide a tenth of the companies at a time, and measure how far off their estimates are.
3. Make the range wide enough to cover 80% of those errors. It is wider for companies that are usually harder to predict.

Margin and return on equity use a 3-year average profit, because one unusual year distorts them and the P/E itself.

This compares a company with other companies' prices. If the whole market is expensive, the estimate will be too.

### What each paper contributed

**Bhojraj and Lee (2002): the way to estimate the P/E.** In their words, "we develop a "warranted multiple" for each firm, and identify peer firms as those having the closest warranted multiple". The tool does this for the P/E, and lists the five closest companies. The inputs follow the authors' later draft with Ng (2003): "we include growth, profitability, and risk-related variables, as well as a measure of the level of research and development (R&D) a firm engages in". They use analysts' growth forecasts. This project uses past revenue growth, because forecasts are not free.

**Lei et al. (2018): the 80% range.** The basic idea is split conformal prediction (Section 2.2): "The split conformal method separates the fitting and ranking steps using sample splitting, and its computational cost is simply that of the fitting step." This project changes it in two ways:

- **The width depends on the company,** as in Section 5.2: "the residual variance will vary nontrivially with X, and in such a case we want the conformal band to adapt correspondingly".
- **Groups are hidden in turn,** instead of splitting the companies in half once. With one split, the estimate changed a lot depending on which half was picked. This is close to the jackknife in Section 2.4, and it has a cost: the paper warns that "its prediction intervals are not guaranteed to have valid coverage in finite samples". So the 80% is not guaranteed by theory here. It is checked with the test below.

**Barber et al. (2023): why the range can fail.** "if the data distribution drifts over time, then the data points are no longer exchangeable". Their fix is that "we employ weighted quantiles to introduce robustness against distribution drift". Test 2 below tries a simple version of it.

**Liu, Nissim and Thomas (2002): how to average and how to judge errors.** "performance improves when multiples are computed using the harmonic mean, relative to the mean or median ratio of price to value driver for comparable firms" (p. 137). The industry averages here are harmonic means, and the errors are measured in the same way as theirs.

**Geertsema and Lu (2023): which inputs matter.** "Profitability ratios, growth measures, and efficiency ratios are the most important value drivers throughout our sample period." This is why asset turnover, an efficiency ratio, is included. The test also tries gradient boosting, the kind of model they use.

### Results

From `src/range_backtest.py`: 5,676 estimates for 515 companies on 16 dates from 2012 to 2026. Each company's own P/E was hidden.

| Method | Typical error, same day | Typical error, knowing only last year's prices |
|---|---|---|
| Industry average (harmonic mean) | 36% | 39% |
| Industry median | 34% | 36% |
| Regression (used by the tool) | 35% | 36% |
| Gradient boosting | 32% | 32% |

- **The regression is about as good as a simple industry median, not better.** On the same day, it had the smaller typical error on 6 of 16 dates. Knowing only last year's prices, it was 7 of 14. Boosting is somewhat better, but harder to explain.
- **What the inputs do:** on the newest date, 10 points more growth went with a 6% higher P/E, and 10 points more research spending with a 20% higher one. These are links, not causes.
- **The errors are larger than published ones.** Liu et al. report that the middle half of errors had a width of 0.44 for past earnings, against 0.63 to 0.74 here, and for forecast earnings "pricing errors are within 15 percent of stock prices for about half our sample". They had more companies, finer industries and analysts' forecasts.
- **Test 1, same day: the ranges work.** The real P/E was inside 80.7% of the time, between 79% and 83% on every date, and about equally often for low, middle and high estimates (79% to 83%). But they are wide: typically the estimate divided by 2.16 to the estimate times 2.16.
- **Test 2, one year later: the ranges can fail.** Using last year's data, they held 76% of the time on average, but only 58% in 2022, when prices fell sharply. The weighted version averaged 80%, but was too narrow in some years and too wide in others, so in a typical year it was no closer to 80%. The tool does not use it, and warns you when the data is over 6 months old instead.

Limits: only companies that still trade today are included, the SEC figures include later corrections, and companies with a loss or negative equity are left out.

### References

- Barber, R. F., Candès, E. J., Ramdas, A., and Tibshirani, R. J. (2023). Conformal prediction beyond exchangeability. *Annals of Statistics*, 51(2), 816-845. Quoted from [arXiv:2202.13415](https://arxiv.org/abs/2202.13415).
- Bhojraj, S., and Lee, C. M. C. (2002). Who is my peer? A valuation-based approach to the selection of comparable firms. *Journal of Accounting Research*, 40(2), 407-439. [Link](https://doi.org/10.1111/1475-679X.00054). Quoted from the abstract.
- Bhojraj, S., Lee, C. M. C., and Ng, D. T. (2003). International valuation using smart multiples. Working paper, marked "Preliminary and Incomplete". [Link](https://people.duke.edu/~charvey/Teaching/BA453_2006/Ng_2003_Smart_multiples.pdf).
- Geertsema, P., and Lu, H. (2023). Relative valuation with machine learning. *Journal of Accounting Research*, 61(1), 329-376. [Link](https://doi.org/10.1111/1475-679X.12464). Quoted from the abstract.
- Lei, J., G'Sell, M., Rinaldo, A., Tibshirani, R. J., and Wasserman, L. (2018). Distribution-free predictive inference for regression. *Journal of the American Statistical Association*, 113(523), 1094-1111. Quoted from [arXiv:1604.04173](https://arxiv.org/abs/1604.04173).
- Liu, J., Nissim, D., and Thomas, J. (2002). Equity valuation using multiples. *Journal of Accounting Research*, 40(1), 135-172. [Link](https://business.columbia.edu/sites/default/files-efs/pubfiles/318/Equity_Valuation_Using_Multiples.pdf).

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
- Companies whose statements count a different kind of share than the price are refused, such as BRK-B, Shell and BP. Otherwise the value per share would be wrong.
- A few other companies also report no current assets and are valued like a bank. Check the method shown.
- Yahoo Finance data can be missing or late, which leaves some results blank (`nan`).

## Project structure

```
src/main.py           Asks for a ticker and prints the full analysis
src/data_loader.py    Downloads data, picks complete periods and checks currencies
src/ratios.py         Financial ratios
src/valuation.py      Valuation methods
src/growth_check.py   Needed and realistic growth, and the test on past data
src/comparables.py    P/E estimate and 80% range from similar companies
src/build_peers.py    Downloads the company data for the comparison
src/build_checks.py   Downloads share returns and finds companies that stopped trading
src/range_backtest.py  Tests the P/E estimates and ranges
src/monte_carlo.py    Monte Carlo simulation of the DCF
src/price_statistics.py  Return and risk calculations
src/indicators.py     Moving average and RSI
src/backtest.py       Trading rule backtest
src/verdict_backtest.py  Tests past verdicts using SEC filings
check_tickers.py      Checks 10 different companies
tests/                Automated tests
data/raw/             Downloaded data
reports/              Saved results
dashboard/            Power BI dashboard
```

## Planned

- Test the estimates on more companies
- Add prices of companies that no longer trade, if a free source is found
