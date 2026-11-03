from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from app.services.clock import add_business_hours

MSK = ZoneInfo("Europe/Moscow")


@pytest.mark.parametrize(
    ("start", "expected"),
    [
        # Внутри окна — просто +3 часа.
        ((2030, 1, 1, 10, 0), (2030, 1, 1, 13, 0)),
        # Таймер приостанавливается в 20:00 и продолжается в 08:00.
        ((2030, 1, 1, 19, 0), (2030, 1, 2, 10, 0)),
        # Заявка ночью — отсчёт начинается с 08:00.
        ((2030, 1, 1, 23, 30), (2030, 1, 2, 11, 0)),
        ((2030, 1, 2, 3, 0), (2030, 1, 2, 11, 0)),
        # Ровно на границе окна.
        ((2030, 1, 1, 17, 0), (2030, 1, 1, 20, 0)),
        ((2030, 1, 1, 20, 0), (2030, 1, 2, 11, 0)),
        ((2030, 1, 1, 19, 59), (2030, 1, 2, 10, 59)),
    ],
)
def test_add_business_hours(start: tuple[int, ...], expected: tuple[int, ...]) -> None:
    result = add_business_hours(datetime(*start, tzinfo=MSK), timedelta(hours=3))

    assert result == datetime(*expected, tzinfo=MSK)
    assert result.utcoffset() is not None


def test_add_business_hours_accepts_utc_and_spans_days() -> None:
    start = datetime(2030, 1, 1, 16, 0, tzinfo=ZoneInfo("UTC"))  # 19:00 MSK

    assert add_business_hours(start, timedelta(hours=15)) == datetime(2030, 1, 3, 10, 0, tzinfo=MSK)


def test_add_business_hours_rejects_naive_datetime() -> None:
    with pytest.raises(ValueError):
        add_business_hours(datetime(2030, 1, 1, 10), timedelta(hours=3))
