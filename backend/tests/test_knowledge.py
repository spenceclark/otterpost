"""Facts about a depot: who can change one, when it stops, and exactly what reaches Otto."""

import asyncio
import json
from uuid import uuid4

import pytest
from cases import NOW, Case, approved, depot
from otterpost.agent import otto
from otterpost.agent.models import AgentSettings, ScriptedChat
from otterpost.domain import events, knowledge
from otterpost.domain.case import GIVEN, Refused, brief, projection

ROUTES = "Croydon sets its delivery routes at 07:30."
CHECK = "2027-01-18T09:00"
LATER = "2026-12-28T09:00:00+00:00"
CASES = [
    {
        "reference": "OP-1",
        "customer_name": "Jo Bloggs",
        "answers": [
            {"id": 1, "state": "corrected", "at": NOW},
            {"id": 2, "state": "active", "at": "2026-12-20T19:00:00+00:00"},
        ],
    },
    {"reference": "OP-2", "customer_name": "Kit Hall", "answers": None},
]


class Desk:
    def __init__(self):
        self.facts: list[dict] = []

    def press(self, operation: str, now: str = NOW, name: str = "Robin", **fields) -> dict:
        body = {"request_id": str(uuid4()), "operation": operation, **fields}
        return knowledge.command(self.facts, body, CASES, now, name)

    def write(self, fact: str = ROUTES, **fields) -> int:
        fields = {"depot": "Croydon", "source": "Croydon depot", **fields}
        return self.press("write", fact=fact, **fields)["number"]

    def approve(self, number: int, **fields) -> dict:
        return self.press("approve", number=number, check_at=CHECK, **fields)

    def states(self) -> list[str]:
        return [f["state"] for f in self.facts]


def seen(case: Case) -> dict | None:
    """What Otto reads, by the same route it takes to the worker."""
    view = brief(projection(case.s))
    assert view == brief(case.s)
    return view.get("about_the_depot")


# What reaches Otto


def test_he_sees_the_words_who_said_them_and_when_and_nothing_else():
    case = Case(knowledge=depot(approved(4, ROUTES)))
    assert seen(case) == {
        "depot_handling_this_parcel": "Croydon",
        "facts_approved_by_dispatch": [
            {
                "fact": ROUTES,
                "said_by": "Croydon depot",
                "last_confirmed": "Mon 21 Dec 2026 09:00 (7 h ago)",
            }
        ],
    }
    sent = json.dumps(projection(case.s))
    assert "OP-SOURCE" not in sent and "Robin" not in sent


@pytest.mark.parametrize("known", [None, depot(), depot(name=None), {"unavailable": "Timeout"}])
def test_with_nothing_to_give_he_sees_exactly_what_he_did_before(known):
    assert brief(projection(Case(knowledge=known).s)) == brief(projection(Case().s))


def test_only_so_many_are_given_newest_confirmation_first_and_the_rest_are_recorded():
    facts = [
        approved(n, f"Fact {n}", confirmed=f"2026-12-{10 + n}T09:00:00+00:00")
        for n in range(1, GIVEN + 3)
    ]
    case = Case(knowledge=depot(*facts))
    block = seen(case)
    assert block
    assert [f["fact"] for f in block["facts_approved_by_dispatch"]] == [
        f"Fact {n}" for n in range(GIVEN + 2, 2, -1)
    ]
    trace = otto.advice(projection(case.s))["knowledge"]
    assert trace == {"given": [7, 6, 5, 4, 3], "left_out": [2, 1]}


def test_he_is_told_that_an_answer_disagrees_and_not_what_it_said():
    against = "2026-12-21T11:00:00+00:00"
    case = Case(knowledge=depot(approved(1, ROUTES, disputed=against), approved(2, "Other.")))
    block = seen(case)
    assert block
    first, second = sorted(block["facts_approved_by_dispatch"], key=lambda f: f["fact"])
    assert first["fact"] == ROUTES and first["disputed"].startswith(
        "An answer Dispatch gave at Mon 21 Dec 2026 11:00 disagrees"
    )
    assert "disputed" not in second
    trace = otto.advice(projection(case.s))["knowledge"]
    assert trace["disputed"] == [1] and sorted(trace["given"]) == [1, 2]


def test_a_fact_stops_when_it_is_due_to_be_checked():
    case = Case(knowledge=depot(approved(1, ROUTES, check_at="2026-12-21T16:30:00+00:00")))
    assert seen(case)
    case.clock("16:30")
    assert seen(case) is None


def test_changing_the_depot_takes_the_other_depots_facts_away():
    case = Case(knowledge=depot(approved(1, ROUTES)))
    case.desk("depot", at_depot="Leeds")
    assert seen(case) is None and case.s["knowledge"]["depot"] == "Leeds"
    case.desk("depot", at_depot="")
    assert case.s["knowledge"]["depot"] is None
    assert not case.s["reasons"]
    with pytest.raises(Refused):
        Case().desk("depot", at_depot="Leeds")


def test_an_answer_can_say_which_depot_and_never_waits_for_it():
    ask = ("ask_colleague", {"title": "Find it", "details": "Please look."})
    for chosen, expected in (("Croydon", "Croydon"), ("", None), (None, None)):
        case = Case(knowledge=depot(name=None))
        case.does(ask, ("stay_quiet", {"reason": "Waiting."}))
        case.desk("claim")
        done = {"depot": "Croydon depot", "summary": "On the van", "verified": True}
        case.desk("complete", **done, at_depot=chosen)
        assert case.s["knowledge"]["depot"] == expected


def test_a_customer_never_sees_the_depots_facts():
    case = Case(knowledge=depot(approved(1, "SENTINEL")))
    assert "SENTINEL" in json.dumps(events.view(case.s, 1, True))
    assert "SENTINEL" not in json.dumps(events.view(case.s, 1, False))
    assert "OP-SOURCE" not in json.dumps(events.view(case.s, 1, True))


def test_the_turn_records_which_facts_he_was_given():
    def run(known) -> dict:
        case = Case(knowledge=known)
        case.says("Where is it?")
        plan = [{"name": "reply", "args": {"so_far": "-", "body": "Hello."}}]
        settings = AgentSettings(model_provider="scripted")
        turn = otto.run_turn(projection(case.s), settings=settings, model=ScriptedChat(plan=plan))
        return asyncio.run(turn)["trace"]

    assert run(depot(approved(3, ROUTES)))["knowledge"] == {"given": [3], "left_out": []}
    assert run({"unavailable": "Timeout"})["knowledge"] == {"unavailable": "Timeout"}
    assert "knowledge" not in run(None)


# What people do


def test_a_person_approves_before_it_is_in_use():
    desk = Desk()
    number = desk.write(reference="OP-1", answer=2)
    (fact,) = desk.facts
    assert (fact["state"], fact["check_at"], fact["approved_by"]) == ("draft", None, None)
    # It was true when the depot said it, which is not when somebody wrote it down.
    assert fact["first_seen"] == fact["confirmed"] == "2026-12-20T19:00:00+00:00"
    desk.approve(number, name="Terri")
    assert (fact["state"], fact["written_by"], fact["approved_by"]) == (
        "approved",
        "Robin",
        "Terri",
    )


def test_an_edit_is_a_new_wording_and_the_old_one_stays_until_it_is_approved():
    desk = Desk()
    first = desk.write(reference="OP-1", answer=2)
    desk.approve(first)
    second = desk.press("edit", LATER, number=first, fact="It is 06:00 now.", source="Croydon")
    assert desk.states() == ["approved", "draft"] and desk.facts[0]["fact"] == ROUTES
    # The answer that said 07:30 is no evidence for 06:00.
    assert second["first_seen"] == second["confirmed"] == LATER and second["answer"] is None
    better = desk.press("edit", LATER, number=second["number"], fact="06:00.", source="Croydon")
    assert better["replaces"] == first and desk.states() == ["approved", "replaced", "draft"]
    second = better
    desk.approve(second["number"], now=LATER)
    assert desk.states() == ["replaced", "replaced", "approved"]
    assert desk.facts[0]["fact"] == ROUTES


def test_a_decision_about_an_out_of_date_wording_is_refused():
    desk = Desk()
    first = desk.write()
    second = desk.press("edit", number=first, fact="Better words.", source="Croydon")["number"]
    with pytest.raises(Refused, match="has changed"):
        desk.approve(first)
    desk.approve(second)
    # Two people edit the approved one. Whoever is approved second was working from old words.
    a, b = (
        desk.press("edit", number=second, fact=f"Version {v}.", source="Croydon")["number"]
        for v in "ab"
    )
    desk.approve(a)
    with pytest.raises(Refused, match="has changed"):
        desk.approve(b)
    for operation in ("withdraw", "confirm", "edit", "reject"):
        with pytest.raises(Refused, match="has changed"):
            desk.press(operation, number=second, fact="x", source="y", check_at=CHECK)
    assert desk.press("reject", number=b)["state"] == "rejected"


def test_a_replacement_can_still_be_approved_after_the_old_one_is_withdrawn():
    desk = Desk()
    desk.approve(desk.write())
    new = desk.press("edit", number=1, fact="It is 06:00 now.", source="Croydon")["number"]
    desk.press("withdraw", number=1)
    desk.approve(new)
    assert desk.states() == ["withdrawn", "approved"]
    with pytest.raises(Refused):
        desk.press("confirm", number=1, check_at=CHECK)


def test_confirming_moves_the_dates_and_not_the_words():
    desk = Desk()
    desk.approve(desk.write())
    desk.press("confirm", LATER, number=1, check_at="2027-02-01T09:00")
    fact = desk.facts[0]
    assert (fact["confirmed"], fact["first_seen"], fact["fact"]) == (LATER, NOW, ROUTES)
    assert fact["check_at"] == "2027-02-01T09:00:00+00:00"


@pytest.mark.parametrize("check", ["2026-12-21T15:00", "2027-06-01T09:00", "soon"])
def test_it_needs_a_date_to_check_it_again(check):
    desk = Desk()
    desk.write()
    with pytest.raises(Refused):
        desk.press("approve", number=1, check_at=check)
    assert desk.states() == ["draft"]


@pytest.mark.parametrize(
    "words",
    ["Jo is at home at five.", "bloggs lives there.", "OP-1 went out late.", "Kit Hall rang."],
)
def test_customers_and_their_parcels_are_kept_out(words):
    desk = Desk()
    with pytest.raises(Refused, match="Leave customers"):
        desk.write(words, reference="OP-1", answer=2)
    with pytest.raises(Refused, match="Leave customers"):
        desk.write(reference="OP-1", answer=2, source=words)
    assert not desk.facts
    # Part of a stranger's name is an ordinary word.
    desk.write("The hall is closed on Sundays.", reference="OP-1", answer=2)


def test_the_answer_behind_it_must_exist_and_still_stand():
    desk = Desk()
    for reference, answer in (("OP-1", 1), ("OP-1", 9), ("OP-2", 1), ("OP-9", 1), (None, 1)):
        with pytest.raises(Refused, match="corrected"):
            desk.write(reference=reference, answer=answer)
    for blank in ({"fact": " "}, {"fact": "x" * 301}, {"source": ""}):
        with pytest.raises(Refused, match="Say what is true"):
            desk.write(**blank)
