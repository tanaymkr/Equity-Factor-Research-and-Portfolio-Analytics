import copy
import json
from pathlib import Path

import pytest

from equity_analytics.market.corrections import (
    apply_corrections,
    correction_factor,
    load_corrections,
    validate_corrections,
)
from equity_analytics.market.report import write_report
from equity_analytics.market.returns import compare_returns

ROOT = Path(__file__).resolve().parents[1]
SOURCE = [{"title": "Exchange notice", "url": "https://example.com/notice"}]


def snapshot(cid, closes, kind="equity", adjusted=None):
    adjusted = closes if adjusted is None else adjusted
    return {
        "instrument": {
            "instrument_id": cid,
            "ticker": cid,
            "name": cid,
            "currency": "INR",
            "kind": kind,
        },
        "data_kind": "synthetic",
        "source": {
            "provider": "test",
            "url": "test://fixture",
            "retrieved_at": "2026-01-10T10:00:00Z",
            "close_basis": "split_adjusted" if kind == "equity" else "index_level",
            "adjusted_basis": "split_dividend_adjusted" if kind == "equity" else kind,
        },
        "bars": [
            {"date": f"2026-01-0{n}", "close": c, "adjusted_close": a, "volume": None}
            for n, (c, a) in enumerate(zip(closes, adjusted, strict=True), 1)
        ],
        "actions": [],
        "snapshot_id": 1,
        "sha256": cid,
    }


def demerger(cid="A", boundary="2026-01-03", before=100.0, spos=40.0):
    return {
        "schema_version": 1,
        "tolerance": 0.1,
        "corrections": [
            {
                "instrument_id": cid,
                "event": "demerger",
                "ex_date": boundary,
                "apply_before": boundary,
                "inputs": {"previous_close": before, "spos_price": spos},
                "sources": SOURCE,
            }
        ],
    }


def closes(s, field="close"):
    return [b[field] for b in s["bars"]]


def test_bundled_corrections_validate_with_sourced_factors():
    rows = {
        c["instrument_id"]: c
        for c in load_corrections(ROOT / "examples/price_corrections.json")[
            "corrections"
        ]
    }
    assert rows["TMPV"]["factor"] == pytest.approx(400 / 660.75)
    assert rows["VEDL"]["factor"] == pytest.approx(289.5 / 773.6)
    assert rows["TRENT"]["factor"] == pytest.approx(2 / 3)
    assert rows["TRENT"]["apply_before"] == "2026-01-01"
    assert rows["MOTHERSON"]["factor"] == pytest.approx(200 * 4 / 9 / 64.151299)


def test_demerger_removes_the_false_fall_and_keeps_the_market_move():
    raw = snapshot("A", [100, 100, 38, 39])
    fixed, records = apply_corrections(raw, validate_corrections(demerger()))
    assert closes(fixed) == pytest.approx([40, 40, 38, 39])
    assert {r["status"] for r in records} == {"applied"}
    # The day's move after the correction is the market move from the SPOS price.
    assert records[0]["return_after_correction"] == pytest.approx(38 / 40 - 1)
    assert closes(raw) == [100, 100, 38, 39], "the stored snapshot is unchanged"


def test_already_adjusted_series_is_left_alone():
    raw = snapshot("A", [40, 40, 38, 39])
    fixed, records = apply_corrections(raw, validate_corrections(demerger()))
    assert closes(fixed) == [40, 40, 38, 39]
    assert all(r["status"].startswith("already adjusted") for r in records)


def test_fields_are_checked_independently():
    raw = snapshot("A", [100, 100, 38, 39], adjusted=[40, 40, 38, 39])
    fixed, records = apply_corrections(raw, validate_corrections(demerger()))
    assert closes(fixed) == pytest.approx([40, 40, 38, 39])
    assert closes(fixed, "adjusted_close") == [40, 40, 38, 39]
    status = {r["field"]: r["status"] for r in records}
    assert status["close"] == "applied"
    assert status["adjusted_close"].startswith("already adjusted")


def test_wrong_date_or_factor_is_rejected():
    raw = snapshot("A", [100, 100, 70, 71])
    with pytest.raises(ValueError, match="matches neither"):
        apply_corrections(raw, validate_corrections(demerger()))


def test_correction_outside_the_series_is_recorded_not_applied():
    raw = snapshot("A", [100, 101, 102])
    fixed, records = apply_corrections(
        raw, validate_corrections(demerger(boundary="2025-06-01"))
    )
    assert closes(fixed) == [100, 101, 102]
    assert {r["status"] for r in records} == {"outside series"}


def test_other_instruments_are_untouched():
    raw = snapshot("B", [100, 100, 38, 39])
    fixed, records = apply_corrections(raw, validate_corrections(demerger()))
    assert fixed["bars"] == raw["bars"] and records == []


def test_overadjusted_demerger_raises_earlier_prices():
    payload = {
        "schema_version": 1,
        "tolerance": 0.1,
        "corrections": [
            {
                "instrument_id": "A",
                "event": "demerger_overadjusted",
                "ex_date": "2026-01-03",
                "apply_before": "2026-01-03",
                # True pre-open 85 vs close 100; later 1:1 bonus halves prices;
                # vendor shows 30 before the event instead of 42.5.
                "inputs": {
                    "previous_close": 100.0,
                    "spos_price": 85.0,
                    "later_adjustment": 0.5,
                    "vendor_previous_close": 30.0,
                },
                "sources": SOURCE,
            }
        ],
    }
    raw = snapshot("A", [30, 30, 41, 42])
    fixed, records = apply_corrections(raw, validate_corrections(payload))
    assert closes(fixed)[:2] == pytest.approx([42.5, 42.5])
    assert records[0]["return_after_correction"] == pytest.approx(41 / 42.5 - 1)


def test_bonus_factor():
    assert correction_factor(
        {"event": "bonus", "inputs": {"shares_held": 2, "bonus_shares": 1}}
    ) == pytest.approx(2 / 3)


@pytest.mark.parametrize(
    "change, message",
    [
        (lambda c: c.update(sources=[]), "needs a source"),
        (lambda c: c.update(event="merger"), "Unsupported"),
        (lambda c: c["inputs"].update(spos_price=120.0), "lower the parent"),
        (lambda c: c["inputs"].update(spos_price=95.0), "too close to 1"),
        (lambda c: c.update(apply_before="2026/01/03"), "YYYY-MM-DD|Invalid"),
    ],
)
def test_invalid_corrections_are_rejected(change, message):
    payload = demerger()
    change(payload["corrections"][0])
    with pytest.raises(ValueError, match=message):
        validate_corrections(payload)


def test_duplicate_correction_rejected():
    payload = demerger()
    payload["corrections"].append(copy.deepcopy(payload["corrections"][0]))
    with pytest.raises(ValueError, match="Duplicate"):
        validate_corrections(payload)


def test_report_lists_corrections(tmp_path):
    stock, _ = apply_corrections(
        snapshot("A", [100, 100, 38, 39]), validate_corrections(demerger())
    )
    bench = snapshot("B", [1000, 1001, 1002, 1003], kind="price_index")
    result = compare_returns([stock, bench], "B", start="2026-01-01", end="2026-01-05")
    result["price_corrections"] = stock["price_corrections"]
    html = write_report(result, [stock, bench], tmp_path).read_text(encoding="utf-8")
    assert "Corporate-action corrections" in html
    assert "applied" in html
    returns = [
        r["return"]
        for r in result["returns"]
        if r["instrument_id"] == "A" and r["end_date"] == "2026-01-03"
    ]
    assert returns == [pytest.approx(-0.05)]
    assert (tmp_path / "price_corrections.csv").read_text(encoding="utf-8-sig")
    assert json.loads((tmp_path / "summary.json").read_text())["price_corrections"]


@pytest.mark.parametrize("skip", [False, True])
def test_pipeline_applies_corrections_end_to_end(tmp_path, capsys, skip):
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "run_price_pipeline", ROOT / "scripts/run_price_pipeline.py"
    )
    pipeline = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pipeline)
    files = []
    for s in (
        snapshot("A", [100, 100, 38, 39]),
        snapshot("B", [1000, 1001, 1002, 1003], kind="price_index"),
    ):
        p = {k: v for k, v in s.items() if k not in {"snapshot_id", "sha256"}}
        p["schema_version"] = 1
        path = tmp_path / f"{s['instrument']['instrument_id']}.json"
        path.write_text(json.dumps(p))
        files.append(path)
    config = {
        "schema_version": 1,
        "start": "2026-01-01",
        "end_exclusive": "2026-01-05",
        "benchmark_id": "B",
        "return_basis": "price",
        "instruments": [snapshot(c, [1])["instrument"] for c in ("AZ" if skip else "A")]
        + [snapshot("B", [1], kind="price_index")["instrument"]],
    }
    (tmp_path / "config.json").write_text(json.dumps(config))
    (tmp_path / "corrections.json").write_text(json.dumps(demerger()))
    code = pipeline.main(
        [
            "--config",
            str(tmp_path / "config.json"),
            "--corrections",
            str(tmp_path / "corrections.json"),
            "--db",
            str(tmp_path / "market.sqlite"),
            "--output",
            str(tmp_path / "out"),
            "--import",
            *map(str, files),
            *(["--skip-unavailable"] if skip else []),
        ]
    )
    assert code == 0, capsys.readouterr().err
    assert "Correction A close applied" in capsys.readouterr().out
    rows = (tmp_path / "out/prices.csv").read_text(encoding="utf-8-sig").splitlines()
    first_a = next(r for r in rows if r.startswith("A,2026-01-01"))
    assert first_a.split(",")[2] == "40.0"
    if skip:
        unavailable = json.loads((tmp_path / "out/unavailable.json").read_text())
        assert [u["instrument_id"] for u in unavailable] == ["Z"]
