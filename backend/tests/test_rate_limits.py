from collections import defaultdict, deque

import pytest
from fastapi import FastAPI, Response
from fastapi.testclient import TestClient
from otterpost.api import bff


@pytest.mark.parametrize(
    ("mode", "project", "e2e", "logins", "writes", "reads"),
    [
        ("local", "otterpost_ci_check", "1", 120, 360, 2400),
        ("local", "otterpost_ci_check", "0", 20, 60, 400),
        ("local", "otterpost_demo", "1", 20, 60, 400),
        ("local", "other_check", "1", 20, 60, 400),
        ("hosted", "otterpost_ci_check", "1", 20, 60, 400),
    ],
)
def test_per_client_limits(monkeypatch, mode, project, e2e, logins, writes, reads):
    monkeypatch.setenv("APP_ENV", mode)
    monkeypatch.setenv("COMPOSE_PROJECT_NAME", project)
    monkeypatch.setenv("OTTERPOST_E2E", e2e)
    monkeypatch.setattr(bff, "limits", defaultdict(deque))
    assert bff.request_limit("POST") == writes
    assert bff.request_limit("GET") == reads

    app = FastAPI()
    app.middleware("http")(bff.limit)

    @app.post("/api/session/login")
    async def login():
        return Response(status_code=204)

    with TestClient(app) as client:
        for _ in range(logins):
            assert client.post("/api/session/login").status_code == 204
        assert client.post("/api/session/login").status_code == 429
