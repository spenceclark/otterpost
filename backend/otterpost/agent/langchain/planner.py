"""Translate OtterPost batches to LangGraph threads and return validated proposals."""

import asyncio
import json
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from importlib.metadata import version
from uuid import UUID

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.types import Command, StateSnapshot
from langsmith import tracing_context
from psycopg_pool import AsyncConnectionPool

from otterpost.adapters.postgres import Connection
from otterpost.adapters.spend import SpendLedger
from otterpost.agent.harness import BudgetExhausted, RunContext, RunFailure, render_reply
from otterpost.agent.langchain.checkpoints import open_saver
from otterpost.agent.langchain.graph import build_graph
from otterpost.agent.langchain.history import compact, scope
from otterpost.agent.langchain.models import AgentSettings, build_model
from otterpost.agent.langchain.skills import select
from otterpost.agent.langchain.tools import Reply, Schedule, terminals
from otterpost.agent.langchain.trace_steps import collect
from otterpost.agent.langchain.traces import Traces
from otterpost.domain.contracts import (
    Assistance,
    CustomerMessage,
    Decision,
    Execution,
    FollowUp,
    NoAction,
    Notification,
    Redelivery,
    RunPlan,
)
from otterpost.domain.followups import allowed_minutes
from otterpost.runtime.batches import Batch

logger = logging.getLogger(__name__)

RECEIPTS: dict[str, type[Decision]] = {
    "request_assistance": Assistance,
    "arrange_redelivery": Redelivery,
    "notify_customer": Notification,
    "record_no_action": NoAction,
}


def config(thread: UUID) -> RunnableConfig:
    """LangGraph restores by thread_id. A lease recovery gets a different writer ID."""
    return {"configurable": {"thread_id": str(thread)}, "recursion_limit": 48}


def marker(context: RunContext) -> str:
    # A projection may lose a slot or refresh tracking without a control
    # version bump. Give that read a new message ID, otherwise LangGraph
    # replaces the old question in place ahead of its obsolete tool result.
    base = f"{context.batch_id}:{context.case.control_version}"
    if options := context.options:
        choices = sorted(terminals(context)) + list(options.slots) + list(options.reasons)
        return f"{base}:{options.fresh}:{','.join(choices)}"
    return base


def completed(state: StateSnapshot, context: RunContext) -> bool:
    """Match only a finished proposal for this batch, never a partial tool exchange."""
    messages = state.values.get("messages", [])
    last_input = next((m for m in reversed(messages) if isinstance(m, HumanMessage)), None)
    return bool(
        not state.next
        and last_input
        and last_input.id == marker(context)
        and last_input.response_metadata.get("scope", scope(context)) == scope(context)
        and isinstance(messages[-1], ToolMessage)
        and messages[-1].status == "success"
        and messages[-1].name in terminals(context)
    )


def proposal(context: RunContext, result: ToolMessage) -> RunPlan:
    """Decode a terminal tool receipt. Ignore model prose and re-evaluate the policy."""
    messages = context.messages
    follow_ups: tuple[FollowUp, ...] = ()
    reply = None
    decision: Decision | None = None
    if result.name is None or result.name not in terminals(context):
        raise RunFailure("No matching authorised tool")
    if context.options:
        # A recovered checkpoint is still only a proposal. Check both its
        # shape and the exact slot or reason allowed by today's projection.
        decision = RECEIPTS[result.name].model_validate_json(result.text, strict=True)
        if not context.options.permits(decision):
            raise RunFailure("Proposal conflicts with current evidence")
    elif context.scheduling and result.name == "schedule_follow_up":
        minutes = Schedule.model_validate_json(result.text).minutes
        if not context.case.sms_consent or minutes not in allowed_minutes(context.case):
            raise RunFailure("Invalid delay proposal")
        follow_ups = (
            FollowUp(
                due_at=context.case.eta + timedelta(minutes=minutes),
                purpose="delay_sms",
                condition="undelivered",
                evidence_ids=(messages[0].event_id,),
                reason="Customer requested a delay-only text after the delivery estimate.",
            ),
        )
    elif not context.scheduling and result.name == "stage_reply":
        choice = Reply.model_validate_json(result.text)
        reply = render_reply(context, include_status=choice.reply == "include_status")
    else:
        raise RunFailure("Tool result mismatched the authorised event")
    return RunPlan(
        scope=messages[0].scope,
        batch_id=context.batch_id,
        event_ids=tuple(m.event_id for m in messages),
        control_version=context.case.control_version,
        follow_ups=follow_ups,
        reply=reply,
        decision=decision,
    )


class OttoPlanner:
    """One compiled agent shared by concurrent workers. Scope lives on each invocation."""

    def __init__(
        self, settings: AgentSettings, saver: BaseCheckpointSaver, ledger: SpendLedger | None = None
    ):
        if settings.model_provider == "openrouter" and ledger is None:
            raise ValueError("OpenRouter requires a spend ledger")
        self.model_id = (
            "otto-fixture" if settings.model_provider == "scripted" else settings.model_id
        )
        # Persist local configuration with the input. Recovery may run in a
        # different deployment, so report the settings that produced the receipt.
        self.run_metadata = {
            "requested_model": self.model_id,
            "model_settings": {
                "adapter": settings.model_provider,
                "timeout_seconds": settings.model_timeout_seconds,
                "output_tokens": settings.model_output_tokens,
                "reasoning": settings.model_reasoning,
            },
            "versions": {
                name: version(name)
                for name in ("langchain", "langgraph", "deepagents", "langchain-openrouter")
            },
        }
        self.graph = build_graph(
            build_model(settings),
            saver,
            f"{settings.model_provider}:{self.model_id}",
            ledger if settings.model_provider == "openrouter" else None,
            settings.model_output_tokens,
        )
        self.traces = Traces(settings)

    async def __call__(self, batch: Batch) -> RunPlan:
        context = RunContext(
            batch.batch_id,
            batch.thread_id,
            batch.case,
            batch.messages,
            batch.options,
            batch.assignment,
        )
        if batch.key != context.messages[0].scope:
            raise RunFailure("Wrong case for batch")
        started = datetime.now(UTC)
        with collect(self.traces.mode) as capture:
            try:
                # Prevent implicit LangSmith callbacks from serialising graph state,
                # including when the host has LANGSMITH_TRACING=true.
                with tracing_context(enabled=False):
                    plan, execution = await self._run(context, batch.previous_thread)
            except BudgetExhausted:
                self.traces.other(context, started, capture, "budget_exhausted")
                raise
            except asyncio.CancelledError:
                self.traces.other(context, started, capture, "cancelled")
                raise
            except Exception as exc:  # noqa: BLE001 - sanitise third-party exceptions at the SDK boundary
                # SDK exceptions can contain prompts or HTTP headers. The retrying
                # worker needs only a safe failure classification.
                self.traces.other(context, started, capture, "failed")
                logger.warning("Agent run rejected (%s)", type(exc).__name__)
                raise RunFailure("Agent did not return a verified decision") from None
        trace_id = self.traces.submit(context, execution, started, capture, fence=batch.fence)
        return plan.model_copy(
            update={"execution": execution.model_copy(update={"trace_id": trace_id})}
        )

    async def premium(
        self, context: RunContext, decision: bool | None = None, interrupt_id: str | None = None
    ) -> str:
        """Keep the approval on a proposal-specific checkpoint of this same graph.

        The batch UUID names the proposal thread so recovery finds the same
        interrupt. Ordinary messages continue on the case conversation thread.
        Never resume from user text or from a different approval's response.
        """
        cfg = config(context.thread_id)
        started = datetime.now(UTC)
        with collect(self.traces.mode) as capture:
            try:
                outcome = await self._approval(context, decision, interrupt_id, cfg)
                self.traces.other(
                    context, started, capture, "awaiting_approval" if decision is None else outcome
                )
                return outcome
            except asyncio.CancelledError:
                self.traces.other(context, started, capture, "cancelled")
                raise
            except Exception as exc:  # noqa: BLE001 - strip provider details at the SDK boundary
                self.traces.other(context, started, capture, "failed")
                logger.warning("Approval turn failed (%s)", type(exc).__name__)
                raise RunFailure("Approval could not be verified") from None

    async def _approval(
        self,
        context: RunContext,
        decision: bool | None,
        interrupt_id: str | None,
        cfg: RunnableConfig,
    ) -> str:
        with tracing_context(enabled=False):
            state = await self.graph.aget_state(cfg)
            if decision is None:
                if not state.interrupts:
                    turn = HumanMessage(
                        content="Dispatch verified access and requested a premium review.",
                        id=str(context.batch_id),
                    )
                    await self.graph.ainvoke(
                        {"messages": [turn]}, cfg, context=context, durability="sync"
                    )
                    state = await self.graph.aget_state(cfg)
                if len(state.interrupts) != 1:
                    raise RunFailure("Premium tool did not pause")
                return str(state.interrupts[0].id)
            if state.interrupts:
                if len(state.interrupts) != 1 or state.interrupts[0].id != interrupt_id:
                    raise RunFailure("Mismatched interrupt")
                await self.graph.ainvoke(
                    Command(resume={interrupt_id: decision}),
                    cfg,
                    context=context,
                    durability="sync",
                )
                state = await self.graph.aget_state(cfg)
            last = state.values["messages"][-1]
            if (
                state.next
                or not isinstance(last, ToolMessage)
                or last.name != "request_premium"
                or last.status != "success"
            ):
                raise RunFailure("Missing premium decision receipt")
            if json.loads(last.text)["approved"] is not decision:
                raise RunFailure("Conflicting approval")
            return "approved" if decision else "rejected"

    async def _run(self, context: RunContext, previous: UUID | None) -> tuple[RunPlan, Execution]:
        current = config(context.thread_id)
        thread = previous or context.thread_id
        # The previous process might have died after its last graph write but
        # before the Postgres business commit. Inspect that generation read-only.
        state = await self.graph.aget_state(config(thread))
        restored = completed(state, context)
        if not restored:
            thread = context.thread_id
            # An expired writer's state is read-only. Never copy a partial exchange.
            history = compact([] if previous else state.values.get("messages", []), context)
            context = replace(
                context,
                earlier_chats=history.earlier_chats,
                earlier_delay_requests=history.earlier_delay_requests,
            )
            # Stable message IDs prevent duplicate customer turns on replay.
            # No identity, ownership or private notes come from customer text.
            if context.options:
                text = f"Platform investigation event: {context.messages[0].event_type}"
            else:
                # Web and SMS can share a burst and checkpoint thread. Label
                # each turn without embedding a destination or provider ID.
                text = "\n".join(
                    f"Customer via {'SMS' if m.source == 'sms' else 'web'}:\n{m.body}"
                    for m in context.messages
                    if isinstance(m, CustomerMessage)
                )
            user = HumanMessage(
                content=text,
                id=marker(context),
                response_metadata={
                    **self.run_metadata,
                    "scope": scope(context),
                    "operational": bool(context.options),
                    "delay_request": context.scheduling,
                    "earlier_chats": context.earlier_chats,
                    "earlier_delay_requests": context.earlier_delay_requests,
                    "skill": select(context).name,
                },
            )
            # Synchronous durability waits for each step's checkpoint before
            # the next node runs. The SQL commit still belongs to the worker.
            await self.graph.ainvoke(
                {"messages": [*history.messages, user]}, current, context=context, durability="sync"
            )
            state = await self.graph.aget_state(current)
        if not completed(state, context):
            raise RunFailure("No complete graph checkpoint")
        history = state.values["messages"]
        start = max(i for i, m in enumerate(history) if isinstance(m, HumanMessage))
        run = history[start].response_metadata
        calls = [m for m in history[start:] if isinstance(m, AIMessage)]
        latest = calls[-1].response_metadata
        # A replay has no incremental usage. Unknown live costs stay unknown.
        paid = [] if restored or run["model_settings"]["adapter"] == "scripted" else calls
        amounts = [m.response_metadata.get("cost_usd") for m in paid]
        execution = Execution(
            thread_id=thread,
            checkpoint_id=state.config.get("configurable", {})["checkpoint_id"],
            requested_model=run["requested_model"],
            model_settings={
                **run["model_settings"],
                "skill": run.get("skill", "legacy"),
                "decision": history[-1].name,
                "compacted_turns": run.get("earlier_chats", 0)
                + run.get("earlier_delay_requests", 0),
                "active_turns": sum(isinstance(m, HumanMessage) for m in history),
            },
            versions=run["versions"],
            returned_model=latest.get("model_name"),
            provider=latest.get("provider"),
            cost_usd=None
            if None in amounts
            else sum((Decimal(x) for x in amounts if x is not None), Decimal(0)),
            input_tokens=sum(m.usage_metadata["input_tokens"] for m in paid if m.usage_metadata),
            output_tokens=sum(m.usage_metadata["output_tokens"] for m in paid if m.usage_metadata),
            restored=restored,
            model_calls=0 if restored else len(calls),
            tool_calls=0 if restored else sum(len(m.tool_calls) for m in calls),
        )
        return proposal(context, history[-1]), execution


@asynccontextmanager
async def open_planner(
    dsn: str, settings: AgentSettings, pool: AsyncConnectionPool[Connection]
) -> AsyncIterator[OttoPlanner]:
    """Keep checkpoint connections alive until the workers have drained."""
    async with open_saver(dsn) as saver:
        planner = OttoPlanner(
            settings, saver, SpendLedger(pool, settings.inference_daily_limit_usd)
        )
        try:
            yield planner
        finally:
            await planner.traces.close()
