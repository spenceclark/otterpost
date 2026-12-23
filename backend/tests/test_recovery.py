"""Recovery decisions, relay supervision and session isolation without paid services."""

import asyncio
from types import SimpleNamespace
from typing import cast
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from otterpost import hosting
from otterpost.adapters.platform import Command
from otterpost.agent.harness import RunFailure
from otterpost.api import a2a_status, bff, delegation, peer
from otterpost.api.vendor import Vendor, trace_parent
from otterpost.runtime import worker
from starlette.requests import Request
from starlette.types import ASGIApp
from uvicorn._types import ASGI3Application
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware


@pytest.mark.parametrize(
    ("code", "prior", "outcome"),
    [
        (409, 0, "stale"),
        (409, 2, "failed"),
        (422, 0, "failed"),
        (429, 0, "retry"),
        (429, 2, "failed"),
        (500, 2, "failed"),
        (404, 0, "superseded"),
        (403, 0, "superseded"),
        (None, 2, "failed"),
    ],
)
def test_worker_bounds_retries(monkeypatch, code, prior, outcome):
    request_id = uuid4()
    cmd = Command(action="premium", request_id=request_id, expected_version=3, events=[uuid4()])
    batch = SimpleNamespace(
        reference="OP-1047", command=cmd.model_dump(), events=[{"payload": {}}], failures=prior
    )
    done = AsyncMock()
    monkeypatch.setattr(worker, "finish", done)
    monkeypatch.setattr(worker, "claim", AsyncMock(return_value=batch))
    client = AsyncMock()
    error = (
        RunFailure("premium")
        if code is None
        else httpx.HTTPStatusError(
            "status",
            request=httpx.Request("POST", "http://fixture"),
            response=httpx.Response(code, headers={"retry-after": "9"}),
        )
    )
    client.submit.side_effect = error
    service = worker.Workers(MagicMock(), MagicMock(), client)
    asyncio.run(service.process("worker"))
    assert done.await_args is not None
    assert done.await_args.args[2] == outcome
    assert client.submit.await_args.args[1].request_id == request_id
    if code == 429:
        assert done.await_args.kwargs["retry_after"] == 9


def test_relay_supervises_exceptions_and_honours_cancellation(monkeypatch):
    state = SimpleNamespace(worker=AsyncMock(), event_headers={})
    state.worker.get.return_value = httpx.Response(200, json={"ready": True})
    step = AsyncMock(side_effect=[ValueError("private sentinel"), asyncio.CancelledError()])
    monkeypatch.setattr(delegation, "forward", step)
    with pytest.raises(asyncio.CancelledError):
        asyncio.run(delegation.relay_loop(state))
    assert step.await_count == 2


def test_shared_reads_are_session_and_cursor_scoped(monkeypatch):
    monkeypatch.setattr(bff.app.state, "polls", {}, raising=False)
    client = AsyncMock()

    async def run():
        await asyncio.gather(*(bff.changes(client, "session", 3) for _ in range(10)))
        assert client.request.await_count == 1
        await bff.changes(client, "other", 3)
        await bff.changes(client, "session", 4)
        assert client.request.await_count == 3
        await asyncio.sleep(0.35)
        assert not bff.app.state.polls

    asyncio.run(run())


def test_trace_context_is_validated():
    valid = "00-" + "a" * 32 + "-" + "b" * 16 + "-01"
    for value in (valid, "00-" + "0" * 32 + "-" + "b" * 16 + "-01", "private sentinel"):
        request = Request({"type": "http", "headers": [(b"traceparent", value.encode())]})
        parent = delegation.parent_of(request)
        assert parent == (valid if value == valid else None)

        async def run(parent=parent):
            token = trace_parent.set(parent)
            try:
                async with httpx.AsyncClient(
                    base_url="http://vendor",
                    transport=httpx.MockTransport(
                        lambda req: httpx.Response(200, json=dict(req.headers))
                    ),
                ) as client:
                    headers = await Vendor(client, "").request("/example")
                    assert headers.get("traceparent") == parent
            finally:
                trace_parent.reset(token)

        asyncio.run(run())


def test_polling_gap_is_retryable_on_both_peer_bindings():
    app = FastAPI()
    app.include_router(peer.router)
    app.include_router(a2a_status.router)
    app.state.refund_auth = "Bearer fixture"
    platform = AsyncMock()
    platform.eligible.return_value = []
    app.state.workers = SimpleNamespace(platform=platform)
    client = TestClient(app)
    for path in ("/peer/tasks/", "/a2a/tasks/"):
        result = client.get(
            path + str(uuid4()), headers={"Authorization": "Bearer fixture", "A2A-Version": "1.0"}
        )
        assert result.status_code == 503 and result.headers["Retry-After"] == "2"
    assert platform.read.await_count == 2


def test_proxy_buckets_respect_trusted_hop_and_expire(monkeypatch):
    from collections import defaultdict, deque

    from fastapi.responses import Response

    monkeypatch.setattr(bff, "limits", defaultdict(deque))
    monkeypatch.setattr(bff, "next_sweep", 0)
    now = 100
    monkeypatch.setattr(bff, "monotonic", lambda: now)
    app = FastAPI()
    app.middleware("http")(bff.limit)

    @app.post("/api/session/login")
    async def endpoint():
        return Response(status_code=204)

    proxy = cast(
        ASGIApp, ProxyHeadersMiddleware(cast(ASGI3Application, app), trusted_hosts=["192.0.2.1"])
    )
    trusted = TestClient(proxy, client=("192.0.2.1", 8000))
    direct = TestClient(proxy, client=("192.0.2.2", 8000))
    for _ in range(21):
        trusted.post("/api/session/login", headers={"X-Forwarded-For": "192.0.2.3"})
    assert (
        trusted.post("/api/session/login", headers={"X-Forwarded-For": "192.0.2.3"}).status_code
        == 429
    )
    assert (
        trusted.post("/api/session/login", headers={"X-Forwarded-For": "192.0.2.4"}).status_code
        == 204
    )
    assert (
        direct.post("/api/session/login", headers={"X-Forwarded-For": "192.0.2.3"}).status_code
        == 204
    )
    now += 61
    direct.post("/api/session/login")
    assert list(bff.limits) == [("192.0.2.2", "login")]


def test_hosted_ca_is_reused_and_cleanup_registered(monkeypatch, tmp_path):
    monkeypatch.setenv("DB_CA_PEM", "synthetic certificate")
    monkeypatch.setattr(hosting.tempfile, "tempdir", str(tmp_path))
    register = MagicMock()
    monkeypatch.setattr(hosting.atexit, "register", register)
    hosting.ca_file.cache_clear()
    try:
        monkeypatch.setenv("APP_ENV", "hosted")
        monkeypatch.setenv("PGSSLROOTCERT", "")
        monkeypatch.setenv("OTTO_DSN", "postgresql://otto_app@db:5432/demo?sslmode=verify-full")
        first = hosting.database("OTTO_DSN", "otto_app")
        assert first == hosting.database("OTTO_DSN", "otto_app")
        assert "sslmode=verify-full" in first and "sslrootcert=" in first
        assert len(list(tmp_path.iterdir())) == 1
        register.assert_called_once()
        register.call_args.args[0](**register.call_args.kwargs)
        assert not list(tmp_path.iterdir())
        hosting.ca_file.cache_clear()
        register.side_effect = RuntimeError("Shutdown registration failed")
        with pytest.raises(RuntimeError):
            hosting.ca_file()
        assert not list(tmp_path.iterdir())
    finally:
        hosting.ca_file.cache_clear()
