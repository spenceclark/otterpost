"""Optional LangSmith export. Never hand the tracing client a graph or message."""

import asyncio
import logging
from datetime import UTC, datetime
from uuid import UUID, uuid4

from langsmith import Client

from otterpost.agent.harness import RunContext
from otterpost.agent.langchain.models import AgentSettings
from otterpost.domain.contracts import Execution

logger = logging.getLogger(__name__)


def metadata(context: RunContext, result: Execution) -> dict[str, object]:
    """Build an allowlist from opaque IDs, counters and locally configured values."""
    return {
        "thread_id": str(context.thread_id),
        "checkpoint_thread_id": str(result.thread_id),
        "case_id": str(context.messages[0].scope.case_id),
        "batch_id": str(context.batch_id),
        "event_ids": [str(m.event_id) for m in context.messages],
        "trigger": context.messages[0].event_type,
        "policy": "missed-delivery-v1",
        "prompt": "otto-v1",
        "model": result.requested_model,
        "restored": result.restored,
        "model_calls": result.model_calls,
        "tool_calls": result.tool_calls,
        "versions": result.versions,
        "settings": result.model_settings,
    }


class Traces:
    """Post completed root runs off the worker's critical path."""

    def __init__(self, settings: AgentSettings):
        self.project = settings.langsmith_project
        self.client = None
        self.tasks: set[asyncio.Task[None]] = set()
        if settings.langsmith_tracing and settings.langsmith_api_key:
            try:
                self.client = Client(
                    api_key=settings.langsmith_api_key.get_secret_value(),
                    auto_batch_tracing=False,
                    # Otherwise the SDK adds host and environment metadata
                    # after our allowlist has already been constructed.
                    omit_traced_runtime_info=True,
                    timeout_ms=3000,
                )
            except Exception as exc:  # noqa: BLE001 - exporting is optional even at startup
                logger.warning("Tracing unavailable (%s)", type(exc).__name__)

    def submit(self, context: RunContext, result: Execution, started: datetime) -> UUID | None:
        if self.client is None or len(self.tasks) >= 8:
            return None
        trace_id = uuid4()
        # Only this allowlisted object crosses the export boundary. The graph
        # itself runs with automatic tracing disabled, including nested calls.
        task = asyncio.create_task(self._send(trace_id, started, metadata(context, result)))
        self.tasks.add(task)
        task.add_done_callback(self.tasks.discard)
        return trace_id

    async def _send(self, trace_id: UUID, started: datetime, fields: dict[str, object]) -> None:
        if self.client is None:
            return
        try:
            await asyncio.to_thread(
                self.client.create_run,
                "Otto decision",
                {},
                "chain",
                id=trace_id,
                project_name=self.project,
                start_time=started,
                end_time=datetime.now(UTC),
                outputs={"result": "staged"},
                extra={"metadata": fields},
            )
        except Exception as exc:  # noqa: BLE001 - optional telemetry must never fail a batch
            # A telemetry outage must not repeat a model call or business action.
            logger.warning("Trace export skipped (%s)", type(exc).__name__)

    async def close(self) -> None:
        if self.client:
            await asyncio.gather(*self.tasks, return_exceptions=True)
            try:
                await asyncio.to_thread(self.client.close)
            except Exception as exc:  # noqa: BLE001 - never log the client's connection details
                logger.warning("Trace shutdown failed (%s)", type(exc).__name__)
