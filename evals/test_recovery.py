"""The public promise survives a change of assignee, even without a due notification."""

import os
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


@pytest.mark.parametrize(
    "mode", ["early", "repeat", "staff", "due", "late", "delivered", "cancel", "sms_stop"]
)
def test_handback_timer(client: Actors, mode: str):
    if mode == "staff":
        staff(client, "takeover").raise_for_status()
        client.alex.post(
            PARCEL + "/commands",
            json={
                "action": "subscribe",
                "request_id": str(uuid4()),
                "expected_version": state(client)["control_version"],
            },
        ).raise_for_status()
        staff(client, "schedule", due_at="2026-12-21T18:30:00Z").raise_for_status()
    else:
        command(client, "subscribe").raise_for_status()
        expect_sql("SELECT count(*) FROM otto.private_checks", "1")
        if mode == "early":
            sql("UPDATE otterpost.workspaces SET clock_at='2026-12-21 17:00Z'")
        staff(client, "takeover").raise_for_status()
        if mode == "early":
            sql("UPDATE otterpost.workspaces SET clock_at='2026-12-21 17:30Z'")
    if mode in ("due", "late"):
        command(client, "advance" if mode == "due" else "past_check").raise_for_status()
        expect_sql("SELECT count(*) FROM otterpost.commitments WHERE fired_at IS NOT NULL", "1")
    for turn in range(2 if mode == "repeat" else 1):
        if turn:
            staff(client, "takeover").raise_for_status()
        staff(client, "handback", body="Continue the promised check.").raise_for_status()
        expect_sql(
            "SELECT count(*) FROM otto.inbox WHERE event_type='ownership.returned' AND status='processed'",
            str(turn + 1),
        )
    if mode == "repeat":
        compose("up", "-d", "--wait", "--force-recreate", "--no-deps", "otto")
    if mode == "delivered":
        command(client, "deliver").raise_for_status()
    if mode == "cancel":
        command(client, "cancel").raise_for_status()
    if mode == "sms_stop":
        client.alex.post(
            PARCEL + "/commands",
            json={
                "action": mode,
                "request_id": str(uuid4()),
                "expected_version": state(client)["control_version"],
            },
        ).raise_for_status()
    if mode not in ("due", "late"):
        command(client, "advance").raise_for_status()
    cancelled = mode in ("delivered", "cancel", "sms_stop")
    wait_for_desk(client, "status", "cancelled" if cancelled else "sent")
    command(client, "replay").raise_for_status()
    expect_sql("SELECT count(*) FROM otterpost.deliveries WHERE acknowledged_at IS NULL", "0")
    expect_sql("SELECT count(*) FROM application.relay WHERE delivered_at IS NULL", "0")
    assert sql("SELECT count(*) FROM otterpost.operations WHERE action='schedule'") == "1"
    assert receipts() == int(not cancelled)
    if os.getenv("EXCLUDED_EVENTS") == "followup.due":
        assert (
            sql(
                "SELECT count(*) FROM application.relay WHERE envelope->>'event_type'='followup.due'"
            )
            == "0"
        )
        assert (
            sql(
                "SELECT count(*) FROM otto.inbox WHERE source='platform' AND event_type='followup.due'"
            )
            == "0"
        )
