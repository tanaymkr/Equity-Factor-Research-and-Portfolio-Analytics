# Roadmap

The project builds a factor research platform for Indian equities, from
point-in-time data to published index methodologies and a portfolio study.
Each stage was finished, tested and documented before the next one started,
and each produces a result that can be read on its own. Stages 0–5 are done;
stages 6 and 7 need a source of financial statements for the whole universe.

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
| 3. Factor indices | Methodologies (eligibility, buffer, weighting, caps, quarterly reviews with a one-month announcement lag), daily levels, review history and factsheets for Momentum 20 and Low Volatility 20 | Done ([indices](indices/factor-indices.md)) |
| 4. Low volatility | Second price-based factor, analysed the same way | Done: lower risk, no return prediction ([study](research/low-volatility-study.md)) |
| 5. Portfolio construction and risk | Equal, inverse-volatility, minimum-variance and mean-variance weights with caps; Ledoit–Wolf shrinkage covariance; VaR, Expected Shortfall, drawdown, beta and stress tests; risk-forecast check; attribution | Done ([study](research/portfolio-study.md)). Sector exposure needs sector data |
| 6. Fundamentals for the universe | Annual statements for the ~150 companies that were members since 2022, through the normalized schema, with publication dates | Not started: needs a data source (below) |
| 7. Value, quality and multi-factor | Two fundamental factors added to the stage 5 portfolio | Not started: depends on stage 6 |

## What stages 6 and 7 need

Value (earnings or book value relative to price) and quality (return on
equity, leverage) need financial statements for every company that was a
member, dated by when each was published so a backtest never uses figures
before they were public. The database already stores that (filing versions
with publication dates); what is missing is the data. Options, roughly in
order of cost:

1. **Transcribe annual reports** into the normalized schema: accurate and
   dated, but about 150 companies × 5 years is a large manual job.
2. **Exchange XBRL filings** (NSE/BSE quarterly results): structured and
   dated, but needs a parser for each filing format.
3. **A paid vendor with point-in-time history** (for example CMIE Prowess or
   Capitaline): fastest, at a cost.

Free aggregator sites show today's restated figures without filing dates,
which would bring back exactly the look-ahead bias the platform avoids.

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
