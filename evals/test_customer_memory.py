"""What Otto knows about a customer, across their parcels, both portals and the database.

Sam has two parcels. Alex has one, and must never reach anything of Sam's. The scripted model saves
what a test tells it to, so these say nothing about what Otto chooses to save.
"""

import os
from typing import Any
from uuid import uuid4

import httpx
import pytest
import recording
from recording import Actors, compose, login, sql, until
from test_cases import do

pytestmark = pytest.mark.skipif(
    os.getenv("MODEL_PROVIDER") == "openrouter", reason="Scripted fixture only"
)

FIRST, SECOND, ALEX = "OP-1052", "OP-1061", "OP-1047"


@pytest.fixture(autouse=True)
def sam(client: Actors) -> httpx.Client:
    assert sql("SELECT count(*) FROM application.customer_memory") == "0", "The reset left some"
    login(client.sam, "sam", "river-bank")
    return client.sam


def page(actor: httpx.Client, ref: str) -> Any:
    return actor.get(f"/api/me/parcels/{ref}").raise_for_status().json()


def say(actor: httpx.Client, ref: str, body: str) -> None:
    path = f"/api/me/parcels/{ref}/messages"
    actor.post(path, json={"request_id": str(uuid4()), "body": body}).raise_for_status()


def quiet(actor: httpx.Client, ref: str) -> None:
    until(lambda: not page(actor, ref)["pending_messages"], "Otto did not finish")


def notes(actor: httpx.Client, ref: str) -> list[str]:
    return [k["note"] for k in page(actor, ref)["support"]["known"]]


def save(actor: httpx.Client, ref: str, note: str) -> None:
    say(actor, ref, note + do("remember_customer", note=note, message="$message"))
    quiet(actor, ref)
    assert note in notes(actor, ref)


def forget(actor: httpx.Client, ref: str, number: int, key: str | None = None) -> httpx.Response:
    body = {"request_id": key or str(uuid4()), "operation": "forget", "id": number}
    return actor.post(f"/api/cases/{ref}", json=body)


def turns(client: Actors, ref: str) -> list[dict]:
    """Newest first."""
    return client.dispatch.get(f"/api/dispatch/parcels/{ref}/turns").raise_for_status().json()


def given(client: Actors, actor: httpx.Client, ref: str) -> list[int]:
    """Wake him, then read from the saved turn what he had in front of him."""
    say(actor, ref, "Hello")
    quiet(actor, ref)
    return turns(client, ref)[0]["trace"]["known_about_customer"]


def rows() -> list[str]:
    query = "SELECT number,state,note IS NULL,ended_by FROM application.customer_memory ORDER BY 1"
    return sql(query).splitlines()


def test_it_reaches_their_other_parcel_and_nobody_else(client: Actors, sam: httpx.Client) -> None:
    save(sam, FIRST, "Works nights.")
    assert notes(sam, SECOND) == ["Works nights."]
    assert given(client, sam, SECOND) == [1]
    # Alex, on his own parcel, has none of it, and can't name it or reach Sam's parcel to try.
    assert notes(client.alex, ALEX) == [] and given(client, client.alex, ALEX) == []
    assert "Works nights" not in client.alex.get(f"/api/me/parcels/{ALEX}").text
    assert forget(client.alex, ALEX, 1).status_code == 409
    assert forget(client.alex, FIRST, 1).status_code in (403, 404)
    assert notes(sam, FIRST) == ["Works nights."]
    # Both can use the same number, because each only ever has their own.
    save(client.alex, ALEX, "Has a dog.")
    assert notes(sam, SECOND) == ["Works nights."] and notes(client.alex, ALEX) == ["Has a dog."]
    assert forget(client.alex, ALEX, 1).status_code == 200
    assert notes(sam, SECOND) == ["Works nights."]


def test_a_deleted_item_is_gone_at_once_and_not_saved_back(
    client: Actors, sam: httpx.Client
) -> None:
    save(sam, FIRST, "Works nights.")
    source = page(sam, FIRST)["support"]["known"][0]["message"]
    # From the other parcel, twice with one request ID, as a lost response would.
    key = str(uuid4())
    first, again = (forget(sam, SECOND, 1, key) for _ in range(2))
    assert first.status_code == again.status_code == 200 and first.json() == again.json()
    assert notes(sam, FIRST) == notes(sam, SECOND) == []
    assert rows() == ["1|deleted|t|Customer"]
    assert given(client, sam, SECOND) == [] and given(client, sam, FIRST) == []
    say(sam, FIRST, do("remember_customer", note="Works nights.", message=source))
    quiet(sam, FIRST)
    step = turns(client, FIRST)[0]["trace"]["steps"][0]
    assert "removed by the customer or Dispatch" in step["result"]["refused"]
    assert notes(sam, FIRST) == []


def test_otto_deletes_one_when_asked(client: Actors, sam: httpx.Client) -> None:
    save(sam, FIRST, "Works nights.")
    say(sam, SECOND, "Forget that " + do("forget_about_customer", item=1, message="$message"))
    quiet(sam, SECOND)
    assert notes(sam, FIRST) == [] and rows() == ["1|deleted|t|Otto"]
    assert given(client, sam, FIRST) == []


def test_dispatch_can_withdraw_one(client: Actors, sam: httpx.Client) -> None:
    save(sam, FIRST, "Works nights.")
    desk = client.dispatch.get(f"/api/dispatch/parcels/{SECOND}").raise_for_status().json()
    assert [k["parcel"] for k in desk["support"]["known"]] == [FIRST]
    assert forget(client.dispatch, SECOND, 1).status_code == 200
    assert notes(sam, FIRST) == [] and rows() == ["1|withdrawn|t|Robin Lee"]
    assert given(client, sam, FIRST) == []
    # He is told that it happened. A customer deleting something of theirs isn't mentioned.
    assert turns(client, FIRST)[0]["trace"]["told_of_withdrawal"]
    save(sam, SECOND, "Has a dog.")
    before = turns(client, SECOND)[0]["trace"]["told_of_withdrawal"]
    forget(sam, SECOND, 2).raise_for_status()
    given(client, sam, SECOND)
    assert turns(client, SECOND)[0]["trace"]["told_of_withdrawal"] == before


def test_deleting_during_a_turn_on_the_other_parcel_restarts_it(
    client: Actors, sam: httpx.Client
) -> None:
    save(sam, FIRST, "Works nights.")
    holding = "SELECT count(*) FROM application.otto_cases WHERE lease_until>now()"
    say(sam, SECOND, "Hi " + do("wait", seconds=6))
    until(lambda: sql(holding) == "1", "The turn never started")
    forget(sam, FIRST, 1).raise_for_status()
    quiet(sam, SECOND)
    until(lambda: len(turns(client, SECOND)) == 2, "The turn was not restarted")
    done, abandoned = turns(client, SECOND)
    assert (abandoned["outcome"], abandoned["trace"]["known_about_customer"]) == ("superseded", [1])
    assert (done["outcome"], done["trace"]["known_about_customer"]) == ("committed", [])
    replies = [m for m in page(sam, SECOND)["timeline"] if m["source"] == "Otto"]
    assert len(replies) == 1


def test_an_abandoned_turn_saves_nothing(client: Actors, sam: httpx.Client) -> None:
    holding = "SELECT count(*) FROM application.otto_cases WHERE lease_until>now()"
    save_it = do("remember_customer", note="Works nights.", message="$message")
    say(sam, FIRST, save_it + do("wait", seconds=6))
    until(lambda: sql(holding) == "1", "The turn never started")
    say(sam, FIRST, "Never mind")
    quiet(sam, FIRST)
    assert notes(sam, FIRST) == [] and rows() == []


def test_switched_off_it_disappears_and_nothing_is_lost(
    client: Actors, sam: httpx.Client, monkeypatch: pytest.MonkeyPatch
) -> None:
    save(sam, FIRST, "Works nights.")
    monkeypatch.setenv("OTTO_MEMORY", "false")
    compose("up", "-d", "--no-deps", "--wait", "bff")
    try:
        assert "known" not in page(sam, SECOND)["support"]
        say(sam, SECOND, "Hello")
        until(lambda: turns(client, SECOND), "Otto did not finish")
        assert "known_about_customer" not in turns(client, SECOND)[0]["trace"]
        assert forget(sam, SECOND, 1).status_code == 409
    finally:
        monkeypatch.setenv("OTTO_MEMORY", "true")
        compose("up", "-d", "--no-deps", "--wait", "bff")
    assert notes(sam, SECOND) == ["Works nights."]


def test_a_customer_can_still_delete_while_logistics_is_out(
    client: Actors, sam: httpx.Client, monkeypatch: pytest.MonkeyPatch
) -> None:
    save(sam, FIRST, "Works nights.")
    monkeypatch.setattr(recording, "WAIT", 120)
    compose("stop", "-t", "1", "backend")
    try:

        def noticed() -> bool:
            try:
                reply = sam.get(f"/api/me/parcels/{FIRST}")
            except httpx.HTTPError:
                return False
            return reply.is_success and "unreachable_since" in reply.json()

        until(noticed, "The application never noticed")
        assert notes(sam, FIRST) == ["Works nights."]
        assert forget(sam, FIRST, 1).status_code == 200
        assert notes(sam, FIRST) == []
    finally:
        compose("up", "-d", "--no-deps", "--wait", "backend")


def test_another_parcel_for_alex_starts_with_what_he_told_otto(client: Actors) -> None:
    save(client.alex, ALEX, "Works nights.")
    for _ in range(2):
        compose("run", "--rm", "--no-deps", "migrate", "/db/next-parcel.sql")
    assert client.alex.get("/api/session").json()["references"] == [ALEX, "OP-1094"]
    assert notes(client.alex, "OP-1094") == ["Works nights."]
    assert given(client, client.alex, "OP-1094") == [1]
