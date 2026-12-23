"""The operations exposed to Otto. No tool has database or network access."""

from typing import Literal

from langchain.tools import ToolRuntime, tool
from langgraph.types import interrupt
from pydantic import BaseModel, ConfigDict

from otterpost.agent.harness import RunContext
from otterpost.agent.langchain.skills import select
from otterpost.domain.contracts import Reason
from otterpost.domain.followups import allowed_minutes


class Empty(BaseModel):
    """Reject extra arguments, especially model-supplied case or customer IDs."""

    model_config = ConfigDict(extra="forbid", strict=True)


class Reply(Empty):
    reply: Literal["received", "include_status"]


class Schedule(Empty):
    minutes: Literal[15, 30, 45, 60]


class Slot(Empty):
    slot: Literal["standard-am"]


class Review(Empty):
    reason: Reason


def terminals(context: RunContext) -> set[str]:
    """The same allowlist gates binding, execution and restored tool receipts."""
    if options := context.options:
        return {
            name
            for name, allowed in (
                ("request_assistance", options.assist),
                ("arrange_redelivery", bool(options.slots)),
                ("notify_customer", options.notify),
                ("record_no_action", bool(options.reasons)),
            )
            if allowed
        }
    if context.premium:
        return {"request_premium"}
    return {"schedule_follow_up" if context.scheduling else "stage_reply"}


@tool
def get_case(runtime: ToolRuntime[RunContext]) -> dict[str, object]:
    """Read current delivery facts, selected guidance and permitted proposals."""
    # ToolRuntime is injected by LangChain and hidden from the model's schema.
    # Never give the model a full Snapshot, a recipient or a Dispatch timeline.
    context = runtime.context
    facts = context.get_case()
    options = context.options
    skill = select(context)
    return {
        "skill": skill.name,
        "guidance": skill.guidance,
        "trigger": context.messages[0].event_type,
        "earlier_chats": context.earlier_chats,
        "earlier_delay_requests": context.earlier_delay_requests,
        "sms_consent": context.case.sms_consent,
        "commitment_status": context.case.status,
        "verified_access": options.verified_access if options else context.case.verified_access,
        "eta": facts.eta.isoformat(),
        "now": facts.clock_at.isoformat(),
        "late": facts.clock_at >= facts.eta,
        "delivered": facts.delivered_at is not None,
        "scan_status": context.case.scan_status,
        "scan_at": context.case.scan_at.isoformat() if context.case.scan_at else None,
        "tracking_uncertain": context.case.tracking_uncertain,
        "due_at": context.case.due_at.isoformat() if context.case.due_at else None,
        "request": "investigation"
        if options
        else "premium_review"
        if context.premium
        else "delay_text"
        if context.scheduling
        else "message",
        "allowed_minutes": allowed_minutes(context.case) if context.scheduling else (),
        "permitted": sorted(terminals(context)),
        **(
            {
                "tracking_fresh": options.fresh,
                "delivery_options": options.slots,
                "allowed_reasons": options.reasons,
            }
            if options
            else {}
        ),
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


@tool(args_schema=Empty, return_direct=True)
def request_assistance() -> dict[str, str]:
    """Ask Dispatch to verify depot access after a failed attempt."""
    return {"action": "assist"}


@tool(args_schema=Slot, return_direct=True)
def arrange_redelivery(slot: Literal["standard-am"]) -> dict[str, str]:
    """Propose one eligible standard slot for courier confirmation."""
    return {"action": "book", "slot": slot}


@tool(args_schema=Empty, return_direct=True)
def notify_customer() -> dict[str, str]:
    """Queue a due delay reminder for platform checks using the agreed channel."""
    return {"action": "send"}


@tool(args_schema=Review, return_direct=True)
def record_no_action(reason: Reason) -> dict[str, str]:
    """Record a private reason from allowed_reasons and leave the next check in place."""
    return {"action": "review", "reason": reason}


# return_direct stops at a proposal. None of these tools can submit a command.
TOOLS = (
    get_case,
    stage_reply,
    schedule_follow_up,
    request_premium,
    request_assistance,
    arrange_redelivery,
    notify_customer,
    record_no_action,
)
ALLOWED = frozenset(t.name for t in TOOLS)
INPUTS = {
    "get_case": Empty,
    "stage_reply": Reply,
    "schedule_follow_up": Schedule,
    "request_premium": Empty,
    "request_assistance": Empty,
    "arrange_redelivery": Slot,
    "notify_customer": Empty,
    "record_no_action": Review,
}
