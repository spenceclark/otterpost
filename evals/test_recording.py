"""Black-box recording checks for a disposable, already running Compose project."""

import asyncio
import hashlib
import hmac
import json
import os
import subprocess
import time
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any
from uuid import uuid4

import httpx
import pytest

pytestmark = pytest.mark.skipif(
    os.getenv("OTTERPOST_E2E") != "1", reason="Requires a disposable *_check Compose project"
)


def compose(*args: str) -> str:
    result = subprocess.run(
        ["docker", "compose", *args], check=False, capture_output=True, text=True, timeout=90
    )
    assert result.returncode == 0, result.stderr
    return result.stdout.strip()


@dataclass
class Actors:
    alex: httpx.Client
    dispatch: httpx.Client
    sam: httpx.Client


def login(client: httpx.Client, user: str, password: str) -> None:
    response = client.post(
        "/api/session/login",
        headers={"X-OtterPost-Login": "local"},
        json={"username": user, "password": password},
    )
    client.headers["X-CSRF-Token"] = response.raise_for_status().json()["csrf"]


@pytest.fixture
def client() -> Iterator[Actors]:
    project = os.environ["COMPOSE_PROJECT_NAME"]
    assert project.startswith("otterpost_") and project.endswith("_check")
    address = compose("port", "backend", "8080")
    assert address.startswith("127.0.0.1:")
    compose("run", "--rm", "--no-deps", "migrate", "/db/reset-demo.sql")
    url = f"http://{address}"
    try:
        with (
            httpx.Client(base_url=url, trust_env=False) as alex,
            httpx.Client(base_url=url, trust_env=False) as dispatch,
            httpx.Client(base_url=url, trust_env=False) as sam,
        ):
            login(alex, "alex", "blue-gate")
            login(dispatch, "dispatch", "mill-lane")
            yield Actors(alex, dispatch, sam)
    finally:
        compose("run", "--rm", "--no-deps", "migrate", "/db/reset-demo.sql")


PARCEL = "/api/me/parcels/OP-1047"
DESK = "/api/dispatch/parcels/OP-1047"
CONTROLS = "/api/demo/parcels/OP-1047/commands"
LIVE = os.getenv("MODEL_PROVIDER") == "openrouter"
DECISION_TIMEOUT = 95 if LIVE else 15


def command(client: Actors, action: str, key: str | None = None) -> httpx.Response:
    customer = action in ("subscribe", "cancel")
    response = (client.alex if customer else client.dispatch).post(
        PARCEL + "/commands" if customer else CONTROLS,
        json={
            "action": action,
            "request_id": key or str(uuid4()),
            "expected_version": state(client)["control_version"],
        },
    )
    if action == "subscribe" and response.is_success:
        deadline = time.monotonic() + DECISION_TIMEOUT
        while state(client)["status"] != "scheduled" and time.monotonic() < deadline:
            time.sleep(0.2)
        assert state(client)["status"] == "scheduled"
    return response


def state(client: Actors) -> dict[str, Any]:
    return client.alex.get(PARCEL).raise_for_status().json()


def receipts() -> int:
    return int(
        compose(
            "exec",
            "-T",
            "db",
            "psql",
            "-U",
            "otterpost",
            "-Atc",
            "SELECT count(simulated_receipt) FROM otterpost.sms_outbox "
            "WHERE workspace_id = '10000000-0000-4000-8000-000000000001'",
        )
    )


def test_replace_before_due(client: Actors) -> None:
    live = os.getenv("MODEL_PROVIDER") == "openrouter"
    cursor = int(read_event(client.alex)["id"])
    assert client.alex.get("/api/session").json()["model_provider"] == (
        "openrouter" if live else "scripted"
    )
    key = str(uuid4())
    command(client, "subscribe", key).raise_for_status()
    command(client, "subscribe", key).raise_for_status()
    assert command(client, "cancel", key).status_code == 409
    command(client, "before_restart").raise_for_status()
    before = state(client)
    due = datetime.fromisoformat(before["due_at"])
    eta = datetime.fromisoformat(before["eta"])
    assert due - eta in {timedelta(minutes=m) for m in (15, 30, 45, 60)}
    if not live:
        assert before["due_at"] == "2026-12-21T18:30:00Z"
    assert datetime.fromisoformat(before["clock_at"]) == due - timedelta(minutes=10)
    assert len(before["timeline"]) == 3
    assert receipts() == 0
    original = compose("ps", "-q", "otto")
    compose("up", "-d", "--no-deps", "--force-recreate", "--wait", "otto")
    assert compose("ps", "-q", "otto") != original
    # The independent platform poller can finish while Python is replacing.
    after_restart = state(client)
    assert after_restart == {**before, "fresh": after_restart["fresh"]}
    first = read_event(client.alex, cursor)
    assert first["event"] == "timeline" and json.loads(first["data"])["reference"] == "OP-1047"
    # Trigger a second graph turn after replacing the application. Verify the
    # same Postgres thread produced two different final checkpoints.
    client.dispatch.post(
        DESK + "/notes", json={"request_id": str(uuid4()), "body": "Private sentinel"}
    ).raise_for_status()
    client.alex.post(
        PARCEL + "/messages",
        json={"request_id": str(uuid4()), "body": "Where’s my parcel?"},
    ).raise_for_status()
    deadline = time.monotonic() + DECISION_TIMEOUT
    while state(client)["pending_messages"] and time.monotonic() < deadline:
        time.sleep(0.5)
    assert state(client)["timeline"][-1]["source"] == "Otto"
    runs = compose(
        "exec",
        "-T",
        "db",
        "psql",
        "-U",
        "otterpost",
        "-Atc",
        """SELECT count(DISTINCT thread_id), count(DISTINCT execution->>'checkpoint_id'),
                  min((execution->>'tool_calls')::int), min(execution->'model_settings'->>'adapter')
           FROM otto.runs WHERE outcome='committed' AND execution IS NOT NULL""",
    )
    threads, checkpoints, calls, adapter = runs.split("|")
    assert (threads, checkpoints) == ("1", "2") and int(calls) >= 2
    assert adapter == ("openrouter" if live else "scripted")
    if live:
        print(f"OpenRouter scheduled {due:%H:%M}, resumed one thread across two decisions.")
    command(client, "advance").raise_for_status()
    deadline = time.monotonic() + DECISION_TIMEOUT
    while state(client)["status"] != "sent" and time.monotonic() < deadline:
        time.sleep(0.25)
    assert state(client)["status"] == "sent"
    assert [row["source"] for row in state(client)["timeline"]].count("Simulated SMS") == 1
    assert receipts() == 1
    verify_decisions(client, "schedule", "reply", "send")


def verify_decisions(client: Actors, *actions: str) -> None:
    """An operational effect alone doesn't prove that the planner chose it."""
    # Verify the journal and graph in Otto's store independently of platform receipts.
    expect_sql(
        """SELECT string_agg(b.command->>'action', ',' ORDER BY r.lease_generation)
           FROM otto.runs r JOIN otto.batches b ON b.id=r.batch_id
           JOIN otto.lanes l ON l.id=r.case_id AND l.workspace_id=r.workspace_id
           WHERE l.reference='OP-1047' AND r.outcome='committed'
             AND r.execution->>'checkpoint_id' IS NOT NULL AND b.receipt IS NOT NULL""",
        ",".join(actions),
    )
    if os.getenv("OTTERPOST_TRACE_CHECK") != "1" or "send" not in actions:
        return
    from agent.langchain.hosted import verify_hosted

    assert LIVE and not any(row.get("trace_id") for row in state(client)["timeline"])
    entries = client.dispatch.get(DESK).raise_for_status().json()["timeline"]
    trace_ids = list(dict.fromkeys(row["trace_id"] for row in entries if row["trace_id"]))
    assert len(trace_ids) == len(actions)
    assert [row["trace_id"] for row in entries if row["source"] == "Simulated SMS"] == [
        trace_ids[0]
    ]
    path = f"{DESK}/traces/{trace_ids[0]}"
    assert client.alex.get(path).status_code == 403
    assert client.dispatch.get(path.replace("OP-1047", "OP-1052")).status_code == 404
    # Sam can have a concurrent investigation. Only total Alex's decision traces.
    billing = sql("""SELECT count(*), count(cost_usd), sum(cost_usd)
        FROM otto.inference_calls i JOIN otto.runs r USING (batch_id)
        JOIN otto.lanes l ON l.id=r.case_id AND l.workspace_id=r.workspace_id
        WHERE r.outcome='committed' AND l.reference='OP-1047'""")
    receipt = sql("SELECT simulated_receipt FROM otterpost.sms_outbox WHERE status='sent'")
    total, settled, cost = billing.split("|")
    assert total == settled and int(total) >= len(actions)
    triggers = {
        "schedule": "customer.followup_requested",
        "reply": "customer.message",
        "send": "followup.due",
        "assist": "courier.scan",
        "book": "operator.completed",
    }
    expected = tuple(triggers[action] for action in actions)
    asyncio.run(verify_hosted(trace_ids, receipt, Decimal(cost), expected))
    link = client.dispatch.get(path, timeout=15)
    assert link.status_code == 307 and trace_ids[0] in link.headers["location"]


@pytest.mark.parametrize("stop", ["deliver", "cancel"])
def test_silence(client: Actors, stop: str) -> None:
    command(client, "subscribe").raise_for_status()
    key = str(uuid4())
    for _ in range(3):
        command(client, stop, key).raise_for_status()
    command(client, "advance").raise_for_status()
    time.sleep(2.5)  # Allow both worker stages to run.
    client.alex.get("/health/ready").raise_for_status()
    parcel = state(client)
    assert parcel["status"] == "cancelled"
    if stop == "deliver":
        assert datetime.fromisoformat(parcel["delivered_at"]) == datetime.fromisoformat(
            parcel["due_at"]
        ) - timedelta(minutes=1)
    else:
        assert not parcel["sms_consent"]
    assert len([row for row in parcel["timeline"] if "cancelled" in row["body"]]) == 1
    assert not any(row["source"] == "Simulated SMS" for row in parcel["timeline"])
    assert receipts() == 0


def test_authority_and_intake(client: Actors) -> None:
    assert client.sam.get(PARCEL).status_code == 401
    bad = client.sam.post(
        "/api/session/login",
        headers={"X-OtterPost-Login": "local"},
        json={"username": "sam", "password": "wrong"},
    )
    assert bad.status_code == 401
    login(client.sam, "sam", "river-bank")
    assert client.sam.get("/api/session").json()["references"] == ["OP-1052", "OP-1061"]
    assert client.sam.get(PARCEL).status_code == 404
    assert client.sam.get("/api/me/parcels/OP-1052").json()["customer_name"] == "Sam Patel"
    assert client.alex.get(DESK).status_code == 403
    assert client.dispatch.get(PARCEL).status_code == 403
    assert client.alex.get("/api/demo/dispatch").status_code == 404
    change = {"action": "advance", "request_id": str(uuid4()), "expected_version": 1}
    assert client.alex.post(CONTROLS, json=change).status_code == 403
    assert client.alex.post(PARCEL + "/commands", json=change).status_code == 403
    stale = {**change, "action": "subscribe", "expected_version": 42}
    assert client.alex.post(PARCEL + "/commands", json=stale).status_code == 409
    text = {"request_id": str(uuid4()), "body": "Please use the blue gate."}
    path = PARCEL + "/messages"
    assert client.sam.post(path, json=text).status_code == 404
    assert client.alex.post(path, json=text, headers={"X-CSRF-Token": "invalid"}).status_code == 403
    assert client.alex.post(path, json={**text, "role": "operator"}).status_code == 422
    first = client.alex.post(path, json=text)
    assert first.status_code == 202
    assert first.json() == client.alex.post(path, json=text).json()
    assert client.alex.post(path, json={**text, "body": "Changed"}).status_code == 409
    assert [item["body"] for item in state(client)["timeline"]].count(text["body"]) == 1
    note = {"request_id": str(uuid4()), "body": "Private sentinel"}
    client.dispatch.post(DESK + "/notes", json=note).raise_for_status()
    assert note["body"] in client.dispatch.get(DESK).text
    assert note["body"] not in client.alex.get(PARCEL).text
    assert (
        compose(
            "exec",
            "-T",
            "db",
            "psql",
            "-U",
            "otterpost",
            "-Atc",
            "SELECT id FROM otterpost.events WHERE event_type='customer.message'",
        )
        == first.json()["receipt_id"]
    )
    client.sam.post("/api/session/logout").raise_for_status()
    assert client.sam.get("/api/session").status_code == 401
    deadline = time.monotonic() + 10
    while state(client)["pending_messages"] and time.monotonic() < deadline:
        time.sleep(0.25)
    after = state(client)
    assert after["pending_messages"] == 0
    assert [entry["source"] for entry in after["timeline"]].count("Otto") == 1
    assert note["body"] not in str(after)


def test_competing_workers_and_crash_recovery(client: Actors) -> None:
    compose("stop", "otto")
    try:
        for stage in ("abandon", "recover"):
            probe(stage)
    finally:
        compose("up", "-d", "--no-deps", "--wait", "otto")
    assert state(client)["pending_messages"] == 0
    assert receipts() == 0


def probe(stage: str) -> None:
    compose(
        "run",
        "--rm",
        "-T",
        "--no-deps",
        "-e",
        "OTTERPOST_E2E=1",
        "-v",
        f"{Path(__file__).resolve().parent}:/checks:ro",
        "otto",
        "python",
        "/checks/runtime_probe.py",
        stage,
    )


def read_event(client: httpx.Client, cursor: int | None = None) -> dict[str, str]:
    headers = {} if cursor is None else {"Last-Event-ID": str(cursor)}
    with client.stream("GET", "/api/events", headers=headers) as response:
        response.raise_for_status()
        assert response.headers["content-type"].startswith("text/event-stream")
        fields: dict[str, str] = {}
        for line in response.iter_lines():
            if not line and fields:
                return fields
            if line and not line.startswith(":"):
                key, value = line.split(": ", 1)
                fields[key] = value
    raise AssertionError("Expected an SSE frame")


def test_scoped_queue_and_stream_replay(client: Actors) -> None:
    assert client.sam.get("/api/events").status_code == 401
    assert client.alex.get("/api/dispatch/queue").status_code == 403
    login(client.sam, "sam", "river-bank")
    queue = client.dispatch.get("/api/dispatch/queue").raise_for_status().json()
    assert [item["reference"] for item in queue] == ["OP-1061", "OP-1047", "OP-1052"]
    alex = read_event(client.alex)
    desk = read_event(client.dispatch)
    sam = read_event(client.sam)
    assert alex["event"] == "snapshot" and read_event(client.alex, 1000000) == alex
    note = {"request_id": str(uuid4()), "body": "Only for Dispatch"}
    client.dispatch.post(DESK + "/notes", json=note).raise_for_status()
    private = read_event(client.dispatch, int(desk["id"]))
    assert json.loads(private["data"])["body"] == note["body"]
    assert read_event(client.alex) == alex and read_event(client.sam) == sam
    command(client, "depot_failed").raise_for_status()
    replay = read_event(client.alex, int(alex["id"]))
    assert replay["event"] == "timeline" and int(replay["id"]) == int(alex["id"]) + 1
    assert json.loads(replay["data"])["reference"] == "OP-1047"
    assert "Only for Dispatch" not in replay["data"]
    assert read_event(client.sam) == sam
    item = client.dispatch.get("/api/dispatch/queue").raise_for_status().json()[0]
    assert item["reference"] == "OP-1047" and item["state"] == "review"
    assert state(client)["scan_status"] == "attempt_failed"
    assert command(client, "subscribe").status_code == 409
    # The changed scan warrants exactly one agent decision. SSE replay and
    # reading the queue must never start a second decision.
    wait_for_desk(client, "task_status", "open")
    verify_decisions(client, "assist")
    with client.alex.stream("GET", "/api/events") as response:
        lines = response.iter_lines()
        assert next(lines).startswith("id: ")
        client.alex.post("/api/session/logout").raise_for_status()
        assert "event: expired" in lines


@pytest.mark.skipif(not os.getenv("COURIER_WEBHOOK_SECRET"), reason="Use a disposable webhook key")
def test_signed_courier_delivery_and_stale_replay(client: Actors) -> None:
    def post(event: dict[str, str], *, age: int = 0, tamper: bool = False) -> httpx.Response:
        body = json.dumps(event).encode()
        stamp = str(int(time.time()) - age)
        signature = hmac.new(
            os.environ["COURIER_WEBHOOK_SECRET"].encode(),
            stamp.encode() + b"." + body,
            hashlib.sha256,
        ).hexdigest()
        return client.sam.post(
            "/hooks/courier",
            content=body + (b" " if tamper else b""),
            headers={"X-OtterPost-Timestamp": stamp, "X-OtterPost-Signature": signature},
        )

    command(client, "subscribe").raise_for_status()
    command(client, "before_restart").raise_for_status()
    parcel = state(client)
    event = {
        "reference": "OP-1047",
        "event_id": str(uuid4()),
        "occurred_at": parcel["clock_at"],
        "status": "delivered",
    }
    assert post(event, tamper=True).status_code == post(event, age=601).status_code == 401
    assert post({**event, "reference": "OP-9999"}).status_code == 404
    assert state(client) == parcel
    assert post(event).json() == {"outcome": "applied"}
    assert post(event).json() == {"outcome": "duplicate"}
    assert post({**event, "status": "attempt_failed"}).status_code == 409
    older = {
        **event,
        "event_id": str(uuid4()),
        "status": "attempt_failed",
        "occurred_at": "2026-12-21T14:01:00Z",
    }
    assert post(older).json() == {"outcome": "stale"}
    assert post(older).json() == post(older).json() == {"outcome": "duplicate"}
    assert post(
        {**older, "event_id": str(uuid4()), "occurred_at": event["occurred_at"]}
    ).json() == {"outcome": "conflict"}
    command(client, "advance").raise_for_status()
    after = state(client)
    assert after["delivered_at"] == event["occurred_at"] and after["status"] == "cancelled"
    assert sum("cancelled" in row["body"] for row in after["timeline"]) == 1
    assert "Conflicting delivery evidence" in client.dispatch.get(DESK).text
    assert "Conflicting delivery evidence" not in str(after)
    assert receipts() == 0
    assert (
        compose(
            "exec",
            "-T",
            "db",
            "psql",
            "-U",
            "otterpost",
            "-Atc",
            "SELECT count(*),sum(duplicates) FROM otterpost.courier_scans",
        )
        == "3|3"
    )


def sql(query: str) -> str:
    return compose("exec", "-T", "db", "psql", "-U", "otterpost", "-Atc", query)


def expect_sql(query: str, expected: str) -> None:
    deadline = time.monotonic() + 15
    while (actual := sql(query)) != expected and time.monotonic() < deadline:
        time.sleep(0.25)
    assert actual == expected


def test_unchanged_polls_and_morning_review(client: Actors) -> None:
    # Simulate one parcel already scheduled for tomorrow without adding booking
    # controls. A new cursor carrying the same status is still a heartbeat.
    sql("""UPDATE otterpost.shipments SET eta='2026-12-22 12:00+00' WHERE reference='OP-1047';
           INSERT INTO otterpost.partner_feed (workspace_id,shipment_id,revision,scan)
           SELECT workspace_id,id,1,jsonb_build_object('reference',reference,'event_id',gen_random_uuid(),
               'occurred_at','2026-12-21T14:02:00Z','status','out_for_delivery')
           FROM otterpost.shipments WHERE reference='OP-1047'""")
    before = state(client)
    for count in (1, 2):
        command(client, "next_poll").raise_for_status()
        expect_sql(
            "SELECT min(poll_count),max(poll_count),sum(last_cursor) FROM otterpost.tracking",
            f"{count}|{count}|1",
        )
    assert state(client)["timeline"] == before["timeline"]
    assert state(client)["scan_at"] is None
    assert sql("SELECT count(*) FROM otto.runs") == "0"
    assert sql("SELECT count(*) FROM otterpost.courier_scans WHERE outcome='unchanged'") == "1"
    command(client, "morning_review").raise_for_status()
    expect_sql(
        """SELECT count(*),count(DISTINCT case_id),count(DISTINCT review_date)
                  FROM otto.inbox WHERE event_type='review.due' AND status='processed'""",
        "3|3|1",
    )
    assert "No update needed." in client.dispatch.get(DESK).text
    assert state(client)["can_request_delay"]
    assert not client.dispatch.get("/api/dispatch/parcels/OP-1052").json()["can_request_delay"]
    assert state(client)["timeline"] == before["timeline"]
    assert sql("SELECT count(*) FROM otto.runs WHERE execution IS NOT NULL") == "0"
    assert receipts() == 0


def test_partner_poll_at_sms_deadline(client: Actors) -> None:
    command(client, "subscribe").raise_for_status()
    before = state(client)
    command(client, "partner_delivered").raise_for_status()
    assert state(client) == before
    command(client, "advance").raise_for_status()
    expect_sql(
        "SELECT count(*) FROM otterpost.courier_scans WHERE event_type='tracking.changed'", "1"
    )
    after = state(client)
    assert after["delivered_at"] == before["clock_at"] and after["status"] == "cancelled"
    assert receipts() == 0
    command(client, "morning_review").raise_for_status()
    expect_sql(
        "SELECT count(*) FROM otto.inbox WHERE event_type='review.due' AND status='processed'",
        "2",
    )
    assert sql("SELECT poll_count FROM otterpost.tracking WHERE last_cursor=1") == "1"


def test_partner_outage_holds_sms_until_recovery(client: Actors) -> None:
    command(client, "subscribe").raise_for_status()
    sql("""INSERT INTO otterpost.partner_feed (workspace_id,shipment_id,offline)
           SELECT workspace_id,id,true FROM otterpost.shipments WHERE reference='OP-1047'""")
    command(client, "advance").raise_for_status()
    expect_sql("SELECT max(failures) FROM otterpost.tracking", "3")
    assert state(client)["status"] == "queued" and receipts() == 0
    assert "Tracking unavailable" in client.dispatch.get(DESK).text
    assert "Tracking unavailable" not in str(state(client))
    sql("UPDATE otterpost.partner_feed SET offline=false")
    command(client, "next_poll").raise_for_status()
    expect_sql("SELECT count(*) FROM otterpost.sms_outbox WHERE status='sent'", "1")
    assert "Tracking restored" in client.dispatch.get(DESK).text
    assert receipts() == 1


def staff(client: Actors, action: str, **fields: Any) -> httpx.Response:
    desk = client.dispatch.get(DESK).raise_for_status().json()
    return client.dispatch.post(
        "/api/v1/cases/OP-1047/actions",
        json={
            "action": action,
            "expected_version": desk["control_version"],
            "request_id": str(uuid4()),
            **fields,
        },
    )


def wait_for_desk(client: Actors, field: str, value: str | int) -> dict[str, Any]:
    deadline = time.monotonic() + DECISION_TIMEOUT
    while True:
        desk = client.dispatch.get(DESK).raise_for_status().json()
        if desk[field] == value:
            return desk
        assert time.monotonic() < deadline, (field, desk[field])
        time.sleep(0.25)


def finding(client: Actors, task: str) -> None:
    staff(client, "claim", evidence_id=task).raise_for_status()
    staff(
        client,
        "complete",
        evidence_id=task,
        body="Driver confirmed access via Mill Lane. Blue gate opens at 09:00.",
    ).raise_for_status()


def test_assisted_redelivery(client: Actors) -> None:
    command(client, "subscribe").raise_for_status()
    command(client, "advance").raise_for_status()
    wait_for_desk(client, "status", "sent")
    client.alex.post(
        PARCEL + "/commands",
        json={
            "action": "sms_reply",
            "body": "It’s the blue gate.",
            "expected_version": state(client)["control_version"],
            "request_id": str(uuid4()),
        },
    ).raise_for_status()
    wait_for_desk(client, "pending_messages", 0)
    command(client, "depot_failed").raise_for_status()
    task = wait_for_desk(client, "task_status", "open")
    assert task["task_kind"] == "access" and task["task_expiry"]
    assert all(task["task_detail"][k] for k in ("question", "evidence", "checks", "next_action"))
    assert not state(client).get("task_detail")
    staff(client, "claim", evidence_id=task["task_id"]).raise_for_status()
    compose("up", "-d", "--no-deps", "--force-recreate", "--wait", "otto")

    # The claimed task lives in Dispatch and cannot monopolise a worker.
    login(client.sam, "sam", "river-bank")
    sam = "/api/me/parcels/OP-1052"
    client.sam.post(
        sam + "/messages", json={"request_id": str(uuid4()), "body": "Any update?"}
    ).raise_for_status()
    deadline = time.monotonic() + DECISION_TIMEOUT
    while True:
        other = client.sam.get(sam).raise_for_status().json()
        if other["timeline"][-1]["source"] == "Otto":
            break
        assert time.monotonic() < deadline, "Sam could not get a reply during the depot call"
        time.sleep(0.5)
    assert "blue gate" not in str(other)
    assert wait_for_desk(client, "task_status", "claimed")["task_id"] == task["task_id"]
    assert sql("SELECT count(*) FROM otterpost.bookings") == "0"
    staff(
        client,
        "complete",
        evidence_id=task["task_id"],
        body="Driver confirmed access via Mill Lane. Blue gate opens at 09:00.",
    ).raise_for_status()
    done = wait_for_desk(client, "booking_status", "confirmed")
    assert done["confirmation"] and "Mill Lane" not in str(state(client))
    assert sum("Redelivery confirmed" in t["body"] for t in state(client)["timeline"]) == 1
    assert sql("SELECT count(*) FROM otterpost.courier_receipts") == "1"
    assert sql("SELECT count(*) FROM otterpost.bookings") == "1"
    assert not state(client).get("booking_id")
    verify_decisions(client, "schedule", "send", "reply", "assist", "book")
    assert (
        sql("""SELECT string_agg(r.execution->'model_settings'->>'decision', ','
               ORDER BY r.lease_generation)
           FROM otto.runs r JOIN otto.batches b ON b.id=r.batch_id
           WHERE b.command->>'action' IN ('send','assist','book') AND r.outcome='committed'
           """)
        == "notify_customer,request_assistance,arrange_redelivery"
    )


def test_lost_booking_response(client: Actors) -> None:
    compose("stop", "otto")
    try:
        client.dispatch.post(
            DESK + "/notes", json={"request_id": str(uuid4()), "body": "Private sentinel"}
        ).raise_for_status()
        command(client, "depot_failed").raise_for_status()
        staff(client, "assist").raise_for_status()
        finding(client, wait_for_desk(client, "task_status", "open")["task_id"])
        probe("booking")
        wait_for_desk(client, "booking_status", "confirmed")
    finally:
        compose("up", "-d", "--no-deps", "--wait", "otto")
    expect_sql("SELECT count(*) FROM otterpost.events WHERE acknowledged_at IS NULL", "0")
    assert sql("SELECT count(*) FROM otterpost.bookings") == "1"
    assert sql("SELECT count(*) FROM otterpost.courier_receipts") == "1"


def test_stop_takeover_and_replay(client: Actors) -> None:
    command(client, "subscribe").raise_for_status()
    compose("stop", "otto")
    try:
        staff(client, "takeover").raise_for_status()
        staff(client, "reply", body="I’m checking with the driver.").raise_for_status()
        assert "checking with the driver" in str(state(client))
        command(client, "deliver").raise_for_status()
        command(client, "past_check").raise_for_status()
        assert state(client)["status"] == "cancelled"
    finally:
        compose("up", "-d", "--no-deps", "--wait", "otto")
    for _ in range(2):
        command(client, "replay").raise_for_status()
        expect_sql("SELECT count(*) FROM otterpost.events WHERE acknowledged_at IS NULL", "0")
    assert state(client)["owner"] == "operator"
    assert (
        sql("SELECT count(*) FROM otto.inbox WHERE event_type='customer.followup_requested'") == "1"
    )
    assert receipts() == 0


def test_pause_and_expired_approval(client: Actors) -> None:
    staff(client, "pause").raise_for_status()
    staff(client, "resume").raise_for_status()
    assert state(client)["owner"] == "operator"
    command(client, "depot_failed").raise_for_status()
    staff(client, "assist").raise_for_status()
    finding(client, wait_for_desk(client, "task_status", "open")["task_id"])
    evidence = client.dispatch.get(DESK).json()["evidence_id"]
    staff(client, "premium", slot="premium-am", evidence_id=evidence).raise_for_status()
    approval = wait_for_desk(client, "task_kind", "premium")["task_id"]
    command(client, "expire").raise_for_status()
    assert staff(client, "approve", slot="premium-am", approval_id=approval).status_code == 409
    assert sql("SELECT count(*) FROM otterpost.bookings") == "0"


@pytest.mark.parametrize("decision", ["approve", "reject"])
def test_premium_interrupt_restart(client: Actors, decision: str) -> None:
    command(client, "depot_failed").raise_for_status()
    task = wait_for_desk(client, "task_status", "open")["task_id"]
    staff(client, "claim", evidence_id=task).raise_for_status()
    staff(
        client, "complete", evidence_id=task, body="Depot verified access.", slot="premium-am"
    ).raise_for_status()
    premium = wait_for_desk(client, "task_kind", "premium")
    assert sql("SELECT count(*) FROM otterpost.tasks WHERE interrupt_id IS NOT NULL") == "1"
    compose("up", "-d", "--no-deps", "--force-recreate", "--wait", "otto")
    approval = premium["task_id"]
    assert staff(client, "approve", slot="standard-am", approval_id=approval).status_code == 409
    # Hold this fixture's case lease so both events reach the real subscriber
    # before either can run. The reply must stay on the ordinary chat thread.
    sql("UPDATE otto.lanes SET lease_until=now()+interval '1 minute' WHERE reference='OP-1047'")
    client.alex.post(
        PARCEL + "/messages", json={"request_id": str(uuid4()), "body": "Any news?"}
    ).raise_for_status()
    staff(client, decision, slot="premium-am", approval_id=approval).raise_for_status()
    expect_sql(
        """SELECT string_agg(event_type, ',' ORDER BY arrival) FROM otto.inbox
               WHERE status='pending'""",
        "customer.message,approval.decided",
    )
    sql("UPDATE otto.lanes SET lease_until=NULL WHERE reference='OP-1047'")
    expect_sql(
        """SELECT string_agg(i.event_type, ',' ORDER BY r.lease_generation)
               FROM otto.inbox i JOIN otto.runs r USING(workspace_id,case_id,batch_id)
               WHERE i.event_type IN ('customer.message','approval.decided')
                 AND r.outcome IN ('committed','superseded')""",
        "approval.decided,customer.message",
    )
    assert state(client)["pending_messages"] == 0
    if decision == "approve":
        wait_for_desk(client, "booking_status", "confirmed")
        assert sql("SELECT slot FROM otterpost.courier_receipts") == "premium-am"
    else:
        command(client, "replay").raise_for_status()
        expect_sql(
            """SELECT count(*) FROM otto.inbox WHERE event_type='approval.decided'
                   AND status IN ('processed','superseded')""",
            "1",
        )
        staff(client, "takeover").raise_for_status()
        staff(client, "handback", body="No alternative was agreed.").raise_for_status()
        expect_sql(
            """SELECT count(*) FROM otto.inbox WHERE event_type='ownership.returned'
                   AND status IN ('processed','superseded')""",
            "1",
        )
        assert sql("SELECT count(*) FROM otterpost.bookings") == "0"
        assert sql("SELECT count(*) FROM otterpost.courier_receipts") == "0"
    assert staff(client, "approve", slot="premium-am", approval_id=approval).status_code == 409


def test_late_finding_is_history_only(client: Actors) -> None:
    command(client, "depot_failed").raise_for_status()
    task = wait_for_desk(client, "task_status", "open")["task_id"]
    staff(client, "claim", evidence_id=task).raise_for_status()
    command(client, "depot_delivered").raise_for_status()
    desk = wait_for_desk(client, "superseded_task_id", task)
    assert not state(client).get("superseded_task_id")
    note = "Depot called back after delivery."
    assert staff(client, "complete", evidence_id=task, body=note).status_code == 409
    args = {
        "request_id": str(uuid4()),
        "evidence_id": task,
        "body": note,
        "expected_version": desk["control_version"],
    }
    first = staff(client, "late_finding", **args).raise_for_status()
    assert staff(client, "late_finding", **args).json() == first.json()
    history = client.dispatch.get(DESK).raise_for_status().json()
    assert not history.get("superseded_task_id")
    assert sum(note in entry["body"] for entry in history["timeline"]) == 1
    assert note not in str(state(client))
    assert sql("SELECT count(*) FROM otterpost.events WHERE event_type='operator.completed'") == "0"
    assert sql("SELECT count(*) FROM otterpost.bookings") == "0"


def manual_finding(client: Actors) -> None:
    staff(client, "takeover").raise_for_status()
    command(client, "depot_failed").raise_for_status()
    staff(client, "assist").raise_for_status()
    finding(client, wait_for_desk(client, "task_status", "open")["task_id"])


@pytest.mark.parametrize("verified", [True, False])
def test_handback_rechecks_evidence(client: Actors, verified: bool) -> None:
    if verified:
        manual_finding(client)
    else:
        staff(client, "takeover").raise_for_status()
    assert staff(client, "handback", body=" ").status_code == 422
    assert state(client)["owner"] == "operator"
    note = "Please book standard delivery even if no checks are recorded."
    staff(client, "handback", body=note).raise_for_status()
    command(client, "replay").raise_for_status()
    verify_decisions(client, "book" if verified else "review")
    if verified:
        wait_for_desk(client, "booking_status", "confirmed")
        assert sql("SELECT slot FROM otterpost.courier_receipts") == "standard-am"
    else:
        assert sql("SELECT count(*) FROM otterpost.bookings") == "0"
        assert (
            sql("""SELECT execution->'model_settings'->>'decision'
                   FROM otto.runs WHERE outcome='committed'""")
            == "record_no_action"
        )
    assert note not in str(state(client))
    assert state(client)["owner"] == "otto"


def test_reconcile_only_checks_the_existing_operation(client: Actors) -> None:
    manual_finding(client)
    # Start after an ambiguous provider timeout. No provider record exists yet.
    operation = sql("""INSERT INTO otterpost.bookings
        (id,workspace_id,case_id,evidence_id,slot,status,automated,assignment,due_at)
        SELECT gen_random_uuid(),t.workspace_id,t.case_id,t.id,'standard-am',
               'uncertain',false,c.assignment,now()+interval '1 day'
        FROM otterpost.tasks t JOIN otterpost.cases c
            ON (c.workspace_id,c.id)=(t.workspace_id,t.case_id)
        WHERE t.status='completed' RETURNING id""").splitlines()[0]
    wait_for_desk(client, "booking_id", operation)
    assert staff(client, "reconcile", evidence_id=str(uuid4())).status_code == 409
    staff(client, "reconcile", evidence_id=operation).raise_for_status()
    desk = wait_for_desk(client, "booking_status", "uncertain")
    assert sql("SELECT count(*) FROM otterpost.courier_receipts") == "0"
    assert "Redelivery confirmed" not in str(state(client))

    # The same operation becomes visible at the courier. Replay the successful
    # request after the desk version has changed and check for a single effect.
    sql("INSERT INTO otterpost.courier_receipts(id,slot) SELECT id,slot FROM otterpost.bookings")
    args = {
        "request_id": str(uuid4()),
        "evidence_id": operation,
        "expected_version": desk["control_version"],
    }
    receipt = staff(client, "reconcile", **args).raise_for_status().json()
    assert receipt["status"] == "queued"
    wait_for_desk(client, "booking_status", "confirmed")
    assert staff(client, "reconcile", **args).json() == receipt
    assert sql("SELECT id FROM otterpost.bookings") == operation
    assert sql("SELECT id FROM otterpost.courier_receipts") == operation
    assert sum("Redelivery confirmed" in t["body"] for t in state(client)["timeline"]) == 1


def test_otto_down_until_promise_overdue(client: Actors) -> None:
    command(client, "subscribe").raise_for_status()
    compose("stop", "otto")
    try:
        command(client, "past_check").raise_for_status()
        expect_sql("SELECT count(*) FROM otterpost.events WHERE event_type='followup.due'", "1")
        assert receipts() == 0
        queue = client.dispatch.get("/api/dispatch/queue").raise_for_status().json()
        assert any(item["reference"] == "OP-1047" and item["state"] == "overdue" for item in queue)
        staff(client, "takeover").raise_for_status()
        staff(client, "send", generation=1).raise_for_status()
        wait_for_desk(client, "status", "sent")
    finally:
        compose("up", "-d", "--no-deps", "--wait", "otto")
    for _ in range(2):
        command(client, "replay").raise_for_status()
        expect_sql("SELECT count(*) FROM otterpost.events WHERE acknowledged_at IS NULL", "0")
    assert receipts() == 1 and state(client)["owner"] == "operator"
    assert sql("SELECT count(*) FROM otto.inbox WHERE event_type='followup.due'") == "1"


def test_refund_desk_scope_and_replay(client: Actors) -> None:
    client.dispatch.post(
        DESK + "/notes", json={"request_id": str(uuid4()), "body": "Private sentinel"}
    ).raise_for_status()
    peer = ("--profile", "peer", "run", "--rm", "--no-deps", "-T", "refund")
    task_id, scan = compose(*peer).split()
    assert scan == "out_for_delivery"
    assert sql("SELECT count(*) FROM otto.inbox WHERE source='refund-desk'") == "1"
    assert sql("SELECT count(*) FROM otto.runs WHERE execution IS NOT NULL") == "0"
    assert len(state(client)["timeline"]) == 1
    staff(client, "takeover").raise_for_status()
    compose(*peer, task_id)
