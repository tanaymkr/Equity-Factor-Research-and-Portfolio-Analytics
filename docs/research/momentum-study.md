# Momentum in Indian large caps, 2022–2026

**Question.** Did stocks with the highest past 12-month returns (skipping the
latest month) go on to outperform other Nifty 100 stocks?

**Answer.** No. Over 53 months from May 2022 to September 2026 the signal had
no measurable relationship with next month's returns. A portfolio of the top
fifth beat the NIFTY 100 index, but by no more than an equal-weighted portfolio
of every stock, so the outperformance came from equal weighting and
survivorship bias rather than from momentum.

Run it yourself: double-click `scripts/Run_Momentum_Study.bat`, or
`python scripts/run_momentum_study.py`. The report is written to
`outputs/research/momentum/report.html`.

## Rules, fixed before the first run

All rules are in [`examples/momentum_study.json`](../../examples/momentum_study.json).

| Item | Rule |
| --- | --- |
| Universe | Nifty 100 constituents with daily prices from April 2021, after the [corporate-action corrections](../guides/price-data.md#corporate-action-corrections) |
| Signal | 12-1 momentum: price at month-end t−1 ÷ price at t−12 − 1; winsorised at the 1st/99th percentiles and standardised each month |
| Analysis | Spearman information coefficient (IC) with next month's return; average return by quintile; IC decay over 1–12 months |
| Portfolio | Top 20% by signal (19 stocks), equal weights, rebalanced on the last index session of each month |
| Costs | 20 basis points per side on every rupee traded (STT 0.10%, brokerage and exchange about 0.03%, stamp duty 0.015% on purchases, impact about 0.05%) |
| Returns | Price returns for stocks and index; dividends excluded from both |
| Test period | The final 12 holding months (October 2025 to September 2026) are reported separately |

## Results

### Signal analysis

| Period | Months | Mean IC | t-stat |
| --- | --- | --- | --- |
| Full period | 53 | −0.001 | −0.03 |
| In-sample | 41 | −0.000 | −0.01 |
| Test (held back) | 12 | −0.002 | −0.03 |

The highest-momentum fifth earned 1.88% a month on average and the lowest
fifth 1.90%: no spread. IC stays near zero at every horizon up to 12 months.

Other lookbacks, reported for robustness and not used to choose the signal,
tell the same story. The only notable result is short-term reversal: 3-1
momentum had a mean IC of −0.049 (t = −2.07), so stocks that rose most over
the previous quarter tended to lag the next month.

### Backtest (full period, 53 months)

| Series | Return a year | Volatility | Sharpe | Max drawdown |
| --- | --- | --- | --- | --- |
| Momentum, after costs | 20.3% | 23.0% | 0.60 | −25.4% |
| Momentum, before costs | 21.7% | 23.0% | 0.66 | −25.1% |
| Equal-weighted universe | 20.8% | 17.5% | 0.82 | −19.8% |
| NIFTY 100 index | 7.2% | 14.6% | 0.05 | −16.4% |

Momentum took more risk than the equal-weighted universe (23.0% against 17.5%
volatility) for slightly less return. One-way turnover averaged 24% a month
(about 2.9 times a year), so costs took 1.4 percentage points a year at 20 bps
and would take about 4 points at 60 bps.

In the held-back final 12 months the momentum portfolio returned −0.3% after
costs, against +3.5% for the equal-weighted universe and −6.2% for the index.

## Why the equal-weighted universe beats the index by 13 points a year

Two reasons, and the second is the larger:

1. **Equal weighting.** Smaller Nifty 100 members outperformed the largest ones
   over this period, and equal weighting holds more of them than the
   cap-weighted index does.
2. **Survivorship bias.** The universe is the list effective October 2026
   applied to earlier years. Every stock in it survived, and many entered the
   index *because* they had risen. Companies that fell out are missing. Any
   portfolio drawn from this list inherits that head start, which is why the
   strategy result cannot be compared with the index at face value.

The comparison between momentum and the equal-weighted universe is fairer,
since both draw on the same biased list. That comparison shows no momentum
effect.

## Checks

- Headline figures (mean IC, gross momentum return, equal-weighted and index
  returns) were recomputed independently from `prices.csv` without the
  project's code and match.
- Tests plant a momentum effect in synthetic prices and confirm the study
  finds it (IC above 0.3, top fifth ahead of the universe), and check the
  signal, IC, quintile, turnover, cost and performance arithmetic by hand.
- No holding month had a missing month-end price.

## Limitations

- Survivorship bias, above. Historical Nifty 100 lists are needed for an
  unbiased universe.
- Four and a half years of monthly data is one market regime and too short to
  detect a small IC reliably. Published Indian studies cover longer periods
  and wider universes; this result says momentum did not work in Nifty 100
  stocks *in this window*, not that it never works.
- Vendor prices with documented corrections; other errors may remain.
- Cost estimates; market impact rises with portfolio size.
