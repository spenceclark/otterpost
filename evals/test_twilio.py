"""Real texts end to end, with evals/compose.sms.yaml standing in for Twilio."""

import base64
import hmac
import json
import os
import time
from typing import Any
from uuid import uuid4

import pytest
from recording import DESK, PARCEL, Actors, compose, login, say, sql, state, until
from test_cases import clock, do, promise, settled, text_promise, written_by

pytestmark = pytest.mark.skipif(
    os.getenv("OTTERPOST_SMS_FIXTURE") != "1", reason="Needs a fresh synthetic Twilio stack"
)
ACCOUNT = "AC" + "0" * 32
TOKEN = b"0" * 32
PHONE = "+447700900123"
NUMBER = "+447700900456"
INBOUND = "/hooks/twilio/inbound"


@pytest.fixture(autouse=True)
def fresh(client: Actors):
    """A take keeps real spend, opt-outs and SIDs. These tests need none of them carried over."""
    sql("TRUNCATE application.texts, application.text_inbound, application.text_optouts")
    recreate()


def recreate(**settings: str) -> None:
    os.environ.update(settings)
    try:
        compose("up", "-d", "--no-deps", "--force-recreate", "--wait", "bff")
    finally:
        for key in settings:
            del os.environ[key]


def signature(path: str, fields: dict[str, str]) -> dict[str, str]:
    message = "https://demo.example.org" + path + "".join(k + v for k, v in sorted(fields.items()))
    digest = hmac.digest(TOKEN, message.encode(), "sha1")
    return {"X-Twilio-Signature": base64.b64encode(digest).decode()}


def deliver(client: Actors, path: str, fields: dict[str, str]) -> Any:
    form = {"AccountSid": ACCOUNT, "MessageSid": "SM" + uuid4().hex, **fields}
    return client.sam.post(path, data=form, headers=signature(path, form))


def arrives(client: Actors, body: str, **more: str) -> None:
    fields = {"From": PHONE, "To": NUMBER, "Body": body, "NumMedia": "0", **more}
    assert deliver(client, INBOUND, fields).text == "<Response/>"


def receipt(client: Actors, sent: dict[str, str], status: str, sid: str) -> int:
    path = "/hooks/twilio/status/" + sent["StatusCallback"].rpartition("/")[2]
    fields = {"From": NUMBER, "To": PHONE, "MessageSid": sid, "MessageStatus": status}
    return deliver(client, path, fields).status_code


def sent(containing: str = "") -> list[dict[str, str]]:
    script = "import urllib.request as u; print(u.urlopen('http://127.0.0.1:8000').read().decode())"
    rows = json.loads(compose("exec", "-T", "twilio", "python", "-c", script))
    return [r for r in rows if containing in r["Body"]]


def outbox() -> list[str]:
    return sql("SELECT status FROM application.otto_outbox ORDER BY written_at").splitlines()


def delivery(client: Actors, body: str) -> str | None:
    return next((m.get("delivery") for m in state(client)["timeline"] if m["body"] == body), None)


def promised(client: Actors) -> list[str]:
    """How each promise that is no longer open stands."""
    return [f["state"] for f in client.dispatch.get(DESK).json()["support"]["history"]]


def text(client: Actors, body: str) -> None:
    """Have Otto send exactly this by text. The first one also agrees to texts."""
    agreed = "" if state(client)["support"]["texts"] else text_promise()
    say(client, agreed + do("reply", body=body, channel="sms"))
    settled(client)


def test_his_words_reach_the_phone_once_and_the_reply_joins_the_case(client: Actors) -> None:
    mark = uuid4().hex[:8]
    body = f"It’s still on the van. I’ll text you by five. {mark}"
    page = state(client)
    assert page["sms_mode"] == "live" and page["sms_contact"] == "•••• 0123"
    text(client, body)
    (request,) = until(lambda: sent(mark), "Nothing was sent")
    assert request["Body"] == body and request["To"] == PHONE and request["From"] == NUMBER
    until(lambda: delivery(client, body) == "queued", "No outcome")
    sid = sql("SELECT sid FROM application.texts")
    for status in ("delivered", "sent", "delivered", "failed"):
        assert receipt(client, request, status, sid) == 204
    assert delivery(client, body) == "delivered"
    assert receipt(client, request, "sent", "SM" + uuid4().hex) == 409
    unknown = {"StatusCallback": f"/{uuid4()}"}
    assert receipt(client, unknown, "sent", sid) == 404

    same = "SM" + uuid4().hex
    for _ in range(2):
        arrives(client, "Blue gate by the school", MessageSid=same)
    until(lambda: written_by(client, "SMS")[1:], "Otto did not answer by text")
    assert written_by(client, "Alex Morgan · SMS") == ["Blue gate by the school"]
    assert len(sent(mark)) == 1
    # Logistics took no part, and nobody is shown a number or a credential.
    assert sql("SELECT count(*) FROM otterpost.sms_outbox") == "0"
    assert sql("SELECT count(*) FROM otterpost.sms_inbound") == "0"
    public = client.alex.get(PARCEL).text + client.dispatch.get(DESK).text
    public += client.dispatch.get(DESK + "/turns").text
    for private in (PHONE, NUMBER, ACCOUNT, sid, same):
        assert private not in public


def test_only_twilio_and_the_enrolled_phone_are_heard(client: Actors) -> None:
    good = {"AccountSid": ACCOUNT, "MessageSid": "SM" + "1" * 32, "From": PHONE, "To": NUMBER}
    good["Body"] = "Hello"
    headers = signature(INBOUND, good)
    post = client.sam.post
    assert post(INBOUND, data=good).status_code == 403
    assert post(INBOUND + "?a=b", data=good, headers=headers).status_code == 403
    assert post(INBOUND, data=good | {"Body": "STOP"}, headers=headers).status_code == 403
    assert post(INBOUND, data=good, headers=list(headers.items()) * 2).status_code == 403
    arrives(client, "Who is this?", From="+447700900987")
    assert sql("SELECT count(*) FROM application.text_inbound") == "0"


def test_a_due_follow_up_is_texted_and_stop_ends_everything(client: Actors) -> None:
    say(client, text_promise())
    settled(client)
    before = len(sent())
    clock(client, "16:30")
    until(lambda: len(sent()) == before + 1, "The promised text was not sent")
    # One promise, followed from the wake-up to the carrier through a single turn.
    path = """SELECT i.kind, i.status, o.status, t.sid IS NOT NULL FROM application.otto_inbox i
        JOIN application.otto_outbox o USING(turn_id) JOIN application.texts t ON t.id=o.id"""
    until(lambda: sql(path) == "due|handled|done|t", "The rows don't join up")
    assert promised(client) == ["awaiting receipt"]
    assert receipt(client, sent()[-1], "delivered", sql("SELECT sid FROM application.texts")) == 204
    assert promised(client) == ["kept"]
    say(client, promise("17:30", "18:00", channel="sms"))
    settled(client)
    arrives(client, "Unsubscribe me", OptOutType="STOP")
    page = state(client)
    assert page["sms_opted_out"] and not page["support"]["texts"]
    clock(client, "18:05")
    until(lambda: not state(client)["pending_messages"], "Otto did not finish")
    arrives(client, "START")
    # The opt-out outlives a restart and a demo reset.
    compose("run", "--rm", "--no-deps", "migrate", "/db/reset-demo.sql")
    recreate()
    login(client.alex, "alex", "blue-gate")
    login(client.dispatch, "dispatch", "mill-lane")
    assert state(client)["sms_opted_out"]
    say(client, text_promise())
    settled(client)
    assert len(sent()) == before + 1


def test_a_promise_outlives_the_text_that_failed_to_keep_it(client: Actors) -> None:
    mark = uuid4().hex[:8]
    say(client, text_promise())
    settled(client)
    keeps = [f["id"] for f in state(client)["support"]["follow_ups"]]
    say(client, do("reply", body=f"refuse {mark}", channel="sms", keeps_follow_ups=keeps))
    until(lambda: delivery(client, f"refuse {mark}") == "failed", "No failure recorded")
    assert [f["id"] for f in state(client)["support"]["follow_ups"]] == keeps
    settled(client)
    say(client, do("reply", body=f"break {mark}", channel="sms", keeps_follow_ups=keeps))
    until(lambda: delivery(client, f"break {mark}") == "uncertain", "No doubt recorded")
    settled(client)
    # An unrelated turn doesn't clear it, and nothing is sent again at the deadline.
    say(client, "Thanks")
    settled(client)
    clock(client, "17:05")
    settled(client)
    support = client.dispatch.get(DESK).json()["support"]
    assert support["risk"] == "A text may not have arrived" and not support["follow_ups"]
    assert len(sent(f"break {mark}")) == 1
    sid = "SM" + uuid4().hex
    assert receipt(client, sent(f"break {mark}")[0], "delivered", sid) == 204
    assert promised(client) == ["kept"]
    assert not client.dispatch.get(DESK).json()["support"]["risk"]


def test_a_refused_text_wakes_him_and_an_unknown_one_is_never_repeated(client: Actors) -> None:
    mark = uuid4().hex[:8]
    text(client, f"refuse {mark}")
    until(lambda: delivery(client, f"refuse {mark}") == "failed", "No failure recorded")
    woken = until(
        lambda: [
            t
            for t in client.dispatch.get(DESK + "/turns").json()
            if any("wasn't delivered" in w for w in t["trace"]["woken_by"])
        ],
        "Otto was not told",
    )
    assert woken
    text(client, f"break {mark}")
    until(lambda: delivery(client, f"break {mark}") == "uncertain", "No doubt recorded")
    text(client, f"hang {mark}")
    until(lambda: sent(f"hang {mark}"), "Not sent")
    compose("kill", "bff")
    assert outbox() == ["done", "uncertain", "sending"]
    recreate()
    until(lambda: delivery(client, f"hang {mark}") == "uncertain", "A lost result was not noticed")
    assert outbox() == ["done", "uncertain", "uncertain"]
    time.sleep(3)
    assert [len(sent(f"{k} {mark}")) for k in ("refuse", "break", "hang")] == [1, 1, 1]
    (request,) = sent(f"hang {mark}")
    assert receipt(client, request, "delivered", "SM" + uuid4().hex) == 204
    assert delivery(client, f"hang {mark}") == "delivered"
    assert outbox() == ["done", "uncertain", "done"]


def test_the_daily_limit_holds_across_restarts(client: Actors) -> None:
    recreate(OTTERPOST_SMS_LIMIT="1")
    mark = uuid4().hex[:8]
    text(client, f"one {mark}")
    until(lambda: sent(f"one {mark}"), "Not sent")
    recreate(OTTERPOST_SMS_LIMIT="1")
    text(client, f"two {mark}")
    until(lambda: delivery(client, f"two {mark}") == "failed", "The limit was ignored")
    assert not sent(f"two {mark}")
    assert outbox() == ["done", "dropped"]


def test_a_reply_waits_when_it_could_be_about_two_parcels(client: Actors) -> None:
    recreate(OTTERPOST_SMS_CUSTOMER="sam")
    login(client.sam, "sam", "river-bank")
    first, second = "/api/me/parcels/OP-1052", "/api/me/parcels/OP-1061"
    for path in (first, second):
        client.sam.get(path).raise_for_status()
    body = "Can you check if the driver has left?"
    arrives(client, body)
    for path in (first, second):
        page = client.sam.get(path)
        assert page.json()["sms_clarification"] and body not in page.text
        assert body not in client.dispatch.get(path.replace("/me/", "/dispatch/")).text
    choice = {
        "action": "sms_select",
        "expected_version": client.sam.get(second).json()["control_version"],
        "request_id": str(uuid4()),
    }
    client.sam.post(second + "/commands", json=choice).raise_for_status()
    assert client.sam.post(second + "/commands", json=choice).status_code == 409
    page = client.sam.get(second).json()
    assert not page["sms_clarification"]
    assert [m["body"] for m in page["timeline"]].count(body) == 1
    assert body not in client.sam.get(first).text
    assert sql("SELECT count(*) FROM application.text_inbound WHERE body IS NOT NULL") == "0"
