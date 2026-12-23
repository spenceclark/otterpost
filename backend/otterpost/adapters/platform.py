"""The only operational interface available to Otto. Never forward caller credentials."""

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

import httpx
from pydantic import AwareDatetime, Field, model_validator

from otterpost.domain.contracts import CaseKey, Contract, CustomerText, OperatorFeedback
from otterpost.domain.promise import Investigation


class Event(CaseKey):
    source: Literal["platform"]
    schema_version: Literal[1]
    event_id: UUID
    reference: str
    case_version: int
    assignment: int
    event_type: str
    sequence: int
    occurred_at: AwareDatetime
    actor_kind: str
    actor_id: UUID | None
    causation_id: UUID
    correlation_id: UUID
    payload: dict[str, Any]

    @model_validator(mode="after")
    def validate_chat(self) -> Event:
        # A previous assignment can be replayed with a deliberately empty
        # payload. Keep its event identity for acknowledgement and deduplication.
        if self.event_type == "customer.message" and self.payload:
            if self.actor_kind != "customer" or not self.actor_id or not self.actor_id.int:
                raise ValueError("Missing customer identity")
            CustomerText.model_validate(self.payload)
        elif self.payload.get("channel") == "sms":
            # A reply from a phone is never a consent or approval event.
            raise ValueError("Invalid SMS event type")
        return self

    def operator_feedback(self) -> OperatorFeedback | None:
        if self.event_type != "operator.feedback":
            return None
        if (
            self.actor_kind != "operator"
            or self.actor_id is None
            or not self.actor_id.int
            or self.correlation_id != self.case_id
            or not self.event_id.int
            or not self.causation_id.int
        ):
            raise ValueError("Invalid feedback provenance")
        feedback = OperatorFeedback.model_validate(self.payload)
        if not feedback.trace_id.int:
            raise ValueError("Missing decision trace")
        return feedback


class Eligible(CaseKey):
    reference: str
    assignment: int
    case_version: int
    clock_at: AwareDatetime
    opened_at: AwareDatetime


class Projection(Investigation):
    fresh: bool
    generation: int
    fired_at: datetime | None
    review_reason: str | None
    evidence_id: UUID | None
    task_id: UUID | None
    task_status: str | None
    booking_status: str | None


class Assigned(CaseKey):
    commitment_id: UUID | None = None
    assignment: int
    parcel: Projection
    request_event: UUID | None
    finding: str | None
    actions: list[str]
    delivery_options: list[str] = Field(default_factory=list)


class Command(Contract):
    request_id: UUID
    expected_version: int
    action: Literal[
        "schedule", "reply", "send", "review", "assist", "book", "failure", "premium", "note"
    ]
    body: str | None = None
    due_at: datetime | None = None
    generation: int | None = None
    slot: str | None = None
    evidence_id: UUID | None = None
    approval_id: UUID | None = None
    interrupt_id: str | None = None
    trace_id: UUID | None = None
    events: list[UUID] = Field(default_factory=list)


class Receipt(Contract):
    commitment_id: UUID | None = None
    generation: int | None = None
    assignment: int | None = None
    due_at: AwareDatetime | None = None
    request_id: UUID
    receipt_id: UUID
    version: int
    status: str


class Platform:
    def __init__(self, http: httpx.AsyncClient):
        self.http = http

    async def eligible(self) -> list[Eligible]:
        response = await self.http.get("/internal/cases")
        return [Eligible.model_validate(row) for row in response.raise_for_status().json()]

    async def read(self, ref: str) -> Assigned:
        response = await self.http.get(f"/internal/cases/{ref}")
        return Assigned.model_validate_json(response.raise_for_status().content)

    async def submit(self, ref: str, command: Command, parent: str | None = None) -> Receipt:
        response = await self.http.post(
            f"/internal/cases/{ref}/actions",
            headers={"traceparent": parent} if parent else {},
            json=command.model_dump(mode="json", exclude_none=True),
        )
        receipt = Receipt.model_validate_json(response.raise_for_status().content)
        if receipt.request_id != command.request_id:
            raise ValueError("Mismatched receipt")
        return receipt
