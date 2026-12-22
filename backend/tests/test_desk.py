"""The scheduled review uses wall time even on the 23 and 25 hour days."""

from datetime import UTC, date, datetime, timedelta

import pytest
from otterpost.runtime.reviews import latest


@pytest.mark.parametrize(("day", "hour"), [(date(2027, 3, 28), 7), (date(2027, 10, 31), 8)])
def test_morning_boundary(day: date, hour: int):
    instant = datetime(day.year, day.month, day.day, hour, tzinfo=UTC)
    assert latest(instant) == day
    assert latest(instant - timedelta(seconds=1)) == day - timedelta(days=1)
