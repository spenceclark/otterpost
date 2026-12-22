from datetime import datetime
from zoneinfo import ZoneInfo

LONDON = ZoneInfo("Europe/London")


def local_time(instant: datetime) -> str:
    return instant.astimezone(LONDON).strftime("%H:%M")
