# Roadmap

The project builds a factor research platform for Indian equities, from
point-in-time data to published index methodologies and a portfolio study.
Each stage was finished, tested and documented before the next one started,
and each produces a result that can be read on its own. Every stage is
done.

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
| 5. Portfolio construction and risk | Equal, inverse-volatility, minimum-variance and mean-variance weights with caps; Ledoit–Wolf shrinkage covariance; VaR, Expected Shortfall, drawdown, beta and stress tests; risk-forecast check; attribution | Done ([study](research/portfolio-study.md)) |
| 6. Fundamentals for the universe | Annual statements for all 146 companies that were members since 2022 (FY2023–FY2026), kept as immutable downloads with coverage and consistency checks; the NSE industry of every company | Data pipeline done ([guide](guides/fundamentals.md)) |
| 7. Value, quality and multi-factor | Value, quality, size, growth and dividend-yield studies on point-in-time statements; every factor compared on the same months and total returns; a four-factor composite and its portfolio | Done: no factor significant in 41 months; value and dividend yield ahead, quality, momentum and low volatility behind ([factors](research/fundamental-factors.md), [comparison](research/multi-factor.md)) |

## How stages 6 and 7 get their data

Value (earnings or book value relative to price), quality (return on equity,
leverage), size, growth and dividend factors need statements for every
company that was a member, used only after they were public. The options
were, roughly in order of cost:

1. **Transcribe annual reports** into the normalized schema: accurate and
   dated, but about 150 companies × 5 years is a large manual job.
2. **Exchange XBRL filings** (NSE/BSE results): structured and exactly
   dated, but needs a parser for each filing format.
3. **A paid vendor with point-in-time history** (for example CMIE Prowess or
   Capitaline): fastest, at a cost.
4. **A free aggregator** (Yahoo Finance): quick, but only about four years,
   one restated version of each year and no publication dates.

The platform uses option 4 now and keeps option 2 as the upgrade path. The
missing publication dates are handled with a fixed lag: SEBI requires
audited annual results within 60 days of the year end, so a fiscal year is
treated as public three months after it ends, and results are checked with
longer lags. What a lag cannot remove is restatement bias, which the studies
report as a limitation ([guide](guides/fundamentals.md#how-the-data-behaves)).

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
- Infosys's statements are in US dollars on Yahoo and are left out of the
  statement-based factors.

## Next

- Parse NSE XBRL results for exact publication dates, figures as first
  published and history before FY2023.
- Sector-neutral versions of value and quality, now that every company has
  an NSE industry.
- A longer universe (Nifty 200 or 500) for more stocks per month, which
  shrinks the standard errors that make every result here inconclusive.
