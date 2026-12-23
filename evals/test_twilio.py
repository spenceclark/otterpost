"""Exercise the signed provider boundary with evals/compose.sms.yaml and no outbound transport."""

import base64
import hmac
import json
import os
import subprocess
from uuid import uuid4

import pytest
from recording import DESK, Actors, command, compose, expect_sql, login, sql, staff, state

pytestmark = pytest.mark.skipif(
    os.getenv("OTTERPOST_SMS_FIXTURE") != "1", reason="Needs a fresh synthetic Twilio stack"
)
ACCOUNT = "AC" + "0" * 32
TOKEN = b"0" * 32
PHONE = "+447700900123"
NUMBER = "+447700900456"
ORIGIN = "https://demo.example.org"
INBOUND = "/hooks/twilio/inbound"


def signature(path: str, fields: dict[str, str]) -> dict[str, str]:
    message = ORIGIN + path + "".join(k + v for k, v in sorted(fields.items()))
    digest = hmac.digest(TOKEN, message.encode(), "sha1")
    return {"X-Twilio-Signature": base64.b64encode(digest).decode()}


def seed_outbox() -> str:
    # The running backend stays inbound-only throughout this drill.
    identity = f"{ACCOUNT}|{NUMBER}|{PHONE}|20000000-0000-4000-8000-000000000001"
    enrollment = hmac.digest(TOKEN, identity.encode(), "sha256").hex().upper()
    sql(f"""
        WITH c AS (
            UPDATE otterpost.cases SET sms_consent=true,sms_enrollment='{enrollment}'
            WHERE id='30000000-0000-4000-8000-000000000001' RETURNING *
        ), f AS (
            INSERT INTO otterpost.commitments(workspace_id,case_id,due_at,purpose,status,fired_at)
            SELECT workspace_id,id,'2026-12-21 14:00+00','delay_sms','queued','2026-12-21 14:00+00'
            FROM c RETURNING *
        )
        INSERT INTO otterpost.sms_outbox(workspace_id,commitment_id,generation,body,status,channel,assignment)
        SELECT workspace_id,id,generation,'Your parcel is still on its way. Is there anything the driver should know?',
            'pending','twilio',1 FROM f
        """)
    return sql("SELECT notification_id FROM otterpost.sms_outbox")


def test_signed_sms_lifecycle(client: Actors) -> None:
    # A single scenario because STOP and provider delivery keys survive demo resets.
    assert state(client)["sms_mode"] == "disabled"
    assert state(client)["sms_contact"] == "•••• 0123"
    assert command(client, "subscribe").status_code == 409
    post = client.sam.post  # No session or cookies.
    fields = {
        "AccountSid": ACCOUNT,
        "MessageSid": "SM" + uuid4().hex,
        "From": PHONE,
        "To": NUMBER,
        "Body": "Is the parcel still coming?",
        "NumMedia": "0",
    }
    headers = signature(INBOUND, fields)
    assert post(INBOUND + "?extra=x", data=fields, headers=headers).status_code == 403
    assert post(INBOUND, data=fields, headers=list(headers.items()) * 2).status_code == 403
    assert post(INBOUND, data=fields | {"Body": "STOP"}, headers=headers).status_code == 403
    for wrong in ({"To": PHONE}, {"AccountSid": "AC" + "1" * 32}):
        bad = fields | wrong
        assert post(INBOUND, data=bad, headers=signature(INBOUND, bad)).status_code == 403
    other = fields | {"From": "+447700900987"}
    assert post(INBOUND, data=other, headers=signature(INBOUND, other)).text == "<Response/>"
    assert sql("SELECT count(*) FROM otterpost.sms_inbound") == "0"
    for _ in range(2):
        assert post(INBOUND, data=fields, headers=headers).text == "<Response/>"
    events = " FROM otterpost.events WHERE event_type='customer.message'"
    expect_sql(
        "SELECT count(*)"
        + " FROM application.relay WHERE handled AND envelope->>'event_type'='customer.message'",
        "1",
    )
    assert json.loads(sql("SELECT payload" + events)) == {"body": fields["Body"], "channel": "sms"}
    assert sql("SELECT status FROM otterpost.sms_inbound WHERE body IS NULL") == "routed"
    timeline = state(client)["timeline"]
    assert [item["source"] for item in timeline].count("Alex Morgan · SMS") == 1
    assert [item["source"] for item in timeline].count("Otto") == 1

    if "compose.12.1.yaml" in os.getenv("COMPOSE_FILE", ""):
        command(client, "depot_delivered").raise_for_status()
        staff(client, "reopen_dispute", body="Review evidence").raise_for_status()
        reply = fields | {"MessageSid": "SM" + uuid4().hex, "Body": "Check the garage"}
        for _ in range(2):
            assert (
                post(INBOUND, data=reply, headers=signature(INBOUND, reply)).text == "<Response/>"
            )
        assert sum(m["body"] == reply["Body"] for m in state(client)["timeline"]) == 1
        staff(client, "resolve_dispute", body="Proof reviewed").raise_for_status()
        compose("run", "--rm", "--no-deps", "migrate", "/db/reset-demo.sql")
        login(client.alex, "alex", "blue-gate")
        login(client.dispatch, "dispatch", "mill-lane")

    notification = seed_outbox()
    # Run the real database release transaction with an in-memory HTTP handler.
    # Its timeout leaves the notification available to the signed callback below.
    address = compose("port", "db", "5432")
    assert address.startswith("127.0.0.1:")

    def release(**extra: str) -> None:
        subprocess.run(
            ["dotnet", "test", "--no-build", "--filter", "FullyQualifiedName~ConcurrentRelease"],
            env=dict(os.environ, OTTERPOST_SMS_DB_PORT=address.split(":")[1], **extra),
            check=True,
            timeout=90,
        )

    release()
    path = f"/hooks/twilio/status/{notification}"
    sid = "SM" + uuid4().hex
    receipt = {"AccountSid": ACCOUNT, "From": NUMBER, "To": PHONE, "MessageSid": sid}
    assert state(client)["sms_status"] == "uncertain"
    for status in ("delivered", "delivered", "sent", "failed", "queued"):
        form = receipt | {"MessageStatus": status}
        assert post(path, data=form, headers=signature(path, form)).status_code == 204
    conflict = receipt | {"MessageSid": fields["MessageSid"], "MessageStatus": "sent"}
    assert post(path, data=conflict, headers=signature(path, conflict)).status_code == 409
    unknown = f"/hooks/twilio/status/{uuid4()}"
    assert post(unknown, data=conflict, headers=signature(unknown, conflict)).status_code == 404
    assert sql("SELECT count(*) FROM otterpost.sms_status_events") == "4"
    assert sql("SELECT provider_sid FROM otterpost.sms_outbox") == sid
    expect_sql(
        "SELECT payload->>'provider' FROM otterpost.events e JOIN otterpost.deliveries d ON d.event_id=e.id WHERE event_type='sms.receipt' AND acknowledged_at IS NOT NULL",
        "twilio",
    )
    parcel = state(client)
    assert parcel["sms_status"] == "delivered" and not parcel.get("delivered_at")
    assert [item["source"] for item in parcel["timeline"]].count("Twilio SMS") == 1
    public = json.dumps(parcel) + client.dispatch.get(DESK).text
    for private in (PHONE, NUMBER, ACCOUNT, notification, sid, fields["MessageSid"]):
        assert private not in public

    compose("run", "--rm", "--no-deps", "migrate", "/db/reset-demo.sql")
    login(client.alex, "alex", "blue-gate")
    login(client.dispatch, "dispatch", "mill-lane")
    seed_outbox()
    release(OTTERPOST_SMS_SPENT_ARM=sql("SELECT arm_id FROM otterpost.sms_segment_spend"))
    assert staff(client, "release_sms", generation=1).status_code == 409
    assert post(INBOUND, data=fields, headers=headers).text == "<Response/>"
    stop = fields | {
        "MessageSid": "SM" + uuid4().hex,
        "Body": "Unsubscribe me",
        "OptOutType": "STOP",
    }
    assert post(INBOUND, data=stop, headers=signature(INBOUND, stop)).text == "<Response/>"
    assert state(client)["sms_opted_out"] and not state(client)["sms_consent"]
    assert sql("SELECT status FROM otterpost.sms_outbox") == "suppressed"
    assert sql("SELECT sum(segments) FROM otterpost.sms_segment_spend") == "1"
    assert sql("SELECT count(*)" + events) == "0"
    compose("run", "--rm", "--no-deps", "migrate", "/db/reset-demo.sql")
    assert sql("SELECT count(*) FROM otterpost.sms_optouts WHERE NOT simulated") == "1"
