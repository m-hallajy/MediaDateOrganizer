from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional, Union

from app.filename_parser import ParsedFilenameDate, parse_date_from_filename
from app.jalali import format_jalali_date, format_time, gregorian_to_jalali, jalali_to_gregorian
from app.metadata_reader import MetadataDateResult, read_metadata


@dataclass(frozen=True)
class DetectedDateResult:
    found: bool
    source: str
    gregorian_datetime: Optional[datetime] = None
    jalali_date: Optional[str] = None
    jalali_time: Optional[str] = None
    filename_date: Optional[ParsedFilenameDate] = None
    metadata_date: Optional[MetadataDateResult] = None
    error: Optional[str] = None


def detect_media_date(file_path: Union[str, Path]) -> DetectedDateResult:
    path = Path(file_path)
    filename_date = parse_date_from_filename(path.name)

    if filename_date.found and filename_date.is_valid:
        filename_datetime = _filename_to_gregorian_datetime(filename_date)
        if filename_datetime is None:
            return _metadata_or_unknown(path, filename_date, "Invalid filename date.")

        metadata_date = None
        source = "Filename"
        final_datetime = filename_datetime

        if not filename_date.has_time:
            metadata_date = read_metadata(path)
            if (
                metadata_date.found
                and metadata_date.gregorian_datetime is not None
                and metadata_date.gregorian_datetime.date() == filename_datetime.date()
            ):
                final_datetime = filename_datetime.replace(
                    hour=metadata_date.gregorian_datetime.hour,
                    minute=metadata_date.gregorian_datetime.minute,
                    second=metadata_date.gregorian_datetime.second,
                )
                source = "Filename+MetadataTime"

        return _detected(
            source=source,
            gregorian_datetime=final_datetime,
            filename_date=filename_date,
            metadata_date=metadata_date,
        )

    return _metadata_or_unknown(path, filename_date)


def _metadata_or_unknown(
    path: Path,
    filename_date: Optional[ParsedFilenameDate],
    filename_error: Optional[str] = None,
) -> DetectedDateResult:
    metadata_date = read_metadata(path)
    if metadata_date.found and metadata_date.gregorian_datetime is not None:
        return _detected(
            source=metadata_date.source or "Metadata",
            gregorian_datetime=metadata_date.gregorian_datetime,
            filename_date=filename_date,
            metadata_date=metadata_date,
        )

    error_parts = []
    if filename_error:
        error_parts.append(filename_error)
    if filename_date and filename_date.error:
        error_parts.append(filename_date.error)
    if metadata_date.error:
        error_parts.append(metadata_date.error)

    return DetectedDateResult(
        found=False,
        source="Unknown",
        filename_date=filename_date,
        metadata_date=metadata_date,
        error=" ".join(error_parts) if error_parts else None,
    )


def _detected(
    source: str,
    gregorian_datetime: datetime,
    filename_date: Optional[ParsedFilenameDate] = None,
    metadata_date: Optional[MetadataDateResult] = None,
) -> DetectedDateResult:
    jalali_parts = gregorian_to_jalali(gregorian_datetime)
    return DetectedDateResult(
        found=True,
        source=source,
        gregorian_datetime=gregorian_datetime,
        jalali_date=format_jalali_date(jalali_parts),
        jalali_time=format_time(jalali_parts),
        filename_date=filename_date,
        metadata_date=metadata_date,
    )


def _filename_to_gregorian_datetime(parsed: ParsedFilenameDate) -> Optional[datetime]:
    hour = parsed.hour if parsed.has_time and parsed.hour is not None else 0
    minute = parsed.minute if parsed.has_time and parsed.minute is not None else 0
    second = parsed.second if parsed.has_time and parsed.second is not None else 0

    try:
        if parsed.date_type == "jalali":
            return jalali_to_gregorian(parsed.year, parsed.month, parsed.day, hour, minute, second)
        return datetime(parsed.year, parsed.month, parsed.day, hour, minute, second)
    except (TypeError, ValueError):
        return None


__all__ = ["DetectedDateResult", "detect_media_date"]
