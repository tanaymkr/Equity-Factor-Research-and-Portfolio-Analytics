import io
import json
import sys
from pathlib import Path
from urllib.error import HTTPError

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from equity_analytics.fundamentals import audit, store, yahoo
from equity_analytics.universe.store import FINANCIALS, GENERAL

INSTRUMENT = {
    "instrument_id": "TCS",
    "ticker": "TCS.NS",
    "name": "Tata Consultancy Services Ltd.",
    "currency": "INR",
    "kind": "equity",
}


def _obs(day, value, period="12M", currency="INR"):
    return {
        "asOfDate": day,
        "periodType": period,
        "currencyCode": currency,
        "reportedValue": {"raw": value, "fmt": "x"},
    }


def _raw(items, symbol="TCS.NS"):
    result = []
    for name, observations in items.items():
        entry = {"meta": {"symbol": [symbol], "type": [name]}}
        if observations is not None:
            entry[name] = observations
        result.append(entry)
    return {"timeseries": {"result": result, "error": None}}


RAW = _raw(
    {
        "annualNetIncome": [_obs("2025-03-31", 485.53e9), _obs("2026-03-31", 492.1e9)],
        "annualOrdinarySharesNumber": [
            _obs("2025-03-31", 3618087518),
            _obs("2026-03-31", 3618087518),
        ],
        "quarterlyOrdinarySharesNumber": [_obs("2026-09-30", 3618087518, "3M")],
        "annualTotalDebt": None,
    }
)
URL = "https://query2.finance.yahoo.com/x"
WHEN = "2026-12-21T10:00:00+00:00"


def test_normalize_keeps_periods_and_values():
    s = yahoo.normalize(RAW, INSTRUMENT, URL, WHEN)
    assert [(p["frequency"], p["period_end"]) for p in s["periods"]] == [
        ("annual", "2025-03-31"),
        ("annual", "2026-03-31"),
        ("quarterly", "2026-09-30"),
    ]
    assert s["periods"][1]["values"] == {
        "NetIncome": 492.1e9,
        "OrdinarySharesNumber": 3618087518.0,
    }
    assert s["source"]["skipped_observations"] == 0


def test_normalize_skips_mislabelled_periods_and_rejects_bad_responses():
    raw = _raw(
        {"annualNetIncome": [_obs("2025-03-31", 1.0), _obs("2025-06-30", 2.0, "3M")]}
    )
    s = yahoo.normalize(raw, INSTRUMENT, URL, WHEN)
    assert s["source"]["skipped_observations"] == 1
    with pytest.raises(ValueError, match="currency"):
        yahoo.normalize(
            _raw({"annualNetIncome": [_obs("2025-03-31", 1.0, currency="USD")]}),
            INSTRUMENT,
            URL,
            WHEN,
        )
    with pytest.raises(ValueError, match="returned"):
        yahoo.normalize(RAW | {}, {**INSTRUMENT, "ticker": "INFY.NS"}, URL, WHEN)
    with pytest.raises(ValueError, match="No financial statements"):
        yahoo.normalize(_raw({"annualNetIncome": None}), INSTRUMENT, URL, WHEN)
    with pytest.raises(ValueError, match="no timeseries"):
        yahoo.normalize({"chart": {}}, INSTRUMENT, URL, WHEN)


def test_validate_rejects_misleading_snapshots():
    good = yahoo.normalize(RAW, INSTRUMENT, URL, WHEN)
    bad = json.loads(json.dumps(good))
    bad["periods"][0]["values"]["OrdinarySharesNumber"] = -1.0
    with pytest.raises(ValueError, match="positive"):
        yahoo.validate_snapshot(bad)
    bad = json.loads(json.dumps(good))
    bad["periods"].append(bad["periods"][0])
    with pytest.raises(ValueError, match="Duplicate"):
        yahoo.validate_snapshot(bad)
    bad = json.loads(json.dumps(good))
    bad["periods"][0]["values"]["Goodwill"] = 1.0
    with pytest.raises(ValueError, match="Unexpected item"):
        yahoo.validate_snapshot(bad)
    bad = json.loads(json.dumps(good))
    bad["source"]["retrieved_at"] = "2026-12-21T10:00:00"
    with pytest.raises(ValueError, match="timezone"):
        yahoo.validate_snapshot(bad)


def test_request_url_asks_for_every_item():
    url = yahoo.request_url("M&M.NS", "2015-01-01", "2026-12-21")
    assert url.startswith(yahoo.ENDPOINT + "M%26M.NS?symbol=M%26M.NS")
    for name in yahoo.ANNUAL:
        assert f"annual{name}" in url
    assert "quarterlyOrdinarySharesNumber" in url
    with pytest.raises(ValueError):
        yahoo.request_url("TCS.NS", "2026-01-01", "2026-01-01")


def test_download_retries_rate_limits_only():
    calls, waits = [], []

    def opener(request, timeout):
        calls.append(request.full_url)
        if len(calls) == 1:
            raise HTTPError(request.full_url, 429, "Too Many Requests", {}, None)
        return io.BytesIO(json.dumps(RAW).encode())

    s = yahoo.download(
        INSTRUMENT, "2015-01-01", "2026-12-21", opener=opener, sleep=waits.append
    )
    assert len(calls) == 2 and waits == [1]
    assert s["instrument"]["instrument_id"] == "TCS"

    def missing(request, timeout):
        raise HTTPError(request.full_url, 404, "Not Found", {}, None)

    with pytest.raises(HTTPError):
        yahoo.download(
            INSTRUMENT, "2015-01-01", "2026-12-21", opener=missing, sleep=waits.append
        )


def test_store_keeps_every_download_and_reads_the_latest(tmp_path):
    first = yahoo.normalize(RAW, INSTRUMENT, URL, "2026-12-20T10:00:00+00:00")
    later_raw = json.loads(json.dumps(RAW))
    later_raw["timeseries"]["result"][0]["annualNetIncome"][1]["reportedValue"][
        "raw"
    ] = 500e9
    later = yahoo.normalize(later_raw, INSTRUMENT, URL, "2026-12-21T10:00:00+00:00")
    a = store.save(first, tmp_path)
    assert store.save(first, tmp_path) == a
    store.save(later, tmp_path)
    assert len(list(tmp_path.glob("*.json"))) == 2
    latest = store.load(tmp_path)["TCS"]
    assert latest["periods"][1]["values"]["NetIncome"] == 500e9
    earlier = store.load(tmp_path, known_at="2026-12-20T12:00:00+00:00")["TCS"]
    assert earlier["periods"][1]["values"]["NetIncome"] == 492.1e9
    table = store.long_table({"TCS": latest})
    assert set(table["field"]) == {"NetIncome", "OrdinarySharesNumber"}
    a.write_bytes(a.read_bytes().replace(b"492100000000.0", b"1.0"))
    with pytest.raises(ValueError, match="changed"):
        store.load(tmp_path)


def _table(rows):
    import pandas as pd

    return pd.DataFrame(
        [("annual", pd.Timestamp(d), f, v, WHEN, c) for c, d, f, v in rows],
        columns=[
            "frequency",
            "period_end",
            "field",
            "value",
            "retrieved_at",
            "instrument_id",
        ],
    )


def test_audit_flags_changed_calendars_and_share_jumps():
    rows = [
        ("A", "2024-03-31", "NetIncome", 1.0),
        ("A", "2025-03-31", "NetIncome", 1.0),
        ("A", "2024-03-31", "OrdinarySharesNumber", 100.0),
        ("A", "2025-03-31", "OrdinarySharesNumber", 140.0),
        ("B", "2022-12-31", "CommonStockEquity", 5.0),
        ("B", "2024-03-31", "CommonStockEquity", 6.0),
    ]
    result = audit.audit(
        _table(rows), ["A", "B", "C"], [{"instrument_id": "C", "error": "404"}]
    )
    assert result["irregular_calendars"] == [
        {
            "instrument_id": "B",
            "period_ends": ["2022-12-31", "2024-03-31"],
            "gaps_months": [15],
        }
    ]
    assert result["share_count_changes"][0]["instrument_id"] == "A"
    assert result["share_count_changes"][0]["ratio"] == pytest.approx(1.4)
    assert result["missing_companies"] == ["C"]
    years = {r["year"]: r for r in result["coverage"]["by_year"]}
    assert years[2024]["companies"] == 2 and years[2024]["Equity"] == 1
    assert years[2025]["Profit"] == 1


def test_first_available_prefers_continuing_operations():
    import pandas as pd

    wide = pd.DataFrame(
        {
            "NetIncomeFromContinuingOperationNetMinorityInterest": [1.0, None],
            "NetIncomeCommonStockholders": [5.0, 7.0],
        }
    )
    got = audit.first_available(wide, audit.KEY_ITEMS["Profit"])
    assert got.tolist() == [1.0, 7.0]


def test_pipeline_rebuilds_outputs_from_saved_downloads(tmp_path):
    import run_fundamentals_pipeline

    config = {
        "universe": {"universe_id": "TEST"},
        "instruments": [
            INSTRUMENT,
            {**INSTRUMENT, "instrument_id": "X", "ticker": "X.NS"},
        ],
    }
    path = tmp_path / "config.json"
    path.write_text(json.dumps(config))
    out = tmp_path / "out"
    store.save(yahoo.normalize(RAW, INSTRUMENT, URL, WHEN), out / "downloads")
    assert (
        run_fundamentals_pipeline.main(["--config", str(path), "--output", str(out)])
        == 0
    )
    summary = json.loads((out / "summary.json").read_text())
    assert summary["companies_with_statements"] == 1
    assert summary["audit"]["missing_companies"] == ["X"]
    assert (out / "report.html").read_text().count("No saved download") == 1
    assert store.read_table(out / "fundamentals.csv").shape[0] == 5


def test_industry_file_uses_nse_names_and_sources():
    payload = json.loads((ROOT / "examples/nifty100_industries.json").read_text())
    assert payload["schema_version"] == 1
    assert set(payload["industries"].values()) <= FINANCIALS | GENERAL
    assert all(s["url"].startswith("https://") for s in payload["sources"])
    assert set(payload["notes"]) <= set(payload["industries"])
    assert payload["industries"]["HDFCBANK"] == "Financial Services"
    assert len(payload["industries"]) == 146
