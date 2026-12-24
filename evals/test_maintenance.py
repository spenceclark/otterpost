"""Client-visible regressions for the independent 12.1 release."""

import os
from uuid import uuid4

import pytest
from recording import (
    DESK,
    PARCEL,
    Actors,
    command,
    compose,
    post_scan,
    sql,
    staff,
    state,
    wait_for_desk,
)

pytestmark = pytest.mark.skipif(
    "compose.12.1.yaml" not in os.getenv("COMPOSE_FILE", ""), reason="Logistics 12.1 only"
)


def finding(client: Actors) -> str:
    staff(client, "assist").raise_for_status()
    task = wait_for_desk(client, "task_status", "open")["task_id"]
    staff(client, "claim", evidence_id=task).raise_for_status()
    staff(
        client, "complete", evidence_id=task, body="Depot verified the west gate."
    ).raise_for_status()
    return task


def test_second_attempt(client: Actors):
    if state(client)["owner"] == "otto":
        staff(client, "takeover").raise_for_status()
    for _ in range(2):
        command(client, "depot_failed").raise_for_status()
        evidence = finding(client)
        staff(client, "book", slot="standard-am", evidence_id=evidence).raise_for_status()
        wait_for_desk(client, "booking_status", "confirmed")
        assert staff(client, "assist").status_code == 409
        assert staff(client, "book", slot="standard-am", evidence_id=evidence).status_code == 409
    assert sql("SELECT count(*) FROM otterpost.courier_receipts") == "2"
    assert sql("SELECT count(*) FROM otterpost.bookings WHERE status='spent'") == "1"


@pytest.mark.parametrize("exists", [True, False])
def test_courier_fence(client: Actors, exists: bool):
    if state(client)["owner"] == "otto":
        staff(client, "takeover").raise_for_status()
    command(client, "depot_failed").raise_for_status()
    finding(client)
    # Inject a lost response just after the submission fence.
    op = sql("""INSERT INTO otterpost.bookings(id,workspace_id,case_id,evidence_id,slot,status,automated,assignment,due_at)
      SELECT gen_random_uuid(),t.workspace_id,t.case_id,t.id,'standard-am','uncertain',false,c.assignment,now()
      FROM otterpost.tasks t JOIN otterpost.cases c ON c.id=t.case_id WHERE t.status='completed' RETURNING id""").splitlines()[
        0
    ]
    request = {"evidence_id": op, "body": "Depot checked operation", "courier_reference": "DEP-130"}

    def submit():
        return compose(
            "exec",
            "-T",
            "bff",
            "python",
            "-c",
            f"""import httpx;print(httpx.post('http://partner:8080/bookings',json={{'id':'{op}','slot':'standard-am'}}).status_code)""",
        )

    if exists:
        assert submit() == "200"
        assert staff(client, "confirm_absence", **request).status_code == 409
        staff(client, "reconcile", evidence_id=op).raise_for_status()
        wait_for_desk(client, "booking_status", "confirmed")
    else:
        assert staff(client, "confirm_absence", evidence_id=op).status_code == 422
        version = state(client)["control_version"]
        assert (
            staff(client, "confirm_absence", expected_version=version - 1, **request).status_code
            == 409
        )
        assert (
            client.alex.post(
                "/api/v1/cases/OP-1047/actions", json=dict(request, action="confirm_absence")
            ).status_code
            == 403
        )
        key = str(uuid4())
        for _ in range(2):
            staff(
                client, "confirm_absence", request_id=key, expected_version=version, **request
            ).raise_for_status()
        changed = dict(request, courier_reference="Different proof")
        assert (
            staff(
                client, "confirm_absence", request_id=key, expected_version=version, **changed
            ).status_code
            == 409
        )
        assert submit() == "409"
        assert sql("SELECT count(*) FROM otterpost.courier_receipts") == "0"
        assert "DEP-130" not in str(state(client))
        staff(client, "assist").raise_for_status()


@pytest.mark.parametrize("chosen", ["attempt_failed", "delivered"])
def test_resolve_conflict(client: Actors, chosen: str):
    if state(client)["owner"] == "otto":
        staff(client, "takeover").raise_for_status()
    command(client, "depot_failed").raise_for_status()
    event = {
        "event_id": str(uuid4()),
        "reference": "OP-1047",
        "status": "delivered",
        "occurred_at": state(client)["scan_at"],
    }
    post_scan(client, event).raise_for_status()
    p = wait_for_desk(client, "tracking_uncertain", True)
    assert p["conflict_id"] == event["event_id"]
    assert (
        staff(
            client,
            "resolve_conflict",
            evidence_id=p["conflict_id"],
            selected_status="out_for_delivery",
            body="No proof",
        ).status_code
        == 409
    )
    request = {
        "request_id": str(uuid4()),
        "expected_version": p["control_version"],
        "evidence_id": p["conflict_id"],
        "selected_status": chosen,
        "body": "Private depot check",
    }
    assert (
        staff(client, "resolve_conflict", **dict(request, evidence_id=str(uuid4()))).status_code
        == 409
    )
    assert (
        client.alex.post(
            "/api/v1/cases/OP-1047/actions", json=dict(request, action="resolve_conflict")
        ).status_code
        == 403
    )
    result = staff(client, "resolve_conflict", **request).raise_for_status().json()
    assert staff(client, "resolve_conflict", **request).raise_for_status().json() == result
    post_scan(client, event).raise_for_status()
    current = state(client)
    assert current["scan_status"] == chosen and not current["tracking_uncertain"]
    assert not current["sms_consent"] and "Private depot check" not in str(current)
    if chosen == "attempt_failed":
        staff(client, "assist").raise_for_status()


def test_conflict_after_delivery_preserves_proof(client: Actors):
    if state(client)["owner"] == "otto":
        staff(client, "takeover").raise_for_status()
    command(client, "depot_delivered").raise_for_status()
    proof = state(client)["delivered_at"]
    event = {
        "event_id": str(uuid4()),
        "reference": "OP-1047",
        "status": "attempt_failed",
        "occurred_at": proof,
    }
    assert post_scan(client, event).raise_for_status().json()["outcome"] == "conflict"
    p = wait_for_desk(client, "review_reason", "conflict")
    assert "resolve_conflict" not in p["recovery_actions"]
    assert (
        staff(
            client,
            "resolve_conflict",
            evidence_id=event["event_id"],
            selected_status="attempt_failed",
            body="Late contradiction",
        ).status_code
        == 409
    )
    assert state(client)["delivered_at"] == proof


def test_dispute_channel(client: Actors):
    command(client, "depot_delivered").raise_for_status()

    def message():
        return client.alex.post(
            PARCEL + "/commands",
            json={
                "request_id": str(uuid4()),
                "action": "sms_reply",
                "expected_version": state(client)["control_version"],
                "body": "Please check the garage.",
            },
        )

    # Otto keeps talking after delivery. Dispatch then takes the case for the review.
    message().raise_for_status()
    staff(client, "reopen_dispute", body="Check proof").raise_for_status()
    message().raise_for_status()
    assert "Please check the garage." in client.dispatch.get(DESK).text
    staff(client, "resolve_dispute", body="Proof verified").raise_for_status()
    message().raise_for_status()


@pytest.mark.skipif(
    os.getenv("OTTO_ENABLED") == "true",
    reason="The Logistics delay text is for a desk without Otto",
)
def test_staff_cancellation(client: Actors):
    client.alex.post(
        PARCEL + "/commands",
        json={
            "action": "subscribe",
            "expected_version": state(client)["control_version"],
            "request_id": str(uuid4()),
        },
    ).raise_for_status()
    if state(client)["owner"] == "operator":
        staff(client, "schedule", due_at="2026-12-21T18:30:00Z").raise_for_status()
    wait_for_desk(client, "status", "scheduled")
    staff(client, "cancel").raise_for_status()
    assert "Dispatch cancelled" in str(state(client))
    assert "You cancelled" not in str(state(client))
