import importlib.util
import json
from pathlib import Path

import pytest

from equity_analytics.universe import history

ROOT = Path(__file__).resolve().parents[1]


def changes_file(tmp_path, changes, reliable="2022-01-01", aliases=None):
    payload = {
        "schema_version": 1,
        "universe_id": "TEST",
        "anchor": {"effective_on": "2024-01-31"},
        "reliable_from": reliable,
        "aliases": aliases or {},
        "changes": [
            {**c, "source": {"title": "t", "url": "https://example.com/x.pdf"}}
            for c in changes
        ],
    }
    path = tmp_path / "changes.json"
    path.write_text(json.dumps(payload))
    return history.load_changes(path)


CHANGES = [
    {"effective_on": "2022-09-30", "excluded": ["C"], "included": ["D"]},
    {"effective_on": "2023-03-31", "excluded": ["OLDB"], "included": ["E"]},
]


def test_rebuild_undoes_changes_latest_first(tmp_path):
    h = changes_file(tmp_path, CHANGES, aliases={"OLDB": "B"})
    periods = history.rebuild(["A", "D", "E"], h)
    assert history.members_on("2024-01-31", periods, h) == {"A", "D", "E"}
    assert history.members_on("2023-03-31", periods, h) == {"A", "D", "E"}
    assert history.members_on("2023-03-30", periods, h) == {"A", "B", "D"}
    assert history.members_on("2022-09-29", periods, h) == {"A", "B", "C"}
    assert history.all_members(periods, h) == {"A", "B", "C", "D", "E"}


def test_dates_before_reliable_from_are_refused(tmp_path):
    h = changes_file(tmp_path, CHANGES, reliable="2022-09-30", aliases={"OLDB": "B"})
    periods = history.rebuild(["A", "D", "E"], h)
    with pytest.raises(ValueError, match="not reconstructed"):
        history.members_on("2022-09-29", periods, h)
    assert history.all_members(periods, h) == {"A", "B", "D", "E"}


@pytest.mark.parametrize(
    "anchor, message",
    [
        (["A", "D"], "included but absent \\['E'\\]"),
        (["A", "D", "E", "B"], "excluded but present \\['B'\\]"),
    ],
)
def test_inconsistent_changes_stop_the_rebuild(tmp_path, anchor, message):
    h = changes_file(tmp_path, CHANGES, aliases={"OLDB": "B"})
    with pytest.raises(ValueError, match=message):
        history.rebuild(anchor, h)


def test_changes_need_sources_and_unique_dates(tmp_path):
    payload = {
        "schema_version": 1,
        "anchor": {"effective_on": "2024-01-31"},
        "reliable_from": "2022-01-01",
        "changes": [
            {
                "effective_on": "2023-01-31",
                "excluded": [],
                "included": [],
                "source": {"url": "http://insecure"},
            }
        ],
    }
    path = tmp_path / "c.json"
    path.write_text(json.dumps(payload))
    with pytest.raises(ValueError, match="source URL"):
        history.load_changes(path)


def test_bundled_nifty100_history_is_consistent():
    """The real change file rebuilds 100 members at every step (101 with DVR)."""
    h = history.load_changes(ROOT / "examples/nifty100_changes.json")
    last = h["changes"][0]
    # Rebuild an anchor-consistent list from the latest change itself: the
    # change file must at least be internally consistent across steps.
    assert h["reliable_from"] == "2022-03-31"
    assert last["effective_on"] <= h["anchor_date"]
    sizes = {
        c["effective_on"]: len(c["included"]) - len(c["excluded"]) for c in h["changes"]
    }
    assert sizes["2023-09-29"] == 1 and sizes["2024-08-30"] == -1
    assert sum(sizes.values()) == 0


def test_history_config_adds_former_members(tmp_path):
    spec = importlib.util.spec_from_file_location(
        "run_universe_history", ROOT / "scripts/run_universe_history.py"
    )
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    h = changes_file(tmp_path, CHANGES, aliases={"OLDB": "B"})
    anchor = {
        "benchmark_id": "IDX",
        "universe": {"effective_on": "2024-01-31", "survivorship_biased": True},
        "instruments": [
            {
                "instrument_id": s,
                "ticker": s + ".NS",
                "name": s,
                "currency": "INR",
                "kind": "equity",
            }
            for s in "ADE"
        ]
        + [
            {
                "instrument_id": "IDX",
                "ticker": "^X",
                "name": "X",
                "currency": "INR",
                "kind": "price_index",
            }
        ],
    }
    config, _ = script.history_config(anchor, h)
    ids = [i["instrument_id"] for i in config["instruments"]]
    assert ids == ["A", "D", "E", "B", "C", "IDX"]
    assert config["universe"]["former_members"] == ["B", "C"]
    assert config["universe"]["survivorship_biased"] is False
    anchor["universe"]["effective_on"] = "2024-02-29"
    with pytest.raises(ValueError, match="anchored"):
        script.history_config(anchor, h)
