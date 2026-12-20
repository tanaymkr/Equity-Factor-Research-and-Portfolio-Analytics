# Platform architecture

All code is in the `equity_analytics` package under `src/`. The data,
universe, price and fundamentals-download modules use only the Python standard library (SQLite
included); the research package uses pandas, NumPy and SciPy.

```mermaid
flowchart LR
    subgraph Sources
        AR[Annual reports<br/>JSON transcriptions]
        NSE[NSE index lists]
        YF[Yahoo Finance<br/>daily prices]
        YS[Yahoo Finance<br/>annual statements]
    end
    subgraph Storage
        RDB[(research.sqlite<br/>filing versions)]
        UDB[(universe.sqlite<br/>dated membership)]
        MDB[(market.sqlite<br/>price snapshots)]
        FDL[(fundamentals<br/>immutable downloads)]
    end
    AR --> data --> RDB
    NSE --> universe --> UDB
    YF --> market --> MDB
    YS --> fundamentals --> FDL
    universe -- price config --> market
    RDB --> financials --> screening
    UDB -- dated changes --> research[research<br/>signals, studies, indices,<br/>portfolio and risk]
    MDB -- corrected prices --> research
    FDL -- statements, lagged --> research
```

## Packages

| Package | Responsibility |
| --- | --- |
| `financials` | Normalized annual-statement contract, validation, ratios and reports; reconciliation of complete reported statements (`reported.py`) |
| `data` | `research.sqlite`: immutable filing versions, publication dates, ingestion audit trail, as-of queries, company comparison |
| `screening` | Filters and ranks dated fundamentals; flags any zero-substituted metric without altering source data |
| `universe` | NSE constituent parsing, dated membership in `universe.sqlite`, survivorship guard, company master, price-config export |
| `market` | `market.sqlite`: immutable price snapshots, corporate actions, sourced corrections (`corrections.py`), Yahoo adapter, benchmark-calendar returns and reports |
| `universe.history` | Rebuilds every earlier index list from the stored one and NSE's dated changes, checking each step |
| `fundamentals` | Yahoo annual statements for the whole universe: download and validation, immutable hash-named downloads readable as of any retrieval time, coverage and consistency checks |
| `research` | Monthly panels; price signals (momentum, low volatility, dividend yield) and statement signals built point in time (`fundamentals.py`: publication lag, traded market values, share basis, demergers); composites; signal analysis (IC, quintiles, decay), monthly backtests, a daily simulator with drift and costs, factor indices, weighting schemes and shrinkage covariance, risk statistics and attribution, and their HTML reports |

## Design rules

- **Dates are explicit.** Financial facts carry a publication date separate
  from the period end; index lists carry an effective date; price snapshots
  carry a retrieval time. Queries select by these dates, never by load order.
- **Stored records are immutable.** A changed filing, list or price history is
  stored as a new version; nothing is silently overwritten. Re-imports are
  idempotent and failed imports roll back.
- **Missing stays missing.** Prices and statements are never forward-filled or
  zero-filled. The screener's zero substitution is the one deliberate,
  flagged exception, applied at its output boundary.
- **Full statements must reconcile.** Complete reported statements are loaded
  only after every balance-sheet, cash-flow and disclosure check passes;
  differences are reported, never plugged.
- **Separate databases.** Financial, universe and price data live in separate
  SQLite files, so a schema change in one cannot corrupt another.

Storage details: [data layer](DATA_LAYER.md), [price data](guides/price-data.md),
[research universe](guides/universe.md).

## Research flow

Corrected prices and point-in-time membership feed the signals. Each factor
study analyses its signal (information coefficient, quintile spreads, decay,
robustness) before backtesting it monthly with costs. The factor indices and
the portfolio study turn the same signals into holdings with their own rules
and run them through the daily simulator, which holds fixed shares between
resets and charges costs on every rupee traded. Statement-based signals see a
fiscal year only from three months after it ends, and the factor comparison
runs every study on the same months and total returns. Every study and index
reads its rules from a file in `examples/`. See the [roadmap](ROADMAP.md).
