"""Optional LangSmith export. Only explicit projections reach the SDK."""

import asyncio
import logging
import os
from datetime import UTC, datetime
from typing import Any, Literal
from urllib.parse import urlsplit
from uuid import UUID, uuid4

from langsmith import Client

from otterpost.agent.harness import RunContext
from otterpost.agent.langchain.models import AgentSettings
from otterpost.agent.langchain.skills import select
from otterpost.agent.langchain.trace_steps import Capture, Mode
from otterpost.domain.contracts import Execution, OperatorFeedback

logger = logging.getLogger(__name__)


async def resolve_project_id(client: Client, name: str) -> UUID:
    """Use the exact-name v2 lookup. The SDK's older project helper calls v1."""
    page = await client.sessions.list_v2(name=name, include_stats=False, page_size=1)
    # Never attach feedback to a different project or pick among ambiguous matches.
    if len(page.items) != 1 or page.next_cursor or page.items[0].name != name:
        raise LookupError("Expected one matching LangSmith project")
    return UUID(page.items[0].id)


def identity(context: RunContext) -> dict[str, Any]:
    """Build an allowlist from opaque IDs, counters and locally configured values."""
    return {
        "thread_id": str(context.thread_id),
        "case_id": str(context.messages[0].scope.case_id),
        "batch_id": str(context.batch_id),
        "event_ids": [str(m.event_id) for m in context.messages],
        "trigger": context.messages[0].event_type,
        "policy": "missed-delivery-v1",
        "prompt": "otto-v4",
        "skill": select(context).name,
        "environment": os.getenv("APP_ENV", "local"),
    }


def metadata(context: RunContext, result: Execution) -> dict[str, Any]:
    return {
        **identity(context),
        "checkpoint_thread_id": str(result.thread_id),
        "checkpoint_id": result.checkpoint_id,
        "model": result.requested_model,
        # Do not forward arbitrary provider strings or raw usage dictionaries.
        "returned_model": result.returned_model
        if result.returned_model == result.requested_model
        else None,
        "cost_usd": str(result.cost_usd) if result.cost_usd is not None else None,
        "input_tokens": result.input_tokens,
        "output_tokens": result.output_tokens,
        "restored": result.restored,
        "model_calls": result.model_calls,
        "tool_calls": result.tool_calls,
        "versions": result.versions,
        "settings": result.model_settings,
    }


def order(start: datetime, identifier: UUID) -> str:
    return start.strftime("%Y%m%dT%H%M%S%fZ") + str(identifier)


class Traces:
    """Export decision traces and feedback off the worker's critical path."""

    def __init__(self, settings: AgentSettings):
        self.project = settings.langsmith_project
        self.mode: Mode = "metadata"
        self.model = (
            settings.model_id if settings.model_provider == "openrouter" else "otto-fixture"
        )
        self.adapter = settings.model_provider
        self._project_id: UUID | None = None
        self._project_lock = asyncio.Lock()
        self.host = urlsplit(settings.langsmith_endpoint.replace("api.", "")).netloc
        self.client = None
        self.tasks: set[asyncio.Task[None]] = set()
        if settings.langsmith_tracing and settings.langsmith_api_key:
            try:
                self.client = Client(
                    api_url=settings.langsmith_endpoint,
                    api_key=settings.langsmith_api_key.get_secret_value(),
                    auto_batch_tracing=False,
                    # Otherwise the SDK adds host and environment metadata
                    # after our allowlist has already been constructed.
                    omit_traced_runtime_info=True,
                    timeout_ms=3000,
                )
                self.mode = settings.langsmith_trace_mode
            except Exception as exc:  # noqa: BLE001 - exporting is optional even at startup
                logger.warning("Tracing unavailable (%s)", type(exc).__name__)

    def submit(
        self,
        context: RunContext,
        result: Execution,
        started: datetime,
        capture: Capture,
        *,
        fence: int,
    ) -> UUID | None:
        fields = metadata(context, result)
        fields["lease_generation"] = fence
        return self._enqueue(started, fields, capture, "restored" if result.restored else "staged")

    def other(self, context: RunContext, started: datetime, capture: Capture, outcome: str) -> None:
        fields = identity(context)
        fields["model"] = self.model
        self._enqueue(started, fields, capture, outcome)

    def _enqueue(
        self, started: datetime, fields: dict[str, Any], capture: Capture, outcome: str
    ) -> UUID | None:
        if self.client is None:
            return None
        if len(self.tasks) >= 8:
            logger.warning("Trace queue full")
            return None
        trace_id = uuid4()
        fields.update(
            trace_mode=capture.mode,
            trace_incomplete=capture.incomplete,
            adapter=self.adapter,
            captured_steps=len(capture.steps),
        )
        task = asyncio.create_task(
            self._send(trace_id, started, datetime.now(UTC), fields, capture, outcome)
        )
        self.tasks.add(task)
        task.add_done_callback(self.tasks.discard)
        return trace_id

    async def _send(
        self,
        trace_id: UUID,
        started: datetime,
        ended: datetime,
        fields: dict[str, Any],
        capture: Capture,
        outcome: str,
    ) -> None:
        try:
            await asyncio.to_thread(self._write, trace_id, started, ended, fields, capture, outcome)
        except Exception as exc:  # noqa: BLE001 - optional telemetry cannot repeat a business action
            logger.warning("Trace export skipped (%s)", type(exc).__name__)

    def _write(
        self,
        trace_id: UUID,
        started: datetime,
        ended: datetime,
        fields: dict[str, Any],
        capture: Capture,
        outcome: str,
    ) -> None:
        assert self.client
        root = order(started, trace_id)
        detailed = capture.mode != "metadata"
        inputs = {}
        outputs: dict[str, Any] = {"result": outcome}
        if detailed:
            inputs = {"trigger": fields["trigger"]}
            first = next((s for s in capture.steps if s.kind == "llm"), None)
            if first:
                messages = first.inputs.get("messages", [])
                inputs["messages"] = messages
            if decision := fields.get("settings", {}).get("decision"):
                outputs["decision"] = decision
            if capture.steps and capture.steps[-1].kind == "tool":
                outputs["proposal"] = capture.steps[-1].outputs
        self.client.create_run(
            "Otto decision",
            inputs,
            "chain",
            id=trace_id,
            trace_id=trace_id,
            dotted_order=root,
            project_name=self.project,
            start_time=started,
            end_time=ended,
            outputs=outputs,
            error="Decision failed"
            if outcome in ("failed", "budget_exhausted", "cancelled")
            else None,
            extra={"metadata": fields},
        )
        for index, span in enumerate(capture.steps, 1):
            child = uuid4()
            tags = {
                key: fields[key]
                for key in (
                    "thread_id",
                    "case_id",
                    "batch_id",
                    "trigger",
                    "prompt",
                    "skill",
                    "trace_mode",
                )
            }
            tags["step"] = index
            if span.kind == "llm":
                tags.update(
                    ls_provider=self.adapter, ls_model_name=self.model, ls_model_type="chat"
                )
            self.client.create_run(
                span.name,
                span.inputs,
                span.kind,
                id=child,
                project_name=self.project,
                trace_id=trace_id,
                parent_run_id=trace_id,
                dotted_order=root + "." + order(span.start, child),
                start_time=span.start,
                end_time=span.end,
                outputs=span.outputs,
                error=span.error,
                extra={"metadata": tags},
            )

    def receipt(self, trace_id: UUID, receipt_id: UUID, *, twilio: bool = False) -> None:
        """Link the first confirmed send to its promise without exporting a provider SID."""
        self._queue_feedback(
            trace_id, receipt_id, "twilio_sms_sent" if twilio else "simulated_sms_sent", 1
        )

    def operator_feedback(self, feedback: OperatorFeedback, receipt_id: UUID) -> None:
        """Dispatch alone maps a rated decision to its original private run."""
        score = 1 if feedback.rating == "helpful" else 0
        self._queue_feedback(feedback.trace_id, receipt_id, "operator_helpful", score)

    def _queue_feedback(
        self,
        trace_id: UUID,
        receipt_id: UUID,
        key: Literal["simulated_sms_sent", "twilio_sms_sent", "operator_helpful"],
        score: int,
    ) -> None:
        # Keep the same bounded exporter for both kinds of feedback. Only
        # opaque IDs, a fixed key and a numeric score reach the SDK.
        if self.client is None or len(self.tasks) >= 8:
            return
        task = asyncio.create_task(self._feedback(trace_id, receipt_id, key, score))
        self.tasks.add(task)
        task.add_done_callback(self.tasks.discard)

    async def _cached_project_id(self) -> UUID:
        """Share one successful lookup across receipts and private Dispatch links."""
        assert self.client is not None
        async with self._project_lock:
            if self._project_id is None:
                # A failed lookup leaves the cache empty for the next request.
                self._project_id = await resolve_project_id(self.client, self.project)
            return self._project_id

    async def _feedback(self, trace_id: UUID, receipt_id: UUID, key: str, score: int) -> None:
        if self.client is None:
            return
        try:
            # LangSmith calls the owning project "session_id" for run feedback.
            project_id = await self._cached_project_id()
            # The opaque receipt is also the feedback's idempotency key.
            await asyncio.to_thread(
                self.client.create_feedback,
                trace_id,
                key,
                session_id=project_id,
                score=score,
                feedback_id=receipt_id,
                stop_after_attempt=3,
                extend_trace_retention=False,
            )
        except Exception as exc:  # noqa: BLE001 - never retry the business action
            logger.warning("Feedback export skipped (%s)", type(exc).__name__)

    async def url(self, trace_id: UUID) -> str | None:
        """Resolve an authenticated UI link on demand. Never create a public share."""
        if self.client is None:
            return None
        try:
            project_id = await self._cached_project_id()
            # Query only the private URL, scoped to the configured project.
            link = await self.client.runs.get_url(
                str(trace_id), project_id=str(project_id), trace_id=str(trace_id), timeout=4
            )
            url = link.url
            if url and urlsplit(url).netloc == self.host and url.startswith("https://"):
                return url
        except Exception as exc:  # noqa: BLE001 - do not expose SDK errors to Dispatch
            logger.warning("Trace lookup failed (%s)", type(exc).__name__)
        return None

    async def close(self) -> None:
        if self.client:
            await asyncio.gather(*self.tasks, return_exceptions=True)
            try:
                await asyncio.to_thread(self.client.close)
            except Exception as exc:  # noqa: BLE001 - never log the client's connection details
                logger.warning("Trace shutdown failed (%s)", type(exc).__name__)
