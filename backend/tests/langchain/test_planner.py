"""Exercise the compiled graph offline. Never contact a model or tracing service."""

import asyncio
import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, Mock
from uuid import uuid4

import httpx2
import pytest
from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langgraph.checkpoint.memory import InMemorySaver
from langsmith.schemas import LangSmithInfo
from openrouter.chat import Chat
from otterpost.agent.harness import DEFAULT_BUDGET, BudgetExhausted, RunFailure
from otterpost.agent.langchain import traces
from otterpost.agent.langchain.graph import reported_cost
from otterpost.agent.langchain.models import AgentSettings, ScriptedChat, build_model
from otterpost.agent.langchain.planner import OttoPlanner, config
from otterpost.domain.contracts import CaseKey, CustomerMessage, OperatorFeedback
from otterpost.domain.promise import Entry, Snapshot
from otterpost.runtime.batches import Batch
from pydantic import SecretStr


def make_batch(*, delay: bool = False) -> Batch:
    now = datetime(2026, 12, 21, 14, tzinfo=UTC)
    key = CaseKey(workspace_id=uuid4(), case_id=uuid4())
    case = Snapshot(
        reference="OP-1047",
        control_version=1,
        owner="otto",
        customer_name="Private name",
        clock_at=now,
        eta=now + timedelta(hours=4),
        sms_consent=delay,
        status=None,
        delivered_at=None,
        due_at=None,
        pending_messages=1,
        timeline=[Entry(sequence=1, occurred_at=now, source="Dispatch", body="Private note")],
    )
    message = CustomerMessage(
        scope=key,
        event_id=uuid4(),
        external_id=uuid4(),
        actor_id=uuid4(),
        occurred_at=now,
        event_type="customer.followup_requested" if delay else "customer.message",
        body="Delivery question? Customer sentinel",
    )
    return Batch(key, uuid4(), uuid4(), 1, case, (message,), None)


def offline() -> AgentSettings:
    return AgentSettings(
        model_provider="scripted",
        openrouter_api_key=None,
        langsmith_tracing=False,
        langsmith_api_key=None,
    )


def test_completed_turn_is_reused_and_the_next_turn_reads_again():
    async def check():
        batch = make_batch()
        saver = InMemorySaver()
        first = await OttoPlanner(offline(), saver)(batch)
        assert first.execution and first.execution.model_calls == first.execution.tool_calls == 2
        assert first.reply and "18:00" in first.reply
        # Recompile against the same saver to rule out an in-process model cache.
        planner = OttoPlanner(offline(), saver)
        again = await planner(batch)
        assert again.execution and again.execution.restored and not again.execution.model_calls
        assert again.execution.checkpoint_id == first.execution.checkpoint_id
        message = batch.messages[0].model_copy(update={"event_id": uuid4(), "body": "Thanks"})
        next_plan = await planner(replace(batch, batch_id=uuid4(), messages=(message,)))
        assert next_plan.execution and next_plan.execution.tool_calls == 2
        state = await planner.graph.aget_state(config(batch.thread_id))
        messages = state.values["messages"]
        assert len([m for m in messages if isinstance(m, HumanMessage)]) == 2
        assert "Private" not in str(state.values)

    asyncio.run(check())


@pytest.mark.parametrize(
    ("tool", "args"),
    [
        ("execute", {}),
        ("stage_reply", {"reply": "received"}),
        ("get_case", {"case_id": "other"}),
        ("schedule_follow_up", {"minutes": 30}),
        ("get_case", {}),
    ],
)
def test_rejects_unavailable_tools_extra_arguments_and_unbounded_reads(monkeypatch, tool, args):
    calls = 0

    # Bypass the cooperative fixture. A model may emit a tool it was never offered.
    def generate(*_args, **_kwargs):
        nonlocal calls
        calls += 1
        message = AIMessage(
            content="",
            tool_calls=[{"id": uuid4().hex, "name": tool, "args": args, "type": "tool_call"}],
        )
        return ChatResult(generations=[ChatGeneration(message=message)])

    monkeypatch.setattr(ScriptedChat, "_generate", generate)
    with pytest.raises(RunFailure):
        asyncio.run(OttoPlanner(offline(), InMemorySaver())(make_batch()))
    assert calls == (DEFAULT_BUDGET.model_calls if tool == "get_case" and not args else 1)


def test_no_implicit_fallback_when_live_key_is_missing():
    with pytest.raises(ValueError, match="OPENROUTER_API_KEY"):
        build_model(AgentSettings(model_provider="openrouter", openrouter_api_key=None))


@pytest.mark.parametrize("cost", [None, "NaN", -1, "n/a", "Infinity"])
def test_invalid_cost_keeps_the_reservation(cost):
    assert reported_cost(AIMessage(content="", response_metadata={"cost": cost})) is None


def test_missing_or_exhausted_budget_blocks_provider(monkeypatch):
    settings = AgentSettings(
        model_provider="openrouter",
        openrouter_api_key=SecretStr("fixture"),
        langsmith_tracing=False,
    )
    with pytest.raises(ValueError, match="ledger"):
        OttoPlanner(settings, InMemorySaver())
    ledger = AsyncMock()
    ledger.reserve.side_effect = BudgetExhausted()
    send = AsyncMock()
    monkeypatch.setattr(Chat, "send_async", send)
    with pytest.raises(BudgetExhausted):
        asyncio.run(OttoPlanner(settings, InMemorySaver(), ledger)(make_batch()))
    send.assert_not_awaited()
    ledger.settle.assert_not_awaited()


def test_unknown_transport_outcome_keeps_the_reservation(monkeypatch):
    settings = AgentSettings(
        model_provider="openrouter",
        openrouter_api_key=SecretStr("fixture"),
        langsmith_tracing=False,
    )
    ledger = AsyncMock()
    ledger.reserve.return_value = uuid4()
    monkeypatch.setattr(Chat, "send_async", AsyncMock(side_effect=TimeoutError()))
    with pytest.raises(RunFailure):
        asyncio.run(OttoPlanner(settings, InMemorySaver(), ledger)(make_batch()))
    ledger.reserve.assert_awaited_once()
    ledger.settle.assert_not_awaited()


def test_openrouter_two_calls_and_metadata_only_export(monkeypatch):
    # Replace only the network methods. Exercise actual LangChain tool schemas,
    # OpenRouter message conversion and the Deep Agents middleware in both calls.
    requests: list[dict[str, Any]] = []
    exports: list[dict[str, Any]] = []

    async def send_async(self, **kwargs):
        requests.append(kwargs)
        name, args = (
            ("get_case", "{}") if len(requests) == 1 else ("schedule_follow_up", '{"minutes":45}')
        )
        message = {
            "role": "assistant",
            "content": "Private prose",
            "reasoning": "Private reasoning",
            "tool_calls": [
                {
                    "id": uuid4().hex,
                    "type": "function",
                    "function": {"name": name, "arguments": args},
                }
            ],
        }
        return {
            "model": "returned-fixture",
            "provider": "example",
            "usage": {
                "prompt_tokens": 100,
                "completion_tokens": 10,
                "total_tokens": 110,
                "cost": 0.000045,
            },
            "choices": [{"message": message, "finish_reason": "tool_calls"}],
        }

    def capture(self, method, url, **kwargs):
        # Inspect what LangSmith actually serialises. No credentials or data
        # leave the process, even with tracing enabled on the test planner.
        assert method == "POST" and url.endswith("/runs")
        exports.append(json.loads(kwargs["request_kwargs"]["data"]))

    monkeypatch.setattr(Chat, "send_async", send_async)
    monkeypatch.setattr(traces.Client, "request_with_retries", capture)
    settings = AgentSettings(
        model_provider="openrouter",
        openrouter_api_key=SecretStr("fixture-key"),
        langsmith_api_key=SecretStr("fixture-key"),
        langsmith_tracing=True,
    )

    async def check():
        ledger = AsyncMock()
        ledger.reserve.return_value = uuid4()
        planner = OttoPlanner(settings, InMemorySaver(), ledger)
        batch = make_batch(delay=True)
        plan = await planner(batch)
        await planner.traces.close()
        assert plan.follow_ups[0].due_at == batch.case.eta + timedelta(minutes=45)
        assert plan.follow_ups[0].evidence_ids == (batch.messages[0].event_id,)
        assert plan.execution and plan.execution.provider == "example"
        assert plan.execution.returned_model == "returned-fixture"
        assert plan.execution.cost_usd == Decimal("0.000090")
        assert ledger.reserve.await_count == ledger.settle.await_count == 2
        ledger.settle.assert_awaited_with(ledger.reserve.return_value, Decimal("0.000045"), 100, 10)
        assert all(r["provider"]["max_price"]["request"] == 0 for r in requests)
        assert len(requests) == 2 and "Private" not in str(requests)
        assert all(r["tool_choice"] == "required" for r in requests)
        assert all(r["retries"] is None and r["reasoning"] == {"effort": "none"} for r in requests)
        assert [{t["function"]["name"] for t in r["tools"]} for r in requests] == [
            {"get_case"},
            {"get_case", "schedule_follow_up"},
        ]
        state = await planner.graph.aget_state(config(batch.thread_id))
        assert "Private" not in str(state.values)
        assert len(exports) == 1 and exports[0]["id"] == str(plan.execution.trace_id)
        assert exports[0]["inputs"] == {} and "runtime" not in exports[0]["extra"]
        assert exports[0]["extra"]["metadata"]["batch_id"] == str(batch.batch_id)
        assert all(s not in str(exports) for s in ("Private", "Customer sentinel", "fixture-key"))

    asyncio.run(check())


@pytest.mark.parametrize(
    "args",
    [
        {"reply": "Your booking is confirmed."},
        {"reply": "received", "follow_ups": []},
        {"reply": "received", "destination": "Phone sentinel"},
    ],
)
def test_reject_untrusted_reply_after_a_valid_read(monkeypatch, args):
    original = ScriptedChat._generate

    def generate(self, messages, *pos, **kwargs):
        result = original(self, messages, *pos, **kwargs)
        message = result.generations[0].message
        if isinstance(message, AIMessage) and message.tool_calls[0]["name"] == "stage_reply":
            message.tool_calls[0]["args"] = args
        return result

    monkeypatch.setattr(ScriptedChat, "_generate", generate)
    with pytest.raises(RunFailure):
        asyncio.run(OttoPlanner(offline(), InMemorySaver())(make_batch()))


@pytest.mark.parametrize(
    ("rating", "key", "score"),
    [
        (None, "simulated_sms_sent", 1),
        (None, "twilio_sms_sent", 1),
        ("helpful", "operator_helpful", 1),
        ("needs_review", "operator_helpful", 0),
    ],
)
def test_receipt_feedback_serializes_project_and_stable_receipt_id(monkeypatch, rating, key, score):
    project_id, trace_id, receipt_id = uuid4(), uuid4(), uuid4()
    requests = []

    def capture(self, method, url, **kwargs):
        # Exercise the installed SDK serializer without contacting LangSmith.
        requests.append((method, url, json.loads(kwargs["request_kwargs"]["data"])))

    lookups = []

    async def lookup_project(self, request, **kwargs):
        # Check the actual route chosen by the SDK, including its API version.
        lookups.append((request.method, request.url.path, dict(request.url.params)))
        # Let the second receipt arrive while the first lookup is in flight.
        await asyncio.sleep(0)
        return httpx2.Response(
            200, request=request, json={"items": [{"id": str(project_id), "name": "desk"}]}
        )

    monkeypatch.setattr(traces.Client, "info", LangSmithInfo(version="0.18.2"))
    monkeypatch.setattr(httpx2.AsyncClient, "send", lookup_project)
    monkeypatch.setattr(traces.Client, "request_with_retries", capture)
    settings = AgentSettings(
        langsmith_tracing=True, langsmith_api_key=SecretStr("fixture-key"), langsmith_project="desk"
    )

    async def check():
        exporter = traces.Traces(settings)
        for _ in range(2):
            if rating is None:
                exporter.receipt(trace_id, receipt_id, twilio=key == "twilio_sms_sent")
            else:
                feedback = OperatorFeedback(trace_id=trace_id, rating=rating)
                exporter.operator_feedback(feedback, receipt_id)
        await exporter.close()

    asyncio.run(check())
    assert lookups == [
        ("GET", "/api/v2/sessions", {"name": "desk", "include_stats": "false", "page_size": "1"})
    ]
    assert len(requests) == 2
    for method, url, body in requests:
        assert method == "POST" and url.endswith("/feedback")
        assert body["session_id"] == str(project_id) and "project_id" not in body
        assert body["id"] == str(receipt_id) and body["run_id"] == str(trace_id)
        assert body["key"] == key and body["score"] == score
        assert not body.get("comment") and not body.get("value")
        if rating:
            assert rating not in str({k: v for k, v in body.items() if k != "key"})
        assert body["extend_trace_retention"] is False
        assert "fixture-key" not in str(body)


@pytest.mark.parametrize("names, cursor", [([], None), (["other"], None), (["desk"], "more")])
def test_project_lookup_requires_one_exact_match(names, cursor):
    client = Mock()
    items = [SimpleNamespace(name=name, id=str(uuid4())) for name in names]
    client.sessions.list_v2 = AsyncMock(
        return_value=SimpleNamespace(items=items, next_cursor=cursor)
    )
    with pytest.raises(LookupError):
        asyncio.run(traces.resolve_project_id(client, "desk"))


def test_project_lookup_recovers_and_is_shared_by_receipts_and_links(monkeypatch, caplog):
    project_id, trace_id, receipt_id = uuid4(), uuid4(), uuid4()
    url = f"https://eu.smith.langchain.com/trace/{trace_id}"
    client = Mock()
    project = SimpleNamespace(id=str(project_id), name="desk")
    client.sessions.list_v2 = AsyncMock(
        side_effect=[
            TimeoutError("private sentinel"),
            SimpleNamespace(items=[project], next_cursor=None),
        ]
    )
    client.runs.get_url = AsyncMock(return_value=SimpleNamespace(url=url))
    monkeypatch.setattr(traces, "Client", Mock(return_value=client))
    settings = AgentSettings(
        langsmith_tracing=True,
        langsmith_api_key=SecretStr("fixture-key"),
        langsmith_endpoint="https://eu.api.smith.langchain.com",
        langsmith_project="desk",
    )

    async def check():
        exporter = traces.Traces(settings)
        exporter.operator_feedback(
            OperatorFeedback(trace_id=trace_id, rating="needs_review"), receipt_id
        )
        await asyncio.gather(*exporter.tasks)
        client.create_feedback.assert_not_called()
        assert await exporter.url(trace_id) == url
        exporter.receipt(trace_id, receipt_id)
        await exporter.close()

    asyncio.run(check())
    assert "private sentinel" not in caplog.text
    assert client.sessions.list_v2.await_count == 2
    client.runs.get_url.assert_awaited_once_with(
        str(trace_id), project_id=str(project_id), trace_id=str(trace_id), timeout=4
    )
    client.create_feedback.assert_called_once()
    assert client.create_feedback.call_args.kwargs["session_id"] == project_id


def test_provider_error_and_client_timeout_are_safe(monkeypatch, caplog):
    async def fail(*args, **kwargs):
        raise TimeoutError("Provider sentinel")

    monkeypatch.setattr(ScriptedChat, "_agenerate", fail)
    with pytest.raises(RunFailure) as exc:
        asyncio.run(OttoPlanner(offline(), InMemorySaver())(make_batch()))
    assert "sentinel" not in str(exc.value) + caplog.text


def test_delay_requires_current_consent_and_eligible_deadline():
    batch = make_batch(delay=True)
    planner = OttoPlanner(offline(), InMemorySaver())
    plan = asyncio.run(planner(batch))
    assert plan.follow_ups[0].due_at == batch.case.eta + timedelta(minutes=30)
    for changes in ({"sms_consent": False}, {"clock_at": batch.case.eta + timedelta(hours=1)}):
        # A saved tool receipt cannot overrule changed business facts.
        changed = replace(batch, case=batch.case.model_copy(update=changes))
        with pytest.raises(RunFailure):
            asyncio.run(planner(changed))
