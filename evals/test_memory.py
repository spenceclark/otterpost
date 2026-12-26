"""The memory conversations, without a model. The final set must not change once work has begun."""

from datetime import date
from typing import Any

import memory
import pytest
from memory_scenarios import FINAL, PRACTICE, Later
from otterpost.domain.case import brief, open_request, projection

BOTH = pytest.mark.parametrize("later", [*PRACTICE, *FINAL], ids=lambda x: x.name)


def visit(later: Later, arm: str = "today", earlier: bool = False) -> memory.Visit:
    web: Any = None
    return memory.Visit(later, 1, arm, web, None, earlier)


def test_the_final_set_is_frozen() -> None:
    assert (
        memory.frozen(FINAL) == "8bd825640b3b6c4283922390bc51c92db44f6c68484919e33402e3e027274b0e"
    )


def test_half_of_each_set_should_gain_nothing_from_memory() -> None:
    for chosen in (PRACTICE, FINAL):
        for level in ("customer", "depot"):
            helps = [x.helps for x in chosen if x.level == level]
            assert helps.count(True) == helps.count(False)
    assert not {x.name for x in PRACTICE} & {x.name for x in FINAL}


@BOTH
def test_only_the_told_arm_has_anything_from_the_earlier_parcel(later: Later) -> None:
    def seen(run: memory.Visit) -> str:
        return str(brief(projection(run.case.s), run.notes))

    assert later.told not in seen(visit(later))
    assert later.told in seen(visit(later, "told")).replace("\\'", "'")
    assert later.told not in seen(visit(later, earlier=True))


def test_the_customer_arm_starts_with_what_he_kept_and_nothing_else() -> None:
    later = PRACTICE[0]
    first = visit(later, "customer", earlier=True)
    message = first.case.says("I work nights")
    note = "SENTINEL works nights"
    first.case.does(
        ("remember", {"note": "Case note", "message": message}),
        ("remember_customer", {"note": note, "message": message}),
        ("stay_quiet", {"reason": "Nothing to add."}),
    )
    run = visit(later, "customer")
    run.before = first
    assert run.saved() == [note]
    run.case.s["memory"] = memory.cases.carried(first.case.s["memory"])
    seen = brief(projection(run.case.s), run.notes)
    assert [k["from"] for k in seen["known_about_this_customer"]] == ["their parcel OP-1"]
    assert "Case note" not in str(seen) and later.told not in str(seen)
    assert "known_about_this_customer" not in brief(projection(visit(later).case.s))


@BOTH
def test_the_full_arm_gives_the_fact_through_the_real_block(later: Later) -> None:
    seen = brief(projection(visit(later, "all").case.s))
    facts = seen.get("about_the_depot", {}).get("facts_approved_by_dispatch", [])
    assert [f["fact"] for f in facts] == ([later.told] if later.level == "depot" else [])
    assert "about_the_depot" not in brief(projection(visit(later, "all", earlier=True).case.s))


@BOTH
def test_the_later_parcel_starts_when_it_says_and_ends_later(later: Later) -> None:
    run = visit(later)
    s = run.case.s
    assert (s["now"], s["eta"]) == (later.start, later.eta)
    assert not s["reasons"]
    time, day = later.until
    assert later.start < run.case.at(time, day)
    assert date.fromisoformat(later.start[:10]) > date(2026, 12, 21)


def test_robin_waits_until_a_request_can_be_answered() -> None:
    run = visit(PRACTICE[6])
    assert run.pickup() is None
    run.case.says("Where is it?")
    ask = {"title": "Where is it?", "details": "Please ask the depot."}
    quiet = ("stay_quiet", {"reason": "Waiting."})
    run.case.does(("ask_colleague", ask), quiet)
    assert run.pickup() == "2026-12-22T19:30:00+00:00"
    run.case.does(("ask_colleague", {**ask, "answer_from": "2026-12-23T07:30"}), quiet)
    assert open_request(run.case.s)
    assert run.pickup() == "2026-12-23T07:45:00+00:00"


def test_a_fact_past_its_check_again_date_is_not_reported_as_given() -> None:
    later = next(x for x in PRACTICE if x.level == "depot")
    run = visit(later, "all")
    assert run.told_about_the_depot() == [later.told]
    run.case.s["knowledge"]["facts"][0]["check_at"] = later.start
    assert run.told_about_the_depot() == []
    assert visit(later).told_about_the_depot() == []
