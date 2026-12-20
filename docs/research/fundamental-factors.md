# Value, quality, size, growth and dividends in Indian large caps

Five factors built on financial statements and dividends, studied on the
point-in-time Nifty 100 the same way as [momentum](momentum-study.md) and
[low volatility](low-volatility-study.md): rules fixed in a file before the
first run, signal analysis first, then a backtest with transaction costs and a
held-back test period. All five use total returns (dividends reinvested).

## Results

Holding months July 2023 to November 2026 (41 months; growth from July 2024,
29 months), after costs, on total returns. "Its universe" is the
equal-weighted portfolio of every member the factor could score.

| Factor | Mean IC | t-stat | Top fifth a year | Its universe | Difference | Volatility | Max drawdown | Turnover a month |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Value | 0.033 | 1.33 | 19.0% | 16.2% | +2.8% | 19.5% | −21.7% | 8% |
| Quality | −0.036 | −1.51 | 14.4% | 16.3% | −1.3% | 18.9% | −26.0% | 8% |
| Size (smaller) | 0.027 | 1.53 | 17.6% | 16.1% | +1.5% | 18.8% | −20.5% | 16% |
| Growth | 0.012 | 0.41 | 6.8% | 5.5% | +1.7% | 21.0% | −20.4% | 11% |
| Dividend yield | 0.019 | 0.75 | 20.3% | 16.1% | +3.9% | 18.9% | −23.7% | 8% |

The NIFTY 100 price index returned 10.7% a year over the same months.

**No factor predicted returns reliably.** Every information coefficient is
within two standard errors of zero, and none of the top-minus-bottom-fifth
spreads is significant. Over 41 months an IC of 0.03 cannot be told apart
from luck, so these are descriptions of one period, not evidence of
premiums.

**Cheap and high-yielding stocks did best, and they overlapped.** The value
portfolio's most-held stocks were public-sector banks, oil and gas, power and
metals (Canara Bank, ONGC, Bank of Baroda, Coal India, Hindalco, IOC), which
re-rated sharply in 2023–24. Coal India, ONGC, GAIL, Canara Bank and Bank of
Baroda were also among dividend yield's most-held, alongside IT services and
ITC. Value and dividend-yield scores had a rank correlation of 0.47
([comparison](multi-factor.md)). In the held-back 14
months both were level with their universe (value 8.2% against 8.6%,
dividend yield 8.6% against 8.5%).

**Quality was negative.** High return on equity and low debt lagged by 1.3%
a year, with an IC of −0.036 (t = −1.51): the same re-rating favoured
lower-quality, cyclical and state-owned companies. Quality's scores were
negatively correlated with value's (−0.24), as in most markets.

**Size had the strongest in-sample IC** (0.039, t = 2.36 over 27 months),
but it disappeared in the test period (0.003), which is what a chance result
looks like.

**The conclusions do not depend on the publication lag.** With fiscal years
assumed public four or six months after they end, the ICs were 0.025 and
0.021 for value, −0.035 and −0.035 for quality, and 0.018 and 0.028 for
growth. Doubling costs to 40 basis points per side lowers the value
portfolio to 18.5% a year; turnover is low (8% a month).

Over its full 55 months from May 2022 (dividends need only prices), the
dividend-yield portfolio returned 18.4% a year against 14.6% for its
universe, with an IC of 0.026 (t = 1.11).

## Definitions

Each score is computed at every month-end for the stocks that were Nifty 100
members that day, winsorised at the 1st and 99th percentiles and standardised.
A composite averages its standardised parts; a stock needs at least one.

| Factor | Score (higher is better) | Rules |
| --- | --- | --- |
| Value | Average of earnings yield (profit from continuing operations ÷ market value) and book-to-price (shareholders' equity ÷ market value) | [value_study.json](../../examples/value_study.json) |
| Quality | Average of return on equity (profit ÷ equity) and low leverage (minus debt ÷ equity). Financial Services companies are scored on return on equity alone, because a bank's or insurer's borrowing is its business | [quality_study.json](../../examples/quality_study.json) |
| Size | Minus the logarithm of market value: within the Nifty 100, the smaller large caps score higher | [size_study.json](../../examples/size_study.json) |
| Growth | Average of revenue growth and profit growth over the previous fiscal year (profit growth only when the earlier profit was positive), each winsorised at the 5th and 95th percentiles | [growth_study.json](../../examples/growth_study.json) |
| Dividend yield | Dividends over the last 12 months, each as a fraction of the share price the day before it went ex-dividend | [dividend_yield_study.json](../../examples/dividend_yield_study.json) |

Every study then follows the momentum study's rules: the top fifth of stocks
in equal weights, rebalanced monthly, 20 basis points per side, a 6.5%
risk-free rate, and holding months from October 2025 held back as a test
period.

## Using statements without look-ahead

The statements come from the [fundamentals pipeline](../guides/fundamentals.md),
which records Yahoo Finance's figures but not when they were published. The
rules in [fundamental_data.json](../../examples/fundamental_data.json)
handle that and the other traps:

1. **Publication lag.** SEBI requires audited annual results within 60 days
   of the year end, so a fiscal year is used from the month three months
   after it ends: a March 2025 year from the end of June 2025. Each study
   also reports its IC with lags of four and six months, to show whether the
   result depends on that assumption. A fiscal year is dropped 18 months
   after it ends, so a company that stops reporting does not keep old
   figures.
2. **Market value on the right share basis.** Market value is the traded
   price times shares outstanding. Yahoo restates share counts for later
   splits and bonus issues, which matches its split-adjusted prices; a split
   after the latest share count in the download (Tech Mahindra's in November
   2026) is applied from the price data. The check: per-share dividends
   times shares should equal the cash dividends in the cash-flow statement.
3. **Traded prices, not corrected ones.** The price corrections make returns
   continuous through demergers by scaling earlier prices down. For market
   value the scaling is undone, because before a demerger the company still
   owned the business it later gave away. The same is done for Siemens,
   whose demerger Yahoo had adjusted itself.
4. **Demergers.** After a material demerger (more than a tenth of the value
   leaving: Tata Motors in October 2025, Vedanta in April 2026, Siemens in
   April 2025) the latest statements describe a larger company than the share
   price. Statement-based scores are left out from the ex-date until the first
   fiscal year that ends after it is public.
5. **Profit from continuing operations.** Net profit including discontinued
   operations counts one-off demerger gains as earnings: ₹840 billion at
   Tata Motors in FY2026 and ₹150 billion at ITC in FY2025. Continuing
   operations exclude them.
6. **Changed fiscal calendars.** A year that is not 12 months after the
   previous one (Nestlé India's 15-month year to March 2025, Ambuja Cements'
   to March 2024) gives no profit or revenue, only balance-sheet items.

## Data checks

- **Coverage.** Statements for 141 of the 146 companies; 97% of member-months
  have value, quality and size scores. HDFC Ltd, MindTree, Piramal
  Enterprises and the Tata Motors DVR no longer exist; Infosys was rejected
  because Yahoo reports its statements in US dollars (it files in the US),
  and mixing currencies would misstate its ratios.
- **Share basis.** Per-share dividends from the price data times shares from
  the statements matched cash dividends paid: median ratio 1.00 over 466
  company-years, 95% within 25%. The outliers are holding companies whose
  consolidated cash flow includes dividends paid by listed subsidiaries to
  outside shareholders (Bajaj Finserv, Grasim) and timing differences.
- **Splits.** One split postdates Yahoo's share counts (Tech Mahindra, 2-for-1
  on 30 November 2026) and is applied.
- **Demergers.** 41 stock-months of statement-based scores are left out after
  the Tata Motors, Vedanta and Siemens demergers. Market values before them
  match the sourced traded previous closes exactly.
- **Changed calendars.** ACC, Ambuja Cements, Nestlé India and P&G Hygiene
  have a fiscal year that is not 12 months after the previous one; their
  profit and revenue for that year are not used.
- **One-off gains remain.** Profit from continuing operations still includes
  exceptional items: Vodafone Idea's FY2026 profit of ₹346 billion (mostly a
  one-off; Yahoo's normalised figure is a ₹6 billion loss) gives it a 27%
  earnings yield from July 2026. The rules were fixed before this was seen, so
  it is reported rather than changed; it affects one stock for five months.

## Limitations

- **Short history.** Statements start with fiscal years ending in 2023, so
  value, quality and size scores start in mid-2023 and growth a year later:
  about three and a half years of monthly data at most, in one market regime.
- **Restatement bias.** Yahoo keeps one version of each year. Around mergers
  and demergers, earlier years can be restated to describe the company as it
  was later redrawn, and restated years sit next to unrestated ones:
  Vedanta's FY2025 revenue covers only the businesses it kept (₹616 billion)
  while FY2024 covers all of them (₹1,418 billion), so its revenue growth
  looks like −57%, and its FY2025 profit from continuing operations is
  ₹37 billion against ₹150 billion in total.
- **Assumed publication dates.** Most companies publish within the 60 days,
  some sooner; the three-month lag is conservative but not exact.
- **Vendor data.** Yahoo's figures are not audited by this project beyond the
  checks above; outliers are limited by winsorising, not removed.
- **The NIFTY 100 is a price index,** so it trails the total-return
  portfolios by roughly its dividend yield. The equal-weighted universe, on
  the same basis, is the fair comparison.
