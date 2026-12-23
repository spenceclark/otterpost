from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from otterpost.adapters.platform import Assigned, Projection
from otterpost.domain.followups import allowed_minutes
from otterpost.domain.promise import Status
from otterpost.runtime.timers import disposition

ETA = datetime(2026, 12, 21, 18, tzinfo=UTC)
DUE = ETA + timedelta(minutes=30)


@pytest.mark.parametrize(
    ("status", "consent", "delivered", "offset", "allowed"),
    [
        (Status.SCHEDULED, True, False, 0, True),
        (Status.SCHEDULED, True, False, 3, True),
        (Status.SCHEDULED, True, False, -1, False),
        (Status.SCHEDULED, True, True, 0, False),
        (Status.SCHEDULED, False, False, 0, False),
        (Status.CANCELLED, True, False, 0, False),
        (Status.SENT, True, False, 0, False),
        (Status.QUEUED, True, False, 0, False),
    ],
)
def test_recheck_before_send(
    status: Status, consent: bool, delivered: bool, offset: int, allowed: bool
) -> None:
    case = Projection(
        generation=1,
        fired_at=DUE,
        fresh=True,
        review_reason=None,
        evidence_id=None,
        task_id=None,
        task_status=None,
        booking_status=None,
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
    current = Assigned(
        workspace_id=uuid4(),
        case_id=uuid4(),
        commitment_id=uuid4(),
        assignment=1,
        parcel=case,
        actions=["send"],
        request_event=None,
        finding=None,
    )
    timer = {
        "workspace_id": current.workspace_id,
        "case_id": current.case_id,
        "commitment_id": current.commitment_id,
        "assignment": 1,
        "due_at": DUE,
        "generation": 1,
    }
    assert (disposition(timer, current) == "admitted") is allowed
    assert disposition({**timer, "generation": 2}, current) == "superseded"
    disputed = case.model_copy(update={"dispute_open": True})
    assert disposition(timer, current.model_copy(update={"parcel": disputed})) == "superseded"
    assert not allowed_minutes(disputed.model_copy(update={"status": None, "clock_at": ETA}))
