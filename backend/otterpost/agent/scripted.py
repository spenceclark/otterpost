"""Deterministic choices for the first recording fixture only."""

from datetime import datetime, timedelta

from otterpost.agent.provider import Turn


async def scripted_turn(turn: Turn) -> dict[str, object]:
    """Offline recording fixture. Free text cannot select a tool or destination."""
    if turn.facts is None:
        return {"tool": "get_case"}
    if (
        turn.facts.delivered_at is not None
        or turn.facts.clock_at >= turn.facts.eta
        or any("?" in message.get_secret_value() for message in turn.messages)
    ):
        return {"reply": "include_status"}
    return {"reply": "received"}


def check_time(eta: datetime) -> datetime:
    return eta + timedelta(minutes=30)


def delay_message(reference: str) -> str:
    return f"OtterPost: {reference} is still on its way. Is there anything the driver should know?"
