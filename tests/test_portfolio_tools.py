import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from equity_analytics.research import daily, factor_index, risk, signals, weights

ROOT = Path(__file__).resolve().parents[1]


def prices(values):
    index = pd.bdate_range("2026-01-01", periods=len(next(iter(values.values()))))
    return pd.DataFrame(values, index=index, dtype=float)


def test_simulate_drift_turnover_and_costs():
    p = prices({"A": [100, 110, 110, 121], "B": [100, 100, 90, 90]})
    d = p.index
    schedule = [
        (d[0], pd.Series({"A": 0.5, "B": 0.5})),
        (d[2], pd.Series({"A": 0.5, "B": 0.5})),
    ]
    out = daily.simulate(p, schedule, cost_bps=100, base=1000)
    lv = out["levels"]
    assert lv.iloc[0] == pytest.approx(1000 * 0.99)  # first purchase costs 1%
    assert lv.iloc[1] == pytest.approx(990 * (0.5 * 1.1 + 0.5))
    # Day 2: A at 110, B at 90 -> value 990*(0.55+0.45)=990; weights 0.55/0.45.
    drift_a = 0.5 * 1.1 / (0.5 * 1.1 + 0.5 * 0.9)
    traded = abs(0.5 - drift_a) * 2
    assert out["resets"]["turnover_one_way"].iloc[1] == pytest.approx(traded / 2)
    assert lv.iloc[2] == pytest.approx(990 * (1 - traded / 100))
    assert lv.iloc[3] == pytest.approx(lv.iloc[2] * (0.5 * 1.1 + 0.5))


def test_simulate_values_stale_prices_and_refuses_unpriced_buys():
    p = prices({"A": [100, np.nan, 120], "B": [100, 100, 100]})
    out = daily.simulate(p, [(p.index[0], pd.Series({"A": 0.5, "B": 0.5}))])
    assert out["levels"].iloc[1] == pytest.approx(1000)
    assert out["stale_valuations"] == 1
    p2 = prices({"A": [np.nan, 100], "B": [100, 100]})
    with pytest.raises(ValueError, match="No price"):
        daily.simulate(p2, [(p2.index[0], pd.Series({"A": 0.5, "B": 0.5}))])
    with pytest.raises(ValueError, match="sum to 1"):
        daily.simulate(p, [(p.index[0], pd.Series({"A": 0.5}))])


def test_cap_weights_spreads_excess():
    w = weights.cap_weights(pd.Series({"A": 0.7, "B": 0.2, "C": 0.1}), 0.5)
    assert w.to_dict() == pytest.approx({"A": 0.5, "B": 0.5 * 2 / 3, "C": 0.5 / 3})
    with pytest.raises(ValueError, match="too low"):
        weights.cap_weights(pd.Series({"A": 0.5, "B": 0.5}), 0.4)


def test_minimum_variance_matches_closed_form():
    cov = pd.DataFrame([[0.04, 0.0], [0.0, 0.01]], index=["A", "B"], columns=["A", "B"])
    w = weights.minimum_variance(cov, cap=1.0)
    assert w["A"] == pytest.approx(0.2, abs=1e-5)
    assert w["B"] == pytest.approx(0.8, abs=1e-5)
    capped = weights.minimum_variance(cov, cap=0.6)
    assert capped["B"] == pytest.approx(0.6, abs=1e-5)


def test_mean_variance_tilts_towards_scores():
    cov = pd.DataFrame(np.eye(3) * 0.04, index=list("ABC"), columns=list("ABC"))
    scores = pd.Series({"A": 1.0, "B": 0.0, "C": -1.0})
    w = weights.mean_variance(scores, cov, risk_aversion=200, cap=1.0)
    # Interior solution: w = 1/3 + z / (2 x 200 x 0.04) = 1/3 + z / 16.
    assert w.to_dict() == pytest.approx(
        {"A": 1 / 3 + 1 / 16, "B": 1 / 3, "C": 1 / 3 - 1 / 16}, abs=1e-4
    )


def test_ledoit_wolf_shrinks_and_stays_positive_definite():
    rng = np.random.default_rng(0)
    x = pd.DataFrame(rng.normal(0, 0.01, (60, 30)))
    cov, shrink = weights.ledoit_wolf(x)
    assert 0 < shrink <= 1
    assert np.linalg.eigvalsh(cov.to_numpy()).min() > 0
    sample = weights.sample_covariance(x)
    # Shrinkage pulls the smallest eigenvalue up from the sample's.
    assert (
        np.linalg.eigvalsh(cov.to_numpy()).min()
        > np.linalg.eigvalsh(sample.to_numpy()).min()
    )


def test_var_es_and_regression():
    r = pd.Series(np.linspace(-0.05, 0.05, 101))
    var, es = risk.value_at_risk(r, 0.95)
    assert var == pytest.approx(0.045, abs=1e-3)
    assert es >= var
    rng = np.random.default_rng(3)
    f = pd.DataFrame({"m": rng.normal(0, 0.04, 200), "s": rng.normal(0, 0.02, 200)})
    y = 0.001 + 0.8 * f["m"] + 0.3 * f["s"] + rng.normal(0, 0.001, 200)
    reg = risk.regression(y, f)
    assert reg["coefficients"]["m"]["value"] == pytest.approx(0.8, abs=0.01)
    assert reg["coefficients"]["s"]["value"] == pytest.approx(0.3, abs=0.02)
    assert reg["r_squared"] > 0.99


def test_worst_drawdown_window():
    lv = pd.Series(
        [100, 120, 90, 110, 80, 130], index=pd.bdate_range("2026-01-01", periods=6)
    )
    peak, trough, fall = risk.worst_drawdown_window(lv)
    assert (peak, trough) == (lv.index[1], lv.index[4])
    assert fall == pytest.approx(80 / 120 - 1)


def test_low_volatility_signal():
    rng = np.random.default_rng(5)
    idx = pd.bdate_range("2025-01-01", periods=300)
    calm = 100 * np.cumprod(1 + rng.normal(0, 0.005, 300))
    wild = 100 * np.cumprod(1 + rng.normal(0, 0.03, 300))
    p = pd.DataFrame({"CALM": calm, "WILD": wild}, index=idx)
    s = signals.low_volatility(p, [idx[-1]], window=252, min_obs=200)
    assert s.loc[idx[-1], "CALM"] > s.loc[idx[-1], "WILD"]
    assert s.loc[idx[-1], "WILD"] == pytest.approx(
        -(p["WILD"].pct_change().iloc[-252:].std() * np.sqrt(252))
    )


def test_selection_buffer_keeps_constituents_within_rank():
    scores = pd.Series({f"S{i}": 10 - i for i in range(10)})  # S0 best
    picked = factor_index.select(scores, previous=["S6", "S9"], size=3, buffer_rank=7)
    assert picked == ["S6", "S0", "S1"]  # S6 (rank 7) kept, S9 (rank 10) dropped


def test_review_dates_use_previous_month_as_reference():
    idx = pd.bdate_range("2026-01-01", "2026-07-15")
    reviews = factor_index.review_dates(pd.Series(1.0, index=idx), [3, 6])
    assert [(r.date().isoformat(), e.date().isoformat()) for r, e in reviews] == [
        ("2026-02-27", "2026-03-31"),
        ("2026-05-29", "2026-06-30"),
    ]


def synthetic_point_in_time(tmp_path):
    rng = np.random.default_rng(11)
    dates = pd.bdate_range("2021-01-01", "2024-02-15")
    names = [f"S{i:02d}" for i in range(60)]
    vols = np.linspace(0.005, 0.03, len(names))
    rets = rng.normal(0.0004, 1, (len(dates), len(names))) * vols
    px = 100 * np.exp(np.cumsum(rets, axis=0))
    rows = []
    for j, n in enumerate(names):
        rows += [
            {
                "instrument_id": n,
                "date": d.date().isoformat(),
                "close": px[i, j],
                "volume": 1000,
            }
            for i, d in enumerate(dates)
        ]
    rows += [
        {
            "instrument_id": "IDX",
            "date": d.date().isoformat(),
            "close": 1000 * (1.0003**i),
            "volume": 1,
        }
        for i, d in enumerate(dates)
    ]
    pd.DataFrame(rows).to_csv(tmp_path / "prices.csv", index=False)
    config = {
        "benchmark_id": "IDX",
        "instruments": [{"instrument_id": n, "kind": "equity"} for n in names]
        + [{"instrument_id": "IDX", "kind": "price_index"}],
        "universe": {"effective_on": "2024-02-01", "former_members": ["S59"]},
    }
    (tmp_path / "config.json").write_text(json.dumps(config))
    changes = {
        "schema_version": 1,
        "anchor": {"effective_on": "2024-02-01"},
        "reliable_from": "2022-01-01",
        "changes": [
            {
                "effective_on": "2023-03-31",
                "excluded": ["S59"],
                "included": ["S58"],
                "source": {"title": "t", "url": "https://example.com"},
            }
        ],
    }
    (tmp_path / "changes.json").write_text(json.dumps(changes))
    return tmp_path


def test_factor_index_end_to_end(tmp_path):
    from equity_analytics.research import index_report

    synthetic_point_in_time(tmp_path)
    m = factor_index.load_methodology(
        ROOT / "examples/indices/nifty100_low_volatility_20.json"
    )
    m["universe"]["membership"] = str(tmp_path / "changes.json")
    m["selection"]["minimum_eligible"] = 30
    result = factor_index.build(tmp_path / "prices.csv", tmp_path / "config.json", m)
    first = result["reviews"][0]
    assert first["effective_date"] == "2022-03-31"
    assert len(first["weights"]) == 20
    assert max(first["weights"].values()) <= 0.1 + 1e-9
    # Calm stocks (low numbers) dominate a low-volatility index.
    assert sum(int(k[1:]) < 25 for k in first["weights"]) >= 18
    assert result["stats"]["Index"]["annual_volatility"] < 0.15
    report = index_report.write(result, tmp_path / "idx")
    assert "Reviews" in report.read_text(encoding="utf-8")


def test_portfolio_study_end_to_end(tmp_path):
    from equity_analytics.research import portfolio_report, portfolio_study

    synthetic_point_in_time(tmp_path)
    rule_files = []
    for name in ("momentum_study", "low_volatility_study"):
        r = json.loads((ROOT / f"examples/{name}.json").read_text())
        r["membership"] = str(tmp_path / "changes.json")
        r["analysis"]["minimum_names"] = 30
        r["test_period_from"] = "2023-09-01"
        path = tmp_path / f"{name}.json"
        path.write_text(json.dumps(r))
        rule_files.append(str(path))
    rules = json.loads((ROOT / "examples/portfolio_study.json").read_text())
    rules.update(membership=str(tmp_path / "changes.json"), signals=rule_files)
    rules["stress_windows"] = [
        {"label": "w", "start": "2023-01-02", "end": "2023-02-01"}
    ]
    result = portfolio_study.run(
        tmp_path / "prices.csv", tmp_path / "config.json", rules
    )
    s = result["stats"]
    assert (
        s["Minimum variance (shrinkage)"]["annual_volatility"]
        < s["Equal weight"]["annual_volatility"]
    )
    assert s["Optimised"]["average_max_weight"] <= 0.1 + 1e-6
    ratio = result["forecast_check"]["Minimum variance (shrinkage)"][
        "realised_over_forecast"
    ]
    assert 0.7 < ratio < 1.3
    html = portfolio_report.write(result, tmp_path / "pf").read_text(encoding="utf-8")
    assert "Stress periods" in html and "Attribution" in html
