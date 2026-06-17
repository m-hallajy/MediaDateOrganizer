from __future__ import annotations

import os
from pathlib import Path
import socket
import sys
import threading
import time
import webbrowser


BASE_DIR = Path(__file__).resolve().parent
HOST = "127.0.0.1"
START_PORT = 8000
MAX_PORT = 8050


def main() -> int:
    os.chdir(BASE_DIR)
    _prepend_import_paths()

    exiftool_path = BASE_DIR / "tools" / "exiftool.exe"
    if not exiftool_path.is_file() or exiftool_path.stat().st_size == 0:
        print("ExifTool not found.")
        print("Expected: tools\\exiftool.exe")
        print("Please place ExifTool for Windows at tools\\exiftool.exe.")
        return 1
    if not (BASE_DIR / "tools" / "exiftool_files").is_dir():
        print("ExifTool support files not found.")
        print("Expected: tools\\exiftool_files")
        print("Please keep the exiftool_files folder next to tools\\exiftool.exe.")
        return 1

    try:
        import uvicorn
    except ImportError as exc:
        print("Portable Python packages were not found or could not be imported.")
        print("Expected packages in runtime\\site-packages or runtime\\python\\Lib\\site-packages.")
        print(f"Import error: {exc}")
        return 1

    port = _find_free_port(START_PORT, MAX_PORT)
    if port is None:
        print(f"No free local port found in range {START_PORT}-{MAX_PORT}.")
        return 1

    url = f"http://{HOST}:{port}"
    print(f"Starting server at {url}")
    threading.Thread(target=_open_browser, args=(url,), daemon=True).start()
    uvicorn.run("main:app", host=HOST, port=port, app_dir=str(BASE_DIR))
    return 0


def _prepend_import_paths() -> None:
    runtime_site_packages = BASE_DIR / "runtime" / "site-packages"
    for path in (BASE_DIR, runtime_site_packages):
        if path.exists():
            sys.path.insert(0, str(path))


def _find_free_port(start_port: int, max_port: int) -> int | None:
    for port in range(start_port, max_port + 1):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                sock.bind((HOST, port))
            except OSError:
                continue
            return port
    return None


def _open_browser(url: str) -> None:
    time.sleep(1.5)
    webbrowser.open(url)


if __name__ == "__main__":
    raise SystemExit(main())
