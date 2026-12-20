import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from equity_analytics.research import factor_report, factor_study, fundamentals

ROOT = Path(__file__).resolve().parents[1]
ITEMS = json.loads((ROOT / "examples/fundamental_data.json").read_text())["items"]


def long_rows(rows, frequency="annual"):
    return pd.DataFrame(
        [
            (c, frequency, pd.Timestamp(d), f, float(v), "2026-12-21T00:00:00+00:00")
            for c, d, f, v in rows
        ],
        columns=[
            "instrument_id",
            "frequency",
            "period_end",
            "field",
            "value",
            "retrieved_at",
        ],
    )


def test_annual_items_flags_irregular_years_and_links_previous_year():
    table = long_rows(
        [
            ("A", "2023-03-31", "NetIncomeCommonStockholders", 10),
            ("A", "2024-03-31", "NetIncomeCommonStockholders", 12),
            (
                "A",
                "2024-03-31",
                "NetIncomeFromContinuingOperationNetMinorityInterest",
                11,
            ),
            ("A", "2024-03-31", "OperatingRevenue", 100),
            ("A", "2023-03-31", "OperatingRevenue", 80),
            ("B", "2022-12-31", "NetIncome", 5),
            ("B", "2024-03-31", "NetIncome", 9),
        ]
    )
    a = fundamentals.annual_items(table, ITEMS)
    assert a.loc[("A", pd.Timestamp("2024-03-31")), "profit"] == 11  # continuing first
    assert a.loc[("A", pd.Timestamp("2024-03-31")), "prev_profit"] == 10
    assert a.loc[("A", pd.Timestamp("2024-03-31")), "prev_revenue"] == 80
    b = a.loc["B"]
    assert b["months"].tolist() == [15, 15]
    assert not b["regular"].any()
    assert b["prev_profit"].isna().all()


def test_point_in_time_waits_for_the_lag_and_drops_stale_years():
    table = long_rows(
        [
            ("A", "2023-03-31", "NetIncome", 1),
            ("A", "2024-03-31", "NetIncome", 2),
        ]
    )
    annual = fundamentals.annual_items(table, ITEMS)
    dates = pd.to_datetime(
        [
            "2023-05-31",
            "2023-06-30",
            "2024-05-31",
            "2024-06-28",
            "2025-09-30",
            "2025-10-31",
        ]
    )
    pit = fundamentals.point_in_time(annual, dates, ["A"], lag=3, max_age=18)
    profit = pit["profit"].droplevel("instrument_id")
    # Public from June: a late-June session still counts as June.
    assert np.isnan(profit.iloc[0])
    assert profit.tolist()[1:5] == [1, 1, 2, 2]
    assert np.isnan(profit.iloc[5]), "older than 18 months: dropped"


def test_traded_close_undoes_demerger_adjustments_from_the_series():
    days = pd.to_datetime(["2025-10-10", "2025-10-13", "2025-10-14", "2025-10-15"])
    close = pd.DataFrame(
        {"T": [396.0, 400.0, 405.0, 410.0], "X": [1.0, 1.0, 1.0, 1.0]}, index=days
    )
    event = {
        "instrument_id": "T",
        "ex_date": "2025-10-14",
        "previous_close": 660.75,
        "spos_price": 400.0,
        "later_adjustment": 1.0,
    }
    traded = fundamentals.traded_close(close, [event])
    assert traded.loc["2025-10-13", "T"] == pytest.approx(660.75)
    assert traded.loc["2025-10-10", "T"] == pytest.approx(396 * 660.75 / 400)
    assert traded.loc["2025-10-14", "T"] == 405.0
    assert traded["X"].tolist() == [1.0] * 4


def test_share_basis_applies_only_splits_after_the_latest_share_count():
    table = long_rows([("A", "2026-03-31", "OrdinarySharesNumber", 100)])
    table = pd.concat(
        [
            table,
            long_rows([("A", "2026-09-30", "OrdinarySharesNumber", 100)], "quarterly"),
        ]
    )
    actions = pd.DataFrame(
        {
            "instrument_id": ["A", "A", "B"],
            "date": ["2026-06-04", "2026-11-30", "2026-11-30"],
            "type": ["split", "split", "split"],
            "value": [1.5, 2.0, 5.0],
        }
    )
    factors, applied = fundamentals.share_basis(table, actions, ["A", "B"])
    assert factors.to_dict() == {"A": 2.0, "B": 1.0}
    assert applied == [
        {
            "instrument_id": "A",
            "split_date": "2026-11-30",
            "ratio": 2.0,
            "latest_share_count": "2026-09-30",
        }
    ]


def test_blackout_runs_from_ex_date_until_a_later_year_is_public():
    table = long_rows(
        [
            ("T", "2025-03-31", "NetIncome", 1),
            ("T", "2026-03-31", "NetIncome", 2),
        ]
    )
    annual = fundamentals.annual_items(table, ITEMS)
    dates = pd.to_datetime(["2025-09-30", "2025-10-31", "2026-05-29", "2026-06-30"])
    pit = fundamentals.point_in_time(annual, dates, ["T"], 3, 18)
    event = {
        "instrument_id": "T",
        "ex_date": "2025-10-14",
        "previous_close": 10,
        "spos_price": 6,
    }
    dark = fundamentals.blackout(pit, [event], 0.9).droplevel("instrument_id")
    assert dark.tolist() == [False, True, True, False]
    small = {**event, "spos_price": 9.5}
    assert not fundamentals.blackout(pit, [small], 0.9).any()


def test_dividend_yield_reads_the_adjustment_ratio():
    days = pd.bdate_range("2024-01-02", "2025-03-31")
    close = pd.DataFrame({"A": 100.0, "B": 50.0}, index=days)
    adjusted = close.copy()
    # A pays 2% on 2024-07-01 and 1% on 2025-01-01; B pays nothing.
    adjusted.loc[:"2024-06-28", "A"] *= 0.98 * 0.99
    adjusted.loc["2024-07-01":"2024-12-31", "A"] *= 0.99
    dates = pd.to_datetime(["2024-12-31", "2025-03-31"])
    dy = fundamentals.trailing_dividend_yield(close, adjusted, dates, 12)
    assert np.isnan(dy.loc["2024-12-31", "A"]), "needs 12 months of prices"
    assert dy.loc["2025-03-31", "A"] == pytest.approx(0.03, abs=1e-12)
    assert dy.loc["2025-03-31", "B"] == 0.0


def _panels(values, columns, dates):
    return pd.DataFrame(values, index=dates, columns=columns, dtype=float)


def test_signals_respect_equity_sign_financials_and_blackout():
    dates = pd.to_datetime(["2025-06-30"])
    cols = ["BANK", "IND", "NEG"]
    p = lambda v: _panels([v], cols, dates)
    f = fundamentals.Fundamentals(
        profit=p([10, 20, 5]),
        revenue=p([100, 200, 50]),
        equity=p([100, 50, -10]),
        debt=p([500, 25, 5]),
        shares=p([1, 1, 1]),
        prev_profit=p([8, -5, 4]),
        prev_revenue=p([80, 160, 40]),
        regular=p([1, 1, 1]).astype("boolean"),
        period_end=p([0, 0, 0]),
        blackout=p([0, 0, 0]).astype(bool),
        market_value=p([200, 400, 100]),
        financial=pd.Series({"BANK": True, "IND": False, "NEG": False}),
        lag=3,
    )
    assert fundamentals.earnings_yield(f).iloc[0].tolist() == [0.05, 0.05, 0.05]
    roe = fundamentals.return_on_equity(f).iloc[0]
    assert roe["BANK"] == 0.1 and roe["IND"] == 0.4 and np.isnan(roe["NEG"])
    lev = fundamentals.low_leverage(f).iloc[0]
    assert np.isnan(lev["BANK"]) and lev["IND"] == -0.5 and np.isnan(lev["NEG"])
    growth = fundamentals.profit_growth(f).iloc[0]
    assert growth["BANK"] == pytest.approx(0.25) and np.isnan(growth["IND"])
    assert fundamentals.revenue_growth(f).iloc[0].tolist() == pytest.approx([0.25] * 3)
    size = fundamentals.small_size(f).iloc[0]
    assert size["NEG"] > size["BANK"] > size["IND"]
    f.blackout.loc[:, "IND"] = True
    assert np.isnan(fundamentals.book_to_price(f).iloc[0]["IND"])
    assert np.isnan(fundamentals.revenue_growth(f).iloc[0]["IND"])


def planted_value_market(tmp_path):
    """Cheap stocks (high earnings and book yields) drift up; dividends paid."""
    rng = np.random.default_rng(11)
    days = pd.bdate_range("2021-04-01", "2025-12-31")
    names = [f"S{i:02d}" for i in range(40)]
    cheapness = np.linspace(0.02, 0.2, len(names))
    drift = np.linspace(-0.0008, 0.0008, len(names))
    noise = rng.normal(0, 0.004, (len(days), len(names)))
    close = 100 * np.exp(np.cumsum(drift + noise, axis=0))
    # A yearly dividend each July of 0.5% to 4.4% of the price, by stock.
    stamps = pd.Series(days)
    first_july = stamps.groupby(stamps.dt.year).transform(
        lambda x: x[x.dt.month == 7].min()
    )
    paid = (stamps == first_july).to_numpy()
    yields = 0.005 + 0.001 * np.arange(len(names))
    later = np.cumsum(paid[::-1])[::-1] - paid  # dividends after each day
    adjusted = close * (1 - yields) ** later[:, None]
    rows = []
    for j, n in enumerate(names):
        rows += [
            (n, d.date().isoformat(), close[i, j], adjusted[i, j])
            for i, d in enumerate(days)
        ]
    rows += [
        ("IDX", d.date().isoformat(), 1000.0 + i, 1000.0 + i)
        for i, d in enumerate(days)
    ]
    prices = pd.DataFrame(
        rows, columns=["instrument_id", "date", "close", "adjusted_close"]
    )
    prices.to_csv(tmp_path / "prices.csv", index=False)
    config = {
        "benchmark_id": "IDX",
        "instruments": [{"instrument_id": n, "kind": "equity"} for n in names]
        + [{"instrument_id": "IDX", "kind": "price_index"}],
        "universe": {"survivorship_biased": True, "effective_on": "2025-12-01"},
    }
    (tmp_path / "config.json").write_text(json.dumps(config))
    statements = []
    for j, n in enumerate(names):
        growth = 1.05 + 0.01 * (j % 7)
        for k, year in enumerate((2022, 2023, 2024, 2025)):
            statements += [
                (
                    n,
                    f"{year}-03-31",
                    "NetIncomeCommonStockholders",
                    cheapness[j] * 100e9 * growth**k,
                ),
                (n, f"{year}-03-31", "CommonStockEquity", cheapness[j] * 500e9),
                (n, f"{year}-03-31", "OrdinarySharesNumber", 1e9),
                (n, f"{year}-03-31", "OperatingRevenue", 1e12 * growth**k),
                (n, f"{year}-03-31", "TotalDebt", 1e11 * (1 + j % 5)),
            ]
    long_rows(statements).to_csv(tmp_path / "fundamentals.csv", index=False)
    industries = {"industries": {n: "Capital Goods" for n in names}}
    (tmp_path / "industries.json").write_text(json.dumps(industries))
    settings = json.loads((ROOT / "examples/fundamental_data.json").read_text())
    settings.update(
        statements=str(tmp_path / "fundamentals.csv"),
        industries=str(tmp_path / "industries.json"),
        corrections=None,
        demergers=[],
    )
    (tmp_path / "settings.json").write_text(json.dumps(settings))
    rules = json.loads((ROOT / "examples/value_study.json").read_text())
    rules.pop("membership")
    rules["signal"]["fundamentals"] = str(tmp_path / "settings.json")
    rules["test_period_from"] = "2025-01-01"
    return rules


def test_value_study_finds_planted_effect_and_labels_report(tmp_path):
    rules = planted_value_market(tmp_path)
    result = factor_study.run(tmp_path / "prices.csv", tmp_path / "config.json", rules)
    ic = result["ic_summary"]["Full period"]
    assert ic["mean"] > 0.15 and ic["t_stat"] > 3
    assert result["return_basis"] == "total"
    assert result["headline_robustness"] == 3
    assert set(result["robustness"]) == {3, 4, 6}
    first = result["scores"].index[0]
    assert first == pd.Timestamp("2022-06-30"), (
        "the first fiscal year is public in June"
    )
    html = factor_report.write(result, tmp_path / "out").read_text(encoding="utf-8")
    assert "<h1>Value in Indian large caps</h1>" in html
    assert (
        "earnings yield (profit from continuing operations over market value)" in html
    )
    assert "first fiscal year is public, 3 months after" in html
    assert "total returns for stocks" in html
    assert "<th>Publication lag</th>" in html


def test_multi_factor_needs_enough_components(tmp_path):
    rules = planted_value_market(tmp_path)
    spec = {
        "name": "mix",
        "fundamentals": rules["signal"]["fundamentals"],
        "components": [
            rules["signal"],
            json.loads((ROOT / "examples/momentum_study.json").read_text())["signal"],
        ],
        "minimum_components": 2,
        "winsorise": [0.01, 0.99],
    }
    daily, _, _, _, monthly, _, _ = factor_study.load(
        tmp_path / "prices.csv", tmp_path / "config.json", {"return_basis": "total"}
    )
    context = factor_study.SignalContext(
        tmp_path / "prices.csv", tmp_path / "config.json", monthly.index
    )
    mix = factor_study.raw_signal(spec, daily, monthly, context=context)
    # Momentum needs 12 months of prices (from April 2022), value starts in June.
    assert mix.loc[:"2022-05-31"].isna().all().all()
    assert mix.loc["2022-06-30"].notna().all()
    one = factor_study.raw_signal(
        {**spec, "minimum_components": 1}, daily, monthly, context=context
    )
    assert one.loc["2022-04-29"].notna().all()
    assert factor_study.statements_settings(spec) == rules["signal"]["fundamentals"]
    with pytest.raises(ValueError, match="SignalContext"):
        factor_study.raw_signal(rules["signal"], daily, monthly)


def test_rules_files_name_known_signals():
    for name in (
        "value",
        "quality",
        "size",
        "growth",
        "dividend_yield",
        "multi_factor",
    ):
        rules = json.loads((ROOT / f"examples/{name}_study.json").read_text())
        assert rules["return_basis"] == "total"
        for spec in (
            factor_study.component_specs(rules["signal"])
            if "components" in rules["signal"]
            else [rules["signal"]]
        ):
            assert "components" in spec or spec["name"] in factor_study.SIGNALS
    settings = fundamentals.load_settings(ROOT / "examples/fundamental_data.json")
    events = fundamentals.demergers(settings, ROOT / settings["corrections"])
    assert {e["instrument_id"] for e in events} == {
        "MOTHERSON",
        "TMPV",
        "VEDL",
        "SIEMENS",
    }


def _temp_rules(tmp_path, rules):
    """Copies of every study's rules that read the planted market's files."""
    settings = rules["signal"]["fundamentals"]
    paths = {}
    for name in (
        "value",
        "quality",
        "size",
        "growth",
        "dividend_yield",
        "momentum",
        "low_volatility",
    ):
        r = json.loads((ROOT / f"examples/{name}_study.json").read_text())
        r.pop("membership", None)
        r["test_period_from"] = "2025-01-01"
        if "fundamentals" in r["signal"]:
            r["signal"]["fundamentals"] = settings
        paths[name] = tmp_path / f"{name}.json"
        paths[name].write_text(json.dumps(r))
    multi = json.loads((ROOT / "examples/multi_factor_study.json").read_text())
    multi.pop("membership")
    multi["test_period_from"] = "2025-01-01"
    multi["signal"]["fundamentals"] = settings
    multi["signal"]["components"] = [
        str(paths[n]) for n in ("value", "quality", "momentum", "low_volatility")
    ]
    paths["multi_factor"] = tmp_path / "multi_factor.json"
    paths["multi_factor"].write_text(json.dumps(multi))
    return paths


def test_factor_comparison_lines_up_every_factor(tmp_path):
    from equity_analytics.research import factor_comparison, factor_comparison_report

    rules = planted_value_market(tmp_path)
    paths = _temp_rules(tmp_path, rules)
    result = factor_comparison.run(
        tmp_path / "prices.csv", tmp_path / "config.json", list(paths.values())
    )
    assert list(result["rows"]) == [
        "Value",
        "Quality",
        "Size",
        "Growth",
        "Dividend yield",
        "Momentum",
        "Low volatility",
        "Multi-factor",
    ]
    # The window starts with the multi-factor score; growth needs two fiscal
    # years, so it starts a year later and is flagged.
    assert result["window"][0] == "2022-07-29"
    assert result["rows"]["Growth"]["starts_later"]
    assert not result["rows"]["Value"]["starts_later"]
    assert "Growth" not in result["score_correlation"]
    assert result["rows"]["Value"]["ic"]["mean"] > 0.15
    corr = result["score_correlation"]
    assert corr.shape == (7, 7) and (corr.values.diagonal() == 1).all()
    assert result["dividend_check"]["compared"] == 0
    html = factor_comparison_report.write(result, tmp_path / "cmp").read_text()
    assert "<h1>Factors compared on the point-in-time Nifty 100</h1>" in html
    assert "Multi-factor" in html


def test_portfolio_study_runs_on_the_multi_factor_score(tmp_path):
    from equity_analytics.research import portfolio_report, portfolio_study

    rules = planted_value_market(tmp_path)
    paths = _temp_rules(tmp_path, rules)
    p = json.loads((ROOT / "examples/portfolio_multi_factor.json").read_text())
    changes = {
        "schema_version": 1,
        "universe_id": "TEST",
        "anchor": {"effective_on": "2025-12-01"},
        "reliable_from": "2021-01-01",
        "changes": [
            {
                "effective_on": "2023-06-30",
                "excluded": ["S01"],
                "included": ["S00"],
                "source": {"title": "t", "url": "https://example.com"},
            }
        ],
    }
    (tmp_path / "changes.json").write_text(json.dumps(changes))
    config = json.loads((tmp_path / "config.json").read_text())
    config["universe"]["former_members"] = ["S01"]
    (tmp_path / "config.json").write_text(json.dumps(config))
    p["membership"] = str(tmp_path / "changes.json")
    p["signals"] = [str(paths["multi_factor"])]
    p["attribution"] = [str(paths["value"]), str(paths["momentum"])]
    result = portfolio_study.run(tmp_path / "prices.csv", tmp_path / "config.json", p)
    assert result["start"] == "2022-06-30"
    assert result["spread_studies"] == ["Value", "Momentum"]
    html = portfolio_report.write(result, tmp_path / "pf").read_text()
    assert "spreads of the value and momentum studies" in html
    assert "Total returns (dividends reinvested)" in html
