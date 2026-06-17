from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Union


IMAGE_EXTENSIONS = {
    ".jpg",
    ".jpeg",
    ".png",
    ".heic",
    ".heif",
    ".webp",
    ".gif",
    ".bmp",
    ".tiff",
}

VIDEO_EXTENSIONS = {
    ".mp4",
    ".mov",
    ".m4v",
    ".avi",
    ".mkv",
    ".webm",
    ".3gp",
    ".mts",
}

MEDIA_EXTENSIONS = IMAGE_EXTENSIONS | VIDEO_EXTENSIONS


@dataclass(frozen=True)
class ScannedFile:
    path: Path
    file_type: str

    @property
    def is_media(self) -> bool:
        return self.file_type in {"image", "video"}


def get_file_type(file_path: Union[str, Path]) -> str:
    suffix = Path(file_path).suffix.lower()
    if suffix in IMAGE_EXTENSIONS:
        return "image"
    if suffix in VIDEO_EXTENSIONS:
        return "video"
    return "non-media"


def scan_directory(source_dir: Union[str, Path]) -> list[ScannedFile]:
    root = Path(source_dir)
    if not root.is_dir():
        raise ValueError(f"Input folder does not exist or is not a directory: {root}")

    scanned: list[ScannedFile] = []
    for path in root.rglob("*"):
        if path.is_file():
            scanned.append(ScannedFile(path=path, file_type=get_file_type(path)))
    return scanned


def scan_media_files(source_dir: Union[str, Path]) -> list[Path]:
    return [item.path for item in scan_directory(source_dir) if item.is_media]


__all__ = [
    "IMAGE_EXTENSIONS",
    "MEDIA_EXTENSIONS",
    "ScannedFile",
    "VIDEO_EXTENSIONS",
    "get_file_type",
    "scan_directory",
    "scan_media_files",
]
