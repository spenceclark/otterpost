"""Readings, requests and ownership, with nothing decided on Otto's behalf."""

import json
from datetime import timedelta

import pytest
from cases import Case, approved, depot, follow_up
from otterpost.agent import otto
from otterpost.domain import events
from otterpost.domain.case import Refused, active, brief, dt, execute, open_request, projection

REPLY = ("reply", {"so_far": "-", "body": "Hello."})


def test_older_reading_is_ignored():
    case = Case(control_version=5)
    assert not case.read(control_version=4, scan_status="attempt_failed")
    assert case.s["scan_status"] == "out_for_delivery"


def test_timeline_is_read_once_and_only_new_messages_wake_him():
    case = Case()
    case.says("one")
    assert len(case.s["reasons"]) == 1
    case.does(REPLY)
    case.read()
    assert not case.s["reasons"]


def test_enrolling_an_old_conversation_picks_up_only_an_unanswered_message():
    row = {"sequence": 1, "source": "Jo Bloggs", "body": "hi", "occurred_at": Case().s["now"]}
    answered = {**row, "sequence": 2, "source": "Robin Lee", "body": "Hello"}
    assert Case(timeline=[row]).kinds() == {"customer"}
    assert not Case(timeline=[row, answered]).s["reasons"]


def test_staff_only_rows_never_enter_the_document():
    case = Case(
        timeline=[
            {
                "sequence": 1,
                "source": "Robin Lee",
                "body": "SENTINEL",
                "occurred_at": "2026-12-21T15:00:00+00:00",
                "audience": "dispatch",
            }
        ]
    )
    assert "SENTINEL" not in str(case.s)


def test_scan_and_estimate_changes_wake_him_once():
    case = Case()
    case.read(scan_status="attempt_failed")
    case.read(eta="2026-12-21T19:00:00+00:00")
    assert len(case.s["reasons"]) == 2
    case.read()
    assert len(case.s["reasons"]) == 2


def test_delivery_is_silent_when_nobody_was_talking():
    case = Case()
    case.read(delivered_at=case.s["now"])
    assert not case.s["reasons"]
    chatty = Case()
    chatty.says("hi")
    chatty.does(REPLY)
    chatty.read(delivered_at=chatty.s["now"])
    assert chatty.kinds() == {"scan"}


def test_request_is_claimed_answered_and_corrected():
    case = Case()
    case.does(("ask_colleague", {"title": "Find it", "details": "Please look."}), REPLY)
    done = {"depot": "Bromley", "summary": "On the van", "verified": True}
    with pytest.raises(Refused, match="Claim"):
        case.desk("complete", **done)
    case.desk("claim")
    with pytest.raises(Refused, match="Already claimed"):
        case.desk("claim", actor="terri")
    with pytest.raises(Refused, match="Give a reason"):
        case.desk("reassign", actor="terri", reason=" ")
    case.desk("reassign", actor="terri", reason="Shift change")
    with pytest.raises(Refused, match="Confirm it"):
        case.desk("complete", actor="terri", **{**done, "verified": False})
    case.desk("complete", actor="terri", **done)
    assert not open_request(case.s)
    case.does(REPLY)
    case.desk("correct", actor="terri", id=1, **{**done, "summary": "Back at the depot"})
    assert [a["state"] for a in case.s["answers"]] == ["corrected", "active"]
    assert case.kinds() == {"answer"}


def test_stale_request_revision_is_refused():
    case = Case()
    case.does(("ask_colleague", {"title": "Find it", "details": "Please look."}), REPLY)
    old = open_request(case.s)
    assert old
    revision = old["revision"]
    case.does(("ask_colleague", {"title": "More", "details": "Also the gate."}), REPLY)
    with pytest.raises(Refused, match="request changed"):
        case.desk("claim", request_revision=revision)


def test_unanswered_request_escalates_then_wakes_him():
    case = Case()
    case.does(("ask_colleague", {"title": "Find it", "details": "Please look."}), REPLY)
    case.clock("16:20")
    r = open_request(case.s)
    assert r and r["escalated"] and not case.s["reasons"]
    case.clock("16:30")
    assert case.kinds() == {"request"}


def test_request_is_due_before_the_promise_that_depends_on_it():
    case = Case()
    case.does(
        ("ask_colleague", {"title": "Find it", "details": "Please look."}),
        ("make_follow_up", follow_up(case, "16:10", "16:15")),
        REPLY,
    )
    r = open_request(case.s)
    assert r and r["due"].startswith("2026-12-21T16:15")


LATER = {"title": "Which van?", "details": "Please ask once loading is done.", "urgent": True}


def test_nobody_is_late_before_an_answer_is_possible():
    case = Case()
    case.does(
        ("ask_colleague", {**LATER, "answer_from": case.at("07:00", 22)}),
        ("make_follow_up", follow_up(case, "18:00", "18:30")),
        REPLY,
    )
    r = open_request(case.s)
    assert r and r["due"].startswith("2026-12-22T07:10"), "an earlier promise can't make it sooner"
    case.clock("17:00")
    assert not r.get("escalated") and not case.s["reasons"]
    case.clock("07:10", 22)
    assert "request" in case.kinds()


def test_adding_to_a_request_keeps_its_time_and_he_can_correct_it():
    case = Case()
    case.does(("ask_colleague", LATER), REPLY)
    case.clock("16:10")
    r = open_request(case.s)
    assert r and r["escalated"] and r["overdue"]
    case.does(("ask_colleague", {**LATER, "answer_from": case.at("07:00", 22)}), REPLY)
    assert r["due"].startswith("2026-12-22T07:10") and not r.get("overdue")
    case.does(("ask_colleague", {**LATER, "urgent": False}), REPLY)
    assert r["due"].startswith("2026-12-22T07:10")
    shown = brief(case.s)["request_to_dispatch"]
    assert shown["answer_possible_from"] == "Tue 22 Dec 2026 07:00"
    case.clock("07:10", 22)
    assert "request" in case.kinds()


def test_adding_something_urgent_does_not_wait_for_an_earlier_question():
    case = Case()
    case.does(("ask_colleague", {**LATER, "answer_from": case.at("07:00", 22)}), REPLY)
    r = open_request(case.s)
    assert r
    case.does(("ask_colleague", LATER), REPLY)
    assert r["due"].startswith("2026-12-21T16:10") and r["answer_from"] is None
    case.clock("16:05")
    case.does(("ask_colleague", LATER), REPLY)
    assert r["due"].startswith("2026-12-21T16:10"), "adding more can't buy Dispatch time"


def test_asking_for_a_person_does_not_wait_for_a_later_answer():
    case = Case()
    later = ("ask_colleague", {**LATER, "answer_from": case.at("07:00", 22)})
    case.does(later, REPLY)
    r = open_request(case.s)
    assert r
    case.does(("hand_over", {"reason": "They want a person."}), REPLY)
    assert r["due"].startswith("2026-12-21T16:10") and r["answer_from"] is None
    case.does(later, REPLY)
    assert r["due"].startswith("2026-12-21T16:10"), "a deadline already set stands"


def held(**fact) -> Case:
    """Otto has put a request off until tomorrow, and had been told something about the depot."""
    known = depot(approved(1, "Croydon sets its delivery routes at 07:30.", **fact))
    case = Case(knowledge=known)
    case.does(("ask_colleague", {**LATER, "answer_from": case.at("07:00", 22)}), REPLY)
    return case


def request(case: Case) -> dict:
    shown = events.view(case.s, 1, True)["request"]
    assert shown
    return shown


def test_dispatch_is_asked_about_a_wait_that_may_rest_on_a_fact():
    case = held()
    shown = request(case)
    assert shown["check_wait"] and shown["hold"]["told"][0]["number"] == 1
    # Without a fact there is nothing to doubt, and without a wait there is nothing to ask.
    without = Case(knowledge=depot())
    without.does(("ask_colleague", {**LATER, "answer_from": case.at("07:00", 22)}), REPLY)
    assert not request(without)["check_wait"]
    at_once = Case(knowledge=depot(approved(1, "Croydon sets its delivery routes at 07:30.")))
    at_once.does(("ask_colleague", LATER), REPLY)
    assert not request(at_once)["check_wait"]
    # It is between the desk and the facts. Otto isn't told that he is being checked.
    assert "hold" not in json.dumps([projection(case.s)["requests"], brief(case.s)])


def test_agreeing_to_the_wait_changes_no_time():
    case = held()
    due = request(case)["due"]
    case.desk("wait")
    shown = request(case)
    assert (shown["check_wait"], shown["due"]) == (False, due)
    assert shown["hold"]["by"] == "Robin" and not case.s["reasons"]
    with pytest.raises(Refused, match="any more"):
        case.desk("answer_now")


def test_dispatch_can_say_that_it_need_not_wait_and_he_cannot_put_it_off_again():
    case = held()
    case.desk("answer_now")
    r = open_request(case.s)
    assert r and r["due"].startswith("2026-12-21T16:10") and r["answer_from"] is None
    assert not request(case)["check_wait"] and not case.s["reasons"]
    told = brief(projection(case.s))["request_to_dispatch"]
    assert "answer_possible_from" not in told
    # He learns that the wait is off and when, not why. Nobody has said that a fact is wrong.
    assert told["wait_called_off"].startswith(
        "You asked for this to wait until Tue 22 Dec 2026 07:00."
    )
    assert (
        "At Mon 21 Dec 2026 16:00 Dispatch said it doesn't have to wait" in told["wait_called_off"]
    )
    case.does(("ask_colleague", {**LATER, "answer_from": case.at("07:00", 22)}), REPLY)
    assert r["due"].startswith("2026-12-21T16:10") and r["answer_from"] is None
    case.clock("16:10")
    assert "request" in case.kinds()


def test_he_hears_of_a_wait_only_when_it_is_called_off_and_only_on_that_request():
    case = held()
    assert "wait_called_off" not in brief(case.s)["request_to_dispatch"]
    case.desk("wait")
    assert "wait_called_off" not in brief(case.s)["request_to_dispatch"]
    case = held()
    case.desk("answer_now")
    case.desk("claim")
    case.desk("complete", depot="Croydon", summary="It's on a van tomorrow.", verified=True)
    case.does(("ask_colleague", LATER), REPLY)
    assert "wait_called_off" not in brief(case.s)["request_to_dispatch"]


def beside_the_facts(case: Case) -> dict:
    block = brief(projection(case.s)).get("about_the_depot", {})
    return {
        f["fact"][:7]: f.get("wait_called_off") for f in block.get("facts_approved_by_dispatch", [])
    }


def test_a_called_off_wait_is_shown_beside_what_he_had_been_told():
    case = held()
    assert beside_the_facts(case) == {"Croydon": None}
    case.desk("answer_now")
    said = beside_the_facts(case)["Croydon"]
    assert said.startswith(
        "You had been told this when you asked Dispatch to wait until Tue 22 Dec"
    )
    assert "At Mon 21 Dec 2026 16:00 they were shown it" in said
    assert "didn't say then whether this still holds" in said
    # A fact approved since had nothing to do with that wait.
    case.s["knowledge"]["facts"].append(approved(2, "Another fact."))
    assert beside_the_facts(case)["Another"] is None
    assert otto.advice(projection(case.s))["knowledge"]["wait_called_off"] == [1]
    # It outlasts the request, and goes when somebody confirms the fact again.
    case.desk("claim")
    case.desk("complete", depot="Croydon", summary="It's on a van tomorrow.", verified=True)
    assert beside_the_facts(case)["Croydon"] == said
    case.s["knowledge"]["facts"][0]["confirmed"] = "2026-12-21T16:01:00+00:00"
    assert beside_the_facts(case)["Croydon"] is None


def test_agreeing_to_a_wait_says_nothing_beside_the_fact():
    case = held()
    case.desk("wait")
    assert beside_the_facts(case) == {"Croydon": None}


def test_a_wait_called_off_before_the_facts_were_noted_still_reads():
    case = held()
    case.desk("answer_now")
    del case.s["requests"][0]["called_off"]["told"]
    assert beside_the_facts(case) == {"Croydon": None}
    assert "wait_called_off" in brief(projection(case.s))["request_to_dispatch"]


def test_a_new_time_is_a_new_wait_to_check():
    case = held()
    case.desk("wait")
    case.does(("ask_colleague", {**LATER, "answer_from": case.at("08:00", 22)}), REPLY)
    assert request(case)["check_wait"]
    case.clock("08:00", 22)
    assert not request(case)["check_wait"], "the wait is over"


def test_an_answer_cannot_be_put_off_for_ever():
    case = Case()
    with pytest.raises(Refused, match="14 days"):
        case.does(("ask_colleague", {**LATER, "answer_from": "2027-02-01T09:00"}), REPLY)


def test_message_after_delivery_reaches_dispatch_when_they_own_the_case():
    case = Case(delivered_at="2026-12-21T15:30:00+00:00", scan_status="delivered")
    case.owner = "operator"
    case.read()
    events.receive(case.s, "Still not here")
    assert not case.s["reasons"] and active(case.s, "requests")


def test_text_follow_up_is_blocked_not_lost_after_stop():
    case = Case()
    message = case.says("text me")
    case.does(
        ("make_follow_up", {**follow_up(case, channel="sms"), "agreed_in_message": message}),
        REPLY,
    )
    case.read(sms_opted_out=True)
    case.s["reasons"] = []
    case.clock("17:30", stuck=True)
    assert not case.texts() and "texts are off" in case.s["risk"]


# Logistics out of reach


LOST = dt("2026-12-26T09:00:00+00:00")  # Real time, which has nothing to do with the case's clock.


def lose(case: Case, minutes: float, stuck: bool = False) -> None:
    events.lose(case.s, case.parcel["clock_at"], LOST, LOST + timedelta(minutes=minutes))
    events.tick(case.s, stuck)


def test_time_and_deadlines_carry_on_without_logistics():
    case = Case()
    case.says("keep me posted")
    case.does(("make_follow_up", follow_up(case, "16:10", "16:20")), REPLY)
    lose(case, 0.5)
    assert case.s["now"].startswith("2026-12-21T16:00")
    lose(case, 9.9)
    assert not case.s["reasons"]
    lose(case, 10)
    assert case.kinds() == {"due"}
    lose(case, 20, stuck=True)
    assert "Automatic message" in case.sent()[-1]["body"]


def test_he_is_told_what_he_cannot_see_and_nothing_is_booked():
    case = Case(scan_status="attempt_failed")
    case.facts["can_assist"] = True
    case.says("bring it back tomorrow")
    lose(case, 1)
    view = brief(case.s)
    assert "out of reach since Mon 21 Dec 2026 16:00" in view["logistics_out_of_reach"]
    assert "Last read at" in view["parcel"]["warning"]
    lose(case, 20)
    assert events.view(case.s, 1, False)["checked_at"] == "2026-12-21T16:00:00+00:00"
    with pytest.raises(Refused, match="Logistics can't be reached"):
        execute(case.s, "request_access_check", {"reason": "Gate"})
    asked = execute(case.s, "ask_colleague", {"title": "Gate", "details": "Which one?"})
    assert "can't open it" in asked["progress"] and "dispatch_aims_to_answer_by" not in asked


def test_an_outage_alone_wakes_nobody():
    case = Case()
    lose(case, 30)
    case.read()
    assert not case.s["reasons"] and "unreachable" not in case.s
    assert "logistics_out_of_reach" not in brief(case.s)


def test_reconnecting_wakes_him_when_he_wrote_and_never_turns_time_back():
    case = Case()
    case.says("any news?")
    lose(case, 30)
    case.does(REPLY)
    # The demo clock stood still meanwhile. A new reading still counts, and time doesn't go back.
    assert case.read(scan_status="attempt_failed")
    assert case.kinds() == {"reconnected", "scan"}
    assert dt(case.s["now"]) == dt("2026-12-21T16:30:00+00:00")
    assert not case.read(clock_at="2026-12-21T15:59:00+00:00")


def test_reconnecting_to_a_case_a_person_holds_wakes_nobody():
    case = Case()
    case.says("any news?")
    lose(case, 1)
    case.does(REPLY)
    case.owner = "operator"
    case.read()
    assert not case.s["reasons"]
