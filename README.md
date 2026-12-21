# Indian Equity Quantitative Research Platform

[![CI](https://github.com/tanaymkr/Equity-Research-Quantitative-Portfolio-Analytics-Platform/actions/workflows/ci.yml/badge.svg)](https://github.com/tanaymkr/Equity-Research-Quantitative-Portfolio-Analytics-Platform/actions/workflows/ci.yml)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)

Factor research, index construction and portfolio risk on Indian large caps,
built on point-in-time data. The platform rebuilds the Nifty 100 as it stood
on every date since March 2022, corrects vendor price errors from sourced
corporate-action data, and uses each company's financial statements only
once they were public. On that base it tests seven factors (momentum, low
volatility, value, quality, size, growth, dividend yield) and a multi-factor
composite, publishes rules-based indices and runs a portfolio-construction
and risk study, all with costs and held-back test periods.

Built by [Tanay Malekar](https://github.com/tanaymkr).

## Findings

| Study | Result (point-in-time Nifty 100; May 2022 – Nov 2026 unless stated) |
| --- | --- |
| [Momentum](docs/research/momentum-study.md) | No predictive power (information coefficient 0.003, t = 0.12). The top fifth returned 6.1% a year after costs against 12.9% for equal weights and 10.0% for the index. Using today's index list for every year instead would have shown 20.4%: survivorship bias of **14 points a year**, measured |
| [Low volatility](docs/research/low-volatility-study.md) | No return prediction (IC 0.019, t = 0.59), but lower risk: 14.1% volatility against 15.3% for the index, for 10.4% a year against 9.5% |
| [Factor indices](docs/indices/factor-indices.md) | Two quarterly rules-based indices. **Low Volatility 20:** 13.3% a year at 11.1% volatility (beta 0.72, Sharpe 0.61) against 12.8% at 13.2% for the NIFTY 100. **Momentum 20:** 13.1% at 18.7% volatility with a −33.7% drawdown |
| [Portfolio construction](docs/research/portfolio-study.md) | Five weighting schemes on one signal. Minimum variance cut volatility by a quarter and lost least in every stress test; optimising hard on a weak signal did worst. Risk forecasts were within 6% of realised volatility |
| [Value, quality, size, growth, dividends](docs/research/fundamental-factors.md) | Built on point-in-time statements (Jul 2023 – Nov 2026, total returns). No factor significant. Value (+2.8% a year after costs against its universe) and dividend yield (+3.9%) led, on the 2023–24 re-rating of state-owned and cyclical companies; quality lagged (−1.3%) |
| [Factor comparison and multi-factor](docs/research/multi-factor.md) | Seven factors on the same 41 months. A four-factor composite (value, quality, momentum, low volatility) was well diversified, with component correlations of −0.24 to 0.16, but returned 1.6% a year less than its universe; no weighting scheme beat equal weights |

## What the platform does

- **Point-in-time universe.** Every Nifty 100 list since March 2022 rebuilt
  from 13 dated NSE changes, each checked against the next; prices for all
  146 companies that were members, including the 46 that have since left
  ([method](docs/guides/universe.md#historical-membership-point-in-time-universe)).
- **Audited prices.** An audit of vendor data found unadjusted and
  over-adjusted demergers (Tata Motors, Vedanta, Motherson) and a mis-dated
  bonus adjustment (Trent). Each is corrected with a sourced factor that is
  checked against the vendor series before it is applied
  ([method](docs/guides/price-data.md#corporate-action-corrections)).
- **Factor research the way practitioners do it.** Rules fixed in a file
  before the first run; information coefficient, quintile spreads, decay and
  robustness first; then a backtest with turnover, transaction costs and a
  held-back test period.
- **Index construction.** Methodology files covering eligibility, buffers,
  capping and a review calendar with a one-month announcement lag; daily
  index levels, review history and factsheets.
- **Portfolio construction and risk.** Equal, inverse-volatility,
  minimum-variance and mean-variance weights with position caps; Ledoit–Wolf
  shrinkage covariance (verified against scikit-learn); VaR, Expected
  Shortfall, beta, stress tests, risk-forecast checks and factor attribution.
- **Fundamental factors without look-ahead.** Annual statements for all 146
  companies, used three months after each fiscal year ends (SEBI's 60-day
  rule plus a margin, with 4- and 6-month checks); market values from traded
  prices and restated share counts, verified against dividends paid (median
  ratio 1.00); demergers and changed fiscal calendars handled
  ([method](docs/research/fundamental-factors.md#using-statements-without-look-ahead)).
- **Point-in-time financial statements.** Every filing version stored with
  its publication date and reconciled before loading; ratios, company
  comparison and a screener (sample data for two companies).
- **Tested.** 200 automated tests run in continuous integration on every
  push, including synthetic markets with planted effects that the studies
  must find.

## Screenshots

<table>
  <tr>
    <td width="50%"><img src="docs/images/low-volatility-index.png" alt="Nifty 100 Low Volatility 20 index factsheet"><br><sub>Index factsheet: Nifty 100 Low Volatility 20</sub></td>
    <td width="50%"><img src="docs/images/portfolio-study.png" alt="Portfolio construction and risk study"><br><sub>Portfolio construction and risk</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/images/momentum-study.png" alt="Momentum study on the point-in-time Nifty 100"><br><sub>Momentum study on the point-in-time Nifty 100</sub></td>
    <td width="50%"><img src="docs/images/nifty100-prices.png" alt="Nifty 100 price coverage report"><br><sub>Price coverage against the NIFTY 100 benchmark</sub></td>
  </tr>
  <tr>
    <td colspan="2"><img src="docs/images/factor-comparison.png" alt="Seven factors and a multi-factor composite compared"><br><sub>Factor comparison: seven factors and a multi-factor composite on the same 41 months</sub></td>
  </tr>
</table>

## Status

| Area | Status | What exists |
| --- | --- | --- |
| Financial data (SQL) | ✅&nbsp;Done | Filing versions, publication dates, as-of queries, reconciliation checks, ingestion audit trail |
| Fundamental analysis and screening | ✅&nbsp;Done | Ratios, company comparison, configurable screener |
| Price data and corrections | ✅&nbsp;Done | Immutable snapshots, sourced corporate-action corrections, benchmark-calendar returns |
| Point-in-time universe | ✅&nbsp;Done | Nifty 100 membership on every date since March 2022, former members' prices |
| Factor studies | ✅&nbsp;Done | Momentum and low volatility: IC, quintiles, decay, robustness, backtests with costs and test periods |
| Factor indices | ✅&nbsp;Done | Momentum 20 and Low Volatility 20: methodology, daily levels, reviews, factsheets |
| Portfolio construction and risk | ✅&nbsp;Done | Five weighting schemes, shrinkage covariance, VaR / ES, stress tests, attribution |
| Fundamentals for the universe | ✅&nbsp;Done | Annual statements for all 146 companies (FY2023–FY2026), coverage and consistency checks, NSE industries |
| Fundamental and multi-factor studies | ✅&nbsp;Done | Value, quality, size, growth, dividend yield; a comparison of every factor; a multi-factor composite and portfolio |

## How it fits together

```mermaid
flowchart LR
    NSE[NSE index lists<br/>and dated changes] --> UV[(Point-in-time<br/>universe)]
    YF[Daily prices] --> MK[(Price data)]
    CA[Sourced corporate<br/>actions] --> MK
    UV --> MK
    MK --> FS[Factor studies]
    UV --> FS
    YS[Annual statements] --> FD2[(Fundamentals)] --> FS
    FS --> IDX[Factor indices]
    FS --> PF[Portfolio construction<br/>and risk]
    AR[Annual reports] --> FD[(Financial data)] --> FA[Fundamental analysis<br/>and screener]
```

See [the architecture](docs/PLATFORM_ARCHITECTURE.md).

## Quick start

Requires Python 3.11 or later.

```bash
git clone https://github.com/tanaymkr/Equity-Research-Quantitative-Portfolio-Analytics-Platform.git
cd Equity-Research-Quantitative-Portfolio-Analytics-Platform
python -m pip install -e .

# Data (needs an internet connection)
python scripts/run_universe.py --download    # current Nifty 100 list
python scripts/run_universe_history.py       # add every former member since March 2022
python scripts/run_price_pipeline.py --download --skip-unavailable --config outputs/universe/NIFTY100/market_config_history.json --output outputs/prices/NIFTY100_HISTORY
python scripts/run_fundamentals_pipeline.py --download   # annual statements for all 146 companies

# Research (reads the saved prices)
python scripts/run_factor_study.py --rules examples/momentum_study.json
python scripts/run_factor_study.py --rules examples/low_volatility_study.json
python scripts/run_factor_index.py
python scripts/run_portfolio_study.py
python scripts/run_factor_study.py --rules examples/value_study.json   # also quality, size, growth, dividend_yield, multi_factor
python scripts/run_factor_comparison.py
python scripts/run_portfolio_study.py --rules examples/portfolio_multi_factor.json --output outputs/research/portfolio_multi_factor

# Financial statements
python scripts/run_company_analysis.py
python scripts/run_screener.py
```

Reports are written to `outputs/` (not committed). On Windows, double-click
`scripts/Run_Universe.bat`, then `scripts/Run_Universe_History_Prices.bat`
and `scripts/Run_Fundamentals.bat` for the data, then `scripts/Run_All_Research.bat` for every study, index and
report. Each step also has its own launcher.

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
  universe/      NSE index membership, historical lists, company master
  market/        price snapshots, corporate-action corrections, returns
  fundamentals/  annual statements for the universe: download, storage, checks
  research/      signals, analysis, backtests, indices, portfolio and risk
  data/          financial-statement database, as-of queries, comparison
  financials/    statement contract, reconciliation, ratios
  screening/     fundamental screener
scripts/         command-line entry points and Windows launchers
examples/        sourced inputs and the rules of every study and index
tests/           automated tests
docs/            write-ups, guides and method notes
```

## Design decisions

- **No survivorship bias.** Research uses the index list in force on each
  date, rebuilt from NSE's dated changes; the momentum study measured the
  bias this removes at 14 points a year.
- **Rules before results.** Every study and index has a rules file fixed
  before its first run, a held-back test period and a robustness check that
  is reported, not used to choose.
- **Analyse before backtesting.** A signal is judged by its information
  coefficient and quantile spreads first; a backtest shows what implementing
  it would have cost.
- **Publication date, not period end.** Financial facts are selected by when
  they became public ([data layer](docs/DATA_LAYER.md)).
- **Missing stays missing.** Prices and statements are never forward-filled
  in research; index valuation uses the last traded price, as index
  providers do, and reports how often.
- **Immutable, auditable storage.** New information becomes a new version;
  every import records the exact source bytes and their hash.

## Documentation

| Research | Guides | Method notes |
| --- | --- | --- |
| [Momentum study](docs/research/momentum-study.md) | [Research universe](docs/guides/universe.md) | [Architecture](docs/PLATFORM_ARCHITECTURE.md) |
| [Low-volatility study](docs/research/low-volatility-study.md) | [Price data](docs/guides/price-data.md) | [Data layer](docs/DATA_LAYER.md) |
| [Factor indices](docs/indices/factor-indices.md) | [Company financial analysis](docs/guides/company-analysis.md) | [Financial-analysis conventions](docs/FINANCIAL_ANALYSIS_METHODS.md) |
| [Portfolio construction and risk](docs/research/portfolio-study.md) | [Screener](docs/guides/screener.md) | [Roadmap](docs/ROADMAP.md) |
| [Fundamental factors](docs/research/fundamental-factors.md) | [Financial statements for the universe](docs/guides/fundamentals.md) | |
| [Factor comparison and multi-factor](docs/research/multi-factor.md) | | |

## Data sources

- **Index membership:** NSE's published constituent lists and NSE Indices
  press releases for every change (linked in the change file).
- **Prices:** Yahoo Finance's public chart endpoint, an unofficial source,
  with sourced corrections. Downloaded data is not committed.
- **Financial statements:** company annual reports, transcribed with page
  references and publication dates; for the whole universe, Yahoo Finance's
  public fundamentals series (about four fiscal years, restated, without
  publication dates), with industries from NSE's index files.

## Limitations

- About four and a half years of point-in-time history (from March 2022):
  one market regime, and too short to detect small effects reliably.
- Five former members (HDFC Ltd, MindTree, Piramal Enterprises, the Tata
  Motors DVR and ICICI Prudential Life) have no vendor prices while they
  were members, about 1.4% of member-months.
- Momentum, low volatility, the indices and the first portfolio study use
  price returns; the fundamental and multi-factor studies use total returns.
  Indices are equal or inverse-volatility weighted, with no sector limits.
- Financial statements for the whole universe cover four fiscal years
  (FY2023–FY2026) and are the vendor's restated figures, used with an
  assumed three-month publication lag
  ([guide](docs/guides/fundamentals.md#how-the-data-behaves)).
- Nothing here is investment advice.
