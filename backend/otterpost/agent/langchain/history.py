"""Compact only whole turns. Prior requests are never evidence of consent."""

from dataclasses import dataclass
from typing import Any

from langchain_core.messages import AnyMessage, HumanMessage
from langgraph.graph.message import REMOVE_ALL_MESSAGES

from otterpost.agent.harness import RunContext, RunFailure

WINDOW = 4


@dataclass(frozen=True)
class History:
    messages: list[AnyMessage | dict[str, Any]]
    earlier_chats: int = 0
    earlier_delay_requests: int = 0


def scope(context: RunContext) -> str:
    key = context.messages[0].scope
    return f"{key.workspace_id}/{key.case_id}/{context.assignment}"


def compact(messages: list[AnyMessage], context: RunContext) -> History:
    """Return one atomic reducer update for the next invocation, never edit prior checkpoints."""
    starts = [i for i, m in enumerate(messages) if isinstance(m, HumanMessage)]
    if not starts:
        return History([])
    previous = messages[starts[-1]].response_metadata
    reset = {"role": "remove", "id": REMOVE_ALL_MESSAGES, "content": ""}
    # Don't import unscoped legacy turns or cross a handback or investigation.
    if context.options or previous.get("operational") or previous.get("scope") != scope(context):
        return History([reset])
    chats = previous.get("earlier_chats", 0)
    delays = previous.get("earlier_delay_requests", 0)
    if any(type(n) is not int or n < 0 for n in (chats, delays)):
        raise RunFailure("Invalid turn counts")
    if len(starts) < WINDOW:
        return History([], chats, delays)
    # Each retained human input travels with *all* its tool calls and receipts.
    # Only the two counts travel forward from discarded turns, never free text.
    for i in starts[: 1 - WINDOW]:
        if messages[i].response_metadata.get("delay_request"):
            delays += 1
        else:
            chats += 1
    return History([reset, *messages[starts[1 - WINDOW] :]], chats, delays)
