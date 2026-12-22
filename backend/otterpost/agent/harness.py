"""Stage one offline web acknowledgement. The worker owns persistence and retries."""

import asyncio
import logging
from dataclasses import dataclass, field
from datetime import datetime
from uuid import UUID
from zoneinfo import ZoneInfo

from pydantic import Field, SecretStr, ValidationError

from otterpost.agent.provider import Acknowledge, CaseFacts, GetCase, Provider, Turn, decision
from otterpost.agent.scripted import scripted_turn
from otterpost.domain.contracts import Contract, CustomerMessage, RunPlan
from otterpost.domain.promise import Investigation

logger = logging.getLogger(__name__)
LONDON = ZoneInfo("Europe/London")


class RunFailure(Exception):
    """Safe reason for a rejected run. Never include provider payloads here."""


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
    messages: tuple[CustomerMessage, ...] = field(repr=False)

    def __post_init__(self) -> None:
        if self.case.owner != "otto":
            raise RunFailure("Case belongs to an operator")
        if not self.messages:
            raise RunFailure("Empty message batch")
        first = self.messages[0]
        if any(m.scope != first.scope or m.actor_id != first.actor_id for m in self.messages):
            raise RunFailure("Mixed case or actor")
        if len({m.event_id for m in self.messages}) != len(self.messages):
            raise RunFailure("Duplicate event in batch")

    def get_case(self) -> CaseFacts:
        # Project explicitly even if given a Snapshot containing Dispatch notes.
        return CaseFacts(
            clock_at=self.case.clock_at,
            eta=self.case.eta,
            delivered_at=self.case.delivered_at,
        )


def _when(value: datetime) -> str:
    return value.astimezone(LONDON).strftime("%H:%M on %d %b (%Z)")


def _render(choice: Acknowledge, turn: Turn) -> str:
    noun = "message" if len(turn.messages) == 1 else "messages"
    received = f"Thanks, I’ve received your {noun}."
    if choice.reply == "received":
        return received
    facts = turn.facts
    if facts is None:
        raise RunFailure("Tracking read required before status reply")
    if facts.delivered_at is not None:
        return f"{received} The courier recorded delivery at {_when(facts.delivered_at)}."
    if facts.clock_at >= facts.eta:
        return f"{received} The estimated time has passed and I can’t see a delivery scan yet."
    return f"{received} The latest delivery estimate is {_when(facts.eta)}."


async def plan(context: RunContext, provider: Provider, budget: Budget = DEFAULT_BUDGET) -> RunPlan:
    turn = Turn(messages=tuple(SecretStr(message.body) for message in context.messages))
    reads = 0
    async with asyncio.timeout(budget.seconds):
        for call in range(1, budget.model_calls + 1):
            try:
                raw = await provider(turn)
            except RuntimeError, OSError, ValueError, TypeError:
                raise RunFailure("Provider failed") from None
            try:
                action = decision.validate_python(raw, strict=True)
            except ValidationError:
                raise RunFailure("Unsupported provider response") from None
            if isinstance(action, GetCase):
                if reads >= budget.tool_calls:
                    raise RunFailure("Tool budget exhausted")
                reads += 1
                turn = turn.model_copy(update={"facts": context.get_case()})
                continue
            reply = _render(action, turn)
            # Export only identifiers and counters, never the turn or raw provider result.
            logger.info(
                "Staged web reply thread=%s batch=%s events=%d provider_turns=%d tool_calls=%d",
                context.thread_id,
                context.batch_id,
                len(context.messages),
                call,
                reads,
            )
            return RunPlan(
                scope=context.messages[0].scope,
                batch_id=context.batch_id,
                event_ids=tuple(m.event_id for m in context.messages),
                control_version=context.case.control_version,
                follow_ups=(),
                reply=reply,
            )
    raise RunFailure("Model budget exhausted")


async def run_messages(
    *,
    case: Investigation,
    messages: tuple[CustomerMessage, ...],
    batch_id: UUID,
    thread_id: UUID,
) -> RunPlan:
    """Accept a worker-scoped batch in inbox order without performing any writes."""
    context = RunContext(batch_id=batch_id, thread_id=thread_id, case=case, messages=messages)
    return await plan(context, scripted_turn)
