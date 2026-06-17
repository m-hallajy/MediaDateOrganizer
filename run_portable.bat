@echo off
setlocal EnableExtensions

cd /d "%~dp0"

set "APP_DIR=%~dp0"
set "PYTHON_EXE=%APP_DIR%runtime\python\python.exe"
set "SITE_PACKAGES=%APP_DIR%runtime\site-packages"
set "EXIFTOOL_EXE=%APP_DIR%tools\exiftool.exe"
set "EXIFTOOL_FILES=%APP_DIR%tools\exiftool_files"

if not exist "%PYTHON_EXE%" (
    echo Portable Python runtime not found.
    echo Expected: runtime\python\python.exe
    echo Please place portable Python runtime in runtime\python.
    pause
    exit /b 1
)

if not exist "%EXIFTOOL_EXE%" (
    echo ExifTool not found.
    echo Expected: tools\exiftool.exe
    echo Please place ExifTool for Windows at tools\exiftool.exe.
    pause
    exit /b 1
)

for %%F in ("%EXIFTOOL_EXE%") do if %%~zF EQU 0 (
    echo ExifTool not found.
    echo Expected: tools\exiftool.exe
    echo Please place ExifTool for Windows at tools\exiftool.exe.
    pause
    exit /b 1
)

if not exist "%EXIFTOOL_FILES%" (
    echo ExifTool support files not found.
    echo Expected: tools\exiftool_files
    echo Please keep the exiftool_files folder next to tools\exiftool.exe.
    pause
    exit /b 1
)

if not exist "%SITE_PACKAGES%" (
    mkdir "%SITE_PACKAGES%" >nul 2>nul
)

set "PYTHONNOUSERSITE=1"
set "PYTHONPATH=%SITE_PACKAGES%;%APP_DIR%"
set "PATH=%APP_DIR%runtime\python;%APP_DIR%runtime\python\DLLs;%SystemRoot%\System32;%SystemRoot%;%SystemRoot%\System32\Wbem"

"%PYTHON_EXE%" -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 9) else 1)" >nul 2>nul
if errorlevel 1 (
    echo Portable Python 3.9 or newer is required.
    echo Expected runtime: runtime\python\python.exe
    pause
    exit /b 1
)

"%PYTHON_EXE%" -c "import fastapi, uvicorn, jinja2, multipart, persiantools" >nul 2>nul
if errorlevel 1 (
    echo Portable Python packages were not found or could not be imported.
    echo Expected packages in runtime\site-packages or runtime\python\Lib\site-packages.
    echo Build or copy dependencies into the portable runtime before running.
    pause
    exit /b 1
)

echo Starting MediaDateOrganizer Portable...
"%PYTHON_EXE%" "%APP_DIR%portable_launcher.py"
if errorlevel 1 (
    pause
    exit /b 1
)

endlocal
