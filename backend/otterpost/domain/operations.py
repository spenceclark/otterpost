"""Compute the narrowest set of proposals from current assigned-case facts."""

from dataclasses import dataclass, field

from otterpost.domain.contracts import Decision, Reason

# These reasons are private Dispatch copy. Free text is never a review or an instruction.
REASONS: dict[Reason, str] = {
    "disputed_proof": "Conflicting delivery evidence. Dispatch needs to check proof before acting.",
    "await_dispatch": "Dispatch already has an open task. Await the finding or decision.",
    "check_booking": "Redelivery is already on file. Check the courier receipt before acting again.",
    "await_tracking": "Tracking needs refreshing. Wait for the next partner poll.",
    "no_slot": "No eligible standard slot. Dispatch needs to check redelivery options.",
    "clarify_handback": "The handback needs clarification. Dispatch should check before proceeding.",
    "monitor": "No action due. Continue monitoring for a change in tracking.",
}


@dataclass(frozen=True)
class Options:
    """A proposal cannot supply authority, IDs, destinations or customer copy."""

    fresh: bool
    verified_access: bool
    notify: bool = False
    assist: bool = False
    slots: tuple[str, ...] = ()
    reasons: tuple[Reason, ...] = ()
    handback: str | None = field(default=None, repr=False)

    def permits(self, decision: Decision) -> bool:
        match decision.action:
            case "send":
                return self.notify
            case "assist":
                return self.assist
            case "book":
                return decision.slot in self.slots
            case "review":
                return decision.reason in self.reasons
