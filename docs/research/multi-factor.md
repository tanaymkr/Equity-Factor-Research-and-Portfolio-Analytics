# Seven factors compared, and a multi-factor portfolio

Stage 7 puts every factor on the same footing: the same months (July 2023 to
November 2026, 41 holding months), total returns, costs and point-in-time
Nifty 100. It then combines four of them into a multi-factor score and runs
it through the [portfolio-construction study](portfolio-study.md).

![Factor comparison report](../images/factor-comparison.png)

Run it with `scripts/Run_Fundamental_Factors.bat`, or
`python scripts/run_factor_comparison.py`. The report is written to
`outputs/research/factor_comparison/`.

## Side by side

After costs, top fifth by score against the equal-weighted stocks each factor
could score. Growth needs two fiscal years and starts in July 2024.

| Factor | Mean IC | t-stat | Top fifth a year | Difference | Volatility | Sharpe | Turnover a month |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Value | 0.033 | 1.33 | 19.0% | +2.8% | 19.5% | 0.64 | 8% |
| Quality | −0.036 | −1.51 | 14.4% | −1.3% | 18.9% | 0.42 | 8% |
| Momentum | −0.003 | −0.09 | 11.7% | −3.2% | 20.7% | 0.25 | 26% |
| Low volatility | 0.010 | 0.25 | 9.6% | −6.2% | 14.8% | 0.21 | 13% |
| Size (smaller) | 0.027 | 1.53 | 17.6% | +1.5% | 18.8% | 0.59 | 16% |
| Growth (29 months) | 0.012 | 0.41 | 6.8% | +1.7% | 21.0% | 0.02 | 11% |
| Dividend yield | 0.019 | 0.75 | 20.3% | +3.9% | 18.9% | 0.73 | 8% |
| **Multi-factor** | −0.001 | −0.06 | 14.0% | −1.6% | 18.9% | 0.40 | 20% |

Equal weights across members returned about 16% a year and the NIFTY 100
price index 10.7%. Momentum and low volatility were first studied on price
returns from 2022 ([momentum](momentum-study.md),
[low volatility](low-volatility-study.md)); here they are on total returns
over the shorter window, so their figures differ.

**No factor, single or combined, predicted returns with statistical
confidence** in these 41 months. What did well was what the 2023–24
re-rating of state-owned and cyclical companies rewarded: cheap stocks,
high dividends and the smaller large caps. Quality, momentum and low
volatility lagged.

## How related the factors are

Average cross-sectional rank correlation of scores:

| | Value | Quality | Momentum | Low vol | Size | Div. yield |
| --- | --- | --- | --- | --- | --- | --- |
| Value | 1 | −0.24 | −0.04 | −0.05 | −0.09 | 0.47 |
| Quality | −0.24 | 1 | −0.06 | 0.16 | 0.03 | 0.24 |
| Momentum | −0.04 | −0.06 | 1 | −0.14 | −0.12 | 0.06 |
| Low volatility | −0.05 | 0.16 | −0.14 | 1 | −0.29 | 0.16 |
| Size | −0.09 | 0.03 | −0.12 | −0.29 | 1 | −0.06 |
| Dividend yield | 0.47 | 0.24 | 0.06 | 0.16 | −0.06 | 1 |

Value and dividend yield are close relatives (0.47); value and quality pull
against each other (−0.24); low volatility is the opposite of small size
(−0.29). The four factors in the composite are nearly uncorrelated with one
another (−0.24 to 0.16), which is what a composite needs. The correlations of
their monthly top-minus-bottom returns tell the same story (value against
quality −0.31, low volatility against size −0.51).

## The multi-factor score

The average of the standardised value, quality, momentum and low-volatility
scores, equally weighted and fixed before the first run
([multi_factor_study.json](../../examples/multi_factor_study.json)); a stock
needs three of the four. These are the four factors with the longest record
in the academic and index literature. Size, growth and dividend yield are not
included: size is a characteristic more than a premium within the largest
100 companies, growth has the shortest history here, and dividend yield
largely repeats value.

The composite was diversified but not profitable: an IC of −0.001, a top
fifth 1.6% a year behind its universe, and 20% turnover a month. Combining
factors cancels their noise, but it also mixes value's gain with quality's,
momentum's and low volatility's losses over this period. In the held-back 14
months it returned 2.1% a year against 8.8%.

## Multi-factor portfolio

The same five weighting schemes and limits as the
[portfolio study](portfolio-study.md)
([portfolio_multi_factor.json](../../examples/portfolio_multi_factor.json)),
on total returns, June 2023 to November 2026:

| Scheme | Return a year | Volatility | Beta | Max drawdown |
| --- | --- | --- | --- | --- |
| Equal weight (top 20) | 15.3% | 16.6% | 1.06 | −25.5% |
| Inverse volatility (top 20) | 14.1% | 15.3% | 0.99 | −25.3% |
| Minimum variance, shrinkage (top 40) | 7.8% | 11.2% | 0.69 | −27.1% |
| Minimum variance, sample (top 40) | 7.9% | 11.2% | 0.69 | −26.9% |
| Optimised | 14.5% | 17.1% | 1.03 | −29.6% |
| Equal-weight members | 16.7% | 15.2% | 1.05 | −21.7% |
| NIFTY 100 (price) | 11.0% | 13.6% | 1.00 | −17.5% |

No scheme beat owning every member equally. Minimum variance again cut
volatility by about a third and lost least on election-results day (−2.4%
against −6.6% for the index) and in the index's largest fall (−17.8%, from
September 2024 to February 2025), but gave up half the return. Regressing
monthly returns on the market and the four factors' spreads shows the
equal-weight and optimised portfolios loading on value (0.26 and 0.42) and
momentum (0.30 and 0.38), as designed, with no significant alpha.

## What this shows

Over three and a half years of point-in-time Indian large-cap data, the
classic factors did not deliver reliable premiums, and combining them did not
help. That is consistent with two things: the window is too short to measure
premiums of a few percent a year, and it was dominated by one theme. The
platform's value is that it gets these answers without the usual biases:
point-in-time membership, publication lags, traded market values, demergers
and costs are all handled, and the rules were fixed before the results were
seen. See [the fundamental factors](fundamental-factors.md) for the data
handling and limitations.
