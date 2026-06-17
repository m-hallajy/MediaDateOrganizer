from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import json
from pathlib import Path
import re
import subprocess
from typing import Any, Iterable, Optional, Union


BASE_DIR = Path(__file__).resolve().parents[1]
DEFAULT_EXIFTOOL_PATH = BASE_DIR / "tools" / "exiftool.exe"


@dataclass(frozen=True)
class MetadataDateResult:
    found: bool
    source: Optional[str] = None
    gregorian_datetime: Optional[datetime] = None
    error: Optional[str] = None


_TAG_PRIORITY = (
    "DateTimeOriginal",
    "SubSecDateTimeOriginal",
    "CreateDate",
    "MediaCreateDate",
    "TrackCreateDate",
    "QuickTime:CreateDate",
    "QuickTime:MediaCreateDate",
    "QuickTime:TrackCreateDate",
    "ModifyDate",
)

_DEFAULT_SOURCES = {
    "DateTimeOriginal": "EXIF:DateTimeOriginal",
    "SubSecDateTimeOriginal": "Composite:SubSecDateTimeOriginal",
    "CreateDate": "EXIF:CreateDate",
    "MediaCreateDate": "QuickTime:MediaCreateDate",
    "TrackCreateDate": "QuickTime:TrackCreateDate",
    "ModifyDate": "EXIF:ModifyDate",
}


def read_metadata(
    file_path: Union[str, Path],
    exiftool_path: Union[str, Path] = DEFAULT_EXIFTOOL_PATH,
) -> MetadataDateResult:
    """Read embedded metadata dates with ExifTool.

    Filesystem timestamps are intentionally never used here.
    """
    media_path = Path(file_path)
    tool_path = Path(exiftool_path)

    if not tool_path.is_file():
        return MetadataDateResult(
            found=False,
            error=f"ExifTool was not found at: {tool_path}",
        )

    try:
        completed = subprocess.run(
            [str(tool_path), "-j", "-G1", "-a", "-s", str(media_path)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
            check=False,
        )
    except OSError as exc:
        return MetadataDateResult(
            found=False,
            error=f"Failed to start ExifTool at {tool_path}: {exc}",
        )
    except subprocess.TimeoutExpired:
        return MetadataDateResult(
            found=False,
            error=f"ExifTool timed out while reading: {media_path}",
        )

    if completed.returncode != 0:
        details = (completed.stderr or completed.stdout or "").strip()
        return MetadataDateResult(
            found=False,
            error=f"ExifTool failed for {media_path}: {details}",
        )

    try:
        payload = json.loads(completed.stdout)
    except json.JSONDecodeError as exc:
        return MetadataDateResult(
            found=False,
            error=f"ExifTool returned invalid JSON for {media_path}: {exc}",
        )

    if not payload or not isinstance(payload, list) or not isinstance(payload[0], dict):
        return MetadataDateResult(
            found=False,
            error=f"ExifTool returned no metadata for: {media_path}",
        )

    return _extract_metadata_date(payload[0])


def _extract_metadata_date(metadata: dict[str, Any]) -> MetadataDateResult:
    invalid_values = []

    for tag in _TAG_PRIORITY:
        found_tag = _find_tag(metadata, tag)
        if found_tag is None:
            continue

        source, value = found_tag
        parsed = parse_exif_datetime(value)
        if parsed is None:
            invalid_values.append(f"{source}={value!r}")
            continue

        return MetadataDateResult(
            found=True,
            source=_display_source(source, tag),
            gregorian_datetime=parsed,
        )

    if invalid_values:
        return MetadataDateResult(
            found=False,
            error="Metadata date fields were present but invalid: "
            + "; ".join(invalid_values),
        )

    return MetadataDateResult(found=False, error="No supported metadata date field found.")


def parse_exif_datetime(value: Any) -> Optional[datetime]:
    if value is None:
        return None

    text = str(value).strip()
    if not text or text.startswith("0000:00:00"):
        return None

    match = re.search(
        r"(?P<year>\d{4})[:-](?P<month>\d{2})[:-](?P<day>\d{2})"
        r"[ T]"
        r"(?P<hour>\d{2}):(?P<minute>\d{2}):(?P<second>\d{2})",
        text,
    )
    if not match:
        return None

    try:
        return datetime(
            int(match.group("year")),
            int(match.group("month")),
            int(match.group("day")),
            int(match.group("hour")),
            int(match.group("minute")),
            int(match.group("second")),
        )
    except ValueError:
        return None


def _find_tag(metadata: dict[str, Any], tag: str) -> Optional[tuple[str, Any]]:
    for candidate in _candidate_keys(tag):
        if candidate in metadata:
            return candidate, metadata[candidate]

    if ":" not in tag:
        suffix = f":{tag}"
        for key, value in metadata.items():
            if key.endswith(suffix):
                return key, value

    return None


def _candidate_keys(tag: str) -> Iterable[str]:
    yield tag
    if ":" in tag:
        return

    default_source = _DEFAULT_SOURCES.get(tag)
    if default_source:
        yield default_source


def _display_source(source: str, tag: str) -> str:
    if ":" in source:
        return source
    return _DEFAULT_SOURCES.get(tag, source)


__all__ = [
    "DEFAULT_EXIFTOOL_PATH",
    "MetadataDateResult",
    "parse_exif_datetime",
    "read_metadata",
]
