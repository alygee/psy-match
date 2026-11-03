from datetime import UTC, datetime, time, timedelta
from zoneinfo import ZoneInfo

BUSINESS_TZ = ZoneInfo("Europe/Moscow")
WINDOW_START = time(8, 0)
WINDOW_END = time(20, 0)
RESPONSE_SLA = timedelta(hours=3)


def now_utc() -> datetime:
    return datetime.now(UTC)


def add_business_hours(start: datetime, duration: timedelta) -> datetime:
    """Прибавляет рабочее время в окне 08:00–20:00 по Москве (вне окна таймер стоит); результат в UTC."""
    if start.tzinfo is None:
        raise ValueError("start must be timezone-aware")
    current = start.astimezone(BUSINESS_TZ)
    remaining = duration
    while True:
        day = current.date()
        window_start = datetime.combine(day, WINDOW_START, BUSINESS_TZ)
        window_end = datetime.combine(day, WINDOW_END, BUSINESS_TZ)
        if current < window_start:
            current = window_start
        elif current >= window_end:
            current = datetime.combine(day + timedelta(days=1), WINDOW_START, BUSINESS_TZ)
            continue
        available = window_end - current
        if remaining <= available:
            return (current + remaining).astimezone(UTC)
        remaining -= available
        current = window_end
