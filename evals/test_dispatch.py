"""Phase 3B rehearsals using the real staff, customer, courier and Otto boundaries."""

import asyncio
import json
import os
from uuid import uuid4

import pytest
from recording import (
    CONTROLS,
    DESK,
    LIVE,
    PARCEL,
    Actors,
    command,
    compose,
    expect_sql,
    post_scan,
    read_event,
    receipts,
    sql,
    staff,
    state,
    wait_for_desk,
)

ACTIONS = "/api/v1/cases/OP-1047/actions"


def test_dispatch_feedback(client: Actors) -> None:
    command(client, "subscribe").raise_for_status()
    command(client, "before_restart").raise_for_status()
    command(client, "depot_delivered").raise_for_status()
    desk = client.dispatch.get(DESK).raise_for_status().json()
    [decision] = [item for item in desk["timeline"] if item.get("can_rate")]
    assert decision["source"] == "Otto"
    note = "Private sentinel: check the new depot guidance."
    fields = {
        "request_id": str(uuid4()),
        "expected_version": desk["control_version"],
        "decision_sequence": decision["sequence"],
        "rating": "needs_review",
        "body": note,
    }
    assert client.alex.post(ACTIONS, json={"action": "feedback", **fields}).status_code == 403
    for override, status in [
        ({"rating": "maybe"}, 422),
        ({"trace_id": str(uuid4())}, 422),
        ({"decision_sequence": desk["timeline"][0]["sequence"]}, 409),
        ({"expected_version": desk["control_version"] - 1}, 409),
    ]:
        assert staff(client, "feedback", **(fields | override)).status_code == status

    # Rate the original decision after delivery closed the case. A rating is
    # independent of the current assignment, customer stream and control version.
    snapshot = state(client)
    cursor = read_event(client.alex)
    receipt = staff(client, "feedback", **fields).raise_for_status().json()
    assert staff(client, "feedback", **fields).json() == receipt
    assert staff(client, "feedback", **(fields | {"rating": "helpful"})).status_code == 409
    assert staff(client, "feedback", **(fields | {"request_id": str(uuid4())})).status_code == 409
    assert state(client) == snapshot and read_event(client.alex) == cursor
    assert not any(row.get("can_rate") or row.get("rating") for row in snapshot["timeline"])
    updated = client.dispatch.get(DESK).raise_for_status().json()
    [rated] = [item for item in updated["timeline"] if item.get("rating")]
    assert rated["sequence"] == decision["sequence"] and not rated["can_rate"]
    assert rated["rating"] == "needs_review"
    assert rated["replay"] == {"schema": 1, "decision": "schedule"}
    assert not any("replay" in row for row in snapshot["timeline"])
    assert sum(note in row["body"] for row in updated["timeline"]) == 1
    assert note not in str(snapshot)

    command(client, "replay").raise_for_status()
    expect_sql("SELECT count(*) FROM otterpost.deliveries WHERE acknowledged_at IS NULL", "0")
    assert sql("SELECT count(*) FROM otto.runs WHERE execution IS NOT NULL") == "1"
    assert receipts() == 0
    if os.getenv("OTTERPOST_TRACE_CHECK") == "1":
        from agent.langchain.hosted import verify_operator_feedback

        assert LIVE and decision["trace_id"]
        payload = sql(
            "SELECT envelope->'payload' FROM application.relay WHERE envelope->>'event_type'='operator.feedback'"
        )
        assert json.loads(payload) == {"trace_id": decision["trace_id"], "rating": "needs_review"}
        assert (
            sql("""SELECT external_id, status, payload FROM otto.inbox
                   WHERE event_type='operator.feedback'""")
            == receipt["receipt_id"] + "|processed|{}"
        )
        asyncio.run(verify_operator_feedback(decision["trace_id"], receipt["receipt_id"], note))


@pytest.mark.skipif(not os.getenv("COURIER_WEBHOOK_SECRET"), reason="Use a disposable webhook key")
def test_disputed_proof_requires_dispatch(client: Actors) -> None:
    reason = "Private claim reference Willow 49."
    result = "Private identity check Cedar 17."
    assert staff(client, "reopen_dispute", body=reason).status_code == 409
    command(client, "next_poll").raise_for_status()
    command(client, "depot_delivered").raise_for_status()
    closed = state(client)
    proof = closed["delivered_at"]
    assert proof and not closed["dispute_open"]
    assert staff(client, "reopen_dispute", body="  ").status_code == 422
    args = {
        "request_id": str(uuid4()),
        "expected_version": closed["control_version"],
        "body": reason,
    }
    assert client.alex.post(ACTIONS, json={"action": "reopen_dispute", **args}).status_code == 403
    first = staff(client, "reopen_dispute", **args).raise_for_status()
    assert staff(client, "reopen_dispute", **args).json() == first.json()
    opened = state(client)
    assert opened["owner"] == "operator" and opened["dispute_open"]
    assert opened["delivered_at"] == proof and not opened["can_request_delay"]
    assert staff(client, "handback", body="Pass to Otto").status_code == 409
    assert staff(client, "assist").status_code == 409
    assert command(client, "subscribe").status_code == 409

    # Even a signed new event cannot replace the proof or decide the dispute.
    command(client, "next_poll").raise_for_status()
    scan = {
        "reference": "OP-1047",
        "event_id": str(uuid4()),
        "occurred_at": state(client)["clock_at"],
        "status": "delivered",
    }
    post_scan(client, scan).raise_for_status()
    assert state(client)["dispute_open"] and state(client)["delivered_at"] == proof
    message = {"request_id": str(uuid4()), "body": "The parcel is not at my door."}
    client.alex.post(PARCEL + "/messages", json=message).raise_for_status()
    staff(client, "reply", body="We are checking the driver's proof.").raise_for_status()
    assert "checking the driver's proof" in str(state(client))
    assert staff(client, "resolve_dispute", body=" ").status_code == 422
    assert (
        staff(
            client, "resolve_dispute", body=result, expected_version=closed["control_version"]
        ).status_code
        == 409
    )
    finish = {
        "body": result,
        "request_id": str(uuid4()),
        "expected_version": state(client)["control_version"],
    }
    resolved = staff(client, "resolve_dispute", **finish).raise_for_status()
    assert staff(client, "resolve_dispute", **finish).json() == resolved.json()
    post_scan(
        client, {**scan, "event_id": str(uuid4()), "status": "attempt_failed"}
    ).raise_for_status()
    customer = state(client)
    assert not customer["dispute_open"] and customer["delivered_at"] == proof
    assert customer["dispute_resolved_at"]
    assert (
        client.alex.post(
            PARCEL + "/messages", json={**message, "request_id": str(uuid4())}
        ).status_code
        == 409
    )
    desk = client.dispatch.get(DESK).raise_for_status().json()
    for private in (reason, result):
        assert private not in str(customer)
        assert sum(private in row["body"] for row in desk["timeline"]) == 1
    assert sql("SELECT count(*) FROM otto.runs WHERE execution IS NOT NULL") == "0"
    assert receipts() == 0


def test_overdue_call_without_otto(client: Actors) -> None:
    command(client, "depot_failed").raise_for_status()
    call = wait_for_desk(client, "task_status", "open")
    task = call["task_id"]
    staff(client, "claim", evidence_id=task).raise_for_status()
    compose("stop", "otto")
    try:
        # Advancing another parcel moves the shared demo clock. Two clock
        # jumps must still produce only one escalation on the original call.
        other = client.dispatch.get(DESK.replace("1047", "1052")).raise_for_status().json()
        client.dispatch.post(
            CONTROLS.replace("1047", "1052"),
            json={
                "action": "expire",
                "request_id": str(uuid4()),
                "expected_version": other["control_version"],
            },
        ).raise_for_status()
        overdue = client.dispatch.get(DESK).raise_for_status().json()
        assert overdue["task_escalated_at"] and overdue["task_id"] == task
        assert overdue["task_status"] == "claimed" and overdue["owner"] == call["owner"]
        queue = client.dispatch.get("/api/dispatch/queue").raise_for_status().json()
        assert next(item for item in queue if item["reference"] == "OP-1047")["state"] == "overdue"
        command(client, "expire").raise_for_status()
        assert not state(client).get("task_escalated_at")
        assert "escalated" not in str(state(client)).casefold()
    finally:
        compose("up", "-d", "--no-deps", "--wait", "otto")
    command(client, "replay").raise_for_status()
    expect_sql("SELECT count(*) FROM otterpost.deliveries WHERE acknowledged_at IS NULL", "0")
    after = client.dispatch.get(DESK).raise_for_status().json()
    assert after["task_escalated_at"] == overdue["task_escalated_at"]
    assert sum("escalated" in row["body"].casefold() for row in after["timeline"]) == 1
    assert after["task_id"] == task and not after.get("booking_status")
    assert staff(client, "book", evidence_id=task, slot="standard-am").status_code == 409
    staff(client, "complete", evidence_id=task, body="Depot verified entrance.").raise_for_status()
    wait_for_desk(client, "booking_status", "confirmed")
    assert sql("SELECT count(*) FROM otterpost.courier_receipts") == "1"
