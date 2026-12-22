"""Input and output boundary for the offline message provider."""

from typing import Literal, Protocol

from pydantic import AwareDatetime, SecretStr, TypeAdapter

from otterpost.domain.contracts import Contract


class CaseFacts(Contract):
    clock_at: AwareDatetime
    eta: AwareDatetime
    delivered_at: AwareDatetime | None


class Turn(Contract):
    # Keep free text out of repr and default JSON serialisation.
    messages: tuple[SecretStr, ...]
    source: Literal["web"] = "web"
    actor: Literal["customer"] = "customer"
    facts: CaseFacts | None = None


class GetCase(Contract):
    # No arguments. The harness binds this read to the worker's case.
    tool: Literal["get_case"]


class Acknowledge(Contract):
    reply: Literal["received", "include_status"]


decision = TypeAdapter(GetCase | Acknowledge)


class Provider(Protocol):
    async def __call__(self, turn: Turn) -> dict[str, object]:
        """Return a tool request or a reply choice for strict validation."""
        ...
