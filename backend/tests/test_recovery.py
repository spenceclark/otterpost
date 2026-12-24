"""Session isolation, rate limits and hosted certificates."""

import asyncio
from typing import cast
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from otterpost import hosting
from otterpost.api import bff
from starlette.types import ASGIApp
from uvicorn._types import ASGI3Application
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware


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
