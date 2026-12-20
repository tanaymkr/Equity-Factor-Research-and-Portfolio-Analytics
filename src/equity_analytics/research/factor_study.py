"""A factor study: signal analysis first, then a backtest with costs.

The signal is chosen by ``rules["signal"]``: a price signal (``momentum``,
``low_volatility`` or ``dividend_yield``), a signal built on financial
statements (the names in ``fundamentals.SIGNALS``), or a composite whose
``components`` are each standardised and then averaged.

``rules["return_basis"]`` is ``price`` (the default: price returns) or
``total`` (dividends reinvested).
"""

import json
from itertools import pairwise
from pathlib import Path

import pandas as pd

from ..universe import history as index_history
from . import analysis, backtest, fundamentals, panel, signals

RETURN_FIELDS = {"price": "close", "total": "adjusted_close"}


def _periods(index, test_from):
    test_from = pd.Timestamp(test_from)
    first, last = index.min(), index.max()
    return [
        ("Full period", first, last),
        ("In-sample", first, test_from - pd.Timedelta(days=1)),
        ("Test (held back)", test_from, last),
    ]


def point_in_time_mask(config, changes_path, dates, columns):
    """Membership on each date, rebuilt from the dated index changes."""
    history = index_history.load_changes(changes_path)
    former = set(config.get("universe", {}).get("former_members", []))
    if not former:
        raise ValueError(
            "The price config has no former members; build it with "
            "run_universe_history.py so the universe is point-in-time"
        )
    anchor = [c for c in columns if c not in former]
    periods = index_history.rebuild(anchor, history)
    dates = [d for d in dates if d.date().isoformat() >= history["reliable_from"]]
    mask = index_history.membership_matrix(dates, periods, history, columns)
    return mask, history


def coverage(mask, monthly):
    """How many members on each date had a price to trade on."""
    priced = monthly.reindex(mask.index).notna() & mask
    unpriced = sorted(c for c in mask.columns if mask[c].any() and not priced[c].any())
    return {
        "member_months": int(mask.values.sum()),
        "priced_member_months": int(priced.values.sum()),
        "members_never_priced": unpriced,
        "members_per_date": [int(mask.sum(axis=1).min()), int(mask.sum(axis=1).max())],
    }


PRICE_SIGNALS = {"momentum", "low_volatility", "dividend_yield"}
SIGNALS = PRICE_SIGNALS | set(fundamentals.SIGNALS)


class SignalContext:
    """Data some signals need beyond the study's own price panel.

    Loaded on first use and kept, so robustness checks and composites do not
    read the same files twice.
    """

    def __init__(self, prices_csv, config_json, dates, mask=None, statements=None):
        self.prices_csv = Path(prices_csv)
        self.config_json = config_json
        self.dates = dates
        self.mask = mask
        self.statements = statements
        self._prices, self._settings, self._built = {}, {}, {}

    def prices(self, field):
        if field not in self._prices:
            self._prices[field] = panel.load_prices(
                self.prices_csv, self.config_json, field
            )[0]
        return self._prices[field]

    def settings(self, path):
        if path not in self._settings:
            self._settings[path] = fundamentals.load_settings(path)
        return self._settings[path]

    def fundamentals(self, path, lag=None):
        settings = self.settings(path)
        lag = settings["publication_lag_months"] if lag is None else lag
        if (path, lag) not in self._built:
            actions_csv = self.prices_csv.parent / "corporate_actions.csv"
            actions = (
                pd.read_csv(actions_csv, encoding="utf-8-sig")
                if actions_csv.exists()
                else None
            )
            self._built[(path, lag)] = fundamentals.build(
                settings,
                self.statements or settings["statements"],
                self.prices("close"),
                self.dates,
                lag=lag,
                actions=actions,
                corrections=settings.get("corrections"),
            )
        return self._built[(path, lag)]


def component_specs(spec):
    """A composite's components; a string names a rules file to read."""
    out = []
    for c in spec["components"]:
        if isinstance(c, str):
            c = json.loads(Path(c).read_text(encoding="utf-8"))["signal"]
        if "fundamentals" not in c and spec.get("fundamentals"):
            c = {**c, "fundamentals": spec["fundamentals"]}
        out.append(c)
    return out


def uses_statements(spec):
    if "components" in spec:
        return any(uses_statements(c) for c in component_specs(spec))
    return spec["name"] in fundamentals.SIGNALS


def statements_settings(spec):
    """The fundamentals settings file a signal reads, if any."""
    if "components" in spec:
        for c in component_specs(spec):
            found = statements_settings(c)
            if found:
                return found
        return None
    return spec.get("fundamentals") if spec["name"] in fundamentals.SIGNALS else None


def _context(context, name):
    if context is None:
        raise ValueError(f"The {name} signal needs a SignalContext")
    return context


def composite(spec, daily, monthly, months=None, context=None):
    """Average of standardised components, needing ``minimum_components``.

    Each component is standardised across that month's index members, so a
    stock's score does not depend on companies outside the index.
    """
    parts = []
    for c in component_specs(spec):
        raw = raw_signal(
            c, daily, monthly, months if uses_statements(c) else None, context
        )
        if context is not None and context.mask is not None:
            raw = raw.loc[context.mask.index].where(context.mask)
        lo, hi = c["winsorise"]
        parts.append(signals.zscore(signals.winsorise(raw, lo, hi)))
    count = sum(p.notna().astype(int) for p in parts)
    total = sum(p.fillna(0.0) for p in parts)
    need = spec.get("minimum_components", len(parts))
    return (total / count.where(count > 0)).where(count >= need)


def raw_signal(spec, daily, monthly, months=None, context=None):
    """The unstandardised signal at each month-end.

    ``months`` overrides the lookback of a price signal, or the publication
    lag of a signal built on statements, for robustness checks.
    """
    if "components" in spec:
        return composite(spec, daily, monthly, months, context)
    name = spec["name"]
    if name == "momentum":
        lookback = months or spec["lookback_months"]
        return signals.momentum(monthly, lookback, spec["skip_months"])
    if name == "low_volatility":
        window = (months or spec["window_months"]) * 21
        minimum = int(window * spec["minimum_share"])
        return signals.low_volatility(daily, monthly.index, window, minimum)
    if name == "dividend_yield":
        ctx = _context(context, name)
        return fundamentals.trailing_dividend_yield(
            ctx.prices("close"),
            ctx.prices("adjusted_close"),
            monthly.index,
            months or spec["window_months"],
        ).reindex(columns=monthly.columns)
    if name in fundamentals.SIGNALS:
        ctx = _context(context, name)
        f = ctx.fundamentals(spec["fundamentals"], months)
        return fundamentals.SIGNALS[name](f).reindex(
            index=monthly.index, columns=monthly.columns
        )
    raise ValueError(f"Unknown signal {name}; use one of {sorted(SIGNALS)}")


def load(prices_csv, config_json, rules):
    """Prices, month-ends and point-in-time membership shared by the studies."""
    basis = rules.get("return_basis", "price")
    if basis not in RETURN_FIELDS:
        raise ValueError(f"return_basis must be one of {sorted(RETURN_FIELDS)}")
    daily, benchmark, config = panel.load_prices(
        prices_csv, config_json, RETURN_FIELDS[basis]
    )
    rebalance = panel.month_ends(benchmark)
    monthly = panel.prices_at(daily, rebalance)
    mask = history = None
    if rules.get("membership"):
        mask, history = point_in_time_mask(
            config, rules["membership"], monthly.index, monthly.columns
        )
    return daily, benchmark, config, rebalance, monthly, mask, history


def scored(raw, mask, rules):
    lo, hi = rules["signal"]["winsorise"]
    if mask is not None:
        raw = raw.loc[mask.index].where(mask)
    scores = signals.zscore(signals.winsorise(raw, lo, hi))
    return scores.loc[signals.valid_rows(scores, rules["analysis"]["minimum_names"])]


def run(prices_csv, config_json, rules, statements=None):
    daily, benchmark, config, rebalance, monthly, mask, history = load(
        prices_csv, config_json, rules
    )
    s, a = rules["signal"], rules["analysis"]
    label = s.get("label", s["name"].replace("_", " ").capitalize())
    context = SignalContext(
        prices_csv, config_json, monthly.index, mask, statements=statements
    )
    raw = raw_signal(s, daily, monthly, context=context)
    membership = None
    if mask is not None:
        membership = {
            "point_in_time_from": history["reliable_from"],
            "changes": len(history["changes"]),
            **coverage(mask, monthly),
        }
    scores = scored(raw, mask, rules)
    if scores.empty:
        raise ValueError(
            f"{label}: no month has {a['minimum_names']} or more scored stocks"
        )
    next_month = signals.forward_returns(monthly).loc[scores.index]

    # Signal analysis: IC is dated by the END of the month it predicts, so it
    # lines up with the backtest's holding months.
    ic = analysis.information_coefficient(scores, next_month, a["minimum_names"])
    ends = dict(pairwise(rebalance))
    ic.index = [ends[d] for d in ic.index]
    quintiles = analysis.quantile_returns(
        scores, next_month, a["quantiles"], a["minimum_names"]
    )
    quintiles.index = [ends[d] for d in quintiles.index]
    top, bottom = quintiles.columns[-1], quintiles.columns[0]
    spread = (quintiles[top] - quintiles[bottom]).rename("spread")
    periods = _periods(ic.index, rules["test_period_from"])
    decay = analysis.ic_decay(scores, monthly, a["decay_horizons"], a["minimum_names"])

    robustness = {}
    for lookback in a.get("robustness_lookbacks", []):
        alt = scored(raw_signal(s, daily, monthly, lookback, context), mask, rules)
        alt = alt.reindex(scores.index)
        robustness[lookback] = analysis.summarise(
            analysis.information_coefficient(alt, next_month, a["minimum_names"])
        )

    # Backtest.
    p, c = rules["portfolio"], rules["costs"]
    if p["weighting"] != "equal":
        raise ValueError("Only equal weighting is implemented")
    trades = backtest.run(
        scores, daily, list(scores.index), p["top_fraction"], c["bps_per_side"]
    )
    universe = backtest.equal_weight_universe(scores, monthly, list(scores.index))
    index = backtest.index_returns(benchmark, rebalance).reindex(trades.index)
    rf = rules["risk_free_rate"]
    series = {
        f"{label} (after costs)": trades["net_return"],
        f"{label} (before costs)": trades["gross_return"],
        "Equal-weight universe": universe.reindex(trades.index),
        f"{config['benchmark_id']} index": index,
    }
    performance = {
        label: {
            name: backtest.performance(
                r.loc[first:last],
                rf,
                None if name.endswith("index") else index.loc[first:last],
            )
            for name, r in series.items()
        }
        for label, first, last in _periods(trades.index, rules["test_period_from"])
    }
    sensitivity = {}
    for bps in c["sensitivity_bps_per_side"]:
        net = (1 - trades["turnover_one_way"] * 2 * bps / 10_000) * (
            1 + trades["gross_return"]
        ) - 1
        sensitivity[bps] = backtest.performance(net, rf, index)

    headline = s.get("lookback_months", s.get("window_months"))
    data_notes = None
    settings_path = statements_settings(s)
    if settings_path:
        built = context.fundamentals(settings_path)
        headline = built.lag
        data_notes = built.notes
    members = mask.loc[scores.index] if mask is not None else scores.notna()
    signal_coverage = float(scores.notna().values.sum() / members.values.sum())

    return {
        "rules": rules,
        "label": label,
        "return_basis": rules.get("return_basis", "price"),
        "headline_robustness": headline,
        "statement_notes": data_notes,
        "signal_coverage": signal_coverage,
        "universe": config.get("universe", {}),
        "membership": membership,
        "benchmark_id": config["benchmark_id"],
        "price_dates": [str(daily.index.min().date()), str(daily.index.max().date())],
        "stocks": int(daily.shape[1]),
        "scores": scores,
        "ic": ic,
        "ic_summary": analysis.split_by_period(ic, periods),
        "quintiles": quintiles,
        "spread_summary": analysis.split_by_period(spread, periods),
        "decay": decay,
        "robustness": robustness,
        "trades": trades,
        "series": pd.DataFrame(series),
        "performance": performance,
        "cost_sensitivity": sensitivity,
        "stale_price_months": int((trades["stale_prices"] != "").sum()),
        "missing_returns": int(trades["missing_returns"].sum()),
    }
