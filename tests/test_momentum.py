import importlib.util
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from equity_analytics.research import analysis, backtest, panel, signals

ROOT = Path(__file__).resolve().parents[1]


def monthly_prices(values, start="2022-01-31"):
    index = pd.date_range(start, periods=len(next(iter(values.values()))), freq="ME")
    return pd.DataFrame(values, index=index, dtype=float)


def test_momentum_skips_latest_month_and_never_fills():
    p = monthly_prices({"A": [100 + i for i in range(14)], "B": [100.0] * 14})
    p.loc[p.index[1], "B"] = np.nan
    m = signals.momentum(p, lookback=12, skip=1)
    assert m["A"].iloc[12] == pytest.approx(111 / 100 - 1)
    assert m["A"].iloc[13] == pytest.approx(112 / 101 - 1)
    assert m["A"].iloc[:12].isna().all()
    assert math.isnan(m["B"].iloc[13]), "a missing start price gives no score"


def test_winsorise_and_zscore():
    scores = pd.DataFrame([[1.0, 2.0, 3.0, 4.0, 100.0]])
    clipped = signals.winsorise(scores, 0.0, 0.75)
    assert clipped.iloc[0, 4] == pytest.approx(4.0)
    z = signals.zscore(clipped)
    assert z.iloc[0].mean() == pytest.approx(0.0)
    assert z.iloc[0].std() == pytest.approx(1.0)


def test_forward_returns_align_to_signal_date():
    p = monthly_prices({"A": [100.0, 110.0, 99.0]})
    f = signals.forward_returns(p)
    assert f["A"].iloc[0] == pytest.approx(0.10)
    assert f["A"].iloc[1] == pytest.approx(-0.10)
    assert math.isnan(f["A"].iloc[2])


def test_information_coefficient_and_quintiles():
    names = [f"S{i}" for i in range(25)]
    dates = pd.date_range("2022-01-31", periods=3, freq="ME")
    scores = pd.DataFrame(
        [list(range(25))] * 3, index=dates, columns=names, dtype=float
    )
    returns = scores / 1000
    ic = analysis.information_coefficient(scores, returns, minimum=20)
    assert ic.tolist() == pytest.approx([1.0, 1.0, 1.0])
    reversed_ic = analysis.information_coefficient(scores, -returns, minimum=20)
    assert reversed_ic.tolist() == pytest.approx([-1.0] * 3)
    q = analysis.quantile_returns(scores, returns, 5, minimum=20)
    assert list(q.columns) == ["Q1", "Q2", "Q3", "Q4", "Q5"]
    assert q.iloc[0]["Q5"] - q.iloc[0]["Q1"] == pytest.approx(0.020)
    assert analysis.information_coefficient(scores.iloc[:, :10], returns, 20).empty


def test_summarise_t_statistic():
    s = analysis.summarise(pd.Series([0.01, 0.03, 0.02, 0.02]))
    assert s["mean"] == pytest.approx(0.02)
    assert s["t_stat"] == pytest.approx(
        0.02 / pd.Series([0.01, 0.03, 0.02, 0.02]).std() * 2
    )
    assert s["hit"] == 1.0


def test_month_ends_drop_the_partial_last_month():
    dates = pd.to_datetime(["2026-01-29", "2026-01-30", "2026-02-27", "2026-03-02"])
    ends = panel.month_ends(pd.Series(1.0, index=dates))
    assert [str(d.date()) for d in ends] == ["2026-01-30", "2026-02-27"]


def test_backtest_costs_turnover_and_drift():
    dates = pd.to_datetime(["2026-01-30", "2026-02-27", "2026-03-31"])
    daily = pd.DataFrame(
        {"A": [100, 120, 120], "B": [100, 100, 110], "C": [100, 90, 90]},
        index=dates,
        dtype=float,
    )
    scores = pd.DataFrame(
        {"A": [3.0, 1.0, 0.0], "B": [2.0, 3.0, 0.0], "C": [1.0, 2.0, 0.0]},
        index=dates,
    )
    t = backtest.run(scores, daily, list(dates), fraction=2 / 3, cost_bps=50)
    first, second = t.iloc[0], t.iloc[1]
    assert first["names"] == "A,B" and second["names"] == "B,C"
    assert first["gross_return"] == pytest.approx(0.10)
    assert first["turnover_one_way"] == pytest.approx(0.5)  # bought everything
    assert first["net_return"] == pytest.approx((1 - 0.005) * 1.10 - 1)
    # After month 1, A has drifted to 120/220 and B to 100/220. Selling all of
    # A and moving B to 50% and C to 50% trades 120/220 + |0.5-100/220| + 0.5.
    traded = 120 / 220 + abs(0.5 - 100 / 220) + 0.5
    assert second["turnover_one_way"] == pytest.approx(traded / 2)
    assert second["gross_return"] == pytest.approx((0.10 + 0.0) / 2)


def test_backtest_uses_last_price_when_month_end_is_missing():
    dates = pd.to_datetime(["2026-01-30", "2026-02-20", "2026-02-27"])
    daily = pd.DataFrame(
        {"A": [100.0, 105.0, np.nan], "B": [100.0, 100.0, 110.0]}, index=dates
    )
    scores = pd.DataFrame({"A": [2.0, 0.0], "B": [1.0, 0.0]}, index=dates[[0, 2]])
    t = backtest.run(scores, daily, list(dates[[0, 2]]), fraction=1.0, cost_bps=0)
    assert t.iloc[0]["gross_return"] == pytest.approx((0.05 + 0.10) / 2)
    assert t.iloc[0]["stale_prices"] == "A"


def test_performance_statistics():
    r = pd.Series(
        [0.10, -0.20, 0.05], index=pd.date_range("2026-01-31", periods=3, freq="ME")
    )
    s = backtest.performance(r, risk_free=0.0)
    assert s["total_return"] == pytest.approx(1.10 * 0.80 * 1.05 - 1)
    assert s["annual_return"] == pytest.approx((1.10 * 0.80 * 1.05) ** 4 - 1)
    assert s["max_drawdown"] == pytest.approx(-0.20)
    bench = pd.Series([0.0, 0.0, 0.0], index=r.index)
    assert backtest.performance(r, 0.0, bench)["active_return"] == pytest.approx(
        r.mean() * 12
    )


def synthetic_inputs(tmp_path):
    """Daily-ish prices where past winners keep winning, plus an index."""
    rng = np.random.default_rng(7)
    dates = pd.bdate_range("2021-01-01", "2024-02-15")
    names = [f"S{i:02d}" for i in range(40)]
    drift = np.linspace(-0.0015, 0.0015, len(names))
    noise = rng.normal(0, 0.004, (len(dates), len(names)))
    prices = 100 * np.exp(np.cumsum(drift + noise, axis=0))
    rows = []
    for j, name in enumerate(names):
        rows += [
            {"instrument_id": name, "date": d.date().isoformat(), "close": prices[i, j]}
            for i, d in enumerate(dates)
        ]
    rows += [
        {"instrument_id": "IDX", "date": d.date().isoformat(), "close": 1000 + i}
        for i, d in enumerate(dates)
    ]
    pd.DataFrame(rows).to_csv(tmp_path / "prices.csv", index=False)
    config = {
        "benchmark_id": "IDX",
        "instruments": [{"instrument_id": n, "kind": "equity"} for n in names]
        + [{"instrument_id": "IDX", "kind": "price_index"}],
        "universe": {"survivorship_biased": True, "effective_on": "2024-02-01"},
    }
    (tmp_path / "config.json").write_text(json.dumps(config))
    rules = json.loads((ROOT / "examples/momentum_study.json").read_text())
    rules["test_period_from"] = "2023-09-01"
    rules.pop("membership", None)
    (tmp_path / "rules.json").write_text(json.dumps(rules))


def test_study_finds_planted_momentum_end_to_end(tmp_path, capsys):
    synthetic_inputs(tmp_path)
    spec = importlib.util.spec_from_file_location(
        "run_momentum_study", ROOT / "scripts/run_momentum_study.py"
    )
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    code = script.main(
        [
            "--prices",
            str(tmp_path / "prices.csv"),
            "--config",
            str(tmp_path / "config.json"),
            "--rules",
            str(tmp_path / "rules.json"),
            "--output",
            str(tmp_path / "out"),
        ]
    )
    assert code == 0, capsys.readouterr().err
    summary = json.loads((tmp_path / "out/summary.json").read_text())
    assert summary["ic_summary"]["Full period"]["mean"] > 0.3
    full = summary["performance"]["Full period"]
    assert (
        full["Momentum (before costs)"]["annual_return"]
        > full["Equal-weight universe"]["annual_return"]
    )
    html = (tmp_path / "out/report.html").read_text(encoding="utf-8")
    assert "Survivorship bias" in html and "<svg" in html
    assert set(summary["cost_sensitivity"]) == {"0", "10", "20", "40", "60"}


def test_point_in_time_membership_limits_scores(tmp_path):
    from equity_analytics.research import momentum_study

    synthetic_inputs(tmp_path)
    config = json.loads((tmp_path / "config.json").read_text())
    # S00 joined the index on 2023-06-30; S01 left it then.
    config["universe"]["former_members"] = ["S01"]
    config["universe"]["effective_on"] = "2024-02-01"
    (tmp_path / "config.json").write_text(json.dumps(config))
    changes = {
        "schema_version": 1,
        "universe_id": "TEST",
        "anchor": {"effective_on": "2024-02-01"},
        "reliable_from": "2022-01-01",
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
    rules = json.loads((tmp_path / "rules.json").read_text())
    rules["membership"] = str(tmp_path / "changes.json")
    rules["analysis"]["minimum_names"] = 20
    result = momentum_study.run(
        tmp_path / "prices.csv", tmp_path / "config.json", rules
    )
    scores = result["scores"]
    before = scores.loc[:"2023-05-31"]
    after = scores.loc["2023-06-30":]
    assert before["S00"].isna().all() and before["S01"].notna().all()
    assert after["S00"].notna().all() and after["S01"].isna().all()
    assert result["membership"]["members_per_date"] == [39, 39]


def test_low_volatility_study_report_is_labelled(tmp_path):
    from equity_analytics.research import factor_report, factor_study

    synthetic_inputs(tmp_path)
    rules = json.loads((ROOT / "examples/low_volatility_study.json").read_text())
    rules.pop("membership")
    rules["test_period_from"] = "2023-09-01"
    result = factor_study.run(tmp_path / "prices.csv", tmp_path / "config.json", rules)
    html = factor_report.write(result, tmp_path / "lv").read_text(encoding="utf-8")
    assert "<h1>Low volatility in Indian large caps</h1>" in html
    assert "Low volatility (after costs)" in result["series"].columns
