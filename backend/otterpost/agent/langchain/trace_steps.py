"""Collect a safe view of each actual model request, response and tool invocation."""

import json
import logging
import re
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any, Literal

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage
from langchain_core.utils.function_calling import convert_to_openai_tool
from langgraph.errors import GraphInterrupt

from otterpost.agent.langchain.tools import INPUTS

logger = logging.getLogger(__name__)
type Mode = Literal["metadata", "redacted", "synthetic"]

# Synthetic mode is for deliberately generated demo data only. Withhold the
# entire message on a contact/credential match rather than exporting fragments.
SENSITIVE = re.compile(
    r"@|https?://|(?:\d[ .()+-]*){7}|(?:sk-|lsv2_|bearer\s|authorization:|x-api-key|"
    r"password|api[ _-]?key|secret|cookie:|access[ _-]?token|OP-\d+|"
    r"Alex Morgan|Robin Lee|Sam Patel|Mill[ -]Lane|blue[ -]gate|river[ -]bank)|"
    r"\b\d+[a-z]?\s+[\w -]+ (street|road|lane|avenue|way|drive|close|court|place)\b|"
    r"\b[A-Z]{1,2}\d[A-Z\d]?\s*\d[A-Z]{2}\b",
    re.IGNORECASE,
)
CASE_FIELDS = frozenset(
    {
        "skill",
        "guidance",
        "trigger",
        "earlier_chats",
        "earlier_delay_requests",
        "sms_consent",
        "commitment_status",
        "eta",
        "now",
        "late",
        "delivered",
        "scan_status",
        "scan_at",
        "tracking_uncertain",
        "due_at",
        "request",
        "allowed_minutes",
        "permitted",
        "tracking_fresh",
        "verified_access",
        "delivery_options",
        "allowed_reasons",
    }
)


def tool_result(message: ToolMessage) -> dict[str, Any]:
    if message.status != "success" or message.name not in INPUTS:
        return {"status": "unavailable"}
    data = json.loads(message.text)
    # get_case may contain private observations injected only for inference.
    keys = (
        CASE_FIELDS
        if message.name == "get_case"
        else {"minutes", "reply", "action", "slot", "approved", "reason"}
    )
    return {key: value for key, value in data.items() if key in keys}


@dataclass
class Step:
    kind: Literal["llm", "tool"]
    name: str
    inputs: dict[str, Any]
    start: datetime = field(default_factory=lambda: datetime.now(UTC))
    end: datetime | None = None
    outputs: dict[str, Any] = field(default_factory=dict)
    error: str | None = None


@dataclass
class Capture:
    mode: Mode
    steps: list[Step] = field(default_factory=list)
    incomplete: bool = False
    _ids: dict[str, str] = field(default_factory=dict, repr=False)

    def call_id(self, value: str) -> str:
        # Provider-supplied IDs are untrusted. Preserve only pairing and order.
        return self._ids.setdefault(value, f"call_{len(self._ids) + 1}")

    def message(self, m: BaseMessage) -> dict[str, Any]:
        if isinstance(m, HumanMessage):
            text = m.text
            if text.startswith("Platform investigation event: "):
                text = text.splitlines()[0]  # exclude the separately injected handback
            elif text.startswith(("Customer via web:\n", "Customer via SMS:\n")):
                if self.mode != "synthetic" or SENSITIVE.search(text):
                    text = text.partition("\n")[0] + "\n[redacted]"
            elif text != "Dispatch verified access and requested a premium review.":
                text = "[redacted]"
            return {"role": "user", "content": text}
        if isinstance(m, AIMessage):
            return {
                "role": "assistant",
                "content": "",
                "tool_calls": [
                    {
                        "type": "function",
                        "id": self.call_id(call["id"] or ""),
                        "function": {
                            "name": call["name"],
                            "arguments": INPUTS[call["name"]]
                            .model_validate(call["args"], strict=True)
                            .model_dump_json(),
                        },
                    }
                    for call in m.tool_calls
                    if call["name"] in INPUTS
                ],
            }
        if isinstance(m, ToolMessage) and m.name in INPUTS:
            return {
                "role": "tool",
                "name": m.name,
                "tool_call_id": self.call_id(m.tool_call_id),
                "content": json.dumps(tool_result(m), ensure_ascii=False),
            }
        return {"role": "user", "content": "[redacted]"}

    def prompt(self, request: Any, system_prompt: str) -> dict[str, Any]:
        # Only the application-owned system prompt may cross this boundary.
        if request.system_message.text != system_prompt:
            raise ValueError("Unrecognised system prompt")
        return {
            "messages": [
                {"role": "system", "content": system_prompt},
                *(self.message(m) for m in request.messages),
            ],
            "tools": [convert_to_openai_tool(tool) for tool in request.tools],
            "tool_choice": "required",
        }

    @staticmethod
    def usage(message: AIMessage, cost: Decimal | None) -> dict[str, Any]:
        result: dict[str, Any] = {}
        usage = message.usage_metadata
        if usage:
            counts: dict[str, float] = {
                "input_tokens": usage["input_tokens"],
                "output_tokens": usage["output_tokens"],
                "total_tokens": usage["total_tokens"],
            }
            if cost is not None:
                counts["total_cost"] = float(cost)
            result["usage_metadata"] = counts
        return result


_active: ContextVar[Capture | None] = ContextVar("otto_trace", default=None)


@contextmanager
def collect(mode: Mode) -> Iterator[Capture]:
    # Concurrent workers share the graph, never the collector or its messages.
    capture = Capture(mode)
    token = _active.set(capture if mode != "metadata" else None)
    try:
        yield capture
    finally:
        _active.reset(token)


def project(build: Callable[[Capture], dict[str, Any]]) -> dict[str, Any]:
    capture = _active.get()
    if capture is None:
        return {}
    try:
        return build(capture)
    except Exception:  # noqa: BLE001 - fail closed for optional telemetry
        # A future SDK shape must neither leak a raw object nor reject a decision.
        capture.incomplete = True
        logger.warning("Trace field omitted")
        return {"omitted": True}


@contextmanager
def step(
    kind: Literal["llm", "tool"], name: str, inputs: Callable[[Capture], dict[str, Any]]
) -> Iterator[Step | None]:
    capture = _active.get()
    if capture is None:
        yield None
        return
    span = Step(kind, name, project(inputs))
    capture.steps.append(span)
    try:
        yield span
    except GraphInterrupt:
        span.outputs = {"status": "awaiting_approval"}
        raise
    except BaseException:
        span.error = "Model call failed" if kind == "llm" else "Tool call failed"
        raise
    finally:
        span.end = datetime.now(UTC)
