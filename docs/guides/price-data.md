# Historical price data

Downloads daily prices into a SQLite store of immutable, dated snapshots and
builds an audited return comparison against a benchmark index. The
[research universe guide](universe.md) uses this layer for all Nifty 100
members; the small example below covers Tega, Wabag and the NIFTY 50.

## Run

On Windows, double-click `scripts/Run_Price_Pipeline.bat`. It downloads the
data and opens `outputs/prices/report.html`. From a terminal:

```bash
python scripts/run_price_pipeline.py --download
```

Python 3.11+; no third-party runtime packages.

The example configuration covers 2024-04-01 through 2026-09-28 (exclusive end 2026-09-29), using TEGA.NS, WABAG.NS and ^NSEI. Edit `examples/market_config.json` to change the dates. Use a completed trading-day range; downloading today's unfinished session can capture provisional values. Availability varies by provider; requested dates are not a promise of complete coverage.

## Outputs

- `outputs/data/market.sqlite`: instrument master, immutable retrieval snapshots, daily prices and corporate actions.
- `outputs/prices/downloads/`: normalized input JSON, including the original provider response, under content-hash filenames.
- `prices.csv`: close, adjusted close, volume, currency and retrieval metadata.
- `returns.csv`: simple decimal returns between consecutive benchmark observations. Weekends can make intervals longer than one calendar day.
- `corporate_actions.csv`: provider dividend amounts and split ratios (new shares / old shares), retained as evidence.
- `price_corrections.csv`: each sourced correction, the vendor's one-day move it removed and the move left after correcting (see below).
- `summary.json` and `report.html`: source lineage, coverage, endpoint returns and missing-interval counts.

Generated outputs and databases remain ignored by Git. Commit source/config/tests/docs, not downloaded data.

## Conventions

The default comparison uses **price returns**: Yahoo split-adjusted Close for equities and the NIFTY 50 price index level. This excludes dividends. Adjusted Close is also stored; the provider describes it as split/dividend adjusted. Vendor corporate actions are not reapplied to these prices; the sourced corrections below are the only adjustments. The adapter checks ticker, currency, instrument type and array lengths, maps timestamps into the exchange timezone, and validates finite positive prices, nonnegative volumes and unique ascending dates.

The total-return proxy option requires an explicitly classified total-return index benchmark and dividend-adjusted equity observations. **^NSEI is not configured as a total-return index.** Renaming it will not produce TRI data; obtain a genuine TRI series before enabling that comparison.

Missing prices and returns remain null (blank in CSV). There is no forward fill, zero substitution, or adjusted-close fallback when Close is missing. This differs intentionally from the fundamental screener's missing-metric-as-zero policy. Both endpoints are required for each interval. An endpoint cumulative return can still be available when intermediate prices are missing: always inspect missing-interval counts.

The benchmark's rows propose the comparison calendar; this is not yet an official NSE holiday/session calendar. Two kinds of row are dropped and listed under "Calendar checks" in the report and `calendar_checks` in `summary.json`: dates where no series has a price (a listed holiday, or a session not yet final), and dates where the benchmark is blank and every priced series repeats its previous price exactly (vendor placeholder rows on a holiday). A date where the benchmark is blank but stocks moved is a real session: it is kept, listed as a benchmark gap, and only the benchmark's returns around it are missing. "Priced dates" counts dates with an actual price, not blank vendor rows. Missing sessions absent from all series cannot be detected by this layer. Off-benchmark stock dates are counted, not silently inserted into the return calendar. Mixed currencies and mixed synthetic/reported data are rejected.

## Corporate-action corrections

Yahoo does not always adjust its history. `examples/price_corrections.json`
lists the events it missed, with sources, and the pipeline applies them when it
reads prices; stored snapshots are never changed. Every price before the
event is multiplied by a factor:

| Event | Factor |
| --- | --- |
| Demerger | NSE special pre-open session price on the ex-date ÷ previous close. NSE uses this price to separate the parent from the demerged businesses, so the factor removes the value that left and no market movement |
| Bonus issue | shares held ÷ (shares held + bonus shares) |
| Demerger the vendor over-adjusted | pre-open price × later bonus/split factors ÷ vendor's previous close (above 1: raises the earlier prices to where the demerger rule puts them) |

| Instrument | Event | Ex-date | Factor |
| --- | --- | --- | --- |
| MOTHERSON | Wiring-harness demerger (₹234.80 → ₹200.00); Yahoo over-adjusted, leaving a false +28.6% | 2022-01-14 | 1.3856 |
| TMPV | Commercial-vehicle demerger (₹660.75 → ₹400.00) | 2025-10-14 | 0.6054 |
| VEDL | Four-way demerger (₹773.60 → ₹289.50) | 2026-04-30 | 0.3742 |
| TRENT | 1:2 bonus issue; Yahoo adjusted only from 1 January 2026, so the correction applies before that date | 2026-06-04 | 0.6667 |

Before applying a correction, the pipeline checks the vendor series. If the
one-day price ratio at the event matches the factor (within 10%), the
correction is applied; if it is close to 1, the vendor has already adjusted
and nothing is applied; anything else stops the run, so a wrong date or
factor can never introduce a new error. The report's *Corporate-action
corrections* table shows the result for close and adjusted close separately.

Cost-of-acquisition ratios published for tax purposes (Tata Motors 68.85%,
Vedanta 52.34%) are based on book values, not market prices, so they are not
used to adjust prices.

To apply new corrections to Nifty 100 prices already downloaded, double-click
`scripts/Run_Price_Corrections.bat`, or rerun the pipeline without
`--download`; either reads the stored snapshots and downloads nothing.

## Offline reuse and audit

After a successful download, regenerate the report without network access:

```bash
python scripts/run_price_pipeline.py
```

Import saved normalized JSON files into another database:

```bash
python scripts/run_price_pipeline.py --import path/to/first.json path/to/second.json path/to/benchmark.json
```

Each snapshot has a raw-content SHA-256, retrieval time, load time, adjustment metadata and retained source payload. Identical-file imports are idempotent. A newly retrieved series is a new full snapshot, even if market values are unchanged. Older snapshots remain available; we never splice differently adjusted versions together.

`--known-at 2026-09-28T23:59:59Z` selects the latest whole snapshot retrieved by that timestamp. This is a **retrieval cutoff**, not proof that historical adjusted values were known on each original trading date. Latest vendor history may be revised and may reflect subsequent corporate actions. Do not present it as a point-in-time or survivorship-free backtest dataset.

The market database is separate from the existing financial database to preserve its schema. TEGA/WABAG IDs match their annual-data IDs. A file import is transactional; multi-file imports are not a single transaction. All downloads complete and all input files validate before ingestion begins. A later metadata conflict can still leave earlier valid files imported. Network errors never cause synthetic fallback. Failed refreshes do not replace the existing report; check the console and displayed retrieval times before using an old report.

## Data source and limitations

The optional standard-library adapter uses Yahoo Finance's chart endpoint. This is an unofficial integration, so availability and response shape can change. Retained normalized JSON enables offline reproduction. Respect the provider's data-use terms; downloaded histories are not committed to this repository.

Provider references:
- Yahoo Adjusted Close: https://in.help.yahoo.com/kb/finance/adjusted-close-sln28256.html
- Upstream chart-adapter implementation: https://github.com/ranaroussi/yfinance/blob/main/yfinance/scrapers/history.py

This layer supplies the inputs for momentum and factor research. It does not implement portfolios, trading costs, rebalancing, risk metrics, or a backtest.

## Tests

Tests in `tests/test_market.py` cover immutable revisions, duplicate imports, retrieval cutoffs, rollback, invalid prices, missing endpoints, dividend conventions, benchmark compatibility, exchange dates and preservation of unrelated financial databases.
