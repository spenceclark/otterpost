from datetime import datetime
from enum import StrEnum
from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field


class Status(StrEnum):
    SCHEDULED = "scheduled"
    QUEUED = "queued"
    CANCELLED = "cancelled"
    SENT = "sent"


class Investigation(BaseModel):
    model_config = ConfigDict(frozen=True)
    private_notes: tuple[str, ...] = ()
    internal_notes: tuple[str, ...] = ()
    verified_access: bool = False
    reference: str
    control_version: int
    owner: Literal["otto", "operator"]
    customer_name: str
    clock_at: AwareDatetime
    eta: AwareDatetime
    delivered_at: AwareDatetime | None
    dispute_open: bool = False
    scan_at: AwareDatetime | None = None
    tracking_uncertain: bool = False
    scan_status: Literal["out_for_delivery", "attempt_failed", "delivered"] = "out_for_delivery"
    sms_consent: bool
    due_at: AwareDatetime | None
    status: Status | None

    @property
    def otto_assigned(self) -> bool:
        # Dispatch owns proof disputes even if an older owner flag says Otto.
        return self.owner == "otto" and not self.dispute_open

    def may_send(self) -> bool:
        return (
            self.status == Status.QUEUED
            and self.otto_assigned
            and self.sms_consent
            and self.delivered_at is None
            and not self.tracking_uncertain
            and self.due_at is not None
            and self.clock_at >= self.due_at
        )


class Entry(BaseModel):
    sequence: int
    occurred_at: datetime
    source: str
    body: str
    trace_id: UUID | None = None


class Snapshot(Investigation):
    timeline: list[Entry]
    pending_messages: int
    can_request_delay: bool = False


class DemoCommand(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: UUID
    expected_version: int = Field(ge=1)
    action: Literal[
        "subscribe",
        "cancel",
        "before_restart",
        "deliver",
        "advance",
        "depot_failed",
        "depot_delivered",
        "partner_delivered",
        "next_poll",
        "morning_review",
    ]
