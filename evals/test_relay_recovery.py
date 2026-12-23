"""Interleave staff, courier and worker actions at real persistence boundaries."""

import os
from uuid import uuid4

import pytest
from recording import (
    PARCEL,
    Actors,
    command,
    expect_sql,
    receipts,
    sql,
    staff,
    state,
    wait_for_desk,
)


def test_takeover_during_schedule(client: Actors):
    # Hold only this disposable BFF command, never the vendor workspace.
    sql("""CREATE FUNCTION application.pause_schedule() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN PERFORM pg_sleep(4); RETURN NEW; END $$;
        CREATE TRIGGER delay_schedule AFTER INSERT ON application.commands
        FOR EACH ROW WHEN (NEW.command->>'action'='schedule') EXECUTE FUNCTION application.pause_schedule()""")
    try:
        client.alex.post(
            PARCEL + "/commands",
            json={
                "action": "subscribe",
                "expected_version": state(client)["control_version"],
                "request_id": str(uuid4()),
            },
        ).raise_for_status()
        expect_sql(
            "SELECT count(*) FROM pg_stat_activity WHERE usename='portal_app' AND wait_event='PgSleep'",
            "1",
        )
        staff(client, "takeover").raise_for_status()
    finally:
        sql(
            "DROP TRIGGER delay_schedule ON application.commands; DROP FUNCTION application.pause_schedule()"
        )
    expect_sql("SELECT count(*) FROM application.commands WHERE rejected_at IS NOT NULL", "1")
    staff(client, "schedule", due_at="2026-12-21T18:30:00Z").raise_for_status()
    staff(client, "handback", body="Please continue monitoring.").raise_for_status()
    expect_sql(
        "SELECT count(*) FROM otto.inbox WHERE event_type='ownership.returned' AND status='processed'",
        "1",
    )
    command(client, "advance").raise_for_status()
    wait_for_desk(client, "status", "sent")
    expect_sql(
        "SELECT count(*) FROM application.relay WHERE envelope->>'event_type'='sms.receipt' AND delivered_at IS NOT NULL",
        "1",
    )
    client.alex.post(
        PARCEL + "/messages", json={"request_id": str(uuid4()), "body": "Where is it?"}
    ).raise_for_status()
    expect_sql("SELECT count(*) FROM otterpost.operations WHERE action='reply'", "1")
    assert receipts() == 1
    assert sql("SELECT count(*) FROM otterpost.operations WHERE action='schedule'") == "1"


@pytest.mark.skipif(
    os.getenv("EXCLUDED_EVENTS") != "followup.due", reason="Isolate the private scheduler"
)
def test_early_reads_leave_the_due_budget_intact(client: Actors):
    command(client, "subscribe").raise_for_status()
    expect_sql("SELECT count(*) FROM otto.private_checks", "1")
    # Hold all courier polls so the list supplies no clock. The detail endpoint
    # still knows the workspace time and should record observations only.
    sql(
        "UPDATE otterpost.tracking SET next_poll_at='2026-12-21 14:00Z',retry_at=now()+interval '2 minutes'"
    )
    expect_sql("SELECT (reads>=5 AND due_attempts=0)::int FROM otto.private_checks", "1")
    command(client, "advance").raise_for_status()
    expect_sql("SELECT (due_attempts>=1 AND status='waiting')::int FROM otto.private_checks", "1")
    sql("UPDATE otterpost.tracking SET retry_at=NULL")
    wait_for_desk(client, "status", "sent")
    assert receipts() == 1
    assert sql("SELECT status FROM otto.private_checks") == "admitted"


def test_failed_batch_reports_once_and_releases_case(client: Actors):
    command(client, "subscribe").raise_for_status()
    expect_sql("SELECT count(*) FROM otto.private_checks", "1")
    sql("""INSERT INTO otto.batches(workspace_id,case_id,status,failures)
        SELECT workspace_id,id,'failed',3 FROM otto.lanes WHERE reference='OP-1047'""")
    reported = "SELECT count(*) FROM application.activity WHERE failed AND failure_id IS NOT NULL"
    expect_sql(reported, "1")
    expect_sql("SELECT count(*) FROM otto.batches WHERE reported_at IS NOT NULL", "1")
    sql("UPDATE otto.batches SET reported_at=NULL,retry_at=NULL WHERE status='failed'")
    expect_sql("SELECT count(*) FROM otto.batches WHERE reported_at IS NOT NULL", "1")
    assert sql(reported) == "1" and state(client)["sms_consent"]
    staff(client, "takeover").raise_for_status()
    assert (
        sql("SELECT count(*) FROM application.activity WHERE failed AND resolved_at IS NOT NULL")
        == "1"
    )


@pytest.mark.skipif(
    "compose.12.1.yaml" not in os.getenv("COMPOSE_FILE", ""), reason="12.1 delivery span"
)
def test_delivery_trace_survives_worker_replacement(client: Actors):
    from recording import compose

    compose("stop", "otto")
    try:
        client.alex.post(
            PARCEL + "/messages", json={"request_id": str(uuid4()), "body": "Checking in"}
        ).raise_for_status()
        expect_sql("SELECT count(*) FROM application.relay WHERE traceparent IS NOT NULL", "1")
    finally:
        compose("up", "-d", "--no-deps", "--force-recreate", "--wait", "otto")
    expect_sql(
        """SELECT count(*) FROM application.commands c JOIN application.relay r ON c.case_id=r.case_id
        JOIN otto.inbox i ON i.id=r.id WHERE c.traceparent=r.traceparent AND c.traceparent=i.payload->>'_traceparent'
        AND c.receipt IS NOT NULL""",
        "1",
    )
