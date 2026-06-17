# MediaDateOrganizer

MediaDateOrganizer is a local Windows Python web app for organizing and validating photo/video files by reliable media dates.

The app runs locally with FastAPI and opens in the browser at:

```text
http://127.0.0.1:8000
```

## Development Mode

Double-click:

```text
start.bat
```

The script will:

1. Check that Python 3.9 or newer is available in `PATH`.
2. Create `.venv` if it does not exist.
3. Install dependencies from `requirements.txt`.
4. Start the local Uvicorn/FastAPI server.
5. Open the browser at `http://127.0.0.1:8000`.

Development mode depends on Python being installed on the development machine.

## Portable Mode

Portable mode is for end users who should not install Python.

Expected portable folder:

```text
MediaDateOrganizer_Portable
|
├── run_portable.bat
├── main.py
├── requirements.txt
├── app
├── web
├── tools
|   ├── exiftool.exe
|   └── exiftool_files
├── runtime
|   ├── python
|   |   └── python.exe
|   └── site-packages
├── logs
└── output
```

The end user should double-click:

```text
run_portable.bat
```

Portable mode uses only:

```text
runtime\python\python.exe
```

It does not use Python from `PATH` and does not fall back to any Python installed on the target Windows system.

If the portable runtime is missing, the launcher prints:

```text
Portable Python runtime not found.
Expected: runtime\python\python.exe
Please place portable Python runtime in runtime\python.
```

Python dependencies must be available inside the portable folder, either in:

```text
runtime\site-packages
```

or in:

```text
runtime\python\Lib\site-packages
```

The launcher sets `PYTHONNOUSERSITE=1` and sets `PYTHONPATH` to the local portable package folder so it does not depend on user-level packages.

If port `8000` is busy, portable mode automatically tries the next free port up to `8050` and opens the browser on the selected URL.

## Files to Copy for Portable Release

Copy these items together:

```text
run_portable.bat
portable_launcher.py
main.py
requirements.txt
README.md
app
web
tools\exiftool.exe
tools\exiftool_files
runtime\python
runtime\site-packages
logs
output
```

Do not copy `.venv` for portable release. `.venv` is only for development mode.

## ExifTool

Embedded metadata is read with ExifTool from:

```text
tools/exiftool.exe
```

Download ExifTool for Windows and place the executable at that exact path. For the current Windows ExifTool package, keep the `tools/exiftool_files` folder next to `tools/exiftool.exe`.

If ExifTool is missing or cannot run, the app records a clear error in the CSV report and continues processing other files.

## Reliable Date Sources

The app intentionally uses only:

1. Date/time parsed from the filename.
2. Embedded metadata read by ExifTool.

The app does not use Windows filesystem dates such as CreationTime, LastWriteTime, Date Created, or Date Modified for media date detection. Those values often reflect copy, download, extraction, phone transfer, or messenger receive time rather than the real photo/video time.

Metadata tag `ModifyDate` is allowed only when it is embedded inside the media metadata returned by ExifTool.

## Organize Mode

Open the `Organize` tab and enter:

- Input folder
- Output folder
- Mode: `Copy` or `Move`

Default mode is `Copy`.

Detection order:

1. Filename date/time
2. Embedded metadata
3. Unknown

If a filename has a date but no time, and metadata has the same date with a time, the app completes the time from metadata. If no time is available, `000000` is used.

Detected media goes to:

```text
Output/1404/03/1404-03-02_213005.jpg
```

Media without a reliable date goes to:

```text
Output/other/unknown-date-media/original-file-name.jpg
```

Non-media files go to:

```text
Output/other/non-media/original-file-name.ext
```

Preview shows:

- Total files
- Images
- Videos
- Non-media files
- Media with detected date
- Unknown date media
- Estimated duplicates

## Validate Mode

Open the `Validate` tab and enter:

- Folder to validate
- Filename date format: Auto detect, Jalali only, Gregorian only
- Compare level: Date only, Date + time
- Allowed difference days
- Mismatch action: Report only, Copy mismatched files, Move mismatched files
- Mismatch output folder

Defaults:

```text
Filename date format = Auto detect
Compare level = Date only
Allowed difference days = 0
Mismatch action = Report only
```

Validate compares filename dates with embedded metadata dates. Filesystem dates are not used.

If `Copy mismatched files` or `Move mismatched files` is selected, only files with status `Mismatch` are copied or moved. Files with statuses such as `MetadataHasNoDate` or `FilenameHasNoDate` are reported only by default.

When mismatches are copied or moved, the relative folder structure is preserved.

## Reports

CSV reports are saved in:

```text
logs
```

After Organize or Validate completes, the UI shows a download link for the CSV report.

Organize CSV columns:

```text
Original Path, New Path, File Name, File Type, Detected Date Source,
Detected Gregorian DateTime, Detected Jalali Date, Detected Jalali Time,
Action, Status, Error
```

Validate CSV columns:

```text
Original Path, File Name, File Type, Filename Date Type, Filename Jalali Date,
Filename Time, Filename Sequence, Metadata Source, Metadata Gregorian DateTime,
Metadata Jalali Date, Metadata Time, Date Difference Days, Compare Level,
Status, Suggested Action, Mismatch Output Path, Error
```

## Duplicate Handling

Files are never overwritten.

If a destination already exists, the app appends a numeric suffix:

```text
1404-03-02_213005.jpg
1404-03-02_213005_001.jpg
1404-03-02_213005_002.jpg
```

Duplicate renames are recorded in the CSV report.

## Supported Media Extensions

Images:

```text
jpg, jpeg, png, heic, heif, webp, gif, bmp, tiff
```

Videos:

```text
mp4, mov, m4v, avi, mkv, webm, 3gp, mts
```

Other files are treated as non-media.

## Notes

- Paths are handled with `pathlib.Path` and support Windows paths with spaces and non-English characters.
- Errors for individual files are written to CSV and do not stop the whole operation.
- The UI provides two main tabs: Organize and Validate.
