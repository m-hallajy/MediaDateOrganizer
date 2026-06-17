from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time
from typing import Optional

from persiantools.jdatetime import JalaliDate, JalaliDateTime


@dataclass(frozen=True)
class JalaliDateTimeParts:
    year: int
    month: int
    day: int
    hour: int = 0
    minute: int = 0
    second: int = 0


def gregorian_to_jalali(value: datetime) -> JalaliDateTimeParts:
    jalali_value = JalaliDateTime.to_jalali(value)
    return JalaliDateTimeParts(
        year=jalali_value.year,
        month=jalali_value.month,
        day=jalali_value.day,
        hour=jalali_value.hour,
        minute=jalali_value.minute,
        second=jalali_value.second,
    )


def jalali_to_gregorian(
    year: int,
    month: int,
    day: int,
    hour: int = 0,
    minute: int = 0,
    second: int = 0,
) -> datetime:
    return JalaliDateTime(year, month, day, hour, minute, second).to_gregorian()


def is_valid_jalali_date(year: int, month: int, day: int) -> bool:
    try:
        JalaliDate(year, month, day)
    except ValueError:
        return False
    return True


def format_jalali_date(value: datetime | JalaliDateTimeParts) -> str:
    parts = value if isinstance(value, JalaliDateTimeParts) else gregorian_to_jalali(value)
    return f"{parts.year:04d}-{parts.month:02d}-{parts.day:02d}"


def format_time(
    value: datetime | JalaliDateTimeParts | time | None,
    default: Optional[str] = None,
) -> Optional[str]:
    if value is None:
        return default
    return f"{value.hour:02d}{value.minute:02d}{value.second:02d}"


def to_jalali(value: date | datetime) -> str:
    if isinstance(value, datetime):
        return format_jalali_date(value)
    return str(JalaliDate.to_jalali(value))


__all__ = [
    "JalaliDateTimeParts",
    "format_jalali_date",
    "format_time",
    "gregorian_to_jalali",
    "is_valid_jalali_date",
    "jalali_to_gregorian",
    "to_jalali",
]
