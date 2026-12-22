"""The operations exposed to Otto. No tool has database or network access."""

from typing import Literal

from langchain.tools import ToolRuntime, tool
from langgraph.types import interrupt
from pydantic import BaseModel, ConfigDict

from otterpost.agent.harness import RunContext
from otterpost.domain.followups import allowed_minutes


class Empty(BaseModel):
    """Reject extra arguments, especially model-supplied case or customer IDs."""

    model_config = ConfigDict(extra="forbid", strict=True)


class Reply(Empty):
    reply: Literal["received", "include_status"]


class Schedule(Empty):
    minutes: Literal[15, 30, 45, 60]


@tool
def get_case(runtime: ToolRuntime[RunContext]) -> dict[str, object]:
    """Read current delivery facts and the permitted action for this customer turn."""
    # ToolRuntime is injected by LangChain and hidden from the model's schema.
    # Never give the model a full Snapshot, a recipient or a Dispatch timeline.
    context = runtime.context
    facts = context.get_case()
    return {
        "eta": facts.eta.isoformat(),
        "now": facts.clock_at.isoformat(),
        "late": facts.clock_at >= facts.eta,
        "delivered": facts.delivered_at is not None,
        "scan_status": context.case.scan_status,
        "request": "premium_review"
        if context.premium
        else "delay_text"
        if context.scheduling
        else "message",
        "allowed_minutes": allowed_minutes(context.case) if context.scheduling else (),
    }


@tool(args_schema=Reply, return_direct=True)
def stage_reply(reply: Literal["received", "include_status"]) -> dict[str, str]:
    """End a message turn by choosing an acknowledgement or a current status update."""
    # return_direct ends the graph on the tool result. Customer copy is rendered
    # later from verified facts. Free-form model text never becomes a promise.
    return {"reply": reply}


@tool(args_schema=Schedule, return_direct=True)
def schedule_follow_up(minutes: Literal[15, 30, 45, 60]) -> dict[str, int]:
    """For a delay_text request only, propose an allowed number of minutes after ETA."""
    # This is a proposal. The worker can still reject it, e.g. after opt-out.
    return {"minutes": minutes}


@tool(args_schema=Empty, return_direct=True)
def request_premium() -> dict[str, bool]:
    """Pause the premium morning slot proposal for Dispatch review."""
    # Native LangGraph interrupt inside the Deep Agents tool node. A resumed
    # tool may run its prefix twice, so there are no side effects here. Only
    # the platform can approve or submit the actual chargeable booking.
    approved = interrupt({"slot": "premium-am", "cost_pence": 500})
    return {"approved": approved is True}


TOOLS = (get_case, stage_reply, schedule_follow_up, request_premium)
ALLOWED = frozenset(t.name for t in TOOLS)
