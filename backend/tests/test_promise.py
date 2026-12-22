from datetime import UTC, datetime, timedelta

import pytest
from otterpost.agent.scripted import check_time
from otterpost.domain.promise import Investigation, Status

ETA = datetime(2026, 12, 21, 18, tzinfo=UTC)
DUE = check_time(ETA)


def test_scripted_check() -> None:
    assert DUE == datetime(2026, 12, 21, 18, 30, tzinfo=UTC)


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
