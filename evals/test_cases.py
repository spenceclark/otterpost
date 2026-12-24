"""Otto's cases across both portals, Logistics, the database and a restarted worker.

The scripted model runs whatever `[[tool {json}]]` a test writes into a message. These tests
check persistence, authority and recovery. They say nothing about how Otto behaves.
"""

import json
import os
import time
from typing import Any
from uuid import uuid4

import pytest
from recording import (
    DESK,
    PARCEL,
    Actors,
    case,
    command,
    compose,
    login,
    post_scan,
    read_event,
    say,
    sql,
    staff,
    state,
    until,
)

pytestmark = pytest.mark.skipif(
    os.getenv("MODEL_PROVIDER") == "openrouter", reason="Scripted fixture only"
)


def do(tool: str, **args) -> str:
    return f"[[{tool} {json.dumps(args)}]]"


def promise(check: str = "16:30", by: str = "17:00", **more) -> str:
    terms = {"about": "whether it has arrived", "channel": "web", **more}
    return do(
        "make_follow_up", check_at=f"2026-12-21T{check}", contact_by=f"2026-12-21T{by}", **terms
    )


def text_promise(**more) -> str:
    return promise(channel="sms", agreed_in_message="$message", **more)


def settled(client: Actors) -> Any:
    return until(
        lambda: (p := state(client)) and not p["pending_messages"] and p, "Otto did not finish"
    )


def written_by(client: Actors, source: str) -> list[str]:
    return [m["body"] for m in state(client)["timeline"] if m["source"] == source]


def clock(client: Actors, local: str, kind: str = "clock") -> None:
    parcel = state(client)
    client.dispatch.post(
        "/api/demo/parcels/OP-1047/commands",
        json={
            "action": kind,
            "request_id": str(uuid4()),
            "expected_version": parcel["control_version"],
            "local": "2026-12-21T" + local,
        },
    ).raise_for_status()


def desk(client: Actors) -> dict:
    return client.dispatch.get(DESK).raise_for_status().json()


def last_turn(client: Actors) -> dict:
    return client.dispatch.get(DESK + "/turns").raise_for_status().json()[0]


def test_message_gets_one_reply_and_dispatch_can_read_the_turn(client: Actors):
    say(client, "Hello there")
    settled(client)
    assert len(written_by(client, "Otto")) == 1
    path = DESK + "/turns"
    (turn,) = client.dispatch.get(path).raise_for_status().json()
    assert turn["outcome"] == "committed" and turn["trace"]["steps"][-1]["tool"] == "reply"
    assert client.alex.get(path).status_code == 403


def test_text_promise_is_kept_at_its_time(client: Actors):
    say(client, text_promise())
    (saved,) = settled(client)["support"]["follow_ups"]
    assert saved["channel"] == "sms"
    clock(client, "16:29")
    assert not written_by(client, "Simulated SMS")
    clock(client, "16:30")
    until(lambda: written_by(client, "Simulated SMS"), "No text")
    clock(client, "17:05")
    assert len(written_by(client, "Simulated SMS")) == 1
    assert not state(client)["support"]["follow_ups"]
    assert desk(client)["support"]["history"][0]["state"] == "kept"


@pytest.mark.parametrize("standby", [None, "Still out for delivery. I'll chase the depot."])
def test_deadline_is_kept_while_the_worker_is_down(client: Actors, standby):
    say(client, text_promise(standby_message=standby))
    settled(client)
    compose("stop", "-t", "1", "otto")
    try:
        clock(client, "17:00")
        (sent,) = until(lambda: written_by(client, "Simulated SMS"), "Nobody told the customer")
        assert sent == standby if standby else sent.startswith("Automatic message")
        support = desk(client)["support"]
        assert support["request"]["urgent"] and support["risk"]
        queue = client.dispatch.get("/api/dispatch/queue").raise_for_status().json()
        assert next(q for q in queue if q["reference"] == "OP-1047")["state"] in (
            "review",
            "overdue",
        )
    finally:
        compose("up", "-d", "--no-deps", "--wait", "otto")
    assert len(written_by(client, "Simulated SMS")) == 1


def test_message_during_an_outage_is_answered_after_restart(client: Actors):
    compose("stop", "-t", "1", "otto")
    try:
        say(client, "Anyone there?")
        assert state(client)["pending_messages"] == 1
    finally:
        compose("up", "-d", "--no-deps", "--wait", "otto")
    settled(client)
    assert len(written_by(client, "Otto")) == 1


def test_takeover_silences_otto_until_handback(client: Actors):
    say(client, promise())
    settled(client)
    before = len(written_by(client, "Otto"))
    staff(client, "takeover").raise_for_status()
    say(client, "Is anyone there?")
    clock(client, "17:00")
    support = until(lambda: (s := desk(client)["support"])["risk"] and s, "Overdue promise hidden")
    assert "Dispatch owns" in support["risk"]
    assert len(written_by(client, "Otto")) == before
    keeps = [f["id"] for f in support["follow_ups"]]
    case(
        client.dispatch, "message", channel="web", body="Sorry, it's delayed.", keeps=keeps
    ).raise_for_status()
    assert "Sorry, it's delayed." in written_by(client, "Robin Lee")
    staff(client, "handback", body="Depot says tomorrow").raise_for_status()
    until(lambda: desk(client)["support"]["revision"] > support["revision"] + 1, "Not resumed")
    say(client, "Thanks")
    settled(client)
    assert len(written_by(client, "Otto")) > before


def test_stop_covers_every_text_before_and_after_delivery(client: Actors):
    say(client, text_promise())
    settled(client)
    client.alex.post(
        PARCEL + "/commands",
        json={
            "action": "sms_stop",
            "request_id": str(uuid4()),
            "expected_version": state(client)["control_version"],
        },
    ).raise_for_status()
    clock(client, "17:00")
    settled(client)
    parcel = state(client)
    assert parcel["sms_opted_out"] and not parcel["support"]["texts"]
    assert not written_by(client, "Simulated SMS")
    say(client, text_promise(check="18:00", by="18:30"))
    settled(client)
    assert "refused" in last_turn(client)["trace"]["steps"][0]["result"]
    assert not state(client)["support"]["texts"]


def test_customer_accepts_changes_and_cancels(client: Actors):
    offer = promise().replace("make_follow_up", "offer_follow_up")
    say(client, offer)
    support = settled(client)["support"]
    assert support["offer"] and not support["follow_ups"]
    body = {
        "request_id": str(uuid4()),
        "revision": support["revision"],
        "operation": "accept",
        "id": support["offer"]["id"],
    }
    first = client.alex.post("/api/cases/OP-1047", json=body).raise_for_status().json()
    assert client.alex.post("/api/cases/OP-1047", json=body).json() == first
    assert client.alex.post("/api/cases/OP-1047", json={**body, "id": 2}).status_code == 409
    (saved,) = state(client)["support"]["follow_ups"]
    case(client.alex, "edit", id=saved["id"], check_at="2026-12-21T18:00").raise_for_status()
    (moved,) = state(client)["support"]["follow_ups"]
    assert "18:30" in moved["contact_by"]
    case(client.alex, "cancel", id=moved["id"]).raise_for_status()
    assert not state(client)["support"]["follow_ups"]
    assert case(client.alex, "claim", id=1, request_revision=1).status_code == 409


def test_conversation_continues_after_delivery(client: Actors):
    say(client, text_promise())
    settled(client)
    command(client, "depot_delivered").raise_for_status()
    assert state(client)["delivered_at"]
    say(
        client,
        "It says delivered but " + do("ask_colleague", title="Not received", details="Check"),
    )
    settled(client)
    assert len(written_by(client, "Otto")) >= 2
    assert desk(client)["support"]["request"]["title"] == "Not received"
    parcel = state(client)
    client.alex.post(
        PARCEL + "/commands",
        json={
            "action": "sms_reply",
            "request_id": str(uuid4()),
            "expected_version": parcel["control_version"],
            "body": "stop",
        },
    ).raise_for_status()
    assert state(client)["sms_opted_out"] and not state(client)["support"]["texts"]
    # Opening a review hands the conversation to a person.
    staff(client, "reopen_dispute", body="Customer has no parcel").raise_for_status()
    before = len(written_by(client, "Otto"))
    say(client, "Any news?")
    case(client.dispatch, "message", channel="web", body="We're looking.").raise_for_status()
    assert len(written_by(client, "Otto")) == before


def test_request_goes_to_dispatch_and_the_answer_comes_back(client: Actors):
    say(client, do("ask_colleague", title="Where is the van?", details="Please ring the depot."))
    settled(client)
    replies = len(written_by(client, "Otto"))
    r = desk(client)["support"]["request"]
    assert "request" not in state(client)["support"]
    case(client.dispatch, "claim", id=r["id"], request_revision=r["revision"]).raise_for_status()
    assert (
        case(client.dispatch, "release", id=r["id"], request_revision=r["revision"]).status_code
        == 409
    )
    r = desk(client)["support"]["request"]
    case(
        client.dispatch,
        "complete",
        id=r["id"],
        request_revision=r["revision"],
        depot="Bromley depot",
        summary="Two stops away.",
        private="SENTINEL",
        verified=True,
    ).raise_for_status()
    until(lambda: len(written_by(client, "Otto")) > replies, "Otto was not woken")
    assert state(client)["support"]["answer"]["summary"] == "Two stops away."
    assert "SENTINEL" not in client.alex.get(PARCEL).text
    traces = client.dispatch.get(DESK + "/turns").text
    assert "SENTINEL" not in traces


def test_redelivery_is_confirmed_only_by_the_courier(client: Actors):
    command(client, "depot_failed").raise_for_status()
    say(client, do("request_access_check", reason="Gate locked"))
    settled(client)
    task = until(lambda: desk(client)["task_id"], "No access check reached Logistics")
    say(client, do("book_redelivery", slot="standard-am"))
    settled(client)
    assert "refused" in last_turn(client)["trace"]["steps"][0]["result"]
    assert sql("SELECT count(*) FROM otterpost.bookings") == "0"
    staff(client, "claim", evidence_id=task).raise_for_status()
    staff(client, "complete", evidence_id=task, body="Use the west gate.").raise_for_status()
    until(lambda: desk(client)["evidence_id"], "No finding")
    settled(client)
    say(client, do("book_redelivery", slot="standard-am"))
    until(lambda: state(client)["booking_status"] == "confirmed", "No courier receipt")
    assert sql("SELECT count(*) FROM otterpost.courier_receipts") == "1"


def test_paid_slot_waits_for_a_person(client: Actors):
    command(client, "depot_failed").raise_for_status()
    say(client, do("request_access_check", reason="Gate locked"))
    task = until(lambda: desk(client)["task_id"], "No access check")
    staff(client, "claim", evidence_id=task).raise_for_status()
    staff(client, "complete", evidence_id=task, body="Use the west gate.").raise_for_status()
    until(lambda: desk(client)["evidence_id"], "No finding")
    settled(client)
    say(client, do("propose_paid_redelivery", reason="They need the morning"))
    approval = until(
        lambda: (p := desk(client))["task_kind"] == "premium" and p["task_id"], "No approval task"
    )
    assert sql("SELECT count(*) FROM otterpost.bookings") == "0"
    staff(client, "approve", approval_id=approval, slot="premium-am").raise_for_status()
    say(client, do("book_redelivery", slot="premium-am"))
    until(lambda: state(client)["booking_status"] == "confirmed", "No courier receipt")


def test_authority_and_scope(client: Actors):
    assert client.sam.get(PARCEL).status_code == 401
    login(client.sam, "sam", "river-bank")
    assert client.sam.get("/api/session").json()["references"] == ["OP-1052", "OP-1061"]
    assert client.sam.get(PARCEL).status_code == 404
    assert client.alex.get(DESK).status_code == 403
    assert client.dispatch.get(PARCEL).status_code == 403
    text = {"request_id": str(uuid4()), "body": "Please use the blue gate."}
    path = PARCEL + "/messages"
    assert client.sam.post(path, json=text).status_code == 404
    assert client.alex.post(path, json=text, headers={"X-CSRF-Token": "bad"}).status_code == 403
    assert client.alex.post(path, json={**text, "role": "operator"}).status_code == 422
    assert client.alex.post(path, json=text).status_code == 202
    assert client.alex.post(path, json={**text, "body": "Changed"}).status_code == 409
    body = {"request_id": str(uuid4()), "revision": 1, "operation": "cancel", "id": 1}
    assert client.sam.post("/api/cases/OP-1047", json=body).status_code == 404
    assert client.alex.post("/api/cases/OP-1047", json={**body, "owner": "me"}).status_code == 422
    note = {"request_id": str(uuid4()), "body": "Private sentinel"}
    client.dispatch.post(DESK + "/notes", json=note).raise_for_status()
    settled(client)
    assert note["body"] in client.dispatch.get(DESK).text
    assert note["body"] not in client.alex.get(PARCEL).text
    assert note["body"] not in sql("SELECT document FROM application.otto_cases")
    assert command(client, "subscribe").status_code == 409


def test_stream_reports_the_case_without_private_text(client: Actors):
    assert client.sam.get("/api/events").status_code == 401
    before = read_event(client.alex)
    note = {"request_id": str(uuid4()), "body": "Only for Dispatch"}
    client.dispatch.post(DESK + "/notes", json=note).raise_for_status()
    command(client, "depot_failed").raise_for_status()
    replayed = read_event(client.alex, int(before["id"]))
    assert "Only for Dispatch" not in json.dumps(replayed)
    with client.alex.stream("GET", "/api/events") as response:
        lines = response.iter_lines()
        assert next(lines).startswith("id: ")
        client.alex.post("/api/session/logout").raise_for_status()
        assert "event: expired" in lines


@pytest.mark.skipif(not os.getenv("COURIER_WEBHOOK_SECRET"), reason="Use a disposable webhook key")
def test_signed_delivery_reaches_otto(client: Actors):
    say(client, promise(only_if_undelivered=True))
    settled(client)
    event = {
        "reference": "OP-1047",
        "event_id": str(uuid4()),
        "occurred_at": state(client)["clock_at"],
        "status": "delivered",
    }
    assert post_scan(client, event, tamper=True).status_code == 401
    assert post_scan(client, event).json() == {"outcome": "applied"}
    # Nobody has either portal open, so only the signed notification can say so.
    query = "SELECT document->>'delivered_at' FROM application.otto_cases WHERE reference='OP-1047'"
    until(lambda: sql(query), "Delivery proof was not recorded")
    assert not state(client)["support"]["follow_ups"]
    assert client.sam.post("/internal/notifications", json={}).status_code == 401


def test_pause_hands_every_case_to_people(client: Actors):
    staff(client, "pause").raise_for_status()
    say(client, "Hello?")
    time.sleep(2)
    assert state(client)["owner"] == "operator" and not written_by(client, "Otto")
    # Logistics leaves the cases with people until each is handed back.
    staff(client, "resume").raise_for_status()
    staff(client, "handback", body="Please answer them").raise_for_status()
    until(lambda: client.dispatch.get(DESK + "/turns").json(), "Otto was not woken")
