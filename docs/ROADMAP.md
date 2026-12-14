# Roadmap

The project builds a factor research platform for Indian equities, from
point-in-time data to a published index methodology and portfolio study.
Each stage is finished, tested and documented before the next one starts,
and each produces a result that can be read on its own.

## Done

| Area | Delivered |
| --- | --- |
| Financial data | Company, source and annual-statement storage with units, currency, basis, publication dates and filing versions; reconciliation checks; an audit record of every ingestion run |
| Fundamentals | Growth, margins, ROE/ROA/ROCE, liquidity, leverage, coverage and cash conversion |
| Screening | Configurable filters on dated fundamentals |
| Price data | Immutable price snapshots, corporate actions, benchmark-calendar returns and coverage reports |
| Research universe | Nifty 100 membership as dated, immutable lists with a survivorship-bias guard; prices for all members since April 2021; an audit of vendor price errors |

## Stages

| Stage | Work | Result |
| --- | --- | --- |
| 0. Clean-up | Remove the company valuation code; add pandas and NumPy; README states only what exists | Done |
| 1. Corporate actions | Sourced corrections for the Vedanta and Tata Motors demergers and the Trent bonus issue, checked against the vendor series before they are applied | Done |
| 2. Momentum | Signal construction (winsorised, standardised), information coefficient, quintile spreads, signal decay; then a backtest with transaction costs and a held-back test period. Also corrected the over-adjusted Motherson demerger | Done: no momentum effect in 2022–2026 ([study](research/momentum-study.md)) |
| 2b. Point-in-time universe | Nifty 100 lists for every date since March 2022 rebuilt from dated NSE changes; prices for former members; study rerun | Done: survivorship bias measured at 14 points a year for momentum |
| 3. Momentum index | Written methodology (eligibility, selection, weighting, caps, rebalance dates), daily index levels, turnover, comparison with the Nifty 100 | Index methodology and levels |
| 4. Low volatility | Second price-based factor, analysed the same way | Factor comparison |
| 5. Portfolio construction and risk | Equal, signal, inverse-volatility and minimum-variance weights with caps; an optimiser with risk, turnover and position limits; shrinkage covariance; VaR, Expected Shortfall, drawdown, beta, sector exposure and stress tests; attribution | Portfolio study |
| 6. Fundamentals for the universe | Annual statements for the Nifty 100 through the normalized schema, with publication dates | Dated fundamentals |
| 7. Value, quality and multi-factor | Two fundamental factors added to the stage 5 portfolio | Full factor study |

## Research rules

- Analyse a signal before backtesting it; a signal with no information
  coefficient is not simulated.
- Fix rules before seeing results, and keep a held-back period untouched
  until the end.
- Report costs, turnover and limitations alongside every result, without
  selecting favourable periods.

## Known data limits

- Index membership is reconstructed from 31 March 2022; the September 2021
  review's press release is an image-only PDF not yet transcribed.
- Five former members have no vendor prices while they were members (about
  1.4% of member-months).
- Yahoo is missing six NIFTY 100 index days; returns spanning them are left
  missing rather than filled.
