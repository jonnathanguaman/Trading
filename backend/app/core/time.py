from datetime import UTC, datetime, time
from zoneinfo import ZoneInfo

from app.core.constants import NY_TIMEZONE


def ensure_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def to_ny(value: datetime) -> datetime:
    return ensure_utc(value).astimezone(ZoneInfo(NY_TIMEZONE))


def parse_hhmm(value: str) -> time:
    hour, minute = value.split(":", 1)
    return time(int(hour), int(minute))


def in_ny_window(value: datetime, start: str, end: str) -> bool:
    local = to_ny(value).time()
    start_time = parse_hhmm(start)
    end_time = parse_hhmm(end)
    if start_time <= end_time:
        return start_time <= local <= end_time
    return local >= start_time or local <= end_time
