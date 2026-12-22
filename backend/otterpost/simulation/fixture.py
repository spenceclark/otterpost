from datetime import datetime
from uuid import UUID
from zoneinfo import ZoneInfo

WORKSPACE = UUID("10000000-0000-4000-8000-000000000001")
CUSTOMER = UUID("20000000-0000-4000-8000-000000000001")
CASE = UUID("30000000-0000-4000-8000-000000000001")
LONDON = ZoneInfo("Europe/London")


def local_time(instant: datetime) -> str:
    return instant.astimezone(LONDON).strftime("%H:%M")
