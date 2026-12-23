"""Exercise the real subscriber with a local inbox stand-in and no provider calls."""

import asyncio
from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import UUID, uuid4

import httpx
import pytest
from otterpost.api.ingress import app
from otterpost.domain.contracts import OperatorFeedback


@pytest.fixture
def feedback():
    case = str(uuid4())
    return {
        "schema_version": 1,
        "source": "platform",
        "event_type": "operator.feedback",
        "case_id": case,
        "correlation_id": case,
        "workspace_id": str(uuid4()),
        "event_id": str(uuid4()),
        "causation_id": str(uuid4()),
        "actor_kind": "operator",
        "actor_id": str(uuid4()),
        "occurred_at": "2026-12-21T18:30:00Z",
        "reference": "OP-1047",
        "case_version": 9,
        "assignment": 3,
        "sequence": 12,
        "payload": {"trace_id": str(uuid4()), "rating": "needs_review"},
    }


@pytest.fixture
def subscriber(monkeypatch):
    planner, pool = Mock(), Mock()
    monkeypatch.setattr(app.state, "planner", planner, raising=False)
    monkeypatch.setattr(app.state, "pool", pool, raising=False)
    monkeypatch.setattr(app.state, "auth", "Bearer test", raising=False)
    return pool, planner


async def post(event, auth="Bearer test"):
    async with httpx.AsyncClient(
        base_url="http://otto", transport=httpx.ASGITransport(app=app)
    ) as client:
        return await client.post(
            "/events",
            headers={"authorization": auth, "traceparent": f"00-{'a' * 32}-{'b' * 16}-01"},
            json=event,
        )


@pytest.mark.parametrize(
    ("kind", "payload"),
    [
        ("customer.message", {"channel": "sms", "body": "Hi", "from": "private sentinel"}),
        ("customer.followup_requested", {"channel": "sms", "body": "private sentinel"}),
        ("approval.decided", {"channel": "sms", "body": "private sentinel"}),
    ],
)
def test_sms_rejects_transport_fields_and_permission_changes(subscriber, feedback, kind, payload):
    pool, _ = subscriber
    event = {**feedback, "actor_kind": "customer", "event_type": kind, "payload": payload}
    response = asyncio.run(post(event))
    assert response.status_code == 422
    assert "private sentinel" not in response.text
    pool.connection.assert_not_called()


def test_feedback_commit_then_export_once_without_inference(subscriber, feedback):
    pool, planner = subscriber
    markers = []
    committed = set()

    async def execute(sql, args):
        if "INSERT INTO otto.inbox" in sql:
            markers.append(args)
            return SimpleNamespace(rowcount=int(args[4] not in committed))

    @asynccontextmanager
    async def connection():
        yield SimpleNamespace(execute=execute)
        if not committed:
            planner.traces.operator_feedback.assert_not_called()
        committed.add(markers[-1][4])

    pool.connection.side_effect = connection
    for event in (feedback, feedback, {**feedback, "event_id": str(uuid4())}):
        assert asyncio.run(post(event)).json() == {"accepted": True}
    receipt = UUID(feedback["causation_id"])
    assert committed == {receipt}
    for marker in markers:
        assert marker[3:6] == ("platform.feedback", receipt, None)
        assert marker[9].obj == {} and marker[-3:] == ("processed", None, None)
    planner.traces.operator_feedback.assert_called_once_with(
        OperatorFeedback.model_validate(feedback["payload"]), receipt
    )
    planner.assert_not_called()


def test_feedback_commit_failure_never_exports(subscriber, feedback):
    pool, planner = subscriber

    @asynccontextmanager
    async def connection():
        async def execute(*args):
            return SimpleNamespace(rowcount=1)

        yield SimpleNamespace(execute=execute)
        raise RuntimeError("inbox rollback")

    pool.connection.side_effect = connection
    with pytest.raises(RuntimeError, match="inbox rollback"):
        asyncio.run(post(feedback))
    planner.traces.operator_feedback.assert_not_called()


def test_invalid_feedback_never_reaches_storage_or_export(subscriber, feedback, caplog):
    pool, planner = subscriber
    assert asyncio.run(post(feedback, auth="Bearer wrong")).status_code == 401
    for invalid in (
        {"comment": "private sentinel"},
        {"payload": "private sentinel"},
        {"actor_kind": "customer"},
        {"actor_id": None},
        {"correlation_id": str(uuid4())},
        {"event_id": str(UUID(int=0))},
        {"causation_id": str(UUID(int=0))},
        {"payload": {}},
        *(
            {"payload": {**feedback["payload"], **extra}}
            for extra in (
                {"trace_id": "private sentinel"},
                {"trace_id": str(UUID(int=0))},
                {"rating": "private sentinel"},
                {"comment": "private sentinel"},
                {"body": "private sentinel"},
                {"score": 1},
            )
        ),
    ):
        response = asyncio.run(post({**feedback, **invalid}))
        assert response.status_code == 422
        assert "private sentinel" not in response.text
    assert "private sentinel" not in caplog.text
    pool.connection.assert_not_called()
    planner.traces.operator_feedback.assert_not_called()
