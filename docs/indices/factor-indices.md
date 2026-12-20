# Nifty 100 Momentum 20 and Low Volatility 20

Two rules-based factor indices on the point-in-time Nifty 100, written and
calculated the way an index provider would: a fixed methodology, quarterly
reviews announced from data a month old, daily index levels and a record of
every review.

Run them: double-click `scripts/Run_Factor_Indices.bat`, or
`python scripts/run_factor_index.py`. Each index writes a factsheet
(`report.html`), daily levels (`levels.csv`) and every review's
constituents and weights (`reviews.json`) to `outputs/indices/<index>/`.

## Methodology

The rules are in [`examples/indices/nifty100_momentum_20.json`](../../examples/indices/nifty100_momentum_20.json)
and [`examples/indices/nifty100_low_volatility_20.json`](../../examples/indices/nifty100_low_volatility_20.json),
fixed before the indices were first calculated.

| Rule | Momentum 20 | Low Volatility 20 |
| --- | --- | --- |
| Parent index | Nifty 100, membership on each date [rebuilt from NSE changes](../guides/universe.md#historical-membership-point-in-time-universe) | Same |
| Eligibility | Member on the reference date and still a member on the effective date (NSE announces its changes about a month ahead); priced on the reference date; traded on at least 90% of the previous 126 sessions | Same |
| Signal | 12-1 momentum: price at month-end t−1 ÷ price at t−12 − 1 | Minus the annualised volatility of daily returns over 12 months |
| Standardisation | Winsorised at the 1st/99th percentiles and converted to z-scores across eligible stocks | Same |
| Selection | 20 highest scores; a current constituent stays while it ranks 30th or better | 20 lowest-volatility stocks, same buffer |
| Weighting | Equal (5% each) | Proportional to 1 ÷ volatility, capped at 10% with the excess spread pro rata |
| Review calendar | Quarterly. Reference date: last session of February, May, August and November. Effective: close of the last session of March, June, September and December | Same |
| Between reviews | Fixed shares, so weights drift with prices | Same |
| Calculation | Price return, base 1,000 on 30 June 2022 | Same |
| Corporate actions | Prices after the [sourced corrections](../guides/price-data.md#corporate-action-corrections); a missing day is valued at the last traded price | Same |

The one-month gap between reference and effective dates means each review
uses only data that would have been available when it was announced. The
buffer stops the index from trading on small rank changes. Market
capitalisation is not in the dataset, so neither index is cap-weighted;
NSE's own factor indices weight by free-float capitalisation adjusted by the
factor score.

## Results, 30 June 2022 to 11 December 2026 (18 reviews)

| Daily data | Momentum 20 | Low Volatility 20 | NIFTY 100 |
| --- | --- | --- | --- |
| Return a year | 13.1% | 13.3% | 12.8% |
| After 20 bps per side | 12.5% | 13.1% | – |
| Volatility | 18.7% | 11.1% | 13.2% |
| Sharpe (6.5% risk-free) | 0.35 | 0.61 | 0.47 |
| Maximum drawdown | −33.7% | −17.8% | −17.5% |
| Beta to NIFTY 100 | 1.20 | 0.72 | 1.00 |
| One-day VaR / ES, 95% | 1.93% / 2.86% | 1.11% / 1.56% | 1.30% / 1.89% |
| Turnover a review (one-way) | 35% | 10% | – |

| Calendar year | Momentum 20 | Low Volatility 20 | NIFTY 100 |
| --- | --- | --- | --- |
| 2022 (from 30 June) | 19.5% | 12.2% | 14.6% |
| 2023 | 24.1% | 31.1% | 20.0% |
| 2024 | 18.6% | 5.8% | 11.8% |
| 2025 | −0.5% | 11.1% | 9.0% |
| 2026 (to 11 December) | −2.7% | −0.8% | 0.4% |

**Low Volatility 20** matched the parent index's return with about 15% less
volatility and a beta of 0.72, so it had the best risk-adjusted result. It
lagged in the momentum-driven rally of 2024 and held up in 2025.

**Momentum 20** returned about the same as the parent index with 40% more
volatility and almost double the drawdown. It led in 2022–2024, the years of the
rally in state-owned, power and Adani stocks that the
[momentum study](../research/momentum-study.md) found its portfolio
concentrated in, and lagged after that rally ended. It did better here than the [monthly momentum study](../research/momentum-study.md)
(6.1% a year) because of the different start date, quarterly reviews and the
buffer. With an information coefficient near zero, that gap is better read
as path dependence than as evidence for the signal.

## Checks

- Final index levels were recomputed independently from the published
  review weights and daily prices, without the project's simulation code,
  and match (Momentum 20: 1,702.58; Low Volatility 20: 1,714.85, within
  weight rounding).
- Tests check the selection buffer, the review calendar, weight caps,
  drift, turnover and cost arithmetic by hand, and that a synthetic
  low-volatility index picks the calm stocks.

## Limitations

- About four and a half years of history; a published index would usually be
  back-tested over ten or more.
- Equal and inverse-volatility weights, not free-float capitalisation, so
  capacity and tracking cost for a real fund would differ.
- Price return only; dividends are excluded from both the indices and the
  NIFTY 100 comparison.
