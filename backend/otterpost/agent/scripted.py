"""Deterministic choices for the first recording fixture only."""

from datetime import datetime, timedelta


def check_time(eta: datetime) -> datetime:
    return eta + timedelta(minutes=30)


def delay_message(reference: str) -> str:
    return f"OtterPost: {reference} is still on its way. Is there anything the driver should know?"
