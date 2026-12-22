"""Policy shared by the tool projection and the final transaction."""

from datetime import timedelta

from otterpost.domain.promise import Investigation, Status


def allowed_minutes(case: Investigation) -> tuple[int, ...]:
    """Prefer 30 minutes in the demo. A late opt-in still needs five minutes' notice."""
    if (
        case.tracking_uncertain
        or case.dispute_open
        or case.delivered_at
        or case.scan_status == "attempt_failed"
        or case.status not in (None, Status.CANCELLED)
    ):
        return ()
    return tuple(
        minutes
        for minutes in (30, 15, 45, 60)
        if timedelta(minutes=5)
        <= case.eta + timedelta(minutes=minutes) - case.clock_at
        <= timedelta(days=7)
    )
