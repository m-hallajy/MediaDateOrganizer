from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import csv
from pathlib import Path
import shutil
from typing import Any, Optional, Union

from app.duplicate_handler import get_unique_destination_path
from app.filename_parser import ParsedFilenameDate, parse_date_from_filename
from app.jalali import format_jalali_date, format_time, gregorian_to_jalali, jalali_to_gregorian
from app.metadata_reader import MetadataDateResult, read_metadata
from app.scanner import ScannedFile, scan_directory


BASE_DIR = Path(__file__).resolve().parents[1]
LOG_DIR = BASE_DIR / "logs"

VALIDATE_CSV_COLUMNS = [
    "Original Path",
    "File Name",
    "File Type",
    "Filename Date Type",
    "Filename Jalali Date",
    "Filename Time",
    "Filename Sequence",
    "Metadata Source",
    "Metadata Gregorian DateTime",
    "Metadata Jalali Date",
    "Metadata Time",
    "Date Difference Days",
    "Compare Level",
    "Status",
    "Suggested Action",
    "Mismatch Output Path",
    "Error",
]


@dataclass(frozen=True)
class ValidateOptions:
    filename_date_format: str = "auto"
    compare_level: str = "date_only"
    allowed_difference_days: int = 0
    mismatch_action: str = "report"
    mismatch_output_folder: Optional[Path] = None


def validate_media(
    source_dir: Union[str, Path],
    filename_date_format: str = "auto",
    compare_level: str = "date_only",
    allowed_difference_days: int = 0,
    mismatch_action: str = "report",
    mismatch_output_folder: Union[str, Path, None] = None,
) -> dict[str, Any]:
    root = Path(source_dir)
    options = ValidateOptions(
        filename_date_format=_normalize_filename_date_format(filename_date_format),
        compare_level=_normalize_compare_level(compare_level),
        allowed_difference_days=max(0, int(allowed_difference_days)),
        mismatch_action=_normalize_mismatch_action(mismatch_action),
        mismatch_output_folder=Path(mismatch_output_folder)
        if mismatch_output_folder
        else None,
    )

    scanned = scan_directory(root)
    rows: list[dict[str, str]] = []
    status_counts: dict[str, int] = {}

    for item in scanned:
        try:
            row = _validate_file(root, item, options)
        except Exception as exc:
            row = _base_row(item)
            row["Compare Level"] = _display_compare_level(options.compare_level)
            row["Status"] = "Error"
            row["Error"] = str(exc)

        status_counts[row["Status"]] = status_counts.get(row["Status"], 0) + 1
        rows.append(row)

    log_path = _write_validate_log(rows)
    return {
        "summary": {
            "total_files": len(scanned),
            "mismatches": status_counts.get("Mismatch", 0),
            "ok": status_counts.get("OK", 0),
            "errors": status_counts.get("Error", 0),
            "status_counts": status_counts,
        },
        "log_path": log_path,
        "log_filename": log_path.name,
        "rows": rows,
    }


def _validate_file(root: Path, item: ScannedFile, options: ValidateOptions) -> dict[str, str]:
    row = _base_row(item)
    row["Compare Level"] = _display_compare_level(options.compare_level)

    if not item.is_media:
        row["Status"] = "UnsupportedFile"
        row["Suggested Action"] = "Report only"
        return row

    filename_date = parse_date_from_filename(item.path.name)
    metadata_date = read_metadata(item.path)

    _fill_filename_columns(row, filename_date)
    _fill_metadata_columns(row, metadata_date)

    filename_datetime = _filename_datetime_if_allowed(filename_date, options)
    metadata_datetime = metadata_date.gregorian_datetime if metadata_date.found else None

    if filename_date.found and not filename_date.is_valid:
        row["Status"] = "InvalidFilenameDate"
        row["Suggested Action"] = "Report only"
        row["Error"] = filename_date.error or ""
        return row

    if filename_datetime is None and metadata_datetime is None:
        row["Status"] = "BothMissing"
        row["Suggested Action"] = "Report only"
        row["Error"] = metadata_date.error or ""
        return row

    if filename_datetime is None:
        row["Status"] = "FilenameHasNoDate"
        row["Suggested Action"] = "Report only"
        row["Error"] = metadata_date.error or ""
        return row

    if metadata_datetime is None:
        row["Status"] = "MetadataHasNoDate"
        row["Suggested Action"] = "Report only"
        row["Error"] = metadata_date.error or ""
        return row

    difference_days = abs((filename_datetime.date() - metadata_datetime.date()).days)
    row["Date Difference Days"] = str(difference_days)

    if options.compare_level == "date_only":
        status = "OK" if difference_days <= options.allowed_difference_days else "Mismatch"
    elif not filename_date.has_time and difference_days <= options.allowed_difference_days:
        status = "FilenameDateOnly_MetadataDateTimeOK"
    else:
        max_seconds = options.allowed_difference_days * 24 * 60 * 60
        seconds_difference = abs((filename_datetime - metadata_datetime).total_seconds())
        status = "OK" if seconds_difference <= max_seconds else "Mismatch"

    row["Status"] = status
    row["Suggested Action"] = "Report only"

    if status == "Mismatch":
        _apply_mismatch_action(root, item.path, row, options)

    return row


def _apply_mismatch_action(
    root: Path,
    source_path: Path,
    row: dict[str, str],
    options: ValidateOptions,
) -> None:
    if options.mismatch_action == "report":
        return

    if options.mismatch_output_folder is None:
        row["Suggested Action"] = "Missing mismatch output folder"
        row["Error"] = "Mismatch output folder is required for copy or move actions."
        return

    relative_path = source_path.relative_to(root)
    destination = options.mismatch_output_folder / relative_path
    destination, renamed = get_unique_destination_path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)

    if options.mismatch_action == "move":
        shutil.move(str(source_path), str(destination))
        row["Suggested Action"] = "Moved mismatch"
    else:
        shutil.copyfile(source_path, destination)
        row["Suggested Action"] = "Copied mismatch"

    row["Mismatch Output Path"] = str(destination)
    if renamed:
        row["Error"] = "Mismatch output duplicate renamed."


def _filename_datetime_if_allowed(
    parsed: ParsedFilenameDate,
    options: ValidateOptions,
) -> Optional[datetime]:
    if not parsed.found or not parsed.is_valid:
        return None
    if options.filename_date_format != "auto" and parsed.date_type != options.filename_date_format:
        return None

    hour = parsed.hour if parsed.has_time and parsed.hour is not None else 0
    minute = parsed.minute if parsed.has_time and parsed.minute is not None else 0
    second = parsed.second if parsed.has_time and parsed.second is not None else 0

    try:
        if parsed.date_type == "jalali":
            return jalali_to_gregorian(parsed.year, parsed.month, parsed.day, hour, minute, second)
        return datetime(parsed.year, parsed.month, parsed.day, hour, minute, second)
    except (TypeError, ValueError):
        return None


def _fill_filename_columns(row: dict[str, str], parsed: ParsedFilenameDate) -> None:
    if not parsed.found:
        return

    row["Filename Date Type"] = parsed.date_type or ""
    row["Filename Sequence"] = str(parsed.sequence) if parsed.sequence is not None else ""
    row["Filename Time"] = (
        f"{parsed.hour:02d}{parsed.minute:02d}{parsed.second:02d}"
        if parsed.has_time
        and parsed.hour is not None
        and parsed.minute is not None
        and parsed.second is not None
        else ""
    )

    if parsed.is_valid:
        filename_datetime = _filename_datetime_if_allowed(
            parsed,
            ValidateOptions(filename_date_format="auto"),
        )
        if filename_datetime:
            row["Filename Jalali Date"] = format_jalali_date(filename_datetime)
    elif parsed.date_type == "jalali":
        row["Filename Jalali Date"] = f"{parsed.year:04d}-{parsed.month:02d}-{parsed.day:02d}"


def _fill_metadata_columns(row: dict[str, str], metadata: MetadataDateResult) -> None:
    if not metadata.found or metadata.gregorian_datetime is None:
        row["Error"] = metadata.error or ""
        return

    jalali_parts = gregorian_to_jalali(metadata.gregorian_datetime)
    row["Metadata Source"] = metadata.source or ""
    row["Metadata Gregorian DateTime"] = metadata.gregorian_datetime.strftime(
        "%Y-%m-%d %H:%M:%S"
    )
    row["Metadata Jalali Date"] = format_jalali_date(jalali_parts)
    row["Metadata Time"] = format_time(jalali_parts) or ""


def _base_row(item: ScannedFile) -> dict[str, str]:
    return {column: "" for column in VALIDATE_CSV_COLUMNS} | {
        "Original Path": str(item.path),
        "File Name": item.path.name,
        "File Type": item.file_type,
    }


def _write_validate_log(rows: list[dict[str, str]]) -> Path:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    log_path = LOG_DIR / f"validate_{datetime.now():%Y%m%d_%H%M%S}.csv"
    with log_path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=VALIDATE_CSV_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    return log_path


def _normalize_filename_date_format(value: str) -> str:
    normalized = str(value).strip().lower().replace("-", "_")
    if normalized in {"jalali", "jalali_only"}:
        return "jalali"
    if normalized in {"gregorian", "gregorian_only"}:
        return "gregorian"
    return "auto"


def _normalize_compare_level(value: str) -> str:
    normalized = str(value).strip().lower().replace("-", "_").replace(" ", "_")
    return "date_time" if normalized in {"date_time", "datetime", "date_+_time"} else "date_only"


def _display_compare_level(value: str) -> str:
    return "Date + time" if value == "date_time" else "Date only"


def _normalize_mismatch_action(value: str) -> str:
    normalized = str(value).strip().lower().replace("-", "_").replace(" ", "_")
    if normalized in {"copy", "copy_mismatched_files"}:
        return "copy"
    if normalized in {"move", "move_mismatched_files"}:
        return "move"
    return "report"


__all__ = [
    "VALIDATE_CSV_COLUMNS",
    "ValidateOptions",
    "validate_media",
]
