"""Readings, requests and ownership, with nothing decided on Otto's behalf."""

import pytest
from cases import Case, follow_up
from otterpost.domain import events
from otterpost.domain.case import Refused, active, open_request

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
