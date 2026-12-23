"""Exercise the default mailbox across the customer, Dispatch and Otto boundaries."""

from uuid import uuid4

from recording import Actors, command, expect_sql, login, receipts, sql, staff, state


def test_inbox_never_guesses_a_case(client: Actors) -> None:
    login(client.sam, "sam", "river-bank")
    first = "/api/me/parcels/OP-1052"
    second = "/api/me/parcels/OP-1061"
    body = "Can you check if the driver has left?"
    request = {
        "action": "sms_reply",
        "request_id": str(uuid4()),
        "expected_version": client.sam.get(first).json()["control_version"],
        "body": body,
    }
    client.sam.post(first + "/commands", json=request).raise_for_status()
    client.sam.post(first + "/commands", json=request).raise_for_status()
    assert sql("SELECT count(*) FROM otterpost.sms_inbound WHERE status='pending'") == "1"
    assert sql("SELECT count(*) FROM otterpost.events WHERE event_type='customer.message'") == "0"
    for path in (first, second):
        parcel = client.sam.get(path)
        assert parcel.json()["sms_clarification"] and body not in parcel.text
        assert body not in client.dispatch.get(path.replace("/me/", "/dispatch/")).text
    assert not state(client)["sms_clarification"]
    selection = {
        "action": "sms_select",
        "expected_version": client.sam.get(second).json()["control_version"],
        "request_id": str(uuid4()),
    }
    assert client.alex.post(second + "/commands", json=selection).status_code == 404
    chosen = client.sam.post(second + "/commands", json=selection).raise_for_status()
    assert client.sam.post(second + "/commands", json=selection).json() == chosen.json()
    assert not client.sam.get(first).json()["sms_clarification"]
    assert body not in client.sam.get(first).text
    assert [row["body"] for row in client.sam.get(second).json()["timeline"]].count(body) == 1
    expect_sql(
        "SELECT reference FROM otterpost.events WHERE event_type='customer.message'", "OP-1061"
    )
    assert sql("SELECT status FROM otterpost.sms_inbound WHERE body IS NULL") == "routed"


def test_stop_cancels_scheduled_sms(client: Actors) -> None:
    assert state(client)["sms_mode"] == "simulated"
    inbound = "/hooks/twilio/inbound"
    # The BFF checks the signed envelope before the vendor sees the request.
    assert client.sam.post(inbound).status_code == 403
    headers = {"X-Twilio-Signature": "synthetic"}
    assert client.sam.post(inbound, headers=headers, data={"Body": "STOP"}).status_code == 404
    command(client, "subscribe").raise_for_status()
    assert staff(client, "release_sms", generation=1).status_code == 409
    stop = {
        "action": "sms_stop",
        "request_id": str(uuid4()),
        "expected_version": state(client)["control_version"],
    }
    client.alex.post("/api/me/parcels/OP-1047/commands", json=stop).raise_for_status()
    assert state(client)["sms_opted_out"] and not state(client)["sms_consent"]
    assert command(client, "subscribe").status_code == 409
    command(client, "advance").raise_for_status()
    assert state(client)["status"] == "cancelled" and receipts() == 0
    assert sql("SELECT count(*) FROM otterpost.sms_segment_spend") == "0"
