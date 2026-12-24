"""Real texts: the phone's settings, Twilio's signatures, and what an outcome does to the case."""

import asyncio
from urllib.parse import urlencode

import httpx
import pytest
from cases import Case, follow_up
from otterpost.adapters.twilio import INBOUND, Phone, Rejected, present, segments
from otterpost.domain import events
from otterpost.domain.case import Refused, brief, projection
from starlette.requests import Request

ENV = {
    "TWILIO_ACCOUNT_SID": "AC" + "0" * 32,
    "TWILIO_AUTH_TOKEN": "0" * 32,
    "TWILIO_API_KEY_SID": "SK" + "0" * 32,
    "TWILIO_API_KEY_SECRET": "a" * 32,
    "TWILIO_FROM_NUMBER": "+447700900456",
    "LIVE_SMS_ALLOWLIST": "+447700900123",
    "TWILIO_CUSTOMER": "alex",
    "TWILIO_PUBLIC_ORIGIN": "https://demo.example.org",
    "TWILIO_REGION": "ie1",
    "LIVE_SMS_ENABLED": "true",
    "SMS_DAILY_SEGMENT_LIMIT": "10",
}
SID = "SM" + "1" * 32
KEY = "3f3a3b1e-0000-4000-8000-000000000001"


@pytest.mark.parametrize(
    "change",
    [
        {"TWILIO_PUBLIC_ORIGIN": "http://demo.example.org"},
        {"TWILIO_PUBLIC_ORIGIN": "https://demo.example.org/path"},
        {"LIVE_SMS_ALLOWLIST": "+447700900123,+447700900124"},
        {"LIVE_SMS_ALLOWLIST": "+447700900456"},
        {"SMS_DAILY_SEGMENT_LIMIT": "0"},
        {"SMS_DAILY_SEGMENT_LIMIT": "1000"},
        {"TWILIO_REGION": "mars"},
        {"CI": "true"},
        {"OTTERPOST_E2E": "1"},
        {"TWILIO_TEST_DOUBLE": "http://x", "TWILIO_ACCOUNT_SID": "AC" + "1" * 32},
    ],
)
def test_unsafe_settings_never_start(change):
    Phone(ENV)
    with pytest.raises(ValueError):
        Phone(ENV | change)


@pytest.mark.parametrize(
    "body,size",
    [("a" * 160, 1), ("a" * 161, 2), ("€" * 80, 1), ("’" * 70, 1), ("’" + "a" * 70, 2)],
)
def test_segments(body, size):
    assert segments(body) == size


def callback(fields, *, path=INBOUND, query=b"", signatures=None):
    phone = Phone(ENV)
    signed = signatures or [phone.signature(path, dict(fields))]

    async def receive():
        return {"type": "http.request", "body": urlencode(fields).encode(), "more_body": False}

    headers = [(b"content-type", b"application/x-www-form-urlencoded")]
    headers += [(b"x-twilio-signature", s.encode()) for s in signed]
    scope = {
        "type": "http",
        "method": "POST",
        "path": path,
        "query_string": query,
        "headers": [*headers, (b"host", b"evil.example")],
        "server": ("evil.example", 80),
        "scheme": "http",
    }
    return asyncio.run(phone.verify(Request(scope, receive)))


FORM = {
    "AccountSid": ENV["TWILIO_ACCOUNT_SID"],
    "MessageSid": SID,
    "From": ENV["LIVE_SMS_ALLOWLIST"],
    "To": ENV["TWILIO_FROM_NUMBER"],
    "Body": "It's the blue gate & the “side” door",
    "MediaUrl": "",
}


def test_signature_covers_every_field_and_only_our_numbers():
    assert callback(FORM)["Body"] == FORM["Body"]
    good = Phone(ENV).signature(INBOUND, FORM)
    for bad in (
        {"fields": FORM | {"Body": "STOP"}, "signatures": [good]},
        {"fields": FORM, "signatures": [good, good]},
        {"fields": FORM, "query": b"a=b"},
        {"fields": FORM | {"To": "+447700900999"}},
        {"fields": FORM | {"AccountSid": "AC" + "2" * 32}},
        {"fields": FORM | {"MessageSid": "nope"}},
        {"fields": [*FORM.items(), ("Body", "again")]},
    ):
        with pytest.raises(Rejected):
            callback(bad.pop("fields"), **bad)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "reply,expected",
    [
        (httpx.Response(201, json={"sid": SID, "status": "queued"}), ("queued", SID)),
        (httpx.Response(400, json={"code": 21610}), ("failed", None)),
        (httpx.Response(408), ("uncertain", None)),
        (httpx.Response(503), ("uncertain", None)),
        (httpx.Response(201, text="gateway"), ("uncertain", None)),
        (httpx.Response(201, json={"status": "queued"}), ("uncertain", None)),
        (httpx.ReadTimeout("slow"), ("uncertain", None)),
    ],
)
def test_one_attempt_and_an_unknown_outcome_stays_unknown(reply, expected):
    calls = []

    def answer(request):
        calls.append(request)
        if isinstance(reply, Exception):
            raise reply
        return reply

    async def go():
        async with httpx.AsyncClient(transport=httpx.MockTransport(answer)) as http:
            return await Phone(ENV).submit(http, KEY, "Hello")  # type: ignore[arg-type]

    assert asyncio.run(go()) == expected
    assert len(calls) == 1
    assert calls[0].url.host == "api.dublin.ie1.twilio.com"
    assert ENV["TWILIO_AUTH_TOKEN"] not in calls[0].headers["authorization"]


# The case


def reading(
    phone, stopped=False, customer="20000000-0000-4000-8000-000000000001", mode="simulated"
):
    p = {"sms_mode": mode, "sms_opted_out": False}
    present(p, phone, stopped, customer)
    return p


def test_only_one_system_ever_texts():
    assert reading(None)["sms_mode"] == "simulated"
    assert reading(None, mode="live")["sms_mode"] == "disabled"
    phone = Phone(ENV)
    assert reading(phone)["sms_mode"] == "live"
    assert reading(phone, stopped=True)["sms_opted_out"]
    other = reading(phone, customer="20000000-0000-4000-8000-000000000002")
    assert other["sms_mode"] == "disabled" and other["sms_contact"] is None


def texting(**changes):
    case = Case(sms_mode="live", phone="real", **changes)
    message = case.says("Text me at five please")
    case.does(
        ("make_follow_up", {**follow_up(case, channel="sms"), "agreed_in_message": message}),
        ("reply", {"so_far": "-", "body": "I will.", "channel": "web"}),
    )
    return case


def text(case, body="Not yet."):
    case.does(("reply", {"so_far": "-", "body": body, "channel": "sms"}))
    return case.texts()[-1]


def test_a_real_text_waits_in_the_case_and_a_simulated_one_does_not():
    assert text(texting())["text"]["status"] == "waiting"
    case = Case()
    message = case.says("Text me")
    case.does(
        ("make_follow_up", {**follow_up(case, channel="sms"), "agreed_in_message": message}),
        ("reply", {"so_far": "-", "body": "Hi", "channel": "sms"}),
    )
    assert "text" not in case.texts()[-1]


def test_consent_does_not_move_to_another_phone():
    case = Case()
    message = case.says("Text me")
    terms = {**follow_up(case, channel="sms"), "agreed_in_message": message}
    case.does(("make_follow_up", terms), ("reply", {"so_far": "-", "body": "ok"}))
    case.read(sms_mode="live", phone="real")
    assert not case.s["texts"] and case.s["follow_ups"][0]["blocked"]
    with pytest.raises(Refused, match="stopped after that message"):
        case.does(("make_follow_up", terms))
    fresh = case.says("Yes, text this phone")
    case.does(
        ("make_follow_up", {**terms, "agreed_in_message": fresh}),
        ("reply", {"so_far": "-", "body": "ok", "channel": "sms"}),
    )
    assert case.texts()[-1]["text"]["status"] == "waiting"


def test_he_is_told_when_a_text_does_not_arrive():
    case = texting()
    m = text(case)
    events.text_result(case.s, m, "failed", "the network refused it")
    assert case.kinds() == {"text"}
    shown = brief(projection(case.s))
    assert "delivery" in shown["conversation"][-1]
    assert "refused" in shown["why_you_are_awake"][0]


def test_after_two_failures_he_uses_the_website_until_the_phone_is_heard_from():
    case = texting()
    for _ in range(2):
        events.text_result(case.s, text(case), "failed")
    with pytest.raises(Refused, match="didn't reach"):
        text(case)
    assert case.s["follow_ups"][0]["blocked"]
    events.receive(case.s, "Back now", "sms")
    assert text(case)["text"]["status"] == "waiting"


def test_a_deadline_is_still_kept_on_the_website_when_texts_fail():
    case = texting()
    for _ in range(2):
        m = text(case)
        m["text"]["status"] = "failed"
    case.clock("17:30", stuck=True)
    assert case.sent()[-1]["channel"] == "web"


def test_an_unconfirmed_text_is_shown_to_dispatch_until_a_receipt_settles_it():
    case = texting()
    m = text(case)
    events.text_result(case.s, m, "uncertain")
    assert case.s["risk"] and not case.s["reasons"]
    events.text_result(case.s, m, "delivered")
    assert not case.s["risk"]


def test_a_text_to_a_case_dispatch_owns_is_kept_without_waking_him():
    case = texting()
    case.owner = "operator"
    case.read()
    events.receive(case.s, "Hello?", "sms")
    assert case.s["history"][-1]["body"] == "Hello?" and not case.s["reasons"]
