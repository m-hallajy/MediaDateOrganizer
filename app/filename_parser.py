from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path, PureWindowsPath
import re
from typing import Optional, Pattern, Sequence, Union


@dataclass(frozen=True)
class ParsedFilenameDate:
    found: bool
    date_type: Optional[str] = None
    year: Optional[int] = None
    month: Optional[int] = None
    day: Optional[int] = None
    hour: Optional[int] = None
    minute: Optional[int] = None
    second: Optional[int] = None
    has_time: bool = False
    sequence: Optional[int] = None
    is_valid: bool = False
    error: Optional[str] = None
    matched_pattern: Optional[str] = None


@dataclass(frozen=True)
class _PatternSpec:
    name: str
    regex: Pattern[str]


_YEAR = r"(?P<year>(?:13|14|19|20)\d{2})"
_MONTH = r"(?P<month>\d{1,2})"
_DAY = r"(?P<day>\d{1,2})"
_COMPACT_MONTH = r"(?P<month>\d{2})"
_COMPACT_DAY = r"(?P<day>\d{2})"
_HOUR = r"(?P<hour>\d{2})"
_MINUTE = r"(?P<minute>\d{2})"
_SECOND = r"(?P<second>\d{2})"

_TIME_JOINER = r"(?:\s+at\s+|[_\s-])"

_PATTERNS: Sequence[_PatternSpec] = (
    _PatternSpec(
        "pxl_compact_gregorian_date_time_milliseconds",
        re.compile(
            r"(?<![A-Za-z0-9])PXL_"
            + _YEAR
            + _COMPACT_MONTH
            + _COMPACT_DAY
            + r"_"
            + _HOUR
            + _MINUTE
            + _SECOND
            + r"\d{3}(?!\d)",
            re.IGNORECASE,
        ),
    ),
    _PatternSpec(
        "compact_date_time",
        re.compile(
            r"(?<!\d)"
            + _YEAR
            + _COMPACT_MONTH
            + _COMPACT_DAY
            + _HOUR
            + _MINUTE
            + _SECOND
            + r"(?!\d)"
        ),
    ),
    _PatternSpec(
        "compact_date_with_compact_time",
        re.compile(
            r"(?<!\d)"
            + _YEAR
            + _COMPACT_MONTH
            + _COMPACT_DAY
            + r"[_\-\s]"
            + _HOUR
            + _MINUTE
            + _SECOND
            + r"(?!\d)"
        ),
    ),
    _PatternSpec(
        "separated_date_with_separated_time",
        re.compile(
            r"(?<!\d)"
            + _YEAR
            + r"[-_.]"
            + _MONTH
            + r"[-_.]"
            + _DAY
            + _TIME_JOINER
            + _HOUR
            + r"[-.]"
            + _MINUTE
            + r"[-.]"
            + _SECOND
            + r"(?!\d)",
            re.IGNORECASE,
        ),
    ),
    _PatternSpec(
        "separated_date_with_compact_time",
        re.compile(
            r"(?<!\d)"
            + _YEAR
            + r"[-_.]"
            + _MONTH
            + r"[-_.]"
            + _DAY
            + _TIME_JOINER
            + _HOUR
            + _MINUTE
            + _SECOND
            + r"(?!\d)",
            re.IGNORECASE,
        ),
    ),
    _PatternSpec(
        "compact_date",
        re.compile(
            r"(?<!\d)"
            + _YEAR
            + _COMPACT_MONTH
            + _COMPACT_DAY
            + r"(?!\d)"
        ),
    ),
    _PatternSpec(
        "separated_date",
        re.compile(
            r"(?<!\d)"
            + _YEAR
            + r"[-_.]"
            + _MONTH
            + r"[-_.]"
            + _DAY
            + r"(?!\d)"
        ),
    ),
)


def parse_date_from_filename(file_path: Union[str, Path]) -> ParsedFilenameDate:
    """Extract a Gregorian or Jalali date/time from a media filename."""
    stem = _get_filename_stem(file_path)

    for pattern in _PATTERNS:
        match = pattern.regex.search(stem)
        if not match:
            continue
        return _result_from_match(stem, match, pattern.name)

    return ParsedFilenameDate(
        found=False,
        is_valid=False,
        error="No supported filename date pattern found.",
    )


def _result_from_match(
    stem: str,
    match: re.Match[str],
    matched_pattern: str,
) -> ParsedFilenameDate:
    year = int(match.group("year"))
    month = int(match.group("month"))
    day = int(match.group("day"))
    date_type = _date_type_for_year(year)

    hour = _group_as_int(match, "hour")
    minute = _group_as_int(match, "minute")
    second = _group_as_int(match, "second")
    has_time = _has_time(match) and _is_valid_time(hour, minute, second)
    sequence_start = match.end() if has_time else match.end("day")
    sequence = None if has_time else _extract_sequence(stem, sequence_start)

    errors = []
    if not _is_valid_date(date_type, year, month, day):
        errors.append(f"Invalid {date_type} date.")

    return ParsedFilenameDate(
        found=True,
        date_type=date_type,
        year=year,
        month=month,
        day=day,
        hour=hour if has_time else None,
        minute=minute if has_time else None,
        second=second if has_time else None,
        has_time=has_time,
        sequence=sequence,
        is_valid=not errors,
        error=" ".join(errors) if errors else None,
        matched_pattern=matched_pattern,
    )


def _get_filename_stem(file_path: Union[str, Path]) -> str:
    name = PureWindowsPath(str(file_path)).name
    if "." not in name:
        return name
    return name.rsplit(".", 1)[0]


def _date_type_for_year(year: int) -> str:
    if str(year).startswith(("13", "14")):
        return "jalali"
    return "gregorian"


def _has_time(match: re.Match[str]) -> bool:
    return match.groupdict().get("hour") is not None


def _group_as_int(match: re.Match[str], group_name: str) -> Optional[int]:
    value = match.groupdict().get(group_name)
    return int(value) if value is not None else None


def _extract_sequence(stem: str, end_index: int) -> Optional[int]:
    suffix = stem[end_index:]
    match = re.fullmatch(r"[_\-\s]+(\d+)", suffix)
    if not match:
        return None

    value = match.group(1)
    if len(value) == 6 and _is_valid_compact_time(value):
        return None
    return int(value)


def _is_valid_date(date_type: str, year: int, month: int, day: int) -> bool:
    if date_type == "jalali":
        return _is_valid_jalali_date(year, month, day)
    return _is_valid_gregorian_date(year, month, day)


def _is_valid_gregorian_date(year: int, month: int, day: int) -> bool:
    if not 1 <= month <= 12:
        return False
    if day < 1:
        return False

    month_days = (
        31,
        29 if _is_gregorian_leap_year(year) else 28,
        31,
        30,
        31,
        30,
        31,
        31,
        30,
        31,
        30,
        31,
    )
    return day <= month_days[month - 1]


def _is_gregorian_leap_year(year: int) -> bool:
    return year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)


def _is_valid_jalali_date(year: int, month: int, day: int) -> bool:
    if not 1 <= month <= 12:
        return False
    if day < 1:
        return False
    if month <= 6:
        return day <= 31
    if month <= 11:
        return day <= 30
    return day <= (30 if _is_jalali_leap_year(year) else 29)


def _is_jalali_leap_year(year: int) -> bool:
    ep_base = year - 474 if year >= 0 else year - 473
    ep_year = 474 + (ep_base % 2820)
    return ((ep_year * 682) - 110) % 2816 < 682


def _is_valid_time(
    hour: Optional[int],
    minute: Optional[int],
    second: Optional[int],
) -> bool:
    if hour is None or minute is None or second is None:
        return False
    return 0 <= hour <= 23 and 0 <= minute <= 59 and 0 <= second <= 59


def _is_valid_compact_time(value: str) -> bool:
    if not re.fullmatch(r"\d{6}", value):
        return False
    return _is_valid_time(int(value[:2]), int(value[2:4]), int(value[4:6]))


__all__ = ["ParsedFilenameDate", "parse_date_from_filename"]
