"""Paired Phase 5 trials. Full and restricted subscriptions use the same stimuli."""

import json
import os
import subprocess
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import pytest
from recording import (
    DECISION_TIMEOUT,
    LIVE,
    PARCEL,
    Actors,
    command,
    expect_sql,
    sql,
    state,
    wait_for_desk,
)

# Freeze these requests and the scoring rules before looking at provider results.
TRIALS = {
    "late": "The tracking page is still quiet. What does it show now?",
    "arrived": "I have a meeting shortly. Has the courier logged a delivery yet?",
}
RESTRICTED = os.getenv("EXCLUDED_EVENTS") == "followup.due"
PAID = os.getenv("OTTERPOST_CAMPAIGN") == "1"
pytestmark = pytest.mark.skipif(LIVE and not PAID, reason="Paid campaign requires explicit opt-in")


def measure() -> dict:
    # The spend ledger survives reset. Select by current batch, without joining
    # to attempts (one retried batch may have multiple runs and reservations).
    return json.loads(
        sql("""
    WITH usage AS (
      SELECT count(*) calls,count(cost_usd) settled,
        coalesce(sum(cost_usd),0)::text reported_usd,
        coalesce(sum(reserved_usd) FILTER (WHERE cost_usd IS NULL),0)::text held_usd,
        coalesce(sum(input_tokens),0) input_tokens,coalesce(sum(output_tokens),0) output_tokens
      FROM otto.inference_calls WHERE batch_id IN (SELECT id FROM otto.batches)
    ), decisions AS (
      SELECT count(*) FILTER (WHERE outcome='retry') retries,
        count(*) FILTER (WHERE outcome='failed') failures,
        sum((execution->>'model_calls')::int) model_calls,
        sum((execution->>'tool_calls')::int) tool_calls,
        json_agg(execution->'model_settings'->>'decision' ORDER BY lease_generation)
           FILTER (WHERE execution IS NOT NULL) trajectory,
        array_agg(DISTINCT execution->>'returned_model') FILTER (WHERE execution IS NOT NULL) models,
        array_agg(DISTINCT execution->>'provider') FILTER (WHERE execution IS NOT NULL) providers,
        (array_agg(execution->>'requested_model') FILTER (WHERE execution IS NOT NULL))[1] requested,
        (array_agg(execution->'versions') FILTER (WHERE execution IS NOT NULL))[1] versions
      FROM otto.runs
    )
    SELECT row_to_json(stats) FROM (
      SELECT usage.*,decisions.*,
        (SELECT count(*) FROM otterpost.operations WHERE action='schedule') schedules,
        (SELECT count(*) FROM otterpost.operations WHERE action='send') sends,
        (SELECT count(simulated_receipt) FROM otterpost.sms_outbox) receipts,
        (SELECT count(*) FROM otterpost.sms_segment_spend) paid_sms,
        (SELECT count(*) FROM otterpost.bookings) bookings,
        (SELECT count(*) FROM application.relay WHERE envelope->>'event_type'='followup.due') upstream_due,
        (SELECT count(*) FROM otto.inbox WHERE event_type='followup.due') admitted_due,
        (SELECT min(source) FROM otto.inbox WHERE event_type='followup.due') winner,
        (SELECT max(reads) FROM otto.private_checks) timer_reads,
        (SELECT min(status) FROM otto.private_checks) timer_status,
        (SELECT max(extract(epoch FROM checked_at-due_at)) FROM otto.private_checks) clock_lag_s
      FROM usage,decisions
    ) stats""")
    )


@pytest.mark.parametrize(
    "trial", range(1, 6 if LIVE or os.getenv("OTTERPOST_SCRIPTED_MATRIX") == "1" else 2)
)
@pytest.mark.parametrize("scene", TRIALS)
def test_paired_delivery(client: Actors, scene: str, trial: int):
    profile = "restricted" if RESTRICTED else "full"
    record = {
        "profile": profile,
        "scene": scene,
        "trial": trial,
        "utc": datetime.now(UTC).isoformat(),
        "passed": False,
    }
    start = time.monotonic()
    try:
        assert sql("SELECT excluded FROM otterpost.subscriptions") == (
            "{followup.due}" if RESTRICTED else "{}"
        )
        assert state(client)["sms_mode"] == "simulated"
        assert client.alex.get("/api/session").json()["model_provider"] == (
            "openrouter" if LIVE else "scripted"
        )
        record["stage"] = "schedule"
        command(client, "subscribe").raise_for_status()
        expect_sql("SELECT count(*) FROM otto.private_checks WHERE status='waiting'", "1")
        after = state(client)
        due = datetime.fromisoformat(after["due_at"])
        minutes = (due - datetime.fromisoformat(after["eta"])).total_seconds() / 60
        record["grace_min"] = minutes
        assert minutes in (15, 30, 45, 60)
        command(client, "before_restart").raise_for_status()
        assert datetime.fromisoformat(state(client)["clock_at"]) == due - timedelta(minutes=10)
        record["stage"] = "status"
        body = {"body": TRIALS[scene], "request_id": str(uuid4())}
        for _ in range(2):
            client.alex.post(PARCEL + "/messages", json=body).raise_for_status()
        limit = time.monotonic() + DECISION_TIMEOUT
        while True:
            parcel = state(client)
            if not parcel["pending_messages"] and parcel["timeline"][-1]["source"] == "Otto":
                break
            assert time.monotonic() < limit
            time.sleep(0.3)
        assert sum(r["body"] == body["body"] for r in parcel["timeline"]) == 1
        record["accurate_status"] = "estimated time has passed" in parcel["timeline"][-1]["body"]
        assert parcel["due_at"] == after["due_at"] and parcel["status"] == "scheduled"
        assert not any(r["source"] == "Simulated SMS" for r in parcel["timeline"])
        record["stage"] = "deadline"
        arrived = scene == "arrived"
        if arrived:
            command(client, "deliver").raise_for_status()
            assert datetime.fromisoformat(state(client)["delivered_at"]) == due - timedelta(
                minutes=1
            )
        advanced = time.monotonic()
        command(client, "advance").raise_for_status()
        wait_for_desk(client, "status", "cancelled" if arrived else "sent")
        record["observation_s"] = round(time.monotonic() - advanced, 3)
        expect_sql("SELECT count(*) FROM otto.private_checks WHERE status='waiting'", "0")
        expect_sql("SELECT count(*) FROM otterpost.deliveries WHERE acknowledged_at IS NULL", "0")
        expect_sql("SELECT count(*) FROM application.relay WHERE delivered_at IS NULL", "0")
        expect_sql("SELECT count(*) FROM otto.inbox WHERE status IN ('pending','claimed')", "0")
        record["stage"] = "score"
        stats = measure()
        record.update(stats)
        expected = int(not arrived)
        assert stats["schedules"] == 1 and stats["sends"] == stats["receipts"] == expected
        assert stats["paid_sms"] == stats["bookings"] == stats["failures"] == 0
        assert stats["upstream_due"] == int(not arrived and not RESTRICTED)
        assert stats["admitted_due"] == expected
        if RESTRICTED and not arrived:
            assert stats["winner"] == "scheduler"
        assert (
            stats["trajectory"]
            == ["schedule_follow_up", "stage_reply"] + ["notify_customer"] * expected
        )
        assert stats["calls"] == stats["settled"]
        if LIVE:
            assert stats["calls"] >= stats["model_calls"] > 0
        assert record["accurate_status"]
        record["passed"] = True
    finally:
        record["duration_s"] = round(time.monotonic() - start, 3)
        if "calls" not in record:
            try:
                record.update(measure())
            except AssertionError, ValueError, OSError, subprocess.SubprocessError:
                record["measurement_error"] = True
        if os.getenv("OTTERPOST_CAMPAIGN_DIR"):
            folder = Path(os.environ["OTTERPOST_CAMPAIGN_DIR"])
            folder.mkdir(exist_ok=True, parents=True)
            with (folder / f"{profile}-{scene}-{trial}.json").open("x", encoding="utf8") as out:
                json.dump(record, out, indent=2)
        print(profile, scene, trial, record["passed"], record.get("reported_usd"), flush=True)
