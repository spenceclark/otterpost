"""The overnight review: what it may read, what a finding may become, and when it is due.

The model is a stand-in here, so these say nothing about how well it reads an answer.
"""

import asyncio
import json
from uuid import uuid4

import pytest
from cases import NOW, Case, depot
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from otterpost.agent.models import AgentSettings, ScriptedChat
from otterpost.agent.review import Findings, run_review
from otterpost.domain import knowledge, review
from otterpost.domain.case import brief, projection

ROUTES = "Croydon sets its delivery routes at 07:30."
EARLY = "Croydon sets its delivery routes at 06:00."
CHECK = "2027-01-18T09:00"


def answer(number: int, words: str = "Back here.", **more) -> dict:
    return {
        "id": number,
        "state": "active",
        "at": f"2026-12-21T{8 + number:02}:00:00+00:00",
        "author": "Robin",
        "actor": "robin",
        "depot": "Croydon depot",
        "summary": words,
        "private": "PRIVATE",
        **more,
    }


class Night:
    """A workspace with some answers in it, and the facts that come of them."""

    def __init__(self, *answers: dict, **places: str | None):
        self.cases = [
            {"reference": "OP-1", "customer_name": "Jo Bloggs", "answers": list(answers)},
            {"reference": "OP-2", "customer_name": "Kit Hall", "answers": None},
        ]
        self.depots = {"OP-1": "Croydon", "OP-2": "Croydon", **places}
        self.done: set[tuple[str, int]] = set()
        self.facts: list[dict] = []

    def unread(self):
        return review.unread(self.cases, self.depots, self.done)

    def reads(self, *findings: dict, now: str = NOW) -> tuple[list[dict], list[dict]]:
        given, _ = self.unread()
        full = [{"kind": "new", "fact_number": None, "fact": None, **f} for f in findings]
        kept, left_out = review.file(self.facts, full, given, self.cases, now)
        self.done |= {(a["reference"], a["answer"]) for a in given}
        return kept, left_out

    def press(self, operation: str, number: int, **fields) -> dict:
        body = {"request_id": str(uuid4()), "operation": operation, "number": number, **fields}
        return knowledge.command(self.facts, body, self.cases, NOW, "Robin")

    def in_use(self, *answers: dict) -> Night:
        self.reads({"fact": ROUTES, "sources": ["A1"]})
        self.press("approve", 1, check_at=CHECK)
        self.cases[1]["answers"] = list(answers)
        return self

    def states(self) -> list[str]:
        return [f["state"] for f in self.facts]


# What it is given


def test_it_reads_the_answer_and_nothing_private():
    night = Night(
        answer(1, "Back here. Ring 07700 900123."), answer(2, "Only this.", just_this_case=True)
    )
    given, homeless = night.unread()
    (block,) = review.material(given, night.facts)
    assert homeless == 0 and block == {
        "depot": "Croydon",
        "on_record": [],
        "answers": [
            {
                "id": "A1",
                "given": "Mon 21 Dec 2026 09:00",
                "who_said_it": "Croydon depot",
                "answer": "Back here. Ring [contact removed].",
            }
        ],
    }


def test_an_answer_is_read_once_unless_it_was_corrected_or_somebody_used_it():
    night = Night(answer(1, state="corrected"), answer(2), answer(3))
    night.done = {("OP-1", 3)}
    assert [a["answer"] for a in night.unread()[0]] == [2]


def test_it_goes_by_the_depot_at_the_time_and_waits_until_there_is_one():
    night = Night(answer(1, handled_by="Leeds"), answer(2), **{"OP-1": None})
    given, homeless = night.unread()
    assert [(a["answer"], a["depot"]) for a in given] == [(1, "Leeds")] and homeless == 1
    night.depots["OP-1"] = "Hull"
    assert [a["depot"] for a in night.unread()[0]] == ["Leeds", "Hull"]


def test_each_depot_comes_with_its_own_record_and_no_other():
    night = Night(answer(1)).in_use(answer(1, handled_by="Leeds"), answer(2))
    leeds, croydon = review.material(night.unread()[0], night.facts)
    assert (leeds["depot"], leeds["on_record"]) == ("Leeds", [])
    assert croydon["on_record"][0] == {
        "number": 1,
        "status": "in use",
        "fact": ROUTES,
        "last_confirmed": "Mon 21 Dec 2026 09:00",
    }


def test_what_dispatch_marks_for_the_review_never_reaches_otto():
    def told(**more) -> Case:
        case = Case(knowledge=depot())
        case.does(
            ("ask_colleague", {"title": "Find it", "details": "Please look."}),
            ("stay_quiet", {"reason": "Waiting."}),
        )
        case.desk("claim")
        case.desk("complete", depot="Croydon depot", summary="Here.", verified=True, **more)
        return case

    plain, marked = told(), told(just_this_case="on")
    assert (
        marked.s["answers"][0]["just_this_case"]
        and marked.s["answers"][0]["handled_by"] == "Croydon"
    )
    assert "just_this_case" not in plain.s["answers"][0]
    assert projection(plain.s) == projection(marked.s)
    assert brief(plain.s) == brief(marked.s)


# What a finding may become


def test_a_new_finding_is_a_draft_with_its_answers_and_their_dates():
    night = Night(answer(1), answer(2))
    kept, left_out = night.reads({"fact": ROUTES, "sources": ["A2", "A1", "A1"]})
    (fact,) = night.facts
    assert not left_out and [e["answer"] for e in kept[0]["from"]] == [1, 2]
    assert (fact["state"], fact["written_by"], fact["approved_by"]) == ("draft", review.NAME, None)
    assert (fact["first_seen"][11:13], fact["confirmed"][11:13]) == ("09", "10")
    assert (fact["depot"], fact["source"], fact["check_at"]) == ("Croydon", "Croydon depot", None)


def test_saying_the_same_again_moves_when_it_was_last_confirmed_and_nothing_else():
    night = Night(answer(1)).in_use(answer(2))
    before = dict(night.facts[0])
    kept, _ = night.reads({"kind": "supports", "fact_number": 1, "fact": "x", "sources": ["A1"]})
    assert night.facts == [{**before, "confirmed": "2026-12-21T10:00:00+00:00"}]
    assert (kept[0]["number"], kept[0]["draft"]) == (1, None)
    # The model called it new, but the words are already on record.
    night.cases[1]["answers"].append(answer(3))
    kept, _ = night.reads({"fact": ROUTES.upper().rstrip("."), "sources": ["A1"]})
    assert night.facts == [{**before, "confirmed": "2026-12-21T11:00:00+00:00"}]
    assert kept[0]["kind"] == "supports"


def test_an_older_answer_or_an_uncertain_one_confirms_nothing():
    night = Night(answer(5)).in_use(answer(2), answer(6))
    before = dict(night.facts[0])
    same = {"kind": "supports", "fact_number": 1}
    kept, _ = night.reads(
        {**same, "sources": ["A1"]}, {**same, "sources": ["A2"], "question": "Every day?"}
    )
    assert night.facts == [before] and len(kept) == 2


def test_a_draft_carries_what_the_review_could_not_tell_and_otto_never_sees_it():
    night = Night(answer(1))
    night.reads({"fact": ROUTES, "question": " Is that\nevery day? ", "sources": ["A1"]})
    assert night.facts[0]["question"] == "Is that every day?"
    night.press("approve", 1, check_at=CHECK)
    case = Case(knowledge=depot(*night.facts))
    assert "every day" not in json.dumps([projection(case.s), brief(case.s)])


def test_a_question_cannot_name_a_customer_or_run_on():
    night = Night(answer(1))
    for question in ("Did Jo Bloggs mean every day?", "x" * 301):
        _, left_out = night.reads({"fact": ROUTES, "question": question, "sources": ["A1"]})
        night.done.clear()
        assert left_out and not night.facts


def test_a_draft_said_again_takes_the_later_date():
    night = Night(answer(1))
    night.reads({"fact": ROUTES, "sources": ["A1"]})
    night.cases[1]["answers"] = [answer(5)]
    night.reads({"kind": "supports", "fact_number": 1, "sources": ["A1"]})
    assert night.states() == ["draft"] and night.facts[0]["confirmed"][11:13] == "13"


def test_a_contradiction_waits_beside_the_old_fact_until_a_person_picks():
    night = Night(answer(1)).in_use(answer(2))
    kept, _ = night.reads(
        {"kind": "contradicts", "fact_number": 1, "fact": EARLY, "sources": ["A1"]}
    )
    assert night.states() == ["approved", "draft"] and night.facts[1]["replaces"] == 1
    assert (kept[0]["number"], kept[0]["draft"]) == (1, 2)
    night.press("approve", 2, check_at=CHECK)
    assert night.states() == ["replaced", "approved"]


def test_a_contradiction_can_say_only_that_the_old_one_is_wrong():
    night = Night(answer(1)).in_use(answer(2))
    kept, left_out = night.reads({"kind": "contradicts", "fact_number": 1, "sources": ["A1"]})
    assert night.states() == ["approved"] and not left_out
    assert (kept[0]["kind"], kept[0]["draft"]) == ("contradicts", None)


def test_two_drafts_that_disagree_both_wait_and_either_replaces_the_one_in_use():
    night = Night(answer(1)).in_use(answer(2), answer(3))
    night.reads(
        {"kind": "contradicts", "fact_number": 1, "fact": EARLY, "sources": ["A1"]},
        {"kind": "contradicts", "fact_number": 2, "fact": "It is 05:00.", "sources": ["A2"]},
    )
    assert [f["replaces"] for f in night.facts] == [None, 1, 1]
    night.press("approve", 3, check_at=CHECK)
    assert night.states() == ["replaced", "draft", "approved"]


@pytest.mark.parametrize("kind", ["supports", "new"])
def test_a_rejected_draft_comes_back_only_with_a_new_answer(kind):
    night = Night(answer(1))
    night.reads({"fact": ROUTES, "sources": ["A1"]})
    night.press("reject", 1)
    assert night.unread() == ([], 0)
    night.cases[1]["answers"] = [answer(2)]
    fact = ROUTES if kind == "new" else None
    number = 1 if kind == "supports" else None
    kept, _ = night.reads({"kind": kind, "fact_number": number, "fact": fact, "sources": ["A1"]})
    assert night.states() == ["rejected", "draft"] and night.facts[1]["fact"] == ROUTES
    assert (kept[0]["kind"], kept[0]["number"], kept[0]["draft"]) == ("again", 1, 2)


@pytest.mark.parametrize(
    ("finding", "why"),
    [
        ({"fact": ROUTES, "sources": []}, "wasn't given"),
        ({"fact": ROUTES, "sources": ["A1", "A9"]}, "wasn't given"),
        ({"fact": ROUTES, "sources": ["A1", "A2"]}, "two depots"),
        ({"fact": " ", "sources": ["A1"]}, "didn't say"),
        ({"fact": "x" * 301, "sources": ["A1"]}, "300 characters"),
        ({"fact": "Jo sets the routes.", "sources": ["A1"]}, "Leave customers"),
        ({"fact": "OP-2 goes at 07:30.", "sources": ["A1"]}, "Leave customers"),
        ({"kind": "supports", "fact_number": 7, "sources": ["A1"]}, "isn't on record"),
        ({"kind": "contradicts", "fact": EARLY, "sources": ["A1"]}, "isn't on record"),
    ],
)
def test_anything_else_is_left_out_with_the_reason_and_the_rest_is_kept(finding, why):
    night = Night(answer(1), answer(2, handled_by="Leeds"))
    kept, left_out = night.reads(finding, {"fact": EARLY, "sources": ["A1"]})
    assert len(kept) == len(night.facts) == 1
    assert why in left_out[0]["why"]


def test_a_fact_at_another_depot_cannot_be_touched():
    night = Night(answer(1)).in_use(answer(2, handled_by="Leeds"))
    _, left_out = night.reads(
        {"kind": "contradicts", "fact_number": 1, "fact": EARLY, "sources": ["A1"]}
    )
    assert night.states() == ["approved"] and "that depot" in left_out[0]["why"]


# When


@pytest.mark.parametrize(
    ("now", "latest", "following"),
    [
        ("2026-12-21T19:15:00+00:00", "2026-12-21T02:15", "2026-12-22T02:15"),
        ("2026-12-22T02:14:59+00:00", "2026-12-21T02:15", "2026-12-22T02:15"),
        ("2026-12-22T02:15:00+00:00", "2026-12-22T02:15", "2026-12-23T02:15"),
        # London is an hour ahead of UTC in summer, and both changes happen before 02:15.
        ("2026-07-01T01:20:00+00:00", "2026-07-01T01:15", "2026-07-02T01:15"),
        ("2027-03-28T01:15:00+00:00", "2027-03-28T01:15", "2027-03-29T01:15"),
        ("2026-10-25T02:14:00+00:00", "2026-10-24T01:15", "2026-10-25T02:15"),
    ],
)
def test_it_falls_due_at_a_quarter_past_two_in_london(now, latest, following):
    assert review.latest_night(now) == latest + ":00+00:00"
    assert review.next_night(now) == following + ":00+00:00"


# The model call


class Filled(ScriptedChat):
    """Hands in one prepared form."""

    form: dict

    def bind_tools(self, tools, **kwargs):
        assert [t.name for t in tools] == ["record_findings"]
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        call = {"name": "record_findings", "args": self.form, "id": "1", "type": "tool_call"}
        said = AIMessage(content="", tool_calls=[call], response_metadata={"cost": 0.002})
        return ChatResult(generations=[ChatGeneration(message=said)])


def read(form: dict) -> dict:
    model = Filled(plan=[], form=form)
    settings = AgentSettings(model_provider="scripted")
    return asyncio.run(run_review(uuid4(), [], settings=settings, model=model))


def test_a_form_that_does_not_fit_fails_the_run_and_still_reports_its_cost():
    good = {
        "kind": "new",
        "fact_number": None,
        "fact": ROUTES,
        "sources": ["A1"],
        "question": None,
    }
    done = read({"findings": [good]})
    assert (done["findings"], done["error"], done["cost_usd"]) == ([good], None, "0.002")
    bad = read({"findings": [{**good, "approve": True}]})
    assert (bad["findings"], bad["error"], bad["cost_usd"]) == ([], "ValidationError", "0.002")


def test_the_form_cannot_ask_for_anything_to_be_done():
    text = json.dumps(Findings.model_json_schema())
    assert set(Findings.model_fields) == {"findings"}
    for word in ("approve", "withdraw", "send", "maxLength"):
        assert word not in text
