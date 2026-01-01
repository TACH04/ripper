@echo off
cd /d "%~dp0"

:: 1. Detect and activate environment
if exist ".venv" (
    call .venv\Scripts\activate
) else if exist "venv" (
    call venv\Scripts\activate
) else (
    echo Creating virtual environment...
    python -m venv venv
    call venv\Scripts\activate
)

:: 2. Ensure dependencies are installed (silently)
python -m pip install -q --disable-pip-version-check -r requirements.txt >nul 2>&1

:: 3. Run the application
python apple_music_archiver.py

:: 4. Close the terminal window immediately after Python exits
exit






