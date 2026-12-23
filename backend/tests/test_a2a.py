"""Exercise the real A2A dispatcher, including failure paths, without a network."""

from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from otterpost.api import a2a_status, peer

AUTH = {"Authorization": "Bearer fixture", "A2A-Version": "1.0"}
SEND = "/a2a/message:send"


@pytest.fixture
def client():
    app = FastAPI()
    app.state.refund_auth = AUTH["Authorization"]
    app.include_router(a2a_status.router)
    return TestClient(app)


def message():
    return {
        "message": {
            "messageId": str(uuid4()),
            "role": "ROLE_USER",
            "parts": [{"data": {"reference": "OP-1047"}}],
        },
        "configuration": {"returnImmediately": True},
    }


def test_card_is_private_to_the_worker_network_and_cannot_redirect_a_token(client):
    response = client.get("/.well-known/agent-card.json", headers={"Host": "other.invalid"})
    assert response.status_code == 200 and "other.invalid" not in response.text
    assert "OP-1047" not in response.text and "fixture" not in response.text
    card = response.json()
    assert [s["id"] for s in card["skills"]] == ["shipment-status"]
    assert card["supportedInterfaces"][0]["protocolBinding"] == "HTTP+JSON"
    assert card["securitySchemes"]["partner"]["httpAuthSecurityScheme"]["scheme"] == "bearer"


def test_auth_before_body_or_case_access(client):
    task = f"/a2a/tasks/{uuid4()}"
    for headers in [
        {},
        {"Authorization": "Bearer another-peer"},
        [("Authorization", "Bearer fixture")] * 2,
    ]:
        assert client.post(SEND, content=b"{", headers=headers).status_code == 401
        assert client.get(task, headers=headers).status_code == 401
    assert client.post(SEND, content=b"x" * 4097, headers=AUTH).status_code == 413
    assert client.get("/a2a/tasks", headers=AUTH).status_code == 404
    assert client.post(task + ":cancel", headers=AUTH).status_code in (404, 405)


@pytest.mark.parametrize(
    "invalid",
    [
        {"role": "ROLE_AGENT"},
        {"taskId": str(uuid4())},
        {"contextId": str(uuid4())},
        {"metadata": {"actor": "private-sentinel"}},
        {"parts": [{"text": "private-sentinel"}]},
        {"parts": [{"data": {"reference": "OP-1047", "refund": True}}]},
        {"parts": [{"data": {"reference": "OP-1047", "peer_id": "admin"}}]},
        {"parts": [{"data": {"reference": "OP-1047"}}, {"text": "private-sentinel"}]},
        {"messageId": "not-an-id"},
    ],
)
def test_only_the_status_skill_can_be_submitted(client, monkeypatch, invalid):
    data = message()
    data["message"].update(invalid)
    admit = AsyncMock()
    monkeypatch.setattr(peer, "admit", admit)
    response = client.post(SEND, json=data, headers=AUTH)
    assert response.status_code == 400 and "private-sentinel" not in response.text
    admit.assert_not_awaited()


def test_no_push_no_blocking_no_other_versions(client):
    data = message()
    for config in (
        {},
        {"returnImmediately": False},
        {
            "returnImmediately": True,
            "taskPushNotificationConfig": {"url": "https://invalid.example"},
        },
    ):
        assert (
            client.post(SEND, json={**data, "configuration": config}, headers=AUTH).status_code
            == 400
        )
    assert client.post(SEND, json=data, headers={**AUTH, "A2A-Version": "0.3"}).status_code >= 400


def test_task_has_a_minimal_artifact_and_revocation_is_rechecked(client, monkeypatch):
    task = uuid4()
    evidence = peer.StatusEvidence.model_validate(
        {"scan": "unknown", "as_of": "2026-12-21T14:00:00Z"}
    )
    monkeypatch.setattr(
        peer,
        "admit",
        AsyncMock(side_effect=[(task, "pending", None), (task, "completed", evidence)]),
    )
    monkeypatch.setattr(
        peer,
        "lookup",
        AsyncMock(
            side_effect=[
                ("pending", None),
                ("completed", evidence),
                HTTPException(404),
            ]
        ),
    )
    data = message()
    response = client.post(SEND, json=data, headers=AUTH)
    assert response.status_code == 200
    assert response.json()["task"]["status"]["state"] == "TASK_STATE_SUBMITTED"
    path = f"/a2a/tasks/{task}"
    assert "artifacts" not in client.get(path, headers=AUTH).json()
    result = client.get(path, headers=AUTH).json()
    assert set(result) == {"id", "contextId", "status", "artifacts"}
    assert result["artifacts"][0]["parts"][0]["data"] == {
        "scan": "unknown",
        "as_of": "2026-12-21T14:00:00Z",
    }
    assert client.post(SEND, json=data, headers=AUTH).json()["task"] == result
    denied = client.get(path, headers=AUTH)
    assert denied.status_code == 404 and "artifacts" not in denied.text
