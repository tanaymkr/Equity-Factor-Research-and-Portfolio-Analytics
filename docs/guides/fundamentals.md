# Financial statements for the research universe

Value, quality, size, growth and dividend factors need financial statements
for every company in the universe, not only the two companies whose annual
reports are transcribed in the [financial database](../DATA_LAYER.md). This
pipeline downloads annual statements for all 146 companies that were Nifty 100
members at any time since March 2022, including the 46 that have since left.

## Running it

On Windows, double-click `scripts/Run_Fundamentals.bat`. It takes about two
minutes and needs the historical universe from
`scripts/Run_Universe_History_Prices.bat`. From a terminal:

```bash
python scripts/run_fundamentals_pipeline.py --download
```

Without `--download`, the saved downloads are read again and the outputs
rebuilt. `--known-at 2026-12-21T12:00:00+00:00` rebuilds them from the
downloads made up to that time, so an earlier view can be reproduced.

## Outputs

Written to `outputs/fundamentals/NIFTY100_HISTORY/`:

| File | Contents |
| --- | --- |
| `downloads/*.json` | One file per company and download, exactly as normalised from the provider, named by its SHA-256 and never changed. A later download adds a file; it does not replace one. Reading checks each file against its name. |
| `fundamentals.csv` | Every item: company, annual or quarterly, period end, item, value and retrieval time. |
| `report.html` | Coverage by fiscal year, changed fiscal calendars, large share-count changes and companies without statements. |
| `summary.json` | The same checks as data. |
| `unavailable.json` | Companies the provider could not serve in the last download. |

## Items

Annual items, using Yahoo's names: revenue (`OperatingRevenue`,
`TotalRevenue`), operating and pre-tax profit (`EBIT`, `PretaxIncome`), net
profit (`NetIncome`, `NetIncomeCommonStockholders`,
`NetIncomeFromContinuingOperationNetMinorityInterest`,
`NetIncomeDiscontinuousOperations`, `NormalizedIncome`), equity
(`CommonStockEquity`, `StockholdersEquity`), `TotalAssets`, `TotalDebt`,
`CashAndCashEquivalents`, shares (`OrdinarySharesNumber`, `ShareIssued`),
`OperatingCashFlow`, `CapitalExpenditure`, `FreeCashFlow` and
`CashDividendsPaid`. Quarterly share counts are also kept, because the most
recent one shows how far Yahoo has updated the share basis.

Values are in rupees, not crores. A response in any other currency is
rejected.

## How the data behaves

These properties decide how research can use the data.

1. **About four fiscal years.** For companies with a March year end that is
   FY2023 to FY2026, so factors built on statements start in mid-2023.
   Growth rates need two consecutive years and start a year later.
2. **One version of each year.** A year that a company later restated shows
   the restated figures. Research on these figures therefore has some
   *restatement bias*: around a merger or demerger, earlier years can
   describe the company as it was later redrawn, not as investors saw it.
3. **No publication dates.** Yahoo does not say when a figure became public.
   SEBI's listing rules require audited annual results within 60 days of the
   end of the financial year
   ([Regulation 33(3)(d) of the LODR Regulations](https://www.sebi.gov.in/sebi_data/meetingfiles/apr-2023/1681702875120_1.pdf)),
   so research treats a fiscal year as public three months after it ends,
   leaving a month's margin, and checks that the results do not depend on
   that choice.
4. **Share counts on today's share basis.** Yahoo restates share counts for
   later splits and bonus issues (HDFC Bank's March 2023 count already
   includes its 2025 bonus), which puts them on the same basis as its
   split-adjusted prices. A split very shortly before a download may not yet
   be reflected; the quarterly share count shows how current the basis is.
5. **Changed fiscal calendars.** A company that moves its year end (Nestlé
   India from December to March, Ambuja Cements likewise) has a period
   that Yahoo labels 12 months but that covers 15, or a missing year. The
   report lists them; research does not use profit or revenue from those
   periods.
6. **Companies that no longer exist.** HDFC Ltd, MindTree, Piramal
   Enterprises and the Tata Motors DVR return nothing, as they also have no
   prices.

## Industries

`examples/nifty100_industries.json` gives the NSE industry of every company:
current members from NSE's Nifty 100 file, former members from NSE's
Nifty 500 file, and six companies that are no longer listed under their old
symbol from notes in the file. Research uses it to treat Financial Services
companies (34 of the 146: banks, lenders, insurers, asset managers and exchanges) separately,
because borrowing is part of their business rather than leverage.

## Upgrade path

NSE publishes every company's results as XBRL filings with the date and time
each was filed. Parsing them would replace the assumed three-month lag with
exact publication times, give the figures as first published (removing the
restatement bias) and extend the history before FY2023. The research code
reads `fundamentals.csv`, so a second source only has to write the same
columns.
