"""The overnight review through the real application: what it saves, and what survives a crash.

The scripted review hands in whatever a test wrote into an answer as `[[finding {json}]]`, so these
say nothing about how well it reads one.
"""

import json
import os
from typing import Any
from uuid import uuid4

import httpx
import pytest
from recording import Actors, command, compose, login, sql, until
from test_business_facts import (
    ALEX,
    CHECK,
    CROYDON,
    KNOWLEDGE,
    ROUTES,
    approve,
    facts,
    given,
    press,
    turns,
)

pytestmark = pytest.mark.skipif(
    os.getenv("MODEL_PROVIDER") == "openrouter", reason="Scripted fixture only"
)

EARLY = "Croydon sets its delivery routes at 06:00."
REVIEW = "/api/demo/review"


@pytest.fixture(autouse=True)
def sam(client: Actors) -> httpx.Client:
    login(client.sam, "sam", "river-bank")
    client.dispatch.get("/api/dispatch/queue").raise_for_status()
    finished(client)  # The night before the demo begins, with nothing in it.
    return client.sam


def finding(kind: str = "new", **more: Any) -> str:
    return f"[[finding {json.dumps({'kind': kind, **more})}]]"


def answered(client: Actors, ref: str, words: str, **more: Any) -> None:
    """Robin opens a request on a case and answers it."""

    def do(operation: str, **fields: Any) -> dict[str, Any]:
        for _ in range(4):
            desk = client.dispatch.get(f"/api/dispatch/parcels/{ref}").raise_for_status().json()
            r = desk["support"]["request"]
            if operation in ("claim", "complete"):
                fields.update(id=r["id"], request_revision=r["revision"])
            body = {
                "request_id": str(uuid4()),
                "revision": desk["support"]["revision"],
                "operation": operation,
                **fields,
            }
            response = client.dispatch.post(f"/api/cases/{ref}", json=body)
            if "changed" not in response.text:
                break
        return response.raise_for_status().json()  # type: ignore[possibly-unbound]

    do("request", title="Where is it?", details="Please look.")
    do("claim")
    do("complete", depot="Croydon depot", summary=words, verified=True, **more)


def book(client: Actors) -> dict[str, Any]:
    return client.dispatch.get(KNOWLEDGE).raise_for_status().json()


def runs(client: Actors) -> list[dict[str, Any]]:
    return book(client)["review"]["runs"]


def finished(client: Actors, count: int = 1) -> dict[str, Any]:
    """Wait for this many runs to have ended, then give back the latest."""
    until(
        lambda: [r["state"] in ("done", "failed") for r in runs(client)] == [True] * count,
        "The review did not finish",
    )
    return runs(client)[0]


def tonight(client: Actors) -> httpx.Response:
    return client.dispatch.post(REVIEW, json={"request_id": str(uuid4())}).raise_for_status()


def test_monday_to_wednesday_without_anyone_writing_a_fact(
    client: Actors, sam: httpx.Client
) -> None:
    answered(client, ALEX, "Back here. " + finding(fact=ROUTES))
    assert facts(client) == []
    command(client, "morning_review").raise_for_status()
    first = finished(client, 2)
    assert first["night"] and not first["asked_by"] and first["answers"] == 1
    (draft,) = facts(client)
    assert (draft["state"], draft["fact"], draft["written_by"]) == (
        "draft",
        ROUTES,
        "Overnight review",
    )
    assert [s["reference"] for s in draft["sources"]] == [ALEX]
    assert given(client, sam, CROYDON) == [], "A draft reached him"
    approve(client, 1)
    assert given(client, sam, CROYDON) == [1]

    # The next day the depot says something else, on another customer's parcel.
    answered(client, CROYDON, finding("contradicts", fact_number=1, fact=EARLY))
    command(client, "morning_review").raise_for_status()
    finished(client, 3)
    old, new = facts(client)
    assert (old["state"], new["state"], new["replaces"]) == ("approved", "draft", 1)
    assert [(a["reference"], a["draft"]) for a in old["against"]] == [(CROYDON, 2)]
    assert new["disagrees_with"] == [1]
    assert given(client, sam, CROYDON) == [1], "The review took a fact away by itself"
    approve(client, 2)
    assert given(client, sam, CROYDON) == [2]
    assert [f["state"] for f in facts(client)] == ["replaced", "approved"]


def test_the_button_and_the_night_read_each_answer_once(client: Actors) -> None:
    answered(client, ALEX, "[[hold 3]] " + finding(fact=ROUTES))
    first, second = tonight(client).json(), tonight(client).json()
    assert first["id"] == second["id"], "Two ran at once"
    command(client, "morning_review").raise_for_status()
    asked = finished(client, 3)
    assert asked["night"] and asked["answers"] == 0
    assert runs(client)[1]["asked_by"] == "Robin Lee" and runs(client)[1]["answers"] == 1
    assert len(facts(client)) == 1


def test_a_crash_partway_neither_loses_nor_repeats_a_draft(client: Actors) -> None:
    answered(client, ALEX, "[[hold 6]] " + finding(fact=ROUTES))
    tonight(client)
    until(lambda: runs(client)[0]["state"] == "running", "It never started")
    compose("kill", "bff")
    assert sql("SELECT count(*) FROM application.business_facts") == "0"
    assert sql("SELECT count(*) FROM application.answers_read") == "0"
    sql("UPDATE application.review_runs SET lease_until=now() WHERE state='running'")
    compose("up", "-d", "--no-build", "--no-deps", "--wait", "bff")
    done = finished(client, 2)
    assert (done["state"], done["answers"], len(facts(client))) == ("done", 1, 1)
    tonight(client)
    assert finished(client, 3)["answers"] == 0 and len(facts(client)) == 1


def test_a_save_that_fails_halfway_leaves_nothing_behind(client: Actors) -> None:
    """The drafts go in first and the answers last, so stop it between the two."""
    sql(
        """CREATE FUNCTION application.stop_here() RETURNS trigger LANGUAGE plpgsql AS
        $$ BEGIN RAISE EXCEPTION 'Stopped by a test'; END $$;
        CREATE TRIGGER stop_here BEFORE INSERT ON application.answers_read
        FOR EACH ROW EXECUTE FUNCTION application.stop_here()"""
    )
    try:
        answered(client, ALEX, finding(fact=ROUTES))
        tonight(client)
        until(lambda: runs(client)[0]["error"], "The save didn't fail")
        assert facts(client) == []
        assert sql("SELECT count(*) FROM application.fact_evidence") == "0"
    finally:
        sql("DROP FUNCTION application.stop_here() CASCADE")
    sql("UPDATE application.review_runs SET retry_at=now() WHERE state='waiting'")
    assert finished(client, 2)["answers"] == 1
    assert len(facts(client)) == 1


def test_after_three_failures_it_stops_and_the_answers_wait(client: Actors) -> None:
    answered(client, ALEX, "[[fail]] " + finding(fact=ROUTES))
    tonight(client)
    hurry = "UPDATE application.review_runs SET retry_at=now() WHERE state='waiting'"
    until(lambda: (sql(hurry), runs(client)[0]["state"] == "failed")[1], "It kept trying")
    failed = book(client)["review"]
    assert (failed["runs"][0]["attempts"], failed["runs"][0]["error"]) == (3, "ValueError")
    assert failed["unread"] == 1 and facts(client) == []
    # Dispatch corrects the answer, and the next night reads that instead.
    desk = client.dispatch.get(f"/api/dispatch/parcels/{ALEX}").json()["support"]
    fixed = {
        "request_id": str(uuid4()),
        "revision": desk["revision"],
        "operation": "correct",
        "id": 1,
        "depot": "Croydon depot",
        "summary": finding(fact=ROUTES),
        "verified": True,
    }
    client.dispatch.post(f"/api/cases/{ALEX}", json=fixed).raise_for_status()
    command(client, "morning_review").raise_for_status()
    assert finished(client, 3)["state"] == "done" and len(facts(client)) == 1


def test_a_decision_made_while_it_reads_is_taken_into_account(client: Actors) -> None:
    answered(client, ALEX, finding(fact=ROUTES))
    tonight(client)
    finished(client, 2)
    answered(client, CROYDON, "[[hold 4]] " + finding("supports", fact_number=1))
    tonight(client)
    until(lambda: runs(client)[0]["state"] == "running", "It never started")
    press(client.dispatch, "reject", number=1).raise_for_status()
    finished(client, 3)
    # It read again and found the fact turned down, so what was said since goes back to a person.
    assert [f["state"] for f in facts(client)] == ["rejected", "draft"]
    assert facts(client)[1]["turned_down"] == [1]
    assert [s["reference"] for s in facts(client)[1]["sources"]] == [CROYDON]


def test_it_never_reads_a_private_note_or_an_answer_for_just_this_case(client: Actors) -> None:
    answered(client, ALEX, "Nothing.", private=finding(fact="From the private note."))
    answered(client, CROYDON, finding(fact="Just theirs."), just_this_case=True)
    assert book(client)["review"]["unread"] == 1
    tonight(client)
    assert finished(client, 2)["answers"] == 1 and facts(client) == []


def test_a_wrong_fact_can_be_flagged_and_a_person_settles_it(
    client: Actors, sam: httpx.Client
) -> None:
    answered(client, ALEX, finding(fact=ROUTES))
    tonight(client)
    finished(client, 2)
    approve(client, 1)
    answered(client, CROYDON, finding("contradicts", fact_number=1))
    tonight(client)
    finished(client, 3)
    (fact,) = facts(client)
    assert fact["state"] == "approved" and fact["against"][0]["draft"] is None

    def told() -> tuple[list[int], list[int]]:
        """What he was given on the next turn, and which of it he was told is disputed."""
        given(client, sam, CROYDON)
        trace = turns(client, CROYDON)[0]["trace"]["knowledge"]
        return trace["given"], trace.get("disputed", [])

    assert fact["disputed"] and told() == ([1], [1])
    press(client.dispatch, "confirm", number=1, check_at=CHECK).raise_for_status()
    assert facts(client)[0]["against"] == [] and not facts(client)[0]["disputed"]
    assert told() == ([1], [])


def test_a_dispute_ends_with_the_decision_on_the_draft_or_a_corrected_answer(
    client: Actors, sam: httpx.Client
) -> None:
    answered(client, ALEX, finding(fact=ROUTES))
    tonight(client)
    finished(client, 2)
    approve(client, 1)
    answered(client, CROYDON, finding("contradicts", fact_number=1, fact=EARLY))
    tonight(client)
    finished(client, 3)
    assert facts(client)[0]["disputed"]
    words = {"fact": EARLY + " It was 07:30.", "source": "Croydon depot"}
    press(client.dispatch, "edit", number=2, **words).raise_for_status()
    assert facts(client)[0]["disputed"], "Better words for the draft decide nothing"
    press(client.dispatch, "reject", number=3).raise_for_status()
    assert not facts(client)[0]["disputed"]

    answered(client, CROYDON, finding("contradicts", fact_number=1))
    tonight(client)
    finished(client, 4)
    assert facts(client)[0]["disputed"]
    desk = client.dispatch.get(f"/api/dispatch/parcels/{CROYDON}").json()["support"]
    fixed = {"operation": "correct", "id": 2, "depot": "Croydon depot", "summary": "Not so."}
    body = {"request_id": str(uuid4()), "revision": desk["revision"], "verified": True, **fixed}
    client.dispatch.post(f"/api/cases/{CROYDON}", json=body).raise_for_status()
    assert not facts(client)[0]["disputed"]


def test_an_answer_that_agrees_moves_the_date_and_not_the_next_check(client: Actors) -> None:
    answered(client, ALEX, finding(fact=ROUTES))
    tonight(client)
    finished(client, 2)
    approve(client, 1)
    before = facts(client)[0]
    client.dispatch.get("/api/dispatch/queue").raise_for_status()
    command(client, "morning_review").raise_for_status()  # Another day.
    answered(client, CROYDON, finding("supports", fact_number=1))
    tonight(client)
    until(lambda: facts(client)[0]["also"], "The answer was never read")
    after = facts(client)[0]
    assert after["confirmed"] > before["confirmed"] and after["check_at"] == before["check_at"]
    assert after["approved"] == before["approved"]


def test_what_it_could_not_tell_is_put_to_the_person_who_decides(client: Actors) -> None:
    answered(client, ALEX, finding(fact=ROUTES, question="Is that every day?"))
    tonight(client)
    finished(client, 2)
    assert facts(client)[0]["question"] == "Is that every day?"
    words = {"fact": "Croydon sets its routes at 07:30 on weekdays.", "source": "Croydon depot"}
    press(client.dispatch, "edit", number=1, **words).raise_for_status()
    assert facts(client)[1]["question"] is None and facts(client)[1]["state"] == "draft"


def test_better_words_for_a_draft_keep_the_answers_behind_it(client: Actors) -> None:
    answered(client, ALEX, finding(fact=ROUTES))
    answered(client, CROYDON, finding(fact=ROUTES))
    tonight(client)
    finished(client, 2)
    words = {"fact": "Routes are set at 07:30.", "source": "Croydon depot"}
    press(client.dispatch, "edit", number=1, **words).raise_for_status()
    new = facts(client)[1]
    assert [s["reference"] for s in new["sources"]] == [ALEX]
    assert [s["reference"] for s in new["also"]] == [CROYDON]


def test_only_dispatch_can_ask_for_it(client: Actors) -> None:
    body = {"request_id": str(uuid4())}
    assert client.alex.post(REVIEW, json=body).status_code == 403
    assert client.dispatch.post(REVIEW, json={**body, "night": "x"}).status_code == 422
    assert len(runs(client)) == 1
