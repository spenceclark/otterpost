"""Trusted case context and typed boundaries for the first web-to-worker handoff."""

from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Principal(Contract):
    workspace_id: UUID
    account_id: UUID
    display_name: str
    role: Literal["customer", "operator"]


class CaseKey(Contract):
    workspace_id: UUID
    case_id: UUID


class OperatorFeedback(Contract):
    """The only two feedback fields allowed across the Dispatch boundary."""

    trace_id: UUID
    rating: Literal["helpful", "needs_review"]


class TextInput(Contract):
    request_id: UUID
    body: str = Field(min_length=1, max_length=2000, pattern=r"\S")


class Accepted(Contract):
    request_id: UUID
    receipt_id: UUID


class CaseEvent(Contract):
    scope: CaseKey
    event_id: UUID
    external_id: UUID
    occurred_at: AwareDatetime
    payload_version: Literal[1] = 1


class CustomerText(Contract):
    """Only message text and a channel may cross the SMS adapter boundary."""

    channel: Literal["web", "sms"] = "web"
    body: str = Field(min_length=1, max_length=2000, pattern=r"\S")


class CustomerMessage(CaseEvent):
    actor_id: UUID
    source: Literal["web", "sms"] = "web"
    event_type: Literal["customer.message", "customer.followup_requested", "operator.completed"] = (
        "customer.message"
    )
    body: str


class OperationalEvent(CaseEvent):
    """Machine events need no invented customer identity or message body."""

    actor_id: UUID | None
    event_type: Literal[
        "courier.scan",
        "tracking.changed",
        "ownership.returned",
        "operator.completed",
        "followup.due",
    ]


type Reason = Literal[
    "disputed_proof",
    "await_dispatch",
    "check_booking",
    "await_tracking",
    "no_slot",
    "clarify_handback",
    "monitor",
]


class Assistance(Contract):
    action: Literal["assist"] = "assist"


class Notification(Contract):
    action: Literal["send"] = "send"


class Redelivery(Contract):
    action: Literal["book"] = "book"
    slot: Literal["standard-am"]


class NoAction(Contract):
    action: Literal["review"] = "review"
    reason: Reason


type Decision = Assistance | Notification | Redelivery | NoAction


class FollowUp(Contract):
    due_at: AwareDatetime
    purpose: Literal["delay_sms"]
    condition: Literal["undelivered"]
    evidence_ids: tuple[UUID, ...] = Field(min_length=1)
    reason: str = Field(min_length=1)


class Execution(Contract):
    """References to the computation, separate from the proposed business actions."""

    thread_id: UUID
    checkpoint_id: str
    requested_model: str
    model_settings: dict[str, str | int]
    versions: dict[str, str]
    returned_model: str | None
    provider: str | None
    model_calls: int
    tool_calls: int
    cost_usd: Decimal | None = None
    input_tokens: int = 0
    output_tokens: int = 0
    restored: bool
    trace_id: UUID | None = None


class RunPlan(Contract):
    scope: CaseKey
    batch_id: UUID
    event_ids: tuple[UUID, ...] = Field(min_length=1)
    control_version: int = Field(ge=1)
    follow_ups: tuple[FollowUp, ...] = Field(max_length=2)
    decision: Decision | None = Field(default=None, discriminator="action")
    reply: str | None = Field(default=None, min_length=1, max_length=1200)
    execution: Execution | None = None


class NotificationKey(Contract):
    scope: CaseKey
    commitment_id: UUID
    generation: int = Field(ge=1)
    purpose: Literal["delay_sms"]


class DeliveryReceipt(Contract):
    action: NotificationKey
    provider_id: str
    observed_at: AwareDatetime
    outcome: Literal["accepted", "delivered", "failed"]
