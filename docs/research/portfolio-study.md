# Portfolio construction and risk

**Question.** Given one signal, how much does the choice of weighting scheme
matter, and what does each scheme do to risk?

**Answer.** It matters more for risk than for return. Minimum variance cut
volatility by a quarter (11.2% against 14.9% for equal weights) and lost the
least of the five schemes in every stress period, for the same return as the NIFTY 100 (10.3% a
year). Optimising hard on the signal was the worst choice, because the signal
carried no reliable information. No scheme beat owning every member in equal
weights.

Run it: double-click `scripts/Run_Portfolio_Study.bat`, or
`python scripts/run_portfolio_study.py`.

## Set-up

Rules are in [`examples/portfolio_study.json`](../../examples/portfolio_study.json),
fixed before the first run.

- **Signal:** the average of the standardised [momentum](momentum-study.md)
  and [low-volatility](low-volatility-study.md) scores, restandardised each
  month.
- **Universe:** point-in-time Nifty 100 members; rebalanced at every
  month-end from April 2022 to November 2026 (55 months).
- **Simulation:** daily, holding fixed shares between rebalances, 20 bps per
  side on every rupee traded, at most 10% in any stock, long-only.
- **Covariance:** the previous 252 sessions of daily returns, either the
  sample covariance or Ledoit–Wolf shrinkage towards a scaled identity.
  The shrinkage estimator matches scikit-learn's `LedoitWolf` to machine
  precision.

| Scheme | Holdings |
| --- | --- |
| Equal weight | Best 20 composite scores, 5% each |
| Inverse volatility | Best 20, weighted by 1 ÷ volatility |
| Minimum variance (shrinkage / sample) | Lowest-variance weights among the best 40 |
| Optimised | All members: maximise composite score − 10 × portfolio variance |

## Return and risk (daily, after costs)

| Scheme | Return a year | Volatility | Sharpe | Max drawdown | Beta | VaR 95% | ES 95% | Turnover a month |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Equal weight | 11.3% | 14.9% | 0.32 | −27.9% | 0.96 | 1.43% | 2.24% | 26% |
| Inverse volatility | 11.1% | 14.1% | 0.33 | −27.1% | 0.92 | 1.39% | 2.10% | 26% |
| Minimum variance (shrinkage) | 10.3% | 11.2% | 0.34 | −26.0% | 0.69 | 1.13% | 1.57% | 20% |
| Minimum variance (sample) | 10.2% | 11.2% | 0.33 | −26.3% | 0.68 | 1.14% | 1.57% | 21% |
| Optimised | 8.1% | 15.5% | 0.10 | −35.1% | 0.92 | 1.56% | 2.31% | 33% |
| Equal-weight members | 13.2% | 14.8% | 0.46 | −21.9% | 1.03 | 1.57% | 2.24% | – |
| NIFTY 100 index | 10.3% | 13.6% | 0.28 | −17.5% | 1.00 | 1.43% | 1.97% | – |

VaR and ES are one-day historical losses: VaR 95% is the loss exceeded on 5%
of days, and ES the average loss on those days.

## Stress periods

| Scheme | Adani–Hindenburg sell-off (24 Jan–28 Feb 2023) | Election results day (4 Jun 2024) | Largest NIFTY 100 fall (26 Sep 2024 peak to 28 Feb 2025) |
| --- | --- | --- | --- |
| Equal weight | −5.8% | −8.5% | −24.1% |
| Inverse volatility | −4.4% | −7.2% | −23.7% |
| Minimum variance (shrinkage) | −2.0% | −2.5% | −19.6% |
| Minimum variance (sample) | −2.0% | −2.4% | −19.7% |
| Optimised | −8.3% | −8.1% | −25.7% |
| Equal-weight members | −7.5% | −6.8% | −21.6% |
| NIFTY 100 index | −6.4% | −6.6% | −17.5% |

The largest fall is found from the data (the index's deepest peak-to-trough
decline). Every scheme built on the composite fell more than the index in it,
probably because the momentum half of the signal was holding the state-owned
and power stocks that had led the 2024 rally (see the
[momentum study](momentum-study.md)).

## Did the risk model forecast risk correctly?

At each rebalance the covariance matrix forecasts the portfolio's
volatility; this compares it with the volatility over the next month.

| Scheme | Forecast | Realised | Realised ÷ forecast | Shrinkage |
| --- | --- | --- | --- | --- |
| Minimum variance (shrinkage) | 9.8% | 10.3% | 1.05 | 8% |
| Minimum variance (sample) | 10.0% | 10.3% | 1.03 | 0% |
| Optimised | 13.3% | 14.1% | 1.06 | 8% |

Forecasts were within about 6%, slightly low as is usual for optimised
portfolios. With 252 days and at most 40 stocks the estimated shrinkage
intensity was small (8%), so the sample covariance was already well behaved
and the two minimum-variance versions are almost identical. Shrinkage matters
more with more stocks or shorter windows.

## Attribution

Monthly excess returns regressed on the market (NIFTY 100 minus the
risk-free rate) and the top-minus-bottom-fifth spreads from the two factor
studies:

| Scheme | Alpha a year (t) | Market | Momentum spread | Low-vol spread | R² |
| --- | --- | --- | --- | --- | --- |
| Equal weight | 2.4% (1.0) | 1.02 | 0.34 (t 5.7) | −0.01 | 0.92 |
| Minimum variance (shrinkage) | 0.9% (0.3) | 0.95 | 0.14 (t 2.2) | 0.17 (t 3.2) | 0.87 |
| Optimised | −0.4% (−0.1) | 1.06 | 0.32 (t 3.9) | −0.01 | 0.86 |

No scheme has significant alpha. The composite portfolios behave mostly like
the market plus a momentum tilt; minimum variance adds a genuine
low-volatility tilt. On monthly data the minimum-variance market loading
(0.95) is higher than its daily beta (0.69), a common effect when stocks do
not all react to news on the same day.

## Limitations

- 55 months; the comparison between schemes is clearer than any return
  ranking, which could change with a different period.
- No sector or capitalisation data, so there are no sector caps or
  sector-exposure reports.
- Price returns only; costs are estimates.
