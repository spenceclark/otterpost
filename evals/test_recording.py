"""Black-box recording checks for a disposable, already running Compose project."""

import os
import subprocess
import time
from collections.abc import Iterator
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


@pytest.fixture
def client() -> Iterator[httpx.Client]:
    project = os.environ["COMPOSE_PROJECT_NAME"]
    assert project.startswith("otterpost_") and project.endswith("_check")
    address = compose("port", "backend", "8000")
    assert address.startswith("127.0.0.1:")
    compose("run", "--rm", "--no-deps", "migrate", "/db/reset-demo.sql")
    try:
        with httpx.Client(base_url=f"http://{address}", trust_env=False) as session:
            yield session
    finally:
        compose("run", "--rm", "--no-deps", "migrate", "/db/reset-demo.sql")


def command(client: httpx.Client, action: str, key: str | None = None) -> httpx.Response:
    return client.post(
        "/api/demo/commands",
        headers={"X-OtterPost-Demo": "local"},
        json={"action": action, "request_id": key or str(uuid4())},
    )


def state(client: httpx.Client) -> dict[str, Any]:
    return client.get("/api/demo/parcel").raise_for_status().json()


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


def test_replace_before_due(client: httpx.Client) -> None:
    key = str(uuid4())
    command(client, "subscribe", key).raise_for_status()
    command(client, "subscribe", key).raise_for_status()
    assert command(client, "cancel", key).status_code == 409
    command(client, "before_restart").raise_for_status()
    before = state(client)
    assert before["due_at"] == "2026-12-21T18:30:00Z"
    assert before["clock_at"] == "2026-12-21T18:20:00Z"
    assert len(before["timeline"]) == 3
    assert receipts() == 0
    original = compose("ps", "-q", "backend")
    compose("up", "-d", "--no-deps", "--force-recreate", "--wait", "backend")
    assert compose("ps", "-q", "backend") != original
    assert state(client) == before
    command(client, "advance").raise_for_status()
    deadline = time.monotonic() + 10
    while state(client)["status"] != "sent" and time.monotonic() < deadline:
        time.sleep(0.25)
    assert state(client)["status"] == "sent"
    assert [row["source"] for row in state(client)["timeline"]].count("Simulated SMS") == 1
    assert receipts() == 1


@pytest.mark.parametrize("stop", ["deliver", "cancel"])
def test_silence(client: httpx.Client, stop: str) -> None:
    command(client, "subscribe").raise_for_status()
    key = str(uuid4())
    for _ in range(3):
        command(client, stop, key).raise_for_status()
    command(client, "advance").raise_for_status()
    time.sleep(2.5)  # Allow both worker stages to run.
    client.get("/health/ready").raise_for_status()
    parcel = state(client)
    assert parcel["status"] == "cancelled"
    if stop == "deliver":
        assert parcel["delivered_at"] == "2026-12-21T18:29:00Z"
    else:
        assert not parcel["sms_consent"]
    assert len([row for row in parcel["timeline"] if "cancelled" in row["body"]]) == 1
    assert not any(row["source"] == "Simulated SMS" for row in parcel["timeline"])
    assert receipts() == 0
