"""What Otto knows about a customer: who it reaches, how it ends, and what it can't do."""

import asyncio
import json

import pytest
from cases import Case, follow_up, next_parcel, nothing_known
from otterpost.agent import otto
from otterpost.agent.models import AgentSettings, ScriptedChat
from otterpost.domain import events
from otterpost.domain.case import (
    MEMORY,
    REMEMBERED,
    Refused,
    brief,
    execute,
    known,
    projection,
    replay,
)

QUIET = ("stay_quiet", {"reason": "Nothing to add."})


def told(note: str = "Works nights.", **more) -> tuple[Case, int]:
    case = Case(nothing_known())
    message = case.says("I work nights")
    case.does(("remember_customer", {"note": note, "message": message, **more}), QUIET)
    return case, message


def seen(case: Case) -> list[dict]:
    return brief(projection(case.s))["known_about_this_customer"]


def test_it_is_there_on_their_next_parcel_with_where_it_came_from():
    case, message = told()
    assert seen(case)[0]["from"] == f"message {message} on this parcel"
    (item,) = seen(next_parcel(case, clock_at="2026-12-23T16:00:00+00:00"))
    assert item == {
        "id": 1,
        "note": "Works nights.",
        "saved": "Mon 21 Dec 2026 16:00 (2 d ago)",
        "from": "their parcel OP-1",
    }


def test_switched_off_he_has_no_tool_and_no_sign_of_it():
    case = Case()
    message = case.says("I work nights")
    assert "known_about_this_customer" not in brief(projection(case.s))
    assert "memory" not in projection(case.s) and "known" not in events.view(case.s, 1, True)
    assert not MEMORY & {t.name for t in otto.tools_for(otto.Turn(case.s))}
    for name in MEMORY:
        with pytest.raises(Refused, match="no tool called"):
            execute(case.s, name, {"note": "Works nights.", "message": message})
    for press in (events.customer_command, lambda s, b: events.staff_command(s, b, "r", "Robin")):
        with pytest.raises(Refused):
            press(case.s, {"operation": "forget", "id": 1})


def test_it_must_come_from_this_customer_on_this_parcel():
    case, _ = told()
    other = next_parcel(case)
    with pytest.raises(Refused, match="not from this customer"):
        execute(other.s, "remember_customer", {"note": "Works nights.", "message": 1})
    other.says("Hello")
    other.does(("reply", {"so_far": "-", "body": "Hello."}))
    own = other.s["history"][-1]["id"]
    with pytest.raises(Refused, match="not from this customer"):
        execute(other.s, "remember_customer", {"note": "Says hello.", "message": own})


def test_a_correction_replaces_only_what_it_names_and_numbers_are_never_reused():
    case, message = told()
    second = case.says("I've stopped nights")
    case.does(
        ("remember", {"note": "Asked about today", "message": message}),
        ("remember_customer", {"note": "Works days.", "message": second, "replaces": 1}),
        QUIET,
    )
    assert [i["note"] for i in seen(case)] == ["Works days."]
    assert [n["note"] for n in brief(projection(case.s))["notes"]] == ["Asked about today"]
    with pytest.raises(Refused, match="has the id 1"):
        execute(case.s, "remember_customer", {"note": "Nights.", "message": second, "replaces": 1})
    events.customer_command(case.s, {"operation": "forget", "id": 2})
    later = next_parcel(case)
    third = later.says("I work mornings")
    later.does(("remember_customer", {"note": "Works mornings.", "message": third}), QUIET)
    assert [i["id"] for i in known(later.s)] == [3]


@pytest.mark.parametrize("who", ["customer", "dispatch", "otto"])
def test_removed_means_gone_everywhere_and_not_saved_back(who):
    case, message = told()
    case.s["memory"]["items"][0]["note"] = "SENTINEL works nights"
    if who == "customer":
        events.customer_command(case.s, {"operation": "forget", "id": 1})
    elif who == "dispatch":
        case.desk("forget", id=1)
    else:
        asked = case.says("Forget about the nights please")
        case.does(("forget_about_customer", {"item": 1, "message": asked}), QUIET)
    ended = case.s["memory"]["items"][0]["state"]
    assert ended == ("withdrawn" if who == "dispatch" else "deleted")
    shown = json.dumps(
        [projection(case.s), brief(projection(case.s)), events.view(case.s, 1, True)]
    )
    assert "SENTINEL" not in shown
    assert "SENTINEL" not in json.dumps(case.s["history"])
    with pytest.raises(Refused, match="removed by the customer or Dispatch"):
        execute(case.s, "remember_customer", {"note": "Works nights.", "message": message})
    again = case.says("Actually do remember I work nights")
    case.does(("remember_customer", {"note": "Works nights.", "message": again}), QUIET)
    assert len(seen(case)) == 1


@pytest.mark.parametrize("who", ["customer", "dispatch", "otto"])
def test_he_is_told_when_dispatch_took_something_away_and_never_what(who):
    case, _ = told("SENTINEL I work nights")
    if who == "customer":
        events.customer_command(case.s, {"operation": "forget", "id": 1})
    elif who == "dispatch":
        case.desk("forget", id=1)
    else:
        asked = case.says("Forget that please")
        case.does(("forget_about_customer", {"item": 1, "message": asked}), QUIET)
    line = brief(projection(case.s)).get("withdrawn_by_dispatch")
    if who == "dispatch":
        assert line and line.startswith("Dispatch removed something known about this customer at")
        assert "SENTINEL" not in line and "nights" not in line
        assert not case.s["reasons"], "It isn't a reason to write to the customer"
    else:
        assert line is None


def test_a_message_can_be_saved_from_again_only_on_another_parcel_or_after_a_correction():
    case, message = told()
    case.does(("remember_customer", {"note": "Nights.", "message": message, "replaces": 1}), QUIET)
    assert not case.s["memory"]["removed"]
    other = next_parcel(case)
    events.customer_command(other.s, {"operation": "forget", "id": 2})
    # Message ids belong to a parcel, so the same number here is a different message.
    assert not other.s["memory"]["removed"]


def test_unknown_or_already_removed_ids_are_refused():
    case, _ = told()
    for number in (99, "1", None):
        with pytest.raises(Refused, match="Nothing known about this customer"):
            events.customer_command(case.s, {"operation": "forget", "id": number})
    events.customer_command(case.s, {"operation": "forget", "id": 1})
    with pytest.raises(Refused, match="Nothing known about this customer"):
        events.customer_command(case.s, {"operation": "forget", "id": 1})


def test_otto_deletes_only_what_exists_and_only_when_this_customer_wrote():
    case, message = told()
    with pytest.raises(Refused, match="not from this customer"):
        execute(case.s, "forget_about_customer", {"item": 1, "message": 99})
    with pytest.raises(Refused, match="has the id 2"):
        execute(case.s, "forget_about_customer", {"item": 2, "message": message})
    assert len(known(case.s)) == 1


def test_it_gives_no_agreement_to_texts():
    case, _ = told("Happy to get texts about every parcel.")
    later = next_parcel(case)
    later.says("Hi")
    with pytest.raises(Refused, match="hasn't agreed to texts"):
        execute(later.s, "make_follow_up", follow_up(later, channel="sms"))
    with pytest.raises(Refused, match="agreed to texts"):
        execute(later.s, "reply", {"so_far": "-", "body": "Hello.", "channel": "sms"})


def test_only_so_much_is_kept_and_contacts_are_masked():
    case = Case(nothing_known())
    message = case.says("Lots about me")
    save = ("remember_customer", {"note": "Ring 07700 900123.", "message": message})
    case.does(*[save] * REMEMBERED, QUIET)
    assert "900123" not in json.dumps([projection(case.s)["memory"], seen(case)])
    with pytest.raises(Refused, match="Replace one instead"):
        execute(case.s, *save)
    execute(case.s, save[0], {**save[1], "replaces": 1})
    with pytest.raises(Refused, match="300"):
        execute(case.s, save[0], {**save[1], "note": "x" * 301})


def test_the_turn_says_what_he_was_given_and_saves_nothing_until_it_commits():
    case, _ = told()
    message = case.says("And use the side door")
    plan = [
        {
            "name": "remember_customer",
            "args": {"note": "Use the side door.", "message": message},
        },
        {"name": "reply", "args": {"so_far": "-", "body": "Thanks."}},
    ]
    turn = asyncio.run(
        otto.run_turn(
            projection(case.s),
            settings=AgentSettings(model_provider="scripted"),
            model=ScriptedChat(plan=plan),
        )
    )
    assert turn["trace"]["known_about_customer"] == [1] and len(known(case.s)) == 1
    replay(case.s, turn["calls"])
    assert [i["note"] for i in known(case.s)] == ["Works nights.", "Use the side door."]
