"""Run enough real web turns to compact the graph and rotate the active thread."""

import time
from uuid import uuid4

import pytest
from recording import (
    LIVE,
    PARCEL,
    Actors,
    command,
    compose,
    expect_sql,
    receipts,
    sql,
    state,
    wait_for_desk,
)


@pytest.mark.skipif(LIVE, reason="Offline stress test only")
def test_long_case_keeps_one_promise(client: Actors):
    command(client, "subscribe").raise_for_status()
    due = state(client)["due_at"]
    for i in range(12):
        if i == 11:
            compose("up", "-d", "--no-deps", "--force-recreate", "--wait", "otto")
        text = f"Tracking question {i}?" + " Please check the estimate." * 60
        client.alex.post(
            PARCEL + "/messages", json={"request_id": str(uuid4()), "body": text}
        ).raise_for_status()
        deadline = time.monotonic() + 20
        while True:
            parcel = state(client)
            if parcel["pending_messages"] == 0 and parcel["timeline"][-1]["source"] == "Otto":
                break
            assert time.monotonic() < deadline
            time.sleep(0.25)
        assert parcel["due_at"] == due and parcel["status"] == "scheduled" and parcel["sms_consent"]
    expect_sql(
        "SELECT count(*) FROM otto.runs WHERE outcome='committed' AND execution IS NOT NULL", "13"
    )
    assert (
        sql("""SELECT count(DISTINCT thread_id),max((execution->'model_settings'->>'active_turns')::int),
       max((execution->'model_settings'->>'compacted_turns')::int),sum((execution->>'model_calls')::int)
       FROM otto.runs WHERE outcome='committed'""")
        == "2|4|8|26"
    )
    assert sql("SELECT count(*) FROM otto.case_sessions WHERE retired_at IS NULL") == "1"
    assert sql("SELECT count(*) FROM otto.private_checks WHERE status='waiting'") == "1"
    command(client, "advance").raise_for_status()
    wait_for_desk(client, "status", "sent")
    assert receipts() == 1
    assert sql("SELECT count(*) FROM otterpost.operations WHERE action='send'") == "1"
