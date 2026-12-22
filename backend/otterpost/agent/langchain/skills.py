"""Read-only skill catalogue for Otto's restricted Deep Agents profile."""

from dataclasses import dataclass

from otterpost.agent.harness import RunContext


@dataclass(frozen=True)
class Skill:
    name: str
    description: str
    guidance: str


MISSED = Skill(
    "missed-delivery-v1",
    "Check a delivery estimate or a conditional delay reminder.",
    "Respect explicit opt-in. When an authorised reminder falls due propose notify_customer. "
    "The platform checks the latest tracking before dispatch, even when a poll is delayed. "
    "Never claim a message has been sent. If nothing is due, monitor the next tracking update.",
)
DEPOT = Skill(
    "depot-assistance-v1",
    "Handle failed attempts, access checks and redelivery.",
    "Request assistance for missing entrance evidence. With verified access, prefer an eligible "
    "standard slot. A premium review requires its own approval. Never infer access or consent "
    "from a handback. If it raises a concern that needs human clarification, choose "
    "clarify_handback when available. An existing task or booking needs no duplicate. "
    "Only the courier receipt confirms a redelivery.",
)
DISPUTE = Skill(
    "disputed-proof-v1",
    "Handle conflicting proof of delivery.",
    "Leave the conflict for Dispatch to investigate. Do not settle disputed proof, promise "
    "a booking or send an update. For an investigation, record disputed_proof.",
)

# The catalogue belongs in the profile. The protected get_case tool supplies
# only the relevant instructions, without exposing a writable filesystem.
CATALOGUE = "\n".join(f"{s.name} — {s.description}" for s in (MISSED, DEPOT, DISPUTE))


def select(context: RunContext) -> Skill:
    if context.case.tracking_uncertain or (
        context.options and "disputed_proof" in context.options.reasons
    ):
        return DISPUTE
    if context.case.scan_status == "attempt_failed" or context.premium:
        return DEPOT
    return MISSED
