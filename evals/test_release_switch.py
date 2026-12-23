"""Exercise a compatible rollback with an outstanding promise on a fresh disposable stack."""

import os

import pytest
from recording import Actors, command, compose, expect_sql, receipts, sql, state, wait_for_desk


@pytest.mark.skipif(
    os.getenv("OTTERPOST_RELEASE_SWITCH") != "1", reason="Dedicated populated switch project"
)
def test_release_switch(client: Actors, monkeypatch):
    assert os.environ["COMPOSE_PROJECT_NAME"].endswith("_switch_check")
    assert os.environ["EXCLUDED_EVENTS"] == "followup.due"
    assert "compose.frozen.yaml" in os.environ["COMPOSE_FILE"]
    command(client, "subscribe").raise_for_status()
    expect_sql("SELECT count(*) FROM otto.private_checks", "1")
    expected = sql("SELECT id,generation,operation_id FROM otterpost.commitments")
    for version in ("12.1", "frozen"):
        compose("stop", "otto", "bff", "backend", "partner")
        assert sql("SELECT count(*) FROM otterpost.bookings") == "0"
        assert sql("SELECT count(*) FROM otterpost.sms_outbox") == "0"
        assert sql("SELECT count(*) FROM application.commands WHERE receipt IS NULL") == "0"
        if version == "frozen":
            assert sql("SELECT count(*) FROM courier.closed_operations") == "0"
        monkeypatch.setenv(
            "COMPOSE_FILE", os.pathsep.join(["compose.yaml", f"compose.{version}.yaml"])
        )
        compose("up", "-d", "--wait", "--wait-timeout", "70", "otto")
        assert state(client)["status"] == "scheduled"
        assert sql("SELECT id,generation,operation_id FROM otterpost.commitments") == expected
        assert sql("SELECT count(*) FROM otto.private_checks WHERE status='waiting'") == "1"
        assert sql("SELECT count(*) FROM otterpost.operations WHERE action='schedule'") == "1"
    command(client, "advance").raise_for_status()
    wait_for_desk(client, "status", "sent")
    assert receipts() == 1
