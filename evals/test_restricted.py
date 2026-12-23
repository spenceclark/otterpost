"""The vendor is configured to omit a notification. Only the HTTP clock and case may wake Otto."""

import os
import time
from uuid import uuid4

import pytest
from recording import (
    PARCEL,
    Actors,
    command,
    compose,
    expect_sql,
    receipts,
    sql,
    staff,
    state,
    wait_for_desk,
)

pytestmark = pytest.mark.skipif(
    os.getenv("EXCLUDED_EVENTS") != "followup.due", reason="Restricted subscription only"
)


def omitted() -> None:
    assert sql("SELECT excluded FROM otterpost.subscriptions") == "{followup.due}"
    assert (
        sql("SELECT count(*) FROM application.relay WHERE envelope->>'event_type'='followup.due'")
        == "0"
    )
    assert (
        sql("SELECT count(*) FROM otto.inbox WHERE event_type='followup.due' AND source='platform'")
        == "0"
    )


def test_lost_worker_commit(client: Actors):
    sql("""CREATE FUNCTION otto.stall() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN PERFORM pg_sleep(60); RETURN NEW; END $$;
        CREATE TRIGGER delay_receipt BEFORE UPDATE ON otto.batches
        FOR EACH ROW WHEN (NEW.receipt IS NOT NULL) EXECUTE FUNCTION otto.stall()""")
    try:
        command(client, "subscribe").raise_for_status()
        expect_sql("SELECT count(*) FROM application.commands WHERE receipt IS NOT NULL", "1")
        expect_sql(
            "SELECT count(*) FROM pg_stat_activity WHERE usename='otto_app' AND wait_event='PgSleep'",
            "1",
        )
        assert sql("SELECT count(*) FROM otto.private_checks") == "0"
        original = compose("ps", "-q", "otto")
        compose("kill", "otto")
        sql("""SELECT pg_terminate_backend(pid) FROM pg_stat_activity
            WHERE usename='otto_app' AND wait_event='PgSleep'""")
    finally:
        sql("DROP TRIGGER delay_receipt ON otto.batches; DROP FUNCTION otto.stall()")
        compose("up", "-d", "--no-deps", "--force-recreate", "--wait", "otto")
    assert original != compose("ps", "-q", "otto")
    deadline = time.monotonic() + 35
    while sql("SELECT count(*) FROM otto.private_checks WHERE status='waiting'") != "1":
        assert time.monotonic() < deadline
        time.sleep(0.5)
    assert sql("SELECT count(DISTINCT batch_id)||'|'||count(*) FROM otto.runs") == "1|2"
    assert sql("SELECT count(*) FROM otterpost.operations WHERE action='schedule'") == "1"
    assert state(client)["due_at"] == "2026-12-21T18:30:00Z"
    start = time.monotonic()
    command(client, "advance").raise_for_status()
    wait_for_desk(client, "status", "sent")
    print("seconds to visible simulated receipt", round(time.monotonic() - start, 2))
    assert sql("SELECT count(*) FROM otterpost.commitments WHERE fired_at IS NOT NULL") == "1"
    assert (
        sql(
            "SELECT count(*) FROM otto.inbox WHERE source='scheduler' AND event_type='followup.due'"
        )
        == "1"
    )
    print(
        "admission, additional case reads, business-clock lag",
        sql("SELECT status,reads,checked_at-due_at FROM otto.private_checks"),
    )
    assert sql("SELECT status FROM otto.private_checks") == "admitted"
    command(client, "replay").raise_for_status()
    expect_sql("SELECT count(*) FROM otterpost.deliveries WHERE acknowledged_at IS NULL", "0")
    omitted()
    assert receipts() == 1
    assert sql("SELECT count(*) FROM otterpost.operations WHERE action='send'") == "1"


@pytest.mark.parametrize("action", ["deliver", "takeover", "cancel", "sms_stop"])
def test_superseded(client: Actors, action: str):
    command(client, "subscribe").raise_for_status()
    expect_sql("SELECT count(*) FROM otto.private_checks", "1")
    if action == "sms_stop":
        client.alex.post(
            PARCEL + "/commands",
            json={
                "action": action,
                "request_id": str(uuid4()),
                "expected_version": state(client)["control_version"],
            },
        ).raise_for_status()
    elif action == "takeover":
        staff(client, action).raise_for_status()
    else:
        command(client, action).raise_for_status()
    command(client, "advance").raise_for_status()
    command(client, "replay").raise_for_status()
    expect_sql("SELECT status FROM otto.private_checks", "superseded")
    if action == "deliver":
        assert state(client)["delivered_at"] == "2026-12-21T18:29:00Z"
    if action == "takeover":
        assert state(client)["owner"] == "operator"
    omitted()
    assert receipts() == 0
    assert sql("SELECT count(*) FROM otterpost.sms_outbox") == "0"


def test_no_fresh_evidence(client: Actors):
    command(client, "subscribe").raise_for_status()
    compose("stop", "partner")
    try:
        command(client, "past_check").raise_for_status()
        expect_sql("SELECT status FROM otto.private_checks", "unresolved")
        assert sql("SELECT reads FROM otto.private_checks") == "4"
        assert receipts() == 0
        queue = client.dispatch.get("/api/dispatch/queue").raise_for_status().json()
        assert any(
            i["reference"] == "OP-1047" and i["state"] in ("failed", "overdue") for i in queue
        )
        staff(client, "takeover").raise_for_status()
    finally:
        compose("up", "-d", "--no-deps", "--wait", "partner")
    command(client, "next_poll").raise_for_status()
    expect_sql("SELECT max(failures) FROM otterpost.tracking", "0")
    staff(client, "send", generation=1).raise_for_status()
    wait_for_desk(client, "status", "sent")
    assert receipts() == 1 and state(client)["owner"] == "operator"
    omitted()
