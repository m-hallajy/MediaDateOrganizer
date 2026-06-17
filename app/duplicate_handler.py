from __future__ import annotations

from pathlib import Path
from typing import Iterable, Union


def get_unique_destination_path(
    destination: Union[str, Path],
    reserved_paths: Iterable[Path] | None = None,
) -> tuple[Path, bool]:
    target = Path(destination)
    reserved = {path.resolve() for path in reserved_paths or []}

    if not target.exists() and target.resolve() not in reserved:
        return target, False

    directory = target.parent
    stem = target.stem
    suffix = target.suffix

    index = 1
    while True:
        candidate = directory / f"{stem}_{index:03d}{suffix}"
        if not candidate.exists() and candidate.resolve() not in reserved:
            return candidate, True
        index += 1


def find_duplicates(source_dir: Union[str, Path]) -> list[Path]:
    """Find duplicate filenames in a folder tree.

    This helper is informational. Destination conflict handling is done by
    get_unique_destination_path so no output file is overwritten.
    """
    root = Path(source_dir)
    seen: set[str] = set()
    duplicates: list[Path] = []

    for path in root.rglob("*"):
        if not path.is_file():
            continue
        key = path.name.casefold()
        if key in seen:
            duplicates.append(path)
        else:
            seen.add(key)

    return duplicates


__all__ = ["find_duplicates", "get_unique_destination_path"]
