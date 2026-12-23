from enum import StrEnum
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict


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
