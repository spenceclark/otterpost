"""Black-box recording checks for a disposable, already running Compose project."""

import asyncio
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
    address = compose("port", "backend", "8000")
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
        deadline = time.monotonic() + (85 if os.getenv("MODEL_PROVIDER") == "openrouter" else 15)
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
    original = compose("ps", "-q", "backend")
    compose("up", "-d", "--no-deps", "--force-recreate", "--wait", "backend")
    assert compose("ps", "-q", "backend") != original
    assert state(client) == before
    # Trigger a second graph turn after replacing the application. Verify the
    # same Postgres thread produced two different final checkpoints.
    client.dispatch.post(
        DESK + "/notes", json={"request_id": str(uuid4()), "body": "Private sentinel"}
    ).raise_for_status()
    client.alex.post(
        PARCEL + "/messages",
        json={"request_id": str(uuid4()), "body": "Where’s my parcel?"},
    ).raise_for_status()
    deadline = time.monotonic() + (85 if live else 15)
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
           FROM otterpost.runs WHERE outcome='committed' AND execution IS NOT NULL""",
    )
    threads, checkpoints, calls, adapter = runs.split("|")
    assert (threads, checkpoints) == ("1", "2") and int(calls) >= 2
    assert adapter == ("openrouter" if live else "scripted")
    if live:
        print(f"OpenRouter scheduled {due:%H:%M}, resumed one thread across two decisions.")
    command(client, "advance").raise_for_status()
    deadline = time.monotonic() + 10
    while state(client)["status"] != "sent" and time.monotonic() < deadline:
        time.sleep(0.25)
    assert state(client)["status"] == "sent"
    assert [row["source"] for row in state(client)["timeline"]].count("Simulated SMS") == 1
    assert receipts() == 1
    if os.getenv("OTTERPOST_TRACE_CHECK") == "1":
        from agent.langchain.hosted import verify_hosted

        assert live and not any(row.get("trace_id") for row in state(client)["timeline"])
        entries = client.dispatch.get(DESK).raise_for_status().json()["timeline"]
        trace_ids = list(dict.fromkeys(row["trace_id"] for row in entries if row["trace_id"]))
        assert len(trace_ids) == 2 and entries[-1]["trace_id"] == trace_ids[0]
        path = f"{DESK}/traces/{trace_ids[0]}"
        assert client.alex.get(path).status_code == 403
        assert client.dispatch.get(path.replace("OP-1047", "OP-1052")).status_code == 404
        billing = compose(
            "exec",
            "-T",
            "db",
            "psql",
            "-U",
            "otterpost",
            "-Atc",
            """SELECT (SELECT simulated_receipt FROM otterpost.sms_outbox WHERE status='sent'),
                      count(*), count(cost_usd), sum(cost_usd)
               FROM otterpost.inference_calls i JOIN otterpost.runs r USING (batch_id)
               WHERE r.outcome='committed'""",
        )
        receipt, total, settled, cost = billing.split("|")
        assert total == settled and int(total) >= 4
        asyncio.run(verify_hosted(trace_ids, receipt, Decimal(cost)))
        link = client.dispatch.get(path, timeout=15)
        assert link.status_code == 307 and trace_ids[0] in link.headers["location"]
        print("Private decision link", link.headers["location"])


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
    assert client.sam.get("/api/session").json()["references"] == ["OP-1052"]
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
            "SELECT id FROM otterpost.inbox WHERE event_type='customer.message'",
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
    # The fixture enforces the disposable project name and resets before/after.
    compose("stop", "backend")
    try:
        for stage in ("abandon", "recover"):
            compose(
                "run",
                "--rm",
                "-T",
                "--no-deps",
                "-e",
                "OTTERPOST_E2E=1",
                "-v",
                f"{Path(__file__).resolve().parent}:/checks:ro",
                "backend",
                "python",
                "/checks/runtime_probe.py",
                stage,
            )
    finally:
        compose("up", "-d", "--no-deps", "--wait", "backend")
    assert state(client)["pending_messages"] == 0
    assert receipts() == 0
