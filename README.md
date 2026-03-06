# Apple Music Archiver

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

> [!NOTE]
> Built for educational purposes and personal archiving. Please use responsibly and respect the terms of service of your media platforms.

A cross-platform Python script that archives songs to your machine.

**Supported Platforms:** macOS, Windows

## Quick Start (macOS)

**Double-click `run_archiver.command`** to launch the archiver directly from Finder.

*(Note: On the first run, you may need to right-click -> "Open" and confirm you want to run it.)*

## Features

- **Automated Recording:** Controls the music player (Play/Pause/Next) automatically.
- **Metadata Integration:** Fetches track name and artist to name files correctly.
- **Smart Monitoring:** Detects track ends, buffering, and silence to ensure clean recordings.
- **High Quality:** Records to 48kHz 24-bit WAV files.
- **Cross-Platform:** Works on macOS (using AppleScript/BlackHole) and Windows (using WinSDK/WASAPI Loopback).

## Installation

1.  **Install Python 3.10+**
2.  **Install Dependencies:**
    ```bash
    pip install -r requirements.txt
    ```

## Platform Setup

### macOS Setup

1.  **Install BlackHole 2ch** (Virtual Audio Driver):
    *   Homebrew: `brew install blackhole-2ch`
    *   Or download from [Existential Audio](https://existential.audio/blackhole/).
2.  **Configure Audio Output**:
    *   Go to **System Settings** -> **Sound** -> **Output**.
    *   Select **BlackHole 2ch**.
3.  **Configure Audio MIDI Setup** (Important):
    *   Open **Audio MIDI Setup.app**.
    *   Select **BlackHole 2ch**.
    *   Set Format to **48,000 Hz** (2ch 24-bit Integer).
4.  **Permissions**:
    *   On first run, allow the terminal to access **Automation** (Music app) and **Microphone** (to record audio).

### Windows Setup

1.  **Audio Source**:
    *   No extra driver needed! The script uses **WASAPI Loopback**.
    *   You will be prompted to select the output device you want to record (usually your default speakers/headphones).
2.  **Apple Music App**:
    *   Install the modern **Apple Music** app from the Microsoft Store (or use iTunes).
    *   Ensure the app is open and a song is selected.
    *   *Note: The script reads the "Now Playing" status from Windows. Ensure Windows allows apps to access diagnostic info if prompted.*

## Usage

1.  **Prepare the Music Player**:
    *   Open Apple Music (or Music app).
    *   Create a playlist or select an album.
    *   Start playing the first song, then **Pause** it immediately at `0:00`.
    *   **Turn off Crossfade** in the player settings for best results.
    *   **Turn on Do Not Disturb** (macOS) or **Focus Assist** (Windows) to prevent notification sounds in your recording.

2.  **Run the Script**:
    *   **macOS:** Double-click `run_archiver.command` (or run `python apple_music_archiver.py` in terminal).
    *   **Windows:** Run `python apple_music_archiver.py` in Command Prompt/PowerShell.

3.  **Follow On-Screen Prompts**:
    *   (Windows) Select your audio output device.
    *   Press **Enter** to start.

4.  **During Recording**:
    *   The script will play the music, record it, and automatically skip to the next track.
    *   Files are saved in the `recorded_tracks/` folder.

5.  **Stop**:
    *   Press `Ctrl+C` to stop safely.

## Troubleshooting

-   **Silent Recordings (macOS):** Ensure System Output is set to *BlackHole 2ch* and the volume is up (even if you can't hear it).
-   **Silent Recordings (Windows):** Ensure you selected the correct loopback device (the one actively playing sound).
-   **No Metadata/Track Info:**
    -   **macOS:** Ensure the Music app is running.
    -   **Windows:** Ensure the "Now Playing" banner appears in the volume overlay. Some older apps (like standard web browsers) might not report full metadata. The Apple Music app works best.
-   **Clipping/Distortion:** The script automatically normalizes loud tracks, but try lowering the player volume to ~85-90% if issues persist.

## License

MIT License. See [LICENSE](LICENSE) file.
