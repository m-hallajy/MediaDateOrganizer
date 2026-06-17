from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import csv
from pathlib import Path
import shutil
from typing import Any, Optional, Union

from app.date_detector import DetectedDateResult, detect_media_date
from app.duplicate_handler import get_unique_destination_path
from app.scanner import ScannedFile, scan_directory


BASE_DIR = Path(__file__).resolve().parents[1]
LOG_DIR = BASE_DIR / "logs"

ORGANIZE_CSV_COLUMNS = [
    "Original Path",
    "New Path",
    "File Name",
    "File Type",
    "Detected Date Source",
    "Detected Gregorian DateTime",
    "Detected Jalali Date",
    "Detected Jalali Time",
    "Action",
    "Status",
    "Error",
]


@dataclass(frozen=True)
class OrganizePlan:
    source_path: Path
    destination_path: Path
    file_type: str
    detected: Optional[DetectedDateResult]
    status: str
    duplicate_renamed: bool = False


def preview_organize(source_dir: Union[str, Path], output_dir: Union[str, Path]) -> dict[str, Any]:
    source_root = Path(source_dir)
    output_root = Path(output_dir)
    scanned = scan_directory(source_root)

    summary = _empty_summary()
    summary["total_files"] = len(scanned)

    reserved_paths: set[Path] = set()
    for item in scanned:
        _count_file_type(summary, item.file_type)
        plan = _plan_file(item, output_root, reserved_paths)
        reserved_paths.add(plan.destination_path)

        if item.is_media and plan.detected and plan.detected.found:
            summary["media_with_detected_date"] += 1
        elif item.is_media:
            summary["unknown_date_media"] += 1

        if plan.duplicate_renamed:
            summary["estimated_duplicates"] += 1

    return summary


def organize_media(
    source_dir: Union[str, Path],
    output_dir: Union[str, Path],
    mode: str = "copy",
) -> dict[str, Any]:
    source_root = Path(source_dir)
    output_root = Path(output_dir)
    normalized_mode = _normalize_mode(mode)
    scanned = scan_directory(source_root)

    summary = _empty_summary()
    summary["total_files"] = len(scanned)

    rows: list[dict[str, str]] = []
    for item in scanned:
        _count_file_type(summary, item.file_type)
        action = "Move" if normalized_mode == "move" else "Copy"

        try:
            plan = _plan_file(item, output_root)
            if item.is_media and plan.detected and plan.detected.found:
                summary["media_with_detected_date"] += 1
            elif item.is_media:
                summary["unknown_date_media"] += 1

            status = "DuplicateRenamed" if plan.duplicate_renamed else plan.status
            _transfer_file(item.path, plan.destination_path, normalized_mode)
            if plan.duplicate_renamed:
                summary["estimated_duplicates"] += 1

            rows.append(_organize_row(item, plan, action, status=status))
        except Exception as exc:
            rows.append(
                _organize_row(
                    item,
                    plan=None,
                    action=action,
                    status="Error",
                    error=str(exc),
                )
            )

    log_path = _write_organize_log(rows)
    return {
        "summary": summary,
        "log_path": log_path,
        "log_filename": log_path.name,
        "rows": rows,
    }


def _plan_file(
    item: ScannedFile,
    output_root: Path,
    reserved_paths: set[Path] | None = None,
) -> OrganizePlan:
    detected = detect_media_date(item.path) if item.is_media else None
    destination = _base_destination(item, output_root, detected)
    unique_destination, renamed = get_unique_destination_path(destination, reserved_paths)

    if item.is_media and detected and detected.found:
        status = "Success"
    elif item.is_media:
        status = "UnknownDateMedia"
    else:
        status = "NonMedia"

    return OrganizePlan(
        source_path=item.path,
        destination_path=unique_destination,
        file_type=item.file_type,
        detected=detected,
        status=status,
        duplicate_renamed=renamed,
    )


def _base_destination(
    item: ScannedFile,
    output_root: Path,
    detected: Optional[DetectedDateResult],
) -> Path:
    if item.is_media and detected and detected.found:
        if not detected.jalali_date or not detected.jalali_time:
            raise ValueError(f"Detected date is incomplete for {item.path}")
        year, month, _day = detected.jalali_date.split("-")
        return (
            output_root
            / year
            / month
            / f"{detected.jalali_date}_{detected.jalali_time}{item.path.suffix}"
        )

    if item.is_media:
        return output_root / "other" / "unknown-date-media" / item.path.name

    return output_root / "other" / "non-media" / item.path.name


def _transfer_file(source: Path, destination: Path, mode: str) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    if mode == "move":
        shutil.move(str(source), str(destination))
    else:
        shutil.copyfile(source, destination)


def _organize_row(
    item: ScannedFile,
    plan: Optional[OrganizePlan],
    action: str,
    status: str,
    error: Optional[str] = None,
) -> dict[str, str]:
    detected = plan.detected if plan else None
    destination = plan.destination_path if plan else None
    return {
        "Original Path": str(item.path),
        "New Path": str(destination or ""),
        "File Name": item.path.name,
        "File Type": item.file_type,
        "Detected Date Source": detected.source if detected else "",
        "Detected Gregorian DateTime": _format_datetime(
            detected.gregorian_datetime if detected else None
        ),
        "Detected Jalali Date": detected.jalali_date if detected and detected.jalali_date else "",
        "Detected Jalali Time": detected.jalali_time if detected and detected.jalali_time else "",
        "Action": action,
        "Status": status,
        "Error": error or (detected.error if detected and detected.error else ""),
    }


def _write_organize_log(rows: list[dict[str, str]]) -> Path:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    log_path = LOG_DIR / f"organize_{datetime.now():%Y%m%d_%H%M%S}.csv"
    with log_path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=ORGANIZE_CSV_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    return log_path


def _empty_summary() -> dict[str, int]:
    return {
        "total_files": 0,
        "images": 0,
        "videos": 0,
        "non_media_files": 0,
        "media_with_detected_date": 0,
        "unknown_date_media": 0,
        "estimated_duplicates": 0,
    }


def _count_file_type(summary: dict[str, int], file_type: str) -> None:
    if file_type == "image":
        summary["images"] += 1
    elif file_type == "video":
        summary["videos"] += 1
    else:
        summary["non_media_files"] += 1


def _normalize_mode(mode: str) -> str:
    return "move" if str(mode).lower() == "move" else "copy"


def _format_datetime(value: Optional[datetime]) -> str:
    return value.strftime("%Y-%m-%d %H:%M:%S") if value else ""


__all__ = [
    "ORGANIZE_CSV_COLUMNS",
    "OrganizePlan",
    "organize_media",
    "preview_organize",
]
