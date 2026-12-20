# Momentum in Indian large caps, 2022–2026

**Question.** Did stocks with the highest past 12-month returns (skipping the
latest month) go on to outperform other Nifty 100 stocks?

**Answer.** No. Over 55 months from May 2022 to November 2026, using the
Nifty 100 as it actually stood each month, the signal had no relationship
with next month's returns. A portfolio of the top fifth returned 6.1% a year
after costs, behind both an equal-weighted portfolio of every member (12.9%)
and the NIFTY 100 index (10.0%).

An earlier version of this study used today's index list for every year and
reported 20.3% a year for momentum. Almost all of that came from survivorship
bias ([below](#what-survivorship-bias-did-to-the-first-version)).

Run it yourself: double-click `scripts/Run_Universe_History_Prices.bat`, then
`scripts/Run_Momentum_Study.bat`. The report is written to
`outputs/research/momentum/report.html`.

## Rules

All rules are in [`examples/momentum_study.json`](../../examples/momentum_study.json).
The signal, portfolio, cost and test-period rules were fixed before the first
run; the universe was later corrected to point-in-time membership, and
nothing else changed.

| Item | Rule |
| --- | --- |
| Universe | Nifty 100 members on each date, rebuilt from [dated NSE changes](../guides/universe.md#historical-membership-point-in-time-universe), with prices after the [corporate-action corrections](../guides/price-data.md#corporate-action-corrections) |
| Signal | 12-1 momentum: price at month-end t−1 ÷ price at t−12 − 1; winsorised at the 1st/99th percentiles and standardised each month across members |
| Analysis | Spearman information coefficient (IC) with next month's return; average return by quintile; IC decay over 1–12 months |
| Portfolio | Top 20% of members by signal (19–20 stocks), equal weights, rebalanced on the last index session of each month |
| Costs | 20 basis points per side on every rupee traded (STT 0.10%, brokerage and exchange about 0.03%, stamp duty 0.015% on purchases, impact about 0.05%) |
| Returns | Price returns for stocks and index; dividends excluded from both |
| Test period | Holding months ending on or after 1 October 2025 (14 months) are reported separately |

## Results

### Signal analysis

| Period | Months | Mean IC | t-stat |
| --- | --- | --- | --- |
| Full period | 55 | 0.003 | 0.12 |
| In-sample | 41 | 0.010 | 0.34 |
| Test (held back) | 14 | −0.018 | −0.45 |

The highest-momentum fifth earned 0.83% a month on average, the lowest of the
five, against 1.14% for the lowest-momentum fifth. IC stays within ±0.02 at
every horizon up to 12 months.

Other lookbacks, reported for robustness and not used to choose the signal,
agree. The one significant result is short-term reversal: 3-1 momentum had a
mean IC of −0.046 (t = −2.09), so stocks that rose most over the previous
quarter tended to lag the next month.

### Backtest (full period, 55 months)

| Series | Return a year | Volatility | Sharpe | Max drawdown |
| --- | --- | --- | --- | --- |
| Momentum, after costs | 6.1% | 21.7% | −0.02 | −29.5% |
| Momentum, before costs | 7.5% | 21.7% | 0.05 | −29.0% |
| Equal-weighted universe | 12.9% | 17.1% | 0.37 | −21.2% |
| NIFTY 100 index | 10.0% | 15.4% | 0.23 | −16.4% |

Momentum took more risk than either comparison for less return. One-way
turnover averaged 27% a month (about 3.2 times a year); costs took 1.4
percentage points a year at 20 bps and would take 4.1 points at 60 bps.

In the held-back final 14 months the momentum portfolio returned −4.8% a year
after costs, against +7.0% for the equal-weighted universe and +5.8% for the
index.

## What survivorship bias did to the first version

The first version used the October 2026 list for every month. Rerun on the
same prices and period, the two versions compare as follows:

| Return a year, May 2022 – Nov 2026 | Today's list for every year | List in force each month | Bias |
| --- | --- | --- | --- |
| Momentum, after costs | 20.4% | 6.1% | +14.3 points |
| Equal-weighted universe | 22.1% | 12.9% | +9.2 points |
| NIFTY 100 index | 10.0% | 10.0% | none |

Today's list contains every company that rose enough to join the index and
none that fell out. Momentum was hit hardest because it buys recent winners,
and the biased list let it hold future index entrants during the rise that got
them in. With the correct lists, the equal-weighted universe still beats the
index by 2.9 points a year, a plausible small-versus-large effect rather than
the 12 points the biased version showed.

## Data coverage

- Membership is rebuilt from 13 dated NSE changes since 31 March 2022; every
  rebuilt list has 100 members (101 while Tata Motors' DVR shares were a
  separate constituent).
- 98.6% of member-months have prices (5,631 of 5,711). Yahoo Finance serves
  no prices for four delisted or merged securities (HDFC Ltd, MindTree,
  Piramal Enterprises and the Tata Motors DVR) and only from July 2026 for
  ICICI Prudential Life, so these are left out while they were members.

## Checks

- The headline figures (mean IC, gross momentum return, equal-weighted
  return) were recomputed independently from `prices.csv` and the change file
  without the study's code, and match.
- The run on the project owner's computer and the run here produce identical
  results.
- Tests plant a momentum effect in synthetic prices and confirm the study
  finds it, check that membership switches on the effective date, and check
  the IC, quintile, turnover, cost and performance arithmetic by hand.

## Limitations

- Members without vendor prices (above) leave a small residual bias.
- About four and a half years of monthly data: one market regime, and too
  few observations to detect a small IC. This says momentum did not work in
  Nifty 100 stocks in this window, not that it never works.
- Vendor prices with documented corrections. The ITC Hotels (January 2025)
  and Kwality Wall's (December 2025) demergers each appear as a one-day fall
  of about 5% in the parent; corrections that small cannot yet be verified
  against the vendor series and are not applied.
- Cost estimates; market impact rises with portfolio size.
