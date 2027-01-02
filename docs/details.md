# How it works, in detail

The methods, test results, papers and limits behind the [Equity Valuation Platform](../README.md).

- [What it does](#what-it-does)
- [Is the growth realistic?](#is-the-growth-realistic)
- [How the valuation works](#how-the-valuation-works)
- [Company comparison and the papers behind it](#supporting-test-company-comparison-and-the-papers-behind-it)
- [Do the estimates work?](#do-the-estimates-work)
- [Known limits](#known-limits)
- [All commands](#all-commands)
- [Example in the terminal](#example-in-the-terminal)
- [Project structure](#project-structure)
- [Planned](#planned)

## What it does

**1. Growth check (the main part).** Shows the P/E next to the usual P/E of its industry and a few key ratios (revenue growth, profit margin, debt and how much profit turns into cash, or P/B for banks). It turns today's price into the profit growth it needs, compares that with similar companies in the past, and gives a realistic growth number with a range. A Monte Carlo simulation then shows the same company in 10,000 possible situations and gives the average growth. The web page can also show what really happened to 100 similar companies, and a slider turns your own growth guess into a yearly return.

**2. One estimated value.** Picks the method that suits the company, such as discounted cash flow (DCF), and suggests the realistic growth as its input. It refuses to value a company if the price and the financial statements use different currencies or different kinds of share.

**3. Details, only if you ask.** Financial statements, ratios, price statistics, a comparison with about 400 US companies, P/E, P/B and Graham values, and a Monte Carlo simulation of the DCF.

**4. Past results.** The last part of the web page shows every past case behind the growth check, with filters for the year, the growth needed and the company. It also shows a separate test of two simple trading rules. The Power BI dashboard (`dashboard/backtest_dashboard.pbip`) reads the same files in `reports/`, so both show the same numbers. On Windows, a button on the page opens it in Power BI Desktop. The dashboard has the folder of these files saved in its `ReportsFolder` parameter, so change that on another computer.

## Is the growth realistic?

`src/growth_check.py` does this in four steps:

1. **Read the price.** It finds how fast profit must grow for 5 years to earn you the return you want (see the next section).
2. **Check the past.** It finds how fast profit really grew over the next 5 years.
3. **Estimate.** Least squares learns how needed growth and company size relate to actual growth, and gives a realistic number. It is fitted again each year, when new results are known.
4. **Self-check.** It compares its old predictions with what happened, and uses those errors to set the range around new ones.

Every estimate in the test is fitted only on results that were already known at the time.

### How the needed growth is calculated

You earn money from cash paid out and from a higher share price, and price = profit x P/E. So the needed growth depends on what the P/E will be in 5 years:

- **The P/E moves towards the usual one,** which is the middle P/E of all companies on that date. In the past, about 30% of the gap was left after 5 years. For example, with a usual P/E of 20, a P/E of 45 is expected to become about 25.
- **Companies pay out 2% of the price a year** as dividends and share buybacks. This is an assumption, and the same for every company.

**The first version was wrong.** It ran the DCF backwards, which quietly assumes that every P/E falls to about 15. It said that only 20% of the highest group reached the growth they needed. But 52% of those shares still earned 10% a year or more, so the growth was not really needed. Comparing the result with real share returns showed the mistake.

### Did the growth happen?

3,540 cases from 457 companies, with prices on 30 June from 2012 to 2021. Each year's companies are split into five equal groups by the growth their price needed.

| Growth needed | Needed (middle value) | Really happened | Share that reached it |
|---|---|---|---|
| Lowest | -1.9% | -3.1% | 48% |
| Low | 4.0% | 4.7% | 53% |
| Middle | 8.0% | 5.8% | 42% |
| High | 11.9% | 9.1% | 41% |
| Highest | 21.3% | 18.3% | **42%** |

- **More than half of the companies with a high growth need missed it.**
- **Prices were still quite sensible on average.** Companies that needed more growth did grow faster, by almost as much as their price needed.

The share for the highest group depends on the two assumptions. It is between 32% and 52% if 20% to 40% of the P/E gap is left and companies pay out 0% to 4% a year. It also depends on the return you want:

| Growth needed | 8% return | 9% | 10% | 11% | 12% |
|---|---|---|---|---|---|
| Lowest | 53% | 50% | 48% | 46% | 43% |
| Low | 59% | 56% | 53% | 51% | 47% |
| Middle | 50% | 46% | 42% | 38% | 34% |
| High | 48% | 44% | 41% | 38% | 34% |
| Highest | 47% | 44% | 42% | 39% | 37% |

### Does the growth matter for the return?

**Yes.** This is what the shares earned a year over the next 5 years, with dividends:

| | Earned a year (middle value) | Earned 10% a year or more |
|---|---|---|
| Reached the growth needed | 15.4% | 70% |
| Missed it | 7.3% | 38% |

**But you can't earn more by simply avoiding shares that need a lot of growth.** All five groups earned about the same:

| Growth needed | Earned a year (middle value) | Beat the market (SPY) |
|---|---|---|
| Lowest | 10.4% | 41% |
| Low | 11.2% | 44% |
| Middle | 10.4% | 37% |
| High | 10.7% | 41% |
| Highest | 10.6% | 41% |

The tool is for checking if your growth number is realistic, not for choosing shares.

### How good are the estimates?

This is the typical error in points of yearly growth, averaged over 5 test years (2017 to 2021):

| Estimate | Typical error |
|---|---|
| Growth the price needs | 10.0 points |
| **Realistic growth (used by the tool)** | **10.1 points** |
| Same growth for every company | 11.5 points |

- **The realistic growth is not better than the growth the price needs.** With the first version of the formula it looked better (9.7 against 12.4 points), but it was mostly correcting the mistake in that formula.
- **Its main use is the range.** The 80% range held 79% of the time (78% to 81% by year). It is made wider when only a few past years are known, because all companies in one year share the same economy.
- **The self-check helped the range a little.** In a separate test on 3-year growth, where results come back sooner, the range held 78% of the time with it and 77% without it. It still held only 70% of the time for 2018 prices.
- **For the largest fifth of companies,** the realistic growth was about 2 points too low.

### What about companies that no longer trade?

Prices of these companies are not freely available, but their old SEC reports are. `research/build_checks.py` uses them to measure how much they could change the result:

- Of 759 large companies, 198 later stopped trading. Some failed, but others were bought or became private.
- **They grew much less:** -1.0% a year (middle value), compared with 7.1% for companies that still trade. This only counts those that still reported results 5 years later.
- Only 75% of the large profitable companies have a full result. If none of the missing ones reached their growth, the share for the highest group would be 32%. If all of them did, it would be 57%. This assumes the missing companies are spread equally over the groups.

### Limits

- The missing companies are only estimated, not included in the tables above. The share returns may be too high for every group.
- The 30% of the P/E gap is measured on all past cases, including later ones. It was stable: using only what was known in each year from 2017 to 2021 gives 26% to 33%.
- The usual P/E is assumed to stay at today's level. If all P/Es fall, companies need more growth than shown.
- The estimated value still uses a stricter DCF: 3% growth forever after 5 years, which often means a much lower P/E than the growth check expects. So the estimate can look low even when the needed growth looks realistic.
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

From `research/range_backtest.py`: 5,676 estimates for 515 companies on 16 dates from 2012 to 2026. Each company's own P/E was hidden.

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

Not reliably, based on `research/verdict_backtest.py`. It gives 29 large US companies a verdict every 30 June from 2010 to 2025, using only reports already filed with the US SEC, then checks the return over the next 1 and 3 years.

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

- The growth simulation adds errors the growth check really made in the past to the realistic growth. Its average is lower than its middle value, because a few very bad situations pull it down. It cannot see anything special about one company, such as a new product. The ups and downs between the first and last year are random.
- The percentages of the DCF simulation are not real-world odds. They depend on the ranges set in `src/monte_carlo.py`, and it varies each input separately, although in reality they can move together.
- The results depend heavily on the numbers you enter.
- The DCF starts from a 3-year average, so unusual years can distort it. Compare it with the latest free cash flow, which the tool also prints.
- P/B and Graham often give values that are too low for companies with few physical assets, such as software companies.
- The return on equity method assumes that today's profitability lasts, so it can mislead after an unusually good or bad year.
- Companies whose statements count a different kind of share than the price are refused, such as BRK-B, Shell and BP. Otherwise the value per share would be wrong.
- A few other companies also report no current assets and are valued like a bank. Check the method shown.
- Yahoo Finance data can be missing or late, which leaves some results blank (`nan`).

## All commands

Run every command from the main project folder. All except the tests need an internet connection.

| Command | What it does |
|---|---|
| `python -m streamlit run src/app.py` | Opens the web page in your browser. Press Ctrl+C in the terminal to stop it |
| `python src/main.py` | The same without a web page: checks the growth behind one company's price, then estimates its value |
| `python src/growth_check.py` | Tests the growth check on past data (no internet needed) |
| `python research/check_tickers.py` | Runs the calculations on 10 different companies and lists any problems |
| `python research/backtest.py` | Tests the trading rules on 5 funds |
| `python research/verdict_backtest.py` | Tests past estimates against what prices did next |
| `python research/range_backtest.py` | Tests the P/E estimates and their 80% ranges (no internet needed) |
| `python research/build_peers.py` | Updates the company data in `data/peers.csv`. Run it every few months |
| `python research/build_checks.py` | Updates the share returns and missing companies used to test the growth check. Run it after `build_peers.py` |
| `python -m pytest` | Runs the tests |

`main.py` asks for:

1. A ticker, such as `AAPL`
2. The yearly return you want (press Enter for 10%)
3. Only what the chosen method needs: the yearly growth for the DCF (press Enter to use the realistic growth), or a fair P/E and P/B when there is no positive cash flow
4. Whether you want the details

## Example in the terminal

Part of the output for AAPL on 31 December 2026, pressing Enter at every question:

```
Today's P/E: 37.1
Middle P/E of 22 companies in its broad industry: 28.7
Middle P/E of all US companies in the data: 23.4
Higher than usual: the price expects more growth than for most companies.

Key ratios (last full year):
Revenue growth: 15.1%
Net profit margin: 27.6%
Debt-to-equity: 0.71
Free cash flow / net income: 1.03

Is the growth behind this price realistic?
Needed: profit must grow 15.2% a year for 5 years to earn you 10% a year. This expects a P/E of about 27 by then.
Past: 35% of 708 similar cases grew that fast.
Realistic: about 11.2% a year. Most similar companies grew between -27.3% and 35.7%.
Simulation: in 10,000 situations, growth was 9.2% a year on average (the sample mean) and 12.9% in the middle. 45% reached the growth needed.

Estimated value: 163.09 (from 130.99 to 207.58 with slightly different inputs)
Current price: 337.81
- Free cash flow growth in the past: 11.0% a year over 3 years.
- Today's price is 107% above the estimate.
```

These inputs are only examples. Different inputs can change the result a lot.

## Project structure

```
src/                     The tool
  app.py                 Web page, using the calculations in main.py
  main.py                Growth check, then one estimate, then the details if you ask
  growth_check.py        Needed and realistic growth, and the test on past data
  monte_carlo.py         Monte Carlo simulations of profit growth and of the DCF
  valuation.py           Valuation methods
  comparables.py         P/E estimate and 80% range from similar companies
  ratios.py              Financial ratios
  price_statistics.py    Return and risk calculations
  data_loader.py         Downloads data, picks complete periods and checks currencies
  static/                The font of the web page and its licence
research/                Scripts that build the data and test the tool
  build_peers.py         Downloads the company data for the comparison
  build_checks.py        Downloads share returns and finds companies that stopped trading
  range_backtest.py      Tests the P/E estimates and ranges
  verdict_backtest.py    Tests past verdicts using SEC filings
  backtest.py            Tests two simple trading rules
  check_tickers.py       Checks 10 different companies
tests/                   Automated tests
data/                    Company data. Downloads for single stocks go to data/raw/, which is not on GitHub
reports/                 Saved results
dashboard/               Power BI dashboard
```

## Planned

- Test the estimates on more companies
- Add prices of companies that no longer trade, if a free source is found
