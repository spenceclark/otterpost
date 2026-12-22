"""HTTP actors and independent database checks for recording rehearsals."""

import hashlib
import hmac
import json
import os
import subprocess
import time
from dataclasses import dataclass
from typing import Any
from uuid import uuid4

import httpx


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
    # Allow extra time for the first password check on parallel cold starts.
    # Workflow requests after sign-in retain the ordinary HTTP timeout.
    response = client.post(
        "/api/session/login",
        timeout=15,
        headers={"X-OtterPost-Login": "local"},
        json={"username": user, "password": password},
    )
    client.headers["X-CSRF-Token"] = response.raise_for_status().json()["csrf"]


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


def sql(query: str) -> str:
    return compose("exec", "-T", "db", "psql", "-U", "otterpost", "-Atc", query)


def expect_sql(query: str, expected: str) -> None:
    deadline = time.monotonic() + 15
    while (actual := sql(query)) != expected and time.monotonic() < deadline:
        time.sleep(0.25)
    assert actual == expected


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


def post_scan(
    client: Actors, event: dict[str, str], *, age: int = 0, tamper: bool = False
) -> httpx.Response:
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
