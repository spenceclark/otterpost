"""The guardrails listed in docs/otto.md. Each test protects an effect, never a form of words."""

import json

import pytest
from cases import Case, follow_up, nothing_known
from otterpost.domain import events
from otterpost.domain.case import (
    TOOLS,
    Refused,
    active,
    brief,
    execute,
    moment,
    open_request,
    projection,
    redact,
    replay,
)

REPLY = ("reply", {"so_far": "-", "body": "Hello."})


# Consent


def test_text_needs_a_message_from_this_customer_on_the_website():
    case = Case()
    message = case.says("whatever they wrote, the code does not read it")
    terms = follow_up(case, channel="sms")
    with pytest.raises(Refused, match="hasn't agreed"):
        execute(case.s, "make_follow_up", terms)
    with pytest.raises(Refused, match="not from this customer"):
        execute(case.s, "make_follow_up", {**terms, "agreed_in_message": 99})
    case.does(("make_follow_up", {**terms, "agreed_in_message": message}), REPLY)
    assert case.s["texts"]["message"] == message


def test_a_text_message_cannot_enrol_a_phone():
    case = Case()
    message = case.says("yes", sms=True)
    with pytest.raises(Refused, match="website"):
        execute(
            case.s,
            "make_follow_up",
            {**follow_up(case, channel="sms"), "agreed_in_message": message},
        )
    with pytest.raises(Refused, match="agreed to texts"):
        execute(case.s, "reply", {"so_far": "-", "body": "Hi", "channel": "sms"})


def test_a_garbled_reply_is_not_sent_and_keeps_no_promise():
    case = Case()
    case.says("keep me posted")
    case.does(("make_follow_up", follow_up(case)), REPLY)
    before = len(case.s["history"])
    with pytest.raises(Refused, match="Write the message itself"):
        execute(case.s, "reply", {"so_far": "-", "body": "text", "keeps_follow_ups": [1]})
    assert len(case.s["history"]) == before
    assert active(case.s, "follow_ups")


def test_own_reply_never_counts_as_customer_agreement():
    case = Case()
    case.says("hi")
    case.does(REPLY)
    with pytest.raises(Refused, match="not from this customer"):
        execute(
            case.s,
            "make_follow_up",
            {
                **follow_up(case, channel="sms"),
                "agreed_in_message": case.s["history"][-1]["id"],
            },
        )


def test_stop_ends_texts_and_older_messages_cannot_restart_them():
    case = Case()
    message = case.says("text me")
    agreed = {**follow_up(case, channel="sms"), "agreed_in_message": message}
    case.does(("make_follow_up", agreed), REPLY)
    case.read(sms_opted_out=True)
    assert not case.s["texts"]
    assert "stopped" in case.kinds()
    with pytest.raises(Refused):
        execute(case.s, "reply", {"so_far": "-", "body": "Hi", "channel": "sms"})
    case.read(sms_opted_out=False)
    with pytest.raises(Refused, match="stopped after that message"):
        execute(case.s, "make_follow_up", agreed)


def test_offer_is_not_a_promise_until_accepted():
    case = Case()
    case.says("hi")
    case.does(("offer_follow_up", follow_up(case, channel="sms")), REPLY)
    assert not active(case.s, "follow_ups") and not case.s["texts"]
    events.customer_command(case.s, {"operation": "accept", "id": 1})
    (promise,) = active(case.s, "follow_ups")
    assert case.s["texts"]["basis"] == "button"
    assert promise["contact_by"].startswith("2026-12-21T17:30")


def test_he_is_told_when_an_offer_is_replaced():
    case = Case()
    case.says("Let me know before five.")
    case.does(("offer_follow_up", follow_up(case)), ("make_follow_up", follow_up(case)), REPLY)
    s = case.s
    assert len(active(s, "offers")) == 1
    case.says("Anything else?")
    made = execute(s, "make_follow_up", follow_up(case))
    assert "offer 1" in made["no_longer_offered"] and not active(s, "offers")
    execute(s, "offer_follow_up", follow_up(case))
    again = execute(s, "offer_follow_up", follow_up(case))
    assert "offer 2" in again["no_longer_offered"] and len(active(s, "offers")) == 1


def test_offer_needs_a_later_message_and_expires():
    case = Case()
    message = case.says("hi")
    execute(case.s, "offer_follow_up", follow_up(case))
    with pytest.raises(Refused, match="before the offer"):
        execute(case.s, "accept_offer", {"offer": 1, "message": message})
    case.does(REPLY)
    case.clock("17:00")
    late = case.says("go on then")
    with pytest.raises(Refused, match="no open offer"):
        execute(case.s, "accept_offer", {"offer": 1, "message": late})


# Promises


@pytest.mark.parametrize(
    ("check", "by", "reason"),
    [
        ("15:00", "17:00", "later than now"),
        ("17:00", "16:30", "earlier than check_at"),
    ],
)
def test_promise_times_must_be_possible(check, by, reason):
    case = Case()
    with pytest.raises(Refused, match=reason):
        execute(case.s, "make_follow_up", follow_up(case, check, by))


def test_deadline_wakes_otto_and_cannot_pass_in_silence():
    case = Case()
    case.does(("make_follow_up", follow_up(case)), REPLY)
    case.clock("16:59")
    assert not case.s["reasons"]
    case.clock("17:00")
    assert case.kinds() == {"due"}
    execute(json.loads(json.dumps(case.s)), "stay_quiet", {"reason": "There is still time"})
    case.clock("17:30")
    with pytest.raises(Refused, match="due to the customer"):
        execute(case.s, "stay_quiet", {"reason": "Busy"})
    case.does(("reply", {"so_far": "-", "body": "Still on its way.", "keeps_follow_ups": [1]}))
    assert case.s["follow_ups"][0]["state"] == "kept"


def test_promise_cannot_be_kept_by_the_message_that_makes_it_or_on_another_channel():
    case = Case()
    message = case.says("text me")
    execute(
        case.s,
        "make_follow_up",
        {**follow_up(case, channel="sms"), "agreed_in_message": message},
    )
    with pytest.raises(Refused, match="is new"):
        execute(
            case.s,
            "reply",
            {"so_far": "-", "body": "Hi", "channel": "sms", "keeps_follow_ups": [1]},
        )
    case.does(REPLY)
    case.clock("17:00")
    case.s["turn"] += 1
    with pytest.raises(Refused, match="promised by sms"):
        execute(
            case.s,
            "reply",
            {"so_far": "-", "body": "Hi", "channel": "web", "keeps_follow_ups": [1]},
        )


@pytest.mark.parametrize("standby", [None, "It's still out. I'll have someone ring the depot."])
def test_missed_deadline_reaches_the_customer_and_dispatch_without_otto(standby):
    case = Case()
    case.does(("make_follow_up", follow_up(case, standby_message=standby)), REPLY)
    case.clock("17:29", stuck=True)
    assert len(case.sent()) == 1
    case.clock("17:30", stuck=True)
    case.clock("17:45", stuck=True)
    last = case.sent()[1:]
    assert len(last) == 1
    if standby:
        assert last[0]["body"] == standby and last[0]["source"] == "Otto"
    else:
        assert last[0]["body"].startswith("Automatic message") and last[0]["source"] != "Otto"
    assert active(case.s, "requests")[0]["urgent"]


def test_failed_otto_is_replaced_by_a_person_and_a_labelled_notice():
    case = Case()
    case.says("Are you there?")
    events.give_up(case.s)
    (notice,) = case.sent()
    assert notice["source"] == "OtterPost" and "Automatic message" in notice["body"]
    assert active(case.s, "requests") and case.s["risk"] and not case.s["reasons"]


def test_customer_is_told_when_a_promise_is_dropped():
    case = Case()
    case.does(("make_follow_up", follow_up(case)), REPLY)
    execute(case.s, "cancel_follow_up", {"follow_up": 1, "reason": "Not needed"})
    with pytest.raises(Refused, match="Tell them"):
        execute(case.s, "stay_quiet", {"reason": "done"})


def test_customer_can_change_and_cancel():
    case = Case()
    case.does(("make_follow_up", follow_up(case)), REPLY)
    events.customer_command(case.s, {"operation": "edit", "id": 1, "check_at": case.at("19:00")})
    (moved,) = active(case.s, "follow_ups")
    assert "T19:30" in moved["contact_by"]
    events.customer_command(case.s, {"operation": "cancel", "id": moved["id"]})
    assert not active(case.s, "follow_ups")


# Ownership


def test_takeover_refuses_every_write_and_drops_unsent_work():
    case = Case(nothing_known())
    case.says("hi")
    case.does(("offer_follow_up", follow_up(case)), REPLY)
    case.owner = "operator"
    case.read()
    assert not active(case.s, "offers") and not case.s["reasons"]
    for name in TOOLS:
        with pytest.raises(Refused, match="Dispatch has taken over"):
            execute(case.s, name, {})
    case.says("anyone?")
    assert not case.s["reasons"]
    case.owner = "otto"
    case.read()
    assert case.kinds() == {"handback"}


def test_promise_survives_takeover_and_shows_as_a_risk():
    case = Case()
    case.does(("make_follow_up", follow_up(case)), REPLY)
    case.owner = "operator"
    case.read()
    case.clock("17:30")
    assert len(case.sent()) == 1 and "Dispatch owns" in case.s["risk"]
    case.desk("message", channel="web", body="It's delayed, sorry.", keeps=[1])
    assert not case.s["risk"] and case.s["follow_ups"][0]["state"] == "kept"


# Replay


def test_replay_needs_exactly_one_ending():
    case = Case()
    for calls in ([], [("remember", {"note": "x", "message": 1})], [REPLY, REPLY]):
        with pytest.raises(Refused):
            replay(json.loads(json.dumps(case.s)), [{"name": n, "args": a} for n, a in calls])
    case.does(REPLY)


def test_worker_copy_and_live_document_agree():
    """What Otto was told would happen is what the portal commits."""
    case = Case()
    message = case.says("Could you text me at five?")
    calls = [
        (
            "make_follow_up",
            {**follow_up(case, channel="sms"), "agreed_in_message": message},
        ),
        ("remember", {"note": "Out until five", "message": message}),
        ("ask_colleague", {"title": "Where is it?", "details": "Please ring the depot."}),
        REPLY,
    ]
    copy = projection(json.loads(json.dumps(case.s)))
    copy["turn"] += 1
    for name, args in calls:
        execute(copy, name, args)
    case.does(*calls)
    for key in ("follow_ups", "notes", "texts"):
        assert copy[key] == case.s[key]


def test_customer_can_end_texts_in_their_own_words():
    case = Case()
    first = case.says("Please text me by seven")
    case.does(("make_follow_up", follow_up(case, channel="sms", agreed_in_message=first)), REPLY)
    later = case.says("I'd rather not have texts")
    with pytest.raises(Refused, match="still goes by text"):
        execute(projection(case.s), "end_texts", {"message": later})
    case.does(
        ("cancel_follow_up", {"follow_up": 1, "reason": "They asked"}),
        ("end_texts", {"message": later}),
        REPLY,
    )
    assert not case.s["texts"]
    with pytest.raises(Refused, match="stopped after"):
        execute(
            projection(case.s),
            "make_follow_up",
            follow_up(case, channel="sms", agreed_in_message=first),
        )


def test_times_are_read_as_the_case_shows_them():
    assert moment("Mon 21 Dec 2026 17:30") == moment("2026-12-21T17:30")
    with pytest.raises(Refused, match="YYYY"):
        moment("half five")


def test_second_access_check_says_nothing_was_passed_on():
    case = Case(scan_status="attempt_failed")
    case.facts["can_assist"] = True
    case.read()
    case.does(("request_access_check", {"reason": "Gate"}), REPLY)
    with pytest.raises(Refused, match="already under way"):
        execute(case.s, "request_access_check", {"reason": "New keypad"})


# Bookings and money


def test_paid_slot_needs_approval_and_booking_needs_a_slot():
    case = Case(scan_status="attempt_failed")
    with pytest.raises(Refused, match="not available"):
        execute(case.s, "book_redelivery", {"slot": "standard-am"})
    with pytest.raises(Refused, match="No access check"):
        execute(case.s, "request_access_check", {"reason": "Gate"})
    case.facts.update(slots=["standard-am"], finding="Use the west gate")
    case.read()
    assert "redelivery" in case.kinds()
    with pytest.raises(Refused, match="approval"):
        execute(case.s, "book_redelivery", {"slot": "premium-am"})
    case.does(("book_redelivery", {"slot": "standard-am"}), REPLY)
    assert [e["state"] for e in case.s["effects"]] == ["pending"]
    with pytest.raises(Refused, match="still being sent"):
        execute(case.s, "propose_paid_redelivery", {"reason": "They asked"})


# Privacy


def test_private_answers_and_notes_stay_with_staff():
    case = Case()
    case.says("Where is it?")
    case.does(("ask_colleague", {"title": "Find it", "details": "Please look."}), REPLY)
    case.desk("claim")
    case.desk(
        "complete",
        depot="Bromley depot",
        summary="It is on the van.",
        private="SENTINEL driver off sick",
        verified=True,
    )
    assert case.kinds() == {"answer"}
    seen = json.dumps(
        [projection(case.s), brief(projection(case.s)), events.view(case.s, 1, False)]
    )
    assert "on the van" in seen and "SENTINEL" not in seen
    assert "SENTINEL" in json.dumps(events.view(case.s, 1, True))


def test_customer_view_hides_dispatch_work():
    case = Case()
    message = case.says("Where is it?")
    case.does(
        ("remember", {"note": "SENTINEL note", "message": message}),
        ("ask_colleague", {"title": "SENTINEL title", "details": "SENTINEL details"}),
        ("set_reminder", {"at": case.at("17:00"), "note": "SENTINEL reminder"}),
        REPLY,
    )
    assert "SENTINEL" not in json.dumps(events.view(case.s, 1, False))


def test_customer_and_otto_see_the_same_request_status():
    case = Case()

    def seen() -> str | None:
        shown = events.view(case.s, 1, False)["asked"]
        r = brief(projection(case.s))["request_to_dispatch"]
        assert shown == (r and r.get("customer_sees"))
        return shown

    case.says("Where is it?")
    assert seen() is None
    case.does(("ask_colleague", {"title": "Find it", "details": "Please ask."}), REPLY)
    assert "waiting" in str(seen())
    case.desk("claim")
    assert "working on it" in str(seen())
    case.desk("no_answer")
    assert "no answer yet" in str(seen())
    case.desk("complete", depot="Depot", summary="On the van.", verified=True)
    assert seen() is None


def test_a_request_dispatch_opens_for_itself_is_not_shown_to_the_customer():
    case = Case()
    case.desk("request", title="Internal", details="Check the scanner.")
    assert open_request(case.s) and events.view(case.s, 1, False)["asked"] is None


def test_contact_details_are_masked():
    text = redact("Ring +44 (0)7700 900123 or me@example.com about parcel OP-1047 at 17:30")
    assert "900123" not in text and "example.com" not in text
    assert "OP-1047" in text and "17:30" in text


# After delivery


def test_conversation_continues_after_delivery():
    case = Case()
    case.says("hi")
    case.does(("make_follow_up", follow_up(case, only_if_undelivered=True)), REPLY)
    case.read(delivered_at=case.parcel["clock_at"], scan_status="delivered")
    assert case.s["follow_ups"][0]["state"] == "not needed"
    case.does(("stay_quiet", {"reason": "Nothing to add"}))
    events.receive(case.s, "It isn't here!")
    assert case.kinds() == {"customer"}
    case.does(
        ("ask_colleague", {"title": "Not received", "details": "Check the photo."}),
        ("make_follow_up", follow_up(case)),
        ("reply", {"so_far": "-", "body": "I'm sorry. I've asked Dispatch to look."}),
    )
    assert active(case.s, "requests") and active(case.s, "follow_ups")


def test_otto_sees_the_promises_that_are_over_and_how_each_ended():
    case = Case()
    case.says("Only message me if it hasn't come. And check in tomorrow whatever happens.")
    case.does(
        ("make_follow_up", follow_up(case, only_if_undelivered=True)),
        ("make_follow_up", follow_up(case)),
        REPLY,
    )
    assert brief(projection(case.s))["follow_ups_ended"] == []
    events.customer_command(case.s, {"operation": "cancel", "id": 2})
    case.read(delivered_at=case.parcel["clock_at"], scan_status="delivered")
    unneeded, cancelled = brief(projection(case.s))["follow_ups_ended"]
    assert "only if undelivered" in unneeded["terms_the_customer_saw"]
    assert "courier recorded delivery first" in unneeded["how"]
    assert cancelled["how"] == "cancelled by the customer"


# Time


def test_times_are_london_and_unambiguous():
    assert moment("2026-07-01T12:00") == "2026-07-01T11:00:00+00:00"
    for bad in ("2026-10-25T01:30", "2026-03-29T01:30", "soon", "2026-13-01T10:00"):
        with pytest.raises(Refused):
            moment(bad)
