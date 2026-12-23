import pytest
from otterpost.domain.contracts import CustomerText
from pydantic import ValidationError


@pytest.mark.parametrize("body", ["", "  \n", "x" * 2001])
def test_reject_invalid_messages(body: str) -> None:
    with pytest.raises(ValidationError):
        CustomerText(body=body)
