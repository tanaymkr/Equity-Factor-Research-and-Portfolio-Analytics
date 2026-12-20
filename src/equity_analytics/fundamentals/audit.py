"""Coverage and consistency checks on downloaded financial statements."""

from itertools import pairwise

import pandas as pd

# Report labels and the Yahoo items behind them, first choice first.
KEY_ITEMS = {
    "Profit": (
        "NetIncomeFromContinuingOperationNetMinorityInterest",
        "NetIncomeCommonStockholders",
        "NetIncome",
    ),
    "Revenue": ("OperatingRevenue", "TotalRevenue"),
    "Equity": ("CommonStockEquity", "StockholdersEquity"),
    "Debt": ("TotalDebt",),
    "Shares": ("OrdinarySharesNumber",),
    "Dividends paid": ("CashDividendsPaid",),
}


def annual(table):
    """Annual items as one row per company and fiscal period end."""
    rows = table[table["frequency"] == "annual"]
    rows = rows.assign(period_end=pd.to_datetime(rows["period_end"]))
    wide = rows.pivot_table(
        index=["instrument_id", "period_end"],
        columns="field",
        values="value",
        aggfunc="first",
    )
    wide.columns.name = None
    return wide.sort_index()


def first_available(wide, items):
    """The first of ``items`` that is present, row by row."""
    out = pd.Series(float("nan"), index=wide.index)
    for item in reversed(items):
        if item in wide.columns:
            out = wide[item].where(wide[item].notna(), out)
    return out


def months_between(a, b):
    return (b.year - a.year) * 12 + (b.month - a.month)


def coverage(wide, companies):
    """Companies with each key item, by the calendar year a fiscal year ends."""
    years = wide.index.get_level_values("period_end").year
    rows = []
    for year in sorted(set(years)):
        part = wide[years == year]
        row = {
            "year": int(year),
            "companies": int(part.index.get_level_values(0).nunique()),
        }
        for label, items in KEY_ITEMS.items():
            row[label] = int(first_available(part, items).notna().sum())
        rows.append(row)
    return {"configured_companies": len(companies), "by_year": rows}


def calendars(wide):
    """Companies whose fiscal years are not 12 months apart.

    A changed year end (for example December to March) gives a period that
    Yahoo still labels 12 months but that covers 15, or leaves a year out.
    """
    out = []
    for company, part in wide.groupby(level="instrument_id"):
        ends = list(part.index.get_level_values("period_end"))
        gaps = [months_between(a, b) for a, b in pairwise(ends)]
        if any(g != 12 for g in gaps):
            out.append(
                {
                    "instrument_id": company,
                    "period_ends": [d.date().isoformat() for d in ends],
                    "gaps_months": gaps,
                }
            )
    return out


def share_changes(wide, low=0.8, high=1.25):
    """Year-on-year changes in shares outstanding outside ``low``–``high``.

    Yahoo restates share counts for splits and bonus issues, so large changes
    should come from mergers, rights issues or buy-backs; anything else points
    to a data problem.
    """
    if "OrdinarySharesNumber" not in wide.columns:
        return []
    out = []
    for company, part in wide["OrdinarySharesNumber"].dropna().groupby(level=0):
        values = part.droplevel(0)
        for (a, x), (b, y) in pairwise(values.items()):
            ratio = y / x
            if not low <= ratio <= high:
                out.append(
                    {
                        "instrument_id": company,
                        "from": a.date().isoformat(),
                        "to": b.date().isoformat(),
                        "ratio": float(ratio),
                    }
                )
    return out


def audit(table, companies, unavailable):
    wide = annual(table)
    latest = wide.reset_index().groupby("instrument_id")["period_end"].max()
    return {
        "coverage": coverage(wide, companies),
        "latest_fiscal_year_end": {
            str(k): int(v)
            for k, v in latest.dt.year.value_counts().sort_index().items()
        },
        "irregular_calendars": calendars(wide),
        "share_count_changes": share_changes(wide),
        "unavailable": unavailable,
        "missing_companies": sorted(
            set(companies) - set(wide.index.get_level_values(0))
        ),
    }
