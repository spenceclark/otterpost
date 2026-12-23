"""Only the full subscription receives an event to delay and redeliver."""

import json
import os
from uuid import uuid4

import pytest
from recording import Actors, command, compose, expect_sql, receipts, sql, staff, wait_for_desk

pytestmark = pytest.mark.skipif(
    bool(os.getenv("EXCLUDED_EVENTS")), reason="Requires full subscription"
)

DUE = " FROM application.relay WHERE envelope->>'event_type'='followup.due'"


def repeat_delivery(event: dict) -> None:
    # A second transport delivery ID for the same occurrence, plus an exact
    # duplicate. The synthetic signer stays in the disposable BFF container.
    script = """
import hashlib,hmac,httpx,sys,time
from pathlib import Path
raw=sys.argv[1].encode()
stamp=str(int(time.time()))
key=Path('/keys/signing').read_text().strip().encode()
signature=hmac.new(key,stamp.encode()+b'.'+raw,hashlib.sha256).hexdigest()
headers={'X-Timestamp':stamp,'X-Signature':signature}
for _ in range(2):
    httpx.post('http://localhost:8000/internal/notifications',content=raw,headers=headers).raise_for_status()
"""
    event["event_id"] = str(uuid4())
    compose("exec", "-T", "bff", "python", "-c", script, json.dumps(event))


@pytest.mark.parametrize("takeover", [False, True])
def test_delayed_delivery(client: Actors, takeover: bool):
    command(client, "subscribe").raise_for_status()
    expect_sql("SELECT count(*) FROM otto.private_checks", "1")
    compose("stop", "otto")
    try:
        command(client, "advance").raise_for_status()
        expect_sql("SELECT count(*)" + DUE, "1")
        event = json.loads(sql("SELECT envelope" + DUE))
        if takeover:
            staff(client, "takeover").raise_for_status()
        repeat_delivery(event)
        assert sql("SELECT count(*)" + DUE) == "2"
        assert receipts() == 0
    finally:
        compose("up", "-d", "--no-deps", "--wait", "otto")
    expect_sql("SELECT count(*)" + DUE + " AND delivered_at IS NOT NULL", "2")
    expect_sql("SELECT count(*) FROM otto.private_checks WHERE status!='waiting'", "1")
    expect_sql(
        "SELECT count(*) FROM otto.inbox WHERE event_type='followup.due' AND status IN ('processed','superseded')",
        "1",
    )
    print("admission, checks", sql("SELECT status,reads FROM otto.private_checks"))
    if takeover:
        assert sql("SELECT status FROM otto.private_checks") == "superseded"
        assert receipts() == 0
    else:
        wait_for_desk(client, "status", "sent")
        assert receipts() == 1
        assert sql("SELECT count(*) FROM otterpost.operations WHERE action='send'") == "1"
        assert sql("SELECT count(*) FROM otto.batches WHERE command->>'action'='send'") == "1"
