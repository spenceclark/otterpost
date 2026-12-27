"""Facts about a depot, from Robin's answer to another customer's turn, through the real application.

Alex's OP-1047 and Sam's OP-1061 are handled by Croydon, and Sam's OP-1052 by Bromley. The scripted
model does what a test tells it to, so these say nothing about how Otto uses a fact.
"""

import os
from datetime import datetime, timedelta
from typing import Any
from uuid import uuid4

import httpx
import pytest
from recording import Actors, case, compose, login, sql, until
from test_cases import do
from test_customer_memory import page, quiet, say, turns

pytestmark = pytest.mark.skipif(
    os.getenv("MODEL_PROVIDER") == "openrouter", reason="Scripted fixture only"
)

ALEX, CROYDON, BROMLEY = "OP-1047", "OP-1061", "OP-1052"
KNOWLEDGE = "/api/dispatch/knowledge"
ROUTES = "Croydon sets its delivery routes at 07:30."
CHECK = "2027-01-18T09:00"


@pytest.fixture(autouse=True)
def sam(client: Actors) -> httpx.Client:
    left = "SELECT count(*) FROM application.business_facts"
    assert sql(left) == "0", "The reset left some"
    login(client.sam, "sam", "river-bank")
    return client.sam


def press(actor: httpx.Client, operation: str, key: str | None = None, **more) -> httpx.Response:
    body = {"request_id": key or str(uuid4()), "operation": operation, **more}
    return actor.post(KNOWLEDGE, json=body)


def write(client: Actors, fact: str = ROUTES, **more: Any) -> int:
    fields = {"depot": "Croydon", "source": "Croydon depot", "fact": fact, **more}
    return press(client.dispatch, "write", **fields).raise_for_status().json()["number"]


def approve(client: Actors, number: int) -> None:
    press(client.dispatch, "approve", number=number, check_at=CHECK).raise_for_status()


def facts(client: Actors) -> list[dict[str, Any]]:
    return client.dispatch.get(KNOWLEDGE).raise_for_status().json()["facts"]


def given(client: Actors, actor: httpx.Client, ref: str) -> list[int]:
    """Wake him, then read from the saved turn which facts he had in front of him."""
    say(actor, ref, "Hello")
    quiet(actor, ref)
    return turns(client, ref)[0]["trace"]["knowledge"]["given"]


def test_robin_explains_once_and_another_customer_benefits(
    client: Actors, sam: httpx.Client
) -> None:
    say(client.alex, ALEX, "When? " + do("ask_colleague", title="When?", details="Please ask."))
    quiet(client.alex, ALEX)
    desk = client.dispatch.get(f"/api/dispatch/parcels/{ALEX}").raise_for_status().json()
    request = {"id": desk["support"]["request"]["id"]}
    case(client.dispatch, "claim", **request, request_revision=1).raise_for_status()
    said = {"depot": "Croydon depot", "summary": "Back here. " + ROUTES, "verified": True}
    done = case(
        client.dispatch, "complete", **request, request_revision=2, at_depot="Croydon", **said
    )
    done.raise_for_status()
    quiet(client.alex, ALEX)
    number = write(client, reference=ALEX, answer=1)
    assert given(client, sam, CROYDON) == [], "A draft reached him"
    approve(client, number)
    assert given(client, sam, CROYDON) == [number]
    assert given(client, sam, BROMLEY) == [], "Another depot's fact reached him"
    (fact,) = facts(client)
    assert fact["given_to"] == [CROYDON]
    assert (fact["written_by"], fact["approved_by"]) == ("Robin Lee", "Robin Lee")
    (behind,) = fact["sources"]
    assert behind["summary"] == said["summary"] and not behind["corrected"]
    shown = turns(client, CROYDON)[0]["facts"]
    assert shown == [{"number": number, "fact": ROUTES}]
    assert ROUTES not in str(page(sam, CROYDON)), "A customer was shown it"

    press(client.dispatch, "withdraw", number=number).raise_for_status()
    assert given(client, sam, CROYDON) == []
    assert facts(client)[0]["state"] == "withdrawn"


def test_a_wait_that_may_rest_on_a_fact_comes_to_dispatch_at_once(client: Actors) -> None:
    def queued() -> dict[str, Any]:
        rows = client.dispatch.get("/api/dispatch/queue").raise_for_status().json()
        return next(r for r in rows if r["reference"] == ALEX)

    approve(client, write(client))
    now = client.dispatch.get(f"/api/dispatch/parcels/{ALEX}").json()["clock_at"]
    tomorrow = (datetime.fromisoformat(now) + timedelta(days=1)).strftime("%Y-%m-%dT07:30")
    ask = do("ask_colleague", title="Which van?", details="Please ask.", answer_from=tomorrow)
    say(client.alex, ALEX, "When? " + ask)
    quiet(client.alex, ALEX)
    row = queued()
    assert (row["state"], row["next_action"]) == ("review", "Does it have to wait?")
    assert row["deadline"][:10] == tomorrow[:10]
    r = client.dispatch.get(f"/api/dispatch/parcels/{ALEX}").json()["support"]["request"]
    assert r["check_wait"] and [f["fact"] for f in r["hold"]["told"]] == [ROUTES]
    assert ROUTES not in str(page(client.alex, ALEX)), "A customer was shown it"
    press_it = {"id": r["id"], "request_revision": r["revision"]}
    case(client.dispatch, "answer_now", **press_it).raise_for_status()
    assert case(client.dispatch, "wait", **press_it).status_code == 409
    row = queued()
    assert (row["next_action"], row["deadline"][:10]) == ("Which van?", now[:10])


def test_calling_off_a_wait_during_a_turn_restarts_it(client: Actors) -> None:
    approve(client, write(client))
    now = client.dispatch.get(f"/api/dispatch/parcels/{ALEX}").json()["clock_at"]
    tomorrow = (datetime.fromisoformat(now) + timedelta(days=1)).strftime("%Y-%m-%dT07:30")
    ask = do("ask_colleague", title="Which van?", details="Please ask.", answer_from=tomorrow)
    say(client.alex, ALEX, "When? " + ask)
    quiet(client.alex, ALEX)
    say(client.alex, ALEX, "Any news? " + do("wait", seconds=6))
    holding = "SELECT count(*) FROM application.otto_cases WHERE lease_until>now()"
    until(lambda: sql(holding) == "1", "The turn never started")
    r = client.dispatch.get(f"/api/dispatch/parcels/{ALEX}").json()["support"]["request"]
    press_it = {"id": r["id"], "request_revision": r["revision"]}
    case(client.dispatch, "answer_now", **press_it).raise_for_status()
    until(lambda: len(turns(client, ALEX)) == 3, "The turn was not restarted")
    quiet(client.alex, ALEX)
    last, dropped, _ = turns(client, ALEX)
    assert [t["outcome"] for t in turns(client, ALEX)] == ["committed", "superseded", "committed"]
    assert "wait_called_off" not in dropped["trace"]["knowledge"]
    assert last["trace"]["knowledge"]["wait_called_off"] == last["trace"]["knowledge"]["given"]


def test_withdrawing_during_a_turn_restarts_it(client: Actors, sam: httpx.Client) -> None:
    approve(client, write(client))
    say(sam, CROYDON, "Hi " + do("wait", seconds=6))
    holding = "SELECT count(*) FROM application.otto_cases WHERE lease_until>now()"
    until(lambda: sql(holding) == "1", "The turn never started")
    press(client.dispatch, "withdraw", number=1).raise_for_status()
    quiet(sam, CROYDON)
    until(lambda: len(turns(client, CROYDON)) == 2, "The turn was not restarted")
    done, abandoned = turns(client, CROYDON)
    assert (abandoned["outcome"], abandoned["trace"]["knowledge"]["given"]) == ("superseded", [1])
    assert (done["outcome"], done["trace"]["knowledge"]["given"]) == ("committed", [])
    replies = [m for m in page(sam, CROYDON)["timeline"] if m["source"] == "Otto"]
    assert len(replies) == 1
    assert facts(client)[0]["given_to"] == [], "A turn that never counted was listed"


def test_a_new_wording_takes_over_only_when_it_is_approved(
    client: Actors, sam: httpx.Client
) -> None:
    approve(client, write(client))
    words = {"fact": "Croydon sets its routes at 06:00.", "source": "Croydon depot"}
    new = press(client.dispatch, "edit", number=1, **words).raise_for_status().json()["number"]
    other = press(client.dispatch, "edit", number=1, **words).raise_for_status().json()["number"]
    assert given(client, sam, CROYDON) == [1]
    approve(client, new)
    assert given(client, sam, CROYDON) == [new]
    for operation, number in (("withdraw", 1), ("approve", other), ("confirm", 1)):
        reply = press(client.dispatch, operation, number=number, check_at=CHECK)
        assert reply.status_code == 409 and "has changed" in reply.json()["detail"]
    assert [f["state"] for f in facts(client)] == ["replaced", "approved", "draft"]


def test_only_dispatch_can_read_or_change_them(client: Actors, sam: httpx.Client) -> None:
    approve(client, write(client))
    assert client.alex.get(KNOWLEDGE).status_code == 403
    assert press(client.alex, "withdraw", number=1).status_code == 403
    assert facts(client)[0]["state"] == "approved"
    body = {"request_id": str(uuid4()), "operation": "depot", "at_depot": "Leeds"}
    assert sam.post(f"/api/cases/{CROYDON}", json=body).status_code == 409
    assert given(client, sam, CROYDON) == [1]


def test_a_repeated_press_writes_one_fact_and_bad_ones_write_none(client: Actors) -> None:
    # Opening Dispatch reads every case, so every customer's name is known.
    client.dispatch.get("/api/dispatch/queue").raise_for_status()
    key = str(uuid4())
    fields = {"depot": "Croydon", "source": "Croydon depot", "fact": ROUTES}
    first, again = (press(client.dispatch, "write", key, **fields) for _ in range(2))
    assert first.json() == again.json() == {"number": 1, "state": "draft"}
    for wrong, status in (
        ({"depot": "Atlantis"}, 409),
        ({"fact": "Alex Morgan works nights."}, 409),
        ({"fact": "OP-1061 is held."}, 409),
        ({"depot": 5}, 409),
        ({"reference": ALEX, "answer": 9}, 409),
        ({"state": "approved"}, 422),
    ):
        assert press(client.dispatch, "write", **{**fields, **wrong}).status_code == status
    assert len(facts(client)) == 1


def test_dispatch_can_change_which_depot_a_parcel_belongs_to(
    client: Actors, sam: httpx.Client
) -> None:
    approve(client, write(client))
    assert given(client, sam, BROMLEY) == []

    def move(depot: str) -> httpx.Response:
        body = {"request_id": str(uuid4()), "operation": "depot", "at_depot": depot}
        return client.dispatch.post(f"/api/cases/{BROMLEY}", json=body)

    move("Croydon").raise_for_status()
    assert given(client, sam, BROMLEY) == [1]
    assert move("Atlantis").status_code == 409
    move("").raise_for_status()
    assert given(client, sam, BROMLEY) == []
    # Starting the stack again seeds the demo's depots, and must not undo what Dispatch chose.
    compose("run", "--rm", "--no-deps", "migrate", "/db/bootstrap.sql")
    assert given(client, sam, BROMLEY) == []


def test_a_fact_past_its_date_goes_back_to_a_person(client: Actors, sam: httpx.Client) -> None:
    write(client)
    soon = "2026-12-21T15:00"
    press(client.dispatch, "approve", number=1, check_at=soon).raise_for_status()
    assert given(client, sam, CROYDON) == [1]
    body = {
        "request_id": str(uuid4()),
        "action": "clock",
        "local": "2026-12-21T15:05",
        "expected_version": page(sam, CROYDON)["control_version"],
    }
    path = f"/api/demo/parcels/{CROYDON}/commands"
    client.dispatch.post(path, json=body).raise_for_status()
    assert given(client, sam, CROYDON) == []
    assert facts(client)[0]["state"] == "approved"
    press(client.dispatch, "confirm", number=1, check_at=CHECK).raise_for_status()
    assert given(client, sam, CROYDON) == [1]


def test_he_carries_on_when_the_facts_cannot_be_read(client: Actors, sam: httpx.Client) -> None:
    approve(client, write(client))
    sql("ALTER TABLE application.business_facts RENAME TO mislaid")
    try:
        say(sam, CROYDON, "Hello")
        quiet(sam, CROYDON)
        saved = sql(
            "SELECT outcome,trace->'knowledge' FROM application.otto_turns "
            f"WHERE reference='{CROYDON}' ORDER BY created_at DESC LIMIT 1"
        )
        assert saved == 'committed|{"unavailable": "UndefinedTable"}'
    finally:
        sql("ALTER TABLE application.mislaid RENAME TO business_facts")
    assert given(client, sam, CROYDON) == [1]


def test_the_application_cannot_reword_a_fact(client: Actors) -> None:
    write(client)
    allowed = "SELECT has_column_privilege('portal_app','application.business_facts','{}','UPDATE')"
    assert [sql(allowed.format(c)) for c in ("fact", "source", "depot", "answer", "state")] == [
        "f",
        "f",
        "f",
        "f",
        "t",
    ]


def test_switched_off_they_disappear_and_nothing_is_lost(
    client: Actors, sam: httpx.Client, monkeypatch: pytest.MonkeyPatch
) -> None:
    approve(client, write(client))
    monkeypatch.setenv("OTTO_KNOWLEDGE", "false")
    compose("up", "-d", "--no-deps", "--wait", "bff")
    try:
        assert client.dispatch.get(KNOWLEDGE).status_code == 404
        say(sam, CROYDON, "Hello")
        until(lambda: turns(client, CROYDON), "Otto did not finish")
        assert "knowledge" not in turns(client, CROYDON)[0]["trace"]
        desk = client.dispatch.get(f"/api/dispatch/parcels/{CROYDON}").raise_for_status().json()
        assert "knowledge" not in desk["support"]
    finally:
        monkeypatch.setenv("OTTO_KNOWLEDGE", "true")
        compose("up", "-d", "--no-deps", "--wait", "bff")
    assert given(client, sam, CROYDON) == [1]
