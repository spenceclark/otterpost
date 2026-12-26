"""Logistics stops answering while the application and Otto carry on.

The scripted model runs here, so these check time, promises, access and recovery. What Otto says
in an outage needs a live run.
"""

import os
from uuid import uuid4

import httpx
import pytest
import recording
from recording import DESK, PARCEL, Actors, case, compose, login, say, sql, state, until
from test_cases import clock, desk, do, last_turn, promise, settled, text_promise, written_by

pytestmark = pytest.mark.skipif(
    os.getenv("MODEL_PROVIDER") == "openrouter", reason="Scripted fixture only"
)


def noticed(client: Actors) -> bool:
    try:
        reply = client.alex.get(PARCEL)
    except httpx.HTTPError:
        return False
    return reply.is_success and "unreachable_since" in reply.json()


@pytest.fixture
def outage(client: Actors, monkeypatch):
    """Cut the link when called, wait until the application has noticed, and mend it afterwards."""
    # The application's own clock runs in real time, so a deadline a minute away takes a minute.
    monkeypatch.setattr(recording, "WAIT", 120)

    def cut() -> None:
        compose("stop", "-t", "1", "backend")
        until(lambda: noticed(client), "The application never noticed")

    yield cut
    mend(client)


def mend(client: Actors) -> None:
    compose("up", "-d", "--no-deps", "--wait", "backend")
    until(lambda: client.dispatch.get(DESK).is_success, "Logistics never came back")


def test_promise_is_kept_on_time_through_an_outage_and_a_restart(client: Actors, outage):
    say(client, text_promise())
    settled(client)
    clock(client, "16:29")
    outage()
    assert client.alex.get("/health/ready").json()["logistics"] == "unreachable"
    # A new container has to find its place in time again from what the old one saved.
    compose("restart", "-t", "1", "bff")
    until(lambda: noticed(client), "The new container never noticed")
    until(lambda: written_by(client, "Simulated SMS"), "The promise was missed")
    page = state(client)
    assert page["unreachable_since"].startswith("2026-12-21T16:29")
    assert not page["support"]["follow_ups"]
    turn = sql(
        "SELECT trace->>'woken_by' FROM application.otto_turns ORDER BY created_at DESC LIMIT 1"
    )
    assert "is due" in turn
    mend(client)
    until(lambda: "reached again" in str(last_turn(client)["trace"]["woken_by"]), "Not woken")
    settled(client)
    clock(client, "17:05")
    assert len(written_by(client, "Simulated SMS")) == 1
    assert desk(client)["support"]["history"][0]["state"] == "kept"


def test_customer_can_read_write_and_cancel_during_an_outage(client: Actors, outage):
    say(client, "First " + promise())
    before = settled(client)
    login(client.sam, "sam", "river-bank")
    outage()
    during = state(client)
    same = ("reference", "customer_name", "owner", "eta", "scan_at", "scan_status", "delivered_at")
    assert {k: during[k] for k in same} == {k: before[k] for k in same}
    words = [(m["source"], m["body"]) for m in before["timeline"]]
    assert [(m["source"], m["body"]) for m in during["timeline"]] == words
    # A reload works. Nobody else's parcel, no new sign-in and no staff screen does.
    assert "OP-1047" in client.alex.get("/api/session").raise_for_status().json()["references"]
    assert client.sam.get(PARCEL).status_code == 404
    assert client.dispatch.get(DESK).status_code == 503
    with httpx.Client(base_url=client.alex.base_url) as stranger, pytest.raises(httpx.HTTPError):
        login(stranger, "alex", "blue-gate")

    body = {
        "request_id": str(uuid4()),
        "body": "Still there? " + do("book_redelivery", slot="standard-am"),
    }
    path = PARCEL + "/messages"
    assert client.sam.post(path, json=body).status_code == 404
    first = client.alex.post(path, json=body).raise_for_status().json()
    assert client.alex.post(path, json=body).json() == first
    after = settled(client)
    assert len(written_by(client, "Otto")) == 2
    (saved,) = after["support"]["follow_ups"]
    case(client.alex, "cancel", id=saved["id"]).raise_for_status()
    assert not state(client)["support"]["follow_ups"]

    mend(client)
    until(lambda: "reached again" in str(last_turn(client)["trace"]["woken_by"]), "Not woken")
    page = settled(client)
    assert "unreachable_since" not in page
    assert sum("Still there?" in m["body"] for m in page["timeline"]) == 1
    steps = client.dispatch.get(DESK + "/turns").json()[1]["trace"]["steps"]
    assert "Logistics can't be reached" in steps[0]["result"]["refused"]


def test_an_outage_nobody_was_waiting_on_is_silent(client: Actors, outage):
    state(client)
    outage()
    mend(client)
    settled(client)
    assert not written_by(client, "Otto") and not client.dispatch.get(DESK + "/turns").json()
