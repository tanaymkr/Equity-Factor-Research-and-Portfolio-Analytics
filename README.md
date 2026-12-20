# Indian Equity Quantitative Research Platform

[![CI](https://github.com/tanaymkr/Equity-Research-Quantitative-Portfolio-Analytics-Platform/actions/workflows/ci.yml/badge.svg)](https://github.com/tanaymkr/Equity-Research-Quantitative-Portfolio-Analytics-Platform/actions/workflows/ci.yml)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)

A Python and SQLite platform for factor research on Indian listed equities.
It stores financial statements and index membership as of the date they were
public, holds five and a half years of audited daily prices for the Nifty 100,
and runs factor studies on them: signal analysis first, then a backtest with
costs and a held-back test period.

Built by [Tanay Malekar](https://github.com/tanaymkr).

## Highlights

- **Momentum study on a point-in-time universe.** 12-1 momentum on the
  Nifty 100 as it stood each month, May 2022 to November 2026: information
  coefficient 0.003 (t = 0.12). The top fifth returned 6.1% a year after
  costs, behind the equal-weighted universe (12.9%) and the index (10.0%).
  Using today's list for every year instead would have shown 20.4%: 14
  points of survivorship bias, measured
  ([write-up](docs/research/momentum-study.md)).
- **Point-in-time financial data.** Every filing version is stored with its
  publication date, so a query reconstructs what was public on any date
  rather than what is known today. Complete statements are loaded only after
  their balance-sheet, cash-flow and disclosure checks reconcile.
- **Point-in-time Nifty 100.** Every list since March 2022 rebuilt from 13
  dated NSE changes, each checked against the next; daily prices from April
  2021 for all 146 companies that were members, including the 46 that left
  ([method](docs/guides/universe.md#historical-membership-point-in-time-universe)).
- **Data-quality auditing.** Automated calendar checks and an audit of the
  vendor data that found unadjusted demergers, a mis-dated bonus adjustment
  and placeholder rows on market holidays ([findings](docs/guides/universe.md#price-data-problems-found-in-the-first-nifty-100-download)).
  The corporate-action errors are corrected with sourced factors, each checked
  against the vendor series before it is applied
  ([method](docs/guides/price-data.md#corporate-action-corrections)).
- **Fundamental analysis and screening.** Growth, margins, returns on
  capital, leverage and cash conversion from dated statements, with a
  configurable screener.
- **Tested.** 164 automated tests run in continuous integration on every push.

## Screenshots

<table>
  <tr>
    <td width="50%"><img src="docs/images/nifty100-prices.png" alt="Nifty 100 price coverage report"><br><sub>Nifty 100 price coverage against the NIFTY 100 benchmark</sub></td>
    <td width="50%"><img src="docs/images/company-comparison.png" alt="Reported financial comparison of two companies"><br><sub>Point-in-time comparison of reported fundamentals</sub></td>
  </tr>
</table>

## Status

| Area | Status | What exists |
| --- | --- | --- |
| Financial data (SQL) | ✅&nbsp;Done | Filing versions, publication dates, as-of queries, reconciliation checks, ingestion audit trail |
| Fundamental analysis | ✅&nbsp;Done | Growth, margins, ROE/ROA/ROCE, liquidity, leverage, cash conversion, company comparison |
| Screening | ✅&nbsp;Done | Configurable filters on dated fundamentals |
| Price data | ✅&nbsp;Done | Immutable price snapshots, corporate actions, benchmark-calendar returns |
| Research universe | ✅&nbsp;Done | Nifty 100 membership rebuilt for every date since March 2022, company master, survivorship guard |
| Corporate-action corrections | ✅&nbsp;Done | Sourced factors for the Vedanta, Tata Motors and Motherson demergers and the Trent bonus, verified against the vendor series |
| Momentum study | ✅&nbsp;Done | Point-in-time universe; signal, information coefficient, quintile spreads, decay, backtest with costs and a held-back test period |
| Momentum index | 🔜&nbsp;Next | Written methodology, daily index levels, turnover |
| Portfolio construction and risk | ⏳&nbsp;Planned | Weighting schemes, optimiser, VaR / Expected Shortfall, stress tests |
| Value and quality factors | ⏳&nbsp;Planned | Needs fundamentals for the whole universe |

Stages and research rules are in the [roadmap](docs/ROADMAP.md).

## How it fits together

```mermaid
flowchart LR
    AR[Annual reports] --> FD[(Financial data)]
    NSE[NSE index lists] --> UV[(Universe)]
    YF[Daily prices] --> MK[(Price data)]
    UV --> MK
    FD --> FA[Fundamental analysis] --> SC[Screener]
    MK -.-> SIG[Signals, backtests,<br/>index, portfolio<br/>planned]
    UV -.-> SIG
    FD -.-> SIG
```

Three separate SQLite databases hold financial statements, index membership
and prices. Each records when every fact became known, and nothing stored is
ever overwritten. See [the architecture](docs/PLATFORM_ARCHITECTURE.md).

## Quick start

Requires Python 3.11 or later.

```bash
git clone https://github.com/tanaymkr/Equity-Research-Quantitative-Portfolio-Analytics-Platform.git
cd Equity-Research-Quantitative-Portfolio-Analytics-Platform
python -m pip install -e .

python scripts/run_company_analysis.py   # load statements into SQL and compare companies
python scripts/run_screener.py           # fundamental screener
python scripts/run_momentum_study.py     # momentum study (needs the Nifty 100 prices below)
```

The research universe and prices need an internet connection:

```bash
python scripts/run_universe.py --download
python scripts/run_universe_history.py   # add every former member since March 2022
python scripts/run_price_pipeline.py --download --skip-unavailable --config outputs/universe/NIFTY100/market_config_history.json --output outputs/prices/NIFTY100_HISTORY
```

Reports are written to `outputs/` (not committed). On Windows, each step also
has a double-click launcher in `scripts/` (`Run_Company_Analysis.bat`,
`Run_Screener.bat`, `Run_Universe.bat`, `Run_Universe_Prices.bat`,
`Run_Universe_History_Prices.bat`, `Run_Price_Corrections.bat`, `Run_Price_Pipeline.bat`, `Run_Momentum_Study.bat`). Each opens its report when it finishes.

### Development

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
python -m pip install -e ".[dev]"
python -m pytest
python -m ruff check .
```

## Repository layout

```text
src/equity_analytics/
  data/          financial-statement database, as-of queries, comparison
  financials/    statement contract, reconciliation, validation, ratios
  screening/     fundamental screener
  research/      signals, signal analysis, backtests, study reports
  universe/      NSE index membership and company master
  market/        price snapshots, returns, reports
scripts/         command-line entry points and Windows launchers
examples/        sourced statements, configurations and reference outputs
tests/           automated tests
docs/            guides and method notes
notebooks/       walkthrough of the ratio engine
```

## Design decisions

- **Publication date, not period end.** Tega's FY2026 annual report was
  published on 28 August 2026, so a query as of 1 August 2026 must not see
  FY2026 figures. Queries select filings by publication date
  ([data layer](docs/DATA_LAYER.md)).
- **No survivorship bias.** Applying today's Nifty 100 to earlier years
  would include only companies that survived and grew. Research uses the list
  in force on each date, rebuilt from NSE's dated changes; the momentum study
  measured the bias this removes at 14 points a year
  ([universe](docs/guides/universe.md)).
- **Missing stays missing.** Prices and statements are never forward-filled
  or zero-filled; gaps are reported, not hidden.
- **Immutable, auditable storage.** New information becomes a new version;
  every import records the exact source bytes and their hash.
- **Analyse before backtesting.** Signals are judged by information
  coefficient and quantile spreads first, with rules fixed and a test period
  held back before any strategy result is reported.

## Documentation

| Guide | Method notes |
| --- | --- |
| [Company financial analysis](docs/guides/company-analysis.md) | [Data layer](docs/DATA_LAYER.md) |
| [Screener](docs/guides/screener.md) | [Financial-analysis conventions](docs/FINANCIAL_ANALYSIS_METHODS.md) |
| [Research universe](docs/guides/universe.md) | [Code walkthrough](docs/FINANCIAL_ANALYSIS_WALKTHROUGH.md) |
| [Price data](docs/guides/price-data.md) | [Tega FY2026 statements](docs/TEGA_FY2026_STATEMENTS.md) · [FY2024–25](docs/TEGA_FY2025_STATEMENTS.md) |
| [Momentum study](docs/research/momentum-study.md) | [Architecture](docs/PLATFORM_ARCHITECTURE.md) · [Roadmap](docs/ROADMAP.md) |

## Data sources

- **Financial statements:** company annual reports, transcribed with page
  references and publication dates (sources listed in each guide).
- **Index membership:** NSE's published constituent lists.
- **Prices:** Yahoo Finance's public chart endpoint, an unofficial source.
  Downloaded data is not committed to this repository.

## Limitations

- Financial statements are loaded for two companies (Tega Industries and
  VA Tech Wabag) plus a synthetic example; the Nifty 100 universe has prices
  but not yet fundamentals.
- Historical membership starts on 31 March 2022. Five former members (HDFC
  Ltd, MindTree, Piramal Enterprises, the Tata Motors DVR and ICICI
  Prudential Life) have no vendor prices while they were members, about 1.4%
  of member-months.
- Vendor price history reflects later adjustments, so it is not
  point-in-time. Known corporate-action errors are corrected; others may
  remain undetected.
- Nothing here is investment advice.
