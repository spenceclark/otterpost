"""What happens to a wake-up when something goes wrong between arriving and being handled.

`[[wait ...]]` holds the scripted turn open. The outbox is covered in test_twilio.py.
"""

import os
from uuid import uuid4

import pytest
from recording import DESK, PARCEL, Actors, compose, say, sql, staff, until
from test_cases import clock, do, promise, settled, written_by

pytestmark = pytest.mark.skipif(
    os.getenv("MODEL_PROVIDER") == "openrouter", reason="Scripted fixture only"
)


def inbox() -> list[list[str]]:
    query = "SELECT kind, status, turn_id FROM application.otto_inbox ORDER BY id"
    return [line.split("|") for line in sql(query).splitlines()]


def turns(client: Actors) -> list[dict]:
    """Newest first."""
    return client.dispatch.get(DESK + "/turns").raise_for_status().json()


def thinking() -> bool:
    return sql("SELECT count(*) FROM application.otto_cases WHERE lease_until>now()") == "1"


def start_thinking(client: Actors) -> None:
    say(client, "Where is it? " + do("wait", seconds=8))
    until(thinking, "The turn never started")
    assert inbox() == [["customer", "waiting", ""]]


def test_a_message_sent_twice_wakes_him_once(client: Actors) -> None:
    message = {"request_id": str(uuid4()), "body": "Hello there"}
    for _ in range(2):
        client.alex.post(PARCEL + "/messages", json=message).raise_for_status()
    settled(client)
    (turn,) = turns(client)
    assert inbox() == [["customer", "handled", turn["id"]]]


def test_news_during_a_turn_restarts_it_and_one_turn_handles_both(client: Actors) -> None:
    start_thinking(client)
    say(client, "It needs to be today")
    settled(client)
    until(lambda: len(turns(client)) == 2, "The abandoned turn was not recorded")
    done = next(t for t in turns(client) if t["outcome"] == "committed")
    assert {t["outcome"] for t in turns(client)} == {"committed", "superseded"}
    assert inbox() == [["customer", "handled", done["id"]]] * 2
    assert len(written_by(client, "Otto")) == 1


def test_a_wake_up_survives_a_crash_in_the_middle_of_its_turn(client: Actors) -> None:
    start_thinking(client)
    compose("kill", "bff", "otto")
    assert inbox() == [["customer", "waiting", ""]]
    # The dead turn still holds the case for two minutes. Skip that wait.
    sql("UPDATE application.otto_cases SET lease_until=now()")
    compose("up", "-d", "--no-deps", "--wait", "bff", "otto")
    settled(client)
    (turn,) = turns(client)
    assert inbox() == [["customer", "handled", turn["id"]]]
    assert len(written_by(client, "Otto")) == 1


def test_a_takeover_drops_what_was_waiting(client: Actors) -> None:
    start_thinking(client)
    staff(client, "takeover").raise_for_status()
    until(lambda: inbox() == [["customer", "dropped", ""]], "It is still waiting")
    until(lambda: turns(client), "The abandoned turn was not recorded")
    assert turns(client)[0]["outcome"] != "committed"
    assert not written_by(client, "Otto")


def test_a_promise_he_never_got_to_is_passed_on(client: Actors) -> None:
    say(client, promise())
    settled(client)
    compose("stop", "-t", "1", "otto")
    try:
        clock(client, "16:30")
        until(lambda: inbox()[1:] == [["due", "waiting", ""]], "The deadline did not wake him")
        clock(client, "17:00")
        until(lambda: inbox()[1:] == [["due", "passed_on", ""]], "Nobody else was asked")
    finally:
        compose("up", "-d", "--no-deps", "--wait", "otto")
