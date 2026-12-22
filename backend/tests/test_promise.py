from datetime import UTC, datetime, timedelta

import pytest
from otterpost.domain.followups import allowed_minutes
from otterpost.domain.promise import Investigation, Status

ETA = datetime(2026, 12, 21, 18, tzinfo=UTC)
DUE = ETA + timedelta(minutes=30)


@pytest.mark.parametrize(
    ("status", "consent", "delivered", "offset", "allowed"),
    [
        (Status.QUEUED, True, False, 0, True),
        (Status.QUEUED, True, False, 3, True),
        (Status.QUEUED, True, False, -1, False),
        (Status.QUEUED, True, True, 0, False),
        (Status.QUEUED, False, False, 0, False),
        (Status.CANCELLED, True, False, 0, False),
        (Status.SENT, True, False, 0, False),
        (Status.SCHEDULED, True, False, 0, False),
    ],
)
def test_recheck_before_send(
    status: Status, consent: bool, delivered: bool, offset: int, allowed: bool
) -> None:
    case = Investigation(
        reference="OP-1047",
        control_version=1,
        owner="otto",
        customer_name="Alex Morgan",
        eta=ETA,
        clock_at=DUE + timedelta(minutes=offset),
        due_at=DUE,
        delivered_at=DUE - timedelta(minutes=1) if delivered else None,
        sms_consent=consent,
        status=status,
    )
    assert case.may_send() is allowed
    disputed = case.model_copy(update={"dispute_open": True})
    assert not disputed.may_send()
    assert not allowed_minutes(disputed.model_copy(update={"status": None, "clock_at": ETA}))
