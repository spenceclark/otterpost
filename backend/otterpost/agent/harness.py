"""Shared authority, run limits and customer copy. No framework or network calls."""

from dataclasses import dataclass, field
from datetime import datetime
from uuid import UUID
from zoneinfo import ZoneInfo

from pydantic import Field

from otterpost.domain.contracts import Contract, CustomerMessage, OperationalEvent
from otterpost.domain.operations import Options
from otterpost.domain.promise import Investigation

LONDON = ZoneInfo("Europe/London")


class RunFailure(Exception):
    """Safe reason for a rejected run. Never include provider payloads here."""


class BudgetExhausted(RunFailure):
    """Do not retry a request declined by the daily inference budget."""


class CaseFacts(Contract):
    clock_at: datetime
    eta: datetime
    delivered_at: datetime | None


class Budget(Contract):
    model_calls: int = Field(default=8, ge=1, le=8)
    tool_calls: int = Field(default=12, ge=1, le=12)
    seconds: float = Field(default=90, gt=0, le=90)


DEFAULT_BUDGET = Budget()


@dataclass(frozen=True)
class RunContext:
    batch_id: UUID
    thread_id: UUID
    case: Investigation = field(repr=False)
    messages: tuple[CustomerMessage | OperationalEvent, ...] = field(repr=False)
    options: Options | None = None
    assignment: int = 1
    earlier_chats: int = 0
    earlier_delay_requests: int = 0

    def __post_init__(self) -> None:
        if not self.case.otto_assigned:
            raise RunFailure("Case belongs to an operator")
        if not self.messages:
            raise RunFailure("Empty message batch")
        first = self.messages[0]
        if any(isinstance(m, OperationalEvent) != bool(self.options) for m in self.messages):
            raise RunFailure("Wrong trigger for options")
        if self.options and len(self.messages) != 1:
            raise RunFailure("Only customer messages can share a turn")
        if any(m.scope != first.scope or m.actor_id != first.actor_id for m in self.messages):
            raise RunFailure("Mixed case or actor")
        if len({m.event_id for m in self.messages}) != len(self.messages):
            raise RunFailure("Duplicate event in batch")

    @property
    def scheduling(self) -> bool:
        return (
            len(self.messages) == 1 and self.messages[0].event_type == "customer.followup_requested"
        )

    @property
    def premium(self) -> bool:
        return (
            self.options is None
            and len(self.messages) == 1
            and self.messages[0].event_type == "operator.completed"
        )

    def get_case(self) -> CaseFacts:
        # Project explicitly even if given a Snapshot containing Dispatch notes.
        return CaseFacts(
            clock_at=self.case.clock_at,
            eta=self.case.eta,
            delivered_at=self.case.delivered_at,
        )


def _when(value: datetime) -> str:
    return value.astimezone(LONDON).strftime("%H:%M on %d %b (%Z)")


def render_reply(context: RunContext, *, include_status: bool) -> str:
    """Use current server facts even when decoding a replayed tool receipt."""
    noun = "message" if len(context.messages) == 1 else "messages"
    received = f"Thanks, I’ve received your {noun}."
    if not include_status:
        return received
    facts = context.get_case()
    if facts.delivered_at is not None:
        return f"{received} The courier recorded delivery at {_when(facts.delivered_at)}."
    if context.case.tracking_uncertain:
        return f"{received} Dispatch needs to confirm the delivery status."
    if context.case.scan_status == "attempt_failed":
        return f"{received} The driver couldn’t complete delivery. Dispatch needs to check access."
    if facts.clock_at >= facts.eta:
        return f"{received} The estimated time has passed and I can’t see a delivery scan yet."
    return f"{received} The latest delivery estimate is {_when(facts.eta)}."
