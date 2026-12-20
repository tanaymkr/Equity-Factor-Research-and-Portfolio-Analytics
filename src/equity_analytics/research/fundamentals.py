"""Company fundamentals as they could have been known on each rebalance date.

Annual statements come from the fundamentals pipeline. Because the provider
gives no publication dates, a fiscal year is used only from the month that is
``publication_lag_months`` after it ends (SEBI requires audited annual results
within 60 days). A year is used for at most ``maximum_age_months`` after it
ends, so a company that stops reporting drops out instead of keeping old
figures.

Market value is the traded price times shares outstanding. The provider's
share counts are restated for later splits and bonus issues, which puts them
on the same basis as its split-adjusted prices; a split after the latest
share count in the download is applied from the price data. Prices are the
corrected closes with demerger adjustments undone, because a company's market
value before a demerger included the business it later gave away.

Around a material demerger the statements and the share price describe
different companies. From the ex-date until the first fiscal year that ends on
or after it is public, signals built on statements are not computed for that
company.
"""

import json
import math
from dataclasses import dataclass, field
from itertools import pairwise
from pathlib import Path

import numpy as np
import pandas as pd

from ..fundamentals.audit import first_available, months_between
from ..fundamentals.store import read_table
from ..market.corrections import load_corrections

ITEMS = ("profit", "revenue", "equity", "debt", "shares")
DEMERGER_EVENTS = {"demerger", "demerger_overadjusted"}


def load_settings(path):
    s = json.loads(Path(path).read_text(encoding="utf-8"))
    if s.get("schema_version") != 1:
        raise ValueError("Unsupported fundamentals settings schema")
    missing = set(ITEMS) - set(s["items"])
    if missing:
        raise ValueError(f"Settings need items for {sorted(missing)}")
    for key in ("publication_lag_months", "maximum_age_months"):
        if type(s[key]) is not int or s[key] < 0:
            raise ValueError(f"{key} must be a whole number of months")
    if s["maximum_age_months"] <= s["publication_lag_months"]:
        raise ValueError("maximum_age_months must exceed the publication lag")
    for d in s.get("demergers", []):
        pd.Timestamp(d["ex_date"])
        if not d.get("sources"):
            raise ValueError(f"{d['instrument_id']}: every demerger needs a source")
    return s


def annual_items(table, items):
    """One row per company and fiscal year with the chosen items.

    ``regular`` marks fiscal years that cover 12 months: the previous year
    ended 12 months earlier (for a company's first year, the next one ends
    12 months later). Flows (profit, revenue) from other years are not used.
    ``prev_*`` hold the previous year's flows when it ended 12 months earlier.
    """
    rows = table[table["frequency"] == "annual"].copy()
    rows["period_end"] = pd.to_datetime(rows["period_end"])
    wide = rows.pivot_table(
        index=["instrument_id", "period_end"],
        columns="field",
        values="value",
        aggfunc="first",
    ).sort_index()
    out = pd.DataFrame(index=wide.index)
    for name in ITEMS:
        out[name] = first_available(wide, items[name])
    out = out.dropna(how="all")
    gaps = pd.Series(np.nan, index=out.index)
    for company, part in out.groupby(level=0):
        ends = list(part.index.get_level_values(1))
        for a, b in pairwise(ends):
            gaps[(company, b)] = months_between(a, b)
        if len(ends) > 1:
            gaps[(company, ends[0])] = months_between(ends[0], ends[1])
        else:
            gaps[(company, ends[0])] = 12
    out["months"] = gaps
    out["regular"] = gaps == 12
    previous = out.groupby(level=0).shift(1)
    follows = out["months"] == 12
    for name in ("profit", "revenue"):
        out[f"prev_{name}"] = previous[name].where(
            follows & previous["regular"].eq(True)
        )
    return out


def _month_end(stamps):
    return pd.DatetimeIndex(stamps).to_period("M").to_timestamp(how="end").normalize()


def point_in_time(annual, dates, companies, lag, max_age):
    """For each date and company, the latest fiscal year public by then.

    Returns a long table indexed by (date, company) with the fiscal year's
    items and its period end; dates are compared by calendar month.
    """
    periods = annual.reset_index()
    periods["available"] = (
        (periods["period_end"].dt.to_period("M") + lag)
        .dt.to_timestamp(how="end")
        .dt.normalize()
    )
    periods = periods.sort_values("available")
    grid = pd.MultiIndex.from_product(
        [dates, companies], names=["date", "instrument_id"]
    )
    left = grid.to_frame(index=False)
    left["month"] = _month_end(left["date"])
    left = left.sort_values("month")
    merged = pd.merge_asof(
        left,
        periods,
        left_on="month",
        right_on="available",
        by="instrument_id",
        direction="backward",
    )
    age = (merged["month"].dt.year - merged["period_end"].dt.year) * 12 + (
        merged["month"].dt.month - merged["period_end"].dt.month
    )
    stale = age > max_age
    merged["regular"] = merged["regular"].astype("boolean")
    merged.loc[stale, [*ITEMS, "prev_profit", "prev_revenue"]] = np.nan
    merged.loc[stale, "period_end"] = pd.NaT
    merged.loc[stale, "regular"] = pd.NA
    return merged.set_index(["date", "instrument_id"]).sort_index()


def demergers(settings, corrections_path):
    """Material demergers: the price-correction file's and the settings' own."""
    events = []
    if corrections_path:
        for c in load_corrections(corrections_path)["corrections"]:
            if c["event"] in DEMERGER_EVENTS:
                i = c["inputs"]
                events.append(
                    {
                        "instrument_id": c["instrument_id"],
                        "ex_date": c["ex_date"],
                        "previous_close": i["previous_close"],
                        "spos_price": i["spos_price"],
                        "later_adjustment": i.get("later_adjustment", 1.0),
                    }
                )
    for d in settings.get("demergers", []):
        events.append(
            {
                "instrument_id": d["instrument_id"],
                "ex_date": d["ex_date"],
                "previous_close": d["previous_close"],
                "spos_price": d["spos_price"],
                "later_adjustment": d.get("later_adjustment", 1.0),
            }
        )
    seen = set()
    for e in events:
        key = (e["instrument_id"], e["ex_date"])
        if key in seen:
            raise ValueError(f"Demerger {key} is listed twice")
        seen.add(key)
        if not 0 < e["spos_price"] < e["previous_close"]:
            raise ValueError(f"Demerger {key}: the pre-open price must be lower")
    return events


def traded_close(close, events):
    """Closes with demerger adjustments undone: the price people paid then.

    Before each ex-date the series is scaled so that the last close before
    the ex-date equals the traded previous close (on today's share basis).
    The scaling is measured from the series itself, so it is right whether
    the vendor, the price corrections or nobody adjusted the history.
    """
    out = close.copy()
    for e in events:
        company = e["instrument_id"]
        if company not in out.columns:
            continue
        ex = pd.Timestamp(e["ex_date"])
        before = out.loc[out.index < ex, company].dropna()
        if before.empty:
            continue
        traded = e["previous_close"] * e["later_adjustment"]
        factor = before.iloc[-1] / traded
        out.loc[out.index < ex, company] = out.loc[out.index < ex, company] / factor
    return out


def share_basis(table, actions, companies):
    """Factor that puts each company's share counts on the price basis.

    The provider restates share counts for splits, but a split after its
    latest share count may not be reflected yet. Splits in the price data
    after that date are applied.
    """
    shares = table[table["field"] == "OrdinarySharesNumber"]
    latest = shares.groupby("instrument_id")["period_end"].max()
    latest = pd.to_datetime(latest)
    factors, applied = pd.Series(1.0, index=companies), []
    if actions is None:
        return factors, applied
    splits = actions[actions["type"] == "split"]
    for _, s in splits.iterrows():
        company, day = s["instrument_id"], pd.Timestamp(s["date"])
        if (
            company in factors.index
            and company in latest.index
            and day > latest[company]
        ):
            factors[company] *= s["value"]
            applied.append(
                {
                    "instrument_id": company,
                    "split_date": day.date().isoformat(),
                    "ratio": float(s["value"]),
                    "latest_share_count": latest[company].date().isoformat(),
                }
            )
    return factors, applied


def blackout(pit, events, threshold):
    """True where a material demerger leaves the statements out of date."""
    mask = pd.Series(False, index=pit.index)
    dates = pit.index.get_level_values("date")
    names = pit.index.get_level_values("instrument_id")
    for e in events:
        if e["spos_price"] / e["previous_close"] > threshold:
            continue
        ex = pd.Timestamp(e["ex_date"])
        hit = (names == e["instrument_id"]) & (dates >= ex)
        mask |= hit & ~(pit["period_end"] >= ex)
    return mask


@dataclass
class Fundamentals:
    """Point-in-time panels, one row per rebalance date, one column per stock."""

    profit: pd.DataFrame
    revenue: pd.DataFrame
    equity: pd.DataFrame
    debt: pd.DataFrame
    shares: pd.DataFrame
    prev_profit: pd.DataFrame
    prev_revenue: pd.DataFrame
    regular: pd.DataFrame
    period_end: pd.DataFrame
    blackout: pd.DataFrame
    market_value: pd.DataFrame
    financial: pd.Series
    lag: int
    notes: dict = field(default_factory=dict)

    def flows(self, frame):
        """A flow item where the fiscal year is regular and not blacked out."""
        return frame.where(self.regular.eq(True) & ~self.blackout)

    def stocks(self, frame):
        """A balance-sheet item where it is not blacked out."""
        return frame.where(~self.blackout)


def industries(path):
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    return payload["industries"]


def build(
    settings, statements_csv, close, dates, *, lag=None, actions=None, corrections=None
):
    """Point-in-time fundamentals on ``dates`` for the columns of ``close``."""
    lag = settings["publication_lag_months"] if lag is None else lag
    table = read_table(statements_csv)
    companies = list(close.columns)
    annual = annual_items(table, settings["items"])
    pit = point_in_time(annual, dates, companies, lag, settings["maximum_age_months"])
    events = demergers(settings, corrections)
    dark = blackout(pit, events, settings["material_demerger_factor"])

    def panel(column):
        return (
            pit[column].unstack("instrument_id").reindex(index=dates, columns=companies)
        )

    traded = traded_close(close, events).reindex(dates)
    basis, applied = share_basis(table, actions, companies)
    shares = panel("shares")
    market_value = traded * shares * basis
    groups = industries(settings["industries"])
    unknown = sorted(set(companies) - set(groups))
    if unknown:
        raise ValueError(f"No industry for {', '.join(unknown)}")
    financial = pd.Series({c: groups[c] == "Financial Services" for c in companies})
    regular = pit["regular"].unstack("instrument_id")
    regular = regular.reindex(index=dates, columns=companies)
    dark_panel = (
        dark.unstack("instrument_id")
        .reindex(index=dates, columns=companies)
        .fillna(False)
        .astype(bool)
    )
    notes = {
        "publication_lag_months": lag,
        "maximum_age_months": settings["maximum_age_months"],
        "demergers": [
            {
                **e,
                "material": e["spos_price"] / e["previous_close"]
                <= settings["material_demerger_factor"],
            }
            for e in events
        ],
        "share_basis_splits": applied,
        "blacked_out_stock_months": int(dark_panel.values.sum()),
    }
    return Fundamentals(
        profit=panel("profit"),
        revenue=panel("revenue"),
        equity=panel("equity"),
        debt=panel("debt"),
        shares=shares,
        prev_profit=panel("prev_profit"),
        prev_revenue=panel("prev_revenue"),
        regular=regular,
        period_end=pit["period_end"]
        .unstack("instrument_id")
        .reindex(index=dates, columns=companies),
        blackout=dark_panel,
        market_value=market_value,
        financial=financial,
        lag=lag,
        notes=notes,
    )


def trailing_dividend_yield(close, adjusted, dates, months=12):
    """Dividends over the last ``months``, each as a share of the price before it.

    The vendor's adjusted close multiplies every earlier price by
    (1 - dividend / previous close) on each ex-date, so the ratio of adjusted
    to unadjusted close falls by exactly that fraction. Summing those falls
    over the window gives the yield without per-share amounts, so splits and
    price corrections (applied to both series) do not affect it.
    """
    ratio = (adjusted / close).ffill()
    step = 1 - ratio.shift(1) / ratio
    step = step.where(step > 1e-6, 0.0)
    out = pd.DataFrame(index=dates, columns=close.columns, dtype=float)
    days = round(months * 365.25 / 12)
    first = pd.to_datetime(close.apply(lambda s: s.first_valid_index()))
    for d in dates:
        window = step.loc[
            (step.index > d - pd.Timedelta(days=days)) & (step.index <= d)
        ]
        value = window.sum(min_count=1)
        enough = first <= d - pd.Timedelta(days=days)
        out.loc[d] = value.where(enough & close.loc[:d].iloc[-1].notna())
    return out.astype(float)


def dividend_check(table, actions, factors):
    """Compare per-share dividends times shares with cash dividends paid.

    Per-share amounts come from the price data (on the price basis), shares
    from the statements (restated to that basis). A ratio near 1 means the
    two bases agree. Timing differs a little: a final dividend is declared
    for one year and paid in the next, as are both of these figures.
    """
    annual = annual_items(
        table,
        {
            "profit": ["NetIncomeCommonStockholders"],
            "revenue": ["OperatingRevenue"],
            "equity": ["CommonStockEquity"],
            "debt": ["TotalDebt"],
            "shares": ["OrdinarySharesNumber"],
        },
    )
    paid = table[
        (table["field"] == "CashDividendsPaid") & (table["frequency"] == "annual")
    ]
    paid = paid.assign(period_end=pd.to_datetime(paid["period_end"]))
    paid = paid.set_index(["instrument_id", "period_end"])["value"].abs()
    if actions is None or paid.empty:
        return {"compared": 0}
    dividends = actions[actions["type"] == "dividend"].copy()
    dividends["date"] = pd.to_datetime(dividends["date"])
    rows = []
    for (company, end), cash in paid.items():
        if cash <= 0 or (company, end) not in annual.index:
            continue
        shares = annual.loc[(company, end), "shares"]
        if not shares or math.isnan(shares):
            continue
        start = end - pd.DateOffset(years=1)
        mine = dividends[
            (dividends["instrument_id"] == company)
            & (dividends["date"] > start)
            & (dividends["date"] <= end)
        ]
        if mine.empty:
            continue
        ratio = mine["value"].sum() * shares * factors.get(company, 1.0) / cash
        rows.append((company, end.date().isoformat(), float(ratio)))
    ratios = pd.Series([r[2] for r in rows])
    outliers = [
        {"instrument_id": c, "period_end": e, "ratio": r}
        for c, e, r in rows
        if not 0.5 <= r <= 2
    ]
    return {
        "compared": len(rows),
        "median_ratio": float(ratios.median()) if len(rows) else None,
        "within_25_percent": float(((ratios > 0.75) & (ratios < 1.25)).mean())
        if len(rows)
        else None,
        "outliers": outliers,
    }


def _non_financial(f, frame):
    keep = f.financial.reindex(frame.columns).eq(False)
    return frame.loc[:, keep].reindex(columns=frame.columns)


def earnings_yield(f):
    """Profit from continuing operations over market value."""
    return f.flows(f.profit) / f.market_value


def book_to_price(f):
    """Shareholders' equity over market value."""
    return f.stocks(f.equity) / f.market_value


def return_on_equity(f):
    """Profit over shareholders' equity; undefined when equity is not positive."""
    equity = f.stocks(f.equity)
    return (f.flows(f.profit) / equity).where(equity > 0)


def low_leverage(f):
    """Minus debt over equity, for companies outside Financial Services.

    A bank's or insurer's borrowing is its business, not leverage in the
    sense meant here, so financial companies get no value.
    """
    equity = f.stocks(f.equity)
    ratio = (-f.stocks(f.debt) / equity).where(equity > 0)
    return _non_financial(f, ratio)


def small_size(f):
    """Minus the logarithm of market value: smaller companies score higher."""
    value = f.market_value.where(f.market_value > 0)
    return -np.log(value)


def revenue_growth(f):
    """Revenue over the previous fiscal year's, minus one."""
    current, previous = f.flows(f.revenue), f.prev_revenue.where(~f.blackout)
    return (current / previous - 1).where(previous > 0)


def profit_growth(f):
    """Change in profit over the previous year's profit, when that was positive."""
    current, previous = f.flows(f.profit), f.prev_profit.where(~f.blackout)
    return ((current - previous) / previous).where(previous > 0)


SIGNALS = {
    "earnings_yield": earnings_yield,
    "book_to_price": book_to_price,
    "return_on_equity": return_on_equity,
    "low_leverage": low_leverage,
    "size": small_size,
    "revenue_growth": revenue_growth,
    "profit_growth": profit_growth,
}
