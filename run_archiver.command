#!/bin/bash
cd "$(dirname "$0")"

# 1. Detect and activate environment (silently)
if [ -d ".venv" ]; then
    source .venv/bin/activate
elif [ -d "venv" ]; then
    source venv/bin/activate
else
    python3 -m venv venv
    source venv/bin/activate
fi

# 2. Ensure dependencies are installed (silently, unless error)
python3 -m pip install -q --disable-pip-version-check -r requirements.txt > /dev/null 2>&1

# 3. Run the application
python3 apple_music_archiver.py

# 4. Close the terminal window immediately after Python exits
osascript -e 'tell application "Terminal" to close first window' & exit
