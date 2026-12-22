from uuid import uuid4

import pytest
from otterpost.domain.contracts import CaseKey, NotificationKey, TextInput
from pydantic import ValidationError


@pytest.mark.parametrize("body", ["", "  \n", "x" * 2001])
def test_reject_invalid_messages(body: str) -> None:
    with pytest.raises(ValidationError):
        TextInput(request_id=uuid4(), body=body)


def test_notification_identity_survives_retries_but_changes_on_reschedule() -> None:
    action = NotificationKey(
        scope=CaseKey(workspace_id=uuid4(), case_id=uuid4()),
        commitment_id=uuid4(),
        generation=1,
        purpose="delay_sms",
    )
    retry = NotificationKey.model_validate_json(action.model_dump_json())
    assert retry == action
    assert retry.model_copy(update={"generation": 2}) != action
