"""Reject partial comparisons and never drop the costs of failed attempts."""

import json
from pathlib import Path

import pytest
from replay import selection
from report_campaign import PROFILES, SCENES, read, stats, summary


def test_only_complete_unique_pairs(tmp_path):
    for profile in PROFILES:
        for scene in SCENES:
            path = tmp_path / f"{profile}-{scene}.json"
            path.write_text(json.dumps({"profile": profile, "scene": scene, "trial": 1}))
    assert len(read(tmp_path, 1)) == 4
    with pytest.raises(ValueError):
        read(tmp_path, 5)
    (tmp_path / "duplicate.json").write_bytes((tmp_path / "full-late.json").read_bytes())
    with pytest.raises(ValueError):
        read(tmp_path, 1)


def test_failed_trials_contribute_cost_and_unknowns():
    row = {
        "passed": False,
        "calls": 2,
        "settled": 1,
        "held_usd": "0.01",
        "reported_usd": "0.001",
        "input_tokens": 200,
        "output_tokens": 20,
        "receipts": 0,
        "sends": 0,
        "retries": 1,
        "failures": 1,
        "upstream_due": 1,
        "paid_sms": 0,
        "bookings": 0,
        "winner": "platform",
    }
    result = stats([row, {"passed": False, "measurement_error": True}])
    assert result["trials"] == 2 and result["passed"] == 0 and result["missing_measurements"] == 1
    assert result["reported_usd"] == "0.001"
    assert result["held_usd"] == "0.01" and result["unsettled"] == 1


def test_dispatch_dataset_rejects_unrecognised_fields_and_deduplicates(tmp_path):
    path = tmp_path / "decision.json"
    entry = {"schema": 1, "decision": "schedule"}
    path.write_text(json.dumps(entry))
    assert selection([path, path]) == ["evals/test_recording.py::test_replace_before_due"]
    send = tmp_path / "send.json"
    send.write_text(json.dumps(entry | {"decision": "send"}))
    assert selection([path, send]) == [
        "evals/test_recording.py::test_replace_before_due",
        "evals/test_recording.py::test_silence",
    ]
    for extra in ({"comment": "private"}, {"decision": "arbitrary.py"}, {"schema": True}):
        path.write_text(json.dumps(entry | extra))
        with pytest.raises(ValueError):
            selection([path])


def test_published_baseline_agrees_with_trial_records():
    path = Path(__file__).resolve().parents[1] / "docs/phase5-results.json"
    report = json.loads(path.read_text(encoding="utf8"))
    assert report["schema"] == 1 and report["scripted"] is False
    rows = report["trials"]
    assert len(rows) == 20
    assert {(r["profile"], r["scene"], r["trial"]) for r in rows} == {
        (p, s, n) for p in PROFILES for s in SCENES for n in range(1, 6)
    }
    assert report["cells"] == summary(rows)
