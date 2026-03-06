import os
import sys
import time
import platform
import subprocess
import sounddevice as sd
import soundfile as sf
import numpy as np
import re
import argparse
from datetime import datetime

# Configuration
SAMPLE_RATE = 48000
CHANNELS = 2
OUTPUT_DIR = "recorded_tracks"

class MusicController:
    """Abstract base class for music player control."""
    def get_track_name(self): raise NotImplementedError
    def get_artist_name(self): raise NotImplementedError
    def get_duration(self): raise NotImplementedError
    def get_position(self): raise NotImplementedError
    def get_state(self): raise NotImplementedError # "playing", "paused", "stopped"
    def play(self): raise NotImplementedError
    def pause(self): raise NotImplementedError
    def next(self): raise NotImplementedError
    def set_volume_max(self): raise NotImplementedError
    def get_album_art(self): raise NotImplementedError  # Returns image data bytes or None

class MacOSController(MusicController):
    """Controller for macOS using AppleScript and 'Music' app."""
    def _run_applescript(self, script):
        try:
            result = subprocess.run(
                ['osascript', '-e', script],
                capture_output=True,
                text=True,
                check=True
            )
            return result.stdout.strip()
        except subprocess.CalledProcessError:
            return None

    def get_track_name(self):
        return self._run_applescript('tell application "Music" to get name of current track')

    def get_artist_name(self):
        return self._run_applescript('tell application "Music" to get artist of current track')

    def get_duration(self):
        res = self._run_applescript('tell application "Music" to get duration of current track')
        try:
            return float(res)
        except (ValueError, TypeError):
            return 0.0

    def get_position(self):
        res = self._run_applescript('tell application "Music" to get player position')
        try:
            return float(res)
        except (ValueError, TypeError):
            return 0.0

    def get_state(self):
        # AppleScript returns "playing", "paused", "stopped"
        return self._run_applescript('tell application "Music" to get player state')

    def play(self):
        self._run_applescript('tell application "Music" to play')

    def pause(self):
        self._run_applescript('tell application "Music" to pause')

    def next(self):
        self._run_applescript('tell application "Music" to next track')

    def set_volume_max(self):
        self._run_applescript('set volume output volume 100')

    def get_album_art(self):
        """Extracts album artwork from the current track. Returns image data bytes or None."""
        import tempfile
        
        # Use AppleScript to get artwork data
        # First check if artwork exists
        has_artwork = self._run_applescript('tell application "Music" to get count of artworks of current track')
        try:
            artwork_count = int(has_artwork)
            if artwork_count == 0:
                print("  Artwork: No artwork found for this track.")
                return None
        except (ValueError, TypeError):
            print(f"  Artwork: Could not check artwork count (got: {has_artwork})")
            return None
        
        print(f"  Artwork: Found {artwork_count} artwork(s), extracting...")
        
        # Use file-based method to save artwork via AppleScript
        temp_file = tempfile.NamedTemporaryFile(delete=False, suffix='.jpg')
        temp_path = temp_file.name
        temp_file.close()
        
        script_file = f'''
        set posixPath to "{temp_path}"
        set hfsPath to POSIX file posixPath
        tell application "Music"
            set trackArtwork to data of artwork 1 of current track
        end tell
        try
            set fileRef to open for access hfsPath with write permission
            write trackArtwork to fileRef
            close access fileRef
            return "success"
        on error errMsg
            try
                close access file hfsPath
            end try
            return "error: " & errMsg
        end try
        '''
        
        try:
            result = subprocess.run(
                ['osascript', '-e', script_file],
                capture_output=True,
                text=True,
                check=True
            )
            if "error:" in result.stdout:
                print(f"  Artwork: File method error: {result.stdout}")
                if os.path.exists(temp_path):
                    os.unlink(temp_path)
                return None
            
            # Read the temporary file
            with open(temp_path, 'rb') as f:
                image_data = f.read()
            os.unlink(temp_path)  # Clean up temp file
            if len(image_data) > 0:
                print(f"  Artwork: Extracted {len(image_data)} bytes via file method")
                return image_data
            print("  Artwork: File read returned empty data")
            return None
        except subprocess.CalledProcessError as e:
            print(f"  Artwork: AppleScript execution failed: {e.stderr if e.stderr else 'Unknown error'}")
            # Clean up temp file on error
            try:
                if os.path.exists(temp_path):
                    os.unlink(temp_path)
            except:
                pass
            return None
        except (IOError, OSError) as e:
            print(f"  Artwork: File I/O error: {e}")
            try:
                if os.path.exists(temp_path):
                    os.unlink(temp_path)
            except:
                pass
            return None

class WindowsController(MusicController):
    """
    Controller for Windows using Windows Media Transport Controls (winsdk).
    Requires: pip install winsdk
    """
    def __init__(self):
        try:
            import winsdk.windows.media.control as wmc
            import asyncio
            self.wmc = wmc
            self.asyncio = asyncio
            self.manager = self._run_async(wmc.GlobalSystemMediaTransportControlsSessionManager.request_async())
            self.session = self.manager.get_current_session()
            if not self.session:
                print("Warning: No active media session found. Make sure Apple Music (or a player) is open.")
        except ImportError:
            print("Error: 'winsdk' library not found. Please install it via 'pip install winsdk'.")
            sys.exit(1)
        except Exception as e:
            print(f"Error initializing Windows controller: {e}")
            sys.exit(1)

    def _run_async(self, coro):
        return self.asyncio.run(coro)

    def _refresh_session(self):
        self.session = self.manager.get_current_session()

    def _get_properties(self):
        if not self.session: self._refresh_session()
        if self.session:
            return self._run_async(self.session.try_get_media_properties_async())
        return None

    def _get_timeline(self):
        if not self.session: self._refresh_session()
        if self.session:
            return self.session.get_timeline_properties()
        return None

    def get_track_name(self):
        props = self._get_properties()
        return props.title if props else None

    def get_artist_name(self):
        props = self._get_properties()
        return props.artist if props else None

    def get_duration(self):
        # Timeline properties might not be supported by all apps
        timeline = self._get_timeline()
        if timeline and timeline.end_time.total_seconds() > 0:
            return timeline.end_time.total_seconds()
        return 0.0 # Fallback

    def get_position(self):
        timeline = self._get_timeline()
        if timeline:
            return timeline.position.total_seconds()
        return 0.0

    def get_state(self):
        if not self.session: self._refresh_session()
        if self.session:
            state = self.session.get_playback_info().playback_status
            # Enum: 0=Closed, 1=Opened, 2=Changing, 3=Stopped, 4=Playing, 5=Paused
            if state == 4: return "playing"
            if state == 5: return "paused"
            return "stopped"
        return "stopped"

    def play(self):
        if self.session: self._run_async(self.session.try_play_async())

    def pause(self):
        if self.session: self._run_async(self.session.try_pause_async())

    def next(self):
        if self.session: self._run_async(self.session.try_skip_next_async())

    def set_volume_max(self):
        # Windows volume control is complex via SDK; usually users set it manually.
        # Could use pycaw but that adds dependency. Skipping for now.
        pass

    def get_album_art(self):
        """Extracts album artwork from the current track. Returns image data bytes or None."""
        try:
            props = self._get_properties()
            if not props:
                print("  Artwork: No media properties available")
                return None
            if not props.thumbnail:
                print("  Artwork: No thumbnail available for this track")
                return None
            
            print("  Artwork: Thumbnail found, extracting...")
            
            # Get the thumbnail stream reference
            thumbnail_ref = props.thumbnail
            if not thumbnail_ref:
                print("  Artwork: Thumbnail reference is null")
                return None
            
            # Open the thumbnail stream
            thumbnail_stream = self._run_async(thumbnail_ref.open_read_async())
            
            # Read the stream data
            import io
            buffer_size = 8192
            image_data = b''
            
            while True:
                buffer = self._run_async(thumbnail_stream.read_async(buffer_size))
                if not buffer or buffer.length == 0:
                    break
                
                # Convert Windows buffer to bytes
                buffer_bytes = bytearray(buffer.length)
                buffer_reader = self.wmc.Windows.Storage.Streams.DataReader.from_buffer(buffer)
                buffer_reader.read_bytes(buffer_bytes)
                image_data += bytes(buffer_bytes)
            
            thumbnail_stream.close()
            
            if len(image_data) > 0:
                print(f"  Artwork: Extracted {len(image_data)} bytes from thumbnail")
                return image_data
            print("  Artwork: Thumbnail stream returned empty data")
            return None
        except Exception as e:
            print(f"  Artwork: Error extracting thumbnail: {e}")
            return None

def sanitize_filename(name):
    """Removes illegal characters from filenames."""
    if not name: return "Unknown"
    return re.sub(r'[\\/*?:"<>|]', "", name)

def get_unique_filename(directory, filename):
    """Ensures the filename is unique by appending a counter if necessary."""
    base, ext = os.path.splitext(filename)
    counter = 1
    new_filename = filename
    while os.path.exists(os.path.join(directory, new_filename)):
        new_filename = f"{base} ({counter}){ext}"
        counter += 1
    return new_filename

def get_audio_device(device_name_substr=None):
    """
    Finds an audio device. 
    On macOS, looks for 'BlackHole'.
    On Windows, looks for a loopback device or asks user.
    """
    devices = sd.query_devices()
    
    # macOS default
    if platform.system() == "Darwin" and device_name_substr is None:
        device_name_substr = "BlackHole 2ch"
    
    # Search if name provided
    if device_name_substr:
        for i, device in enumerate(devices):
            if device_name_substr in device['name']:
                return i, device
        return None, None

    # Windows Auto-detection (WASAPI Loopback)
    if platform.system() == "Windows":
        # Try to find the default output device's loopback
        # We can look for 'WASAPI' hostapi and a device that is an output.
        # Actually, sounddevice supports 'loopback=True' on the WASAPI device.
        # We should ask the user to select the output device they want to record.
        print("\nAvailable WASAPI Output Devices (for loopback):")
        wasapi_idx = -1
        for idx, hostapi in enumerate(sd.query_hostapis()):
            if "WASAPI" in hostapi["name"]:
                wasapi_idx = idx
                break
        
        if wasapi_idx != -1:
            candidates = []
            for i, device in enumerate(devices):
                if device['hostapi'] == wasapi_idx and device['max_output_channels'] > 0:
                    candidates.append((i, device))
                    print(f"{len(candidates)}. {device['name']}")
            
            if candidates:
                print("Enter the number of the device to record (usually your speakers):")
                try:
                    # selection = int(input("Selection [1]: ") or "1") 
                    # Default to 1 for automation if needed, but interactive is better
                    # For now, let's try to default to the first one if not interactive? 
                    # But the user script had an input() call, so interaction is expected.
                    pass # We will handle interaction in main
                    return -1, candidates # Return list to let main handle selection
                except:
                    pass
            
    return None, None

def record_track_stream(duration, samplerate, channels, device, use_silence_monitoring, controller):
    """Records audio stream."""
    recording_data = []
    
    def callback(indata, frames, time_info, status):
        if status:
            print(f"Stream status: {status}")
        recording_data.append(indata.copy())

    # Windows loopback handling
    extra_kwargs = {}
    if platform.system() == "Windows":
        extra_kwargs = {'loopback': True}

    try:
        stream = sd.InputStream(
            samplerate=samplerate,
            channels=channels,
            device=device,
            callback=callback,
            **extra_kwargs
        )
        stream.start()
    except Exception as e:
        print(f"Error starting stream: {e}")
        return None

    time.sleep(0.5) # Pre-roll
    controller.play()
    
    print(f"Recording... (Duration: {duration:.2f}s)")
    start_time = time.time()
    last_pos = -1
    stalled_count = 0
    silence_start_time = None
    
    try:
        while True:
            elapsed = time.time() - start_time
            
            # Silence Monitoring
            if use_silence_monitoring and recording_data:
                last_chunk = recording_data[-1]
                amplitude = np.max(np.abs(last_chunk))
                if amplitude < 0.01:
                    if silence_start_time is None:
                        silence_start_time = time.time()
                    elif time.time() - silence_start_time > 5.0:
                        print("5 seconds of silence detected. Stopping.")
                        break
                else:
                    silence_start_time = None

            # Smart Monitoring
            if not use_silence_monitoring:
                current_pos = controller.get_position()
                
                # End of track check
                if current_pos >= duration - 0.5:
                    print("End of track reached. Pausing.")
                    controller.pause()
                    break
                
                # Stall/Buffering check
                if current_pos == last_pos and controller.get_state() == "playing":
                    stalled_count += 1
                    if stalled_count > 20: # ~2 seconds
                        print("Buffering detected...")
                else:
                    stalled_count = 0
                
                last_pos = current_pos

            # Safety timeout
            if elapsed > duration + 10:
                print("Safety timeout reached.")
                break
            
            time.sleep(0.1)

    finally:
        if controller.get_state() == "playing":
            controller.pause()
        time.sleep(0.5) # Tail
        stream.stop()
        stream.close()

    return recording_data

def embed_artwork_and_metadata(flac_path, artwork_data, title, artist):
    """Embeds album artwork and metadata into a FLAC file."""
    try:
        from mutagen.flac import FLAC, Picture
        
        # Open the FLAC file
        audio = FLAC(flac_path)
        
        # Add basic metadata
        if title:
            audio['TITLE'] = [title]
        if artist:
            audio['ARTIST'] = [artist]
        
        # Embed artwork if available
        if artwork_data and len(artwork_data) > 0:
            print(f"  Embedding artwork ({len(artwork_data)} bytes)...")
            picture = Picture()
            picture.data = artwork_data
            picture.type = 3  # 3 = Cover (front)
            
            # Try to determine MIME type from image data
            # Check for common image formats
            if artwork_data[:4] == b'\xff\xd8\xff\xe0' or artwork_data[:2] == b'\xff\xd8':
                picture.mime = 'image/jpeg'
                print("  Artwork format: JPEG")
            elif artwork_data[:8] == b'\x89PNG\r\n\x1a\n':
                picture.mime = 'image/png'
                print("  Artwork format: PNG")
            elif artwork_data[:6] == b'GIF87a' or artwork_data[:6] == b'GIF89a':
                picture.mime = 'image/gif'
                print("  Artwork format: GIF")
            else:
                # Default to JPEG if unknown
                picture.mime = 'image/jpeg'
                print("  Artwork format: Unknown, defaulting to JPEG")
            
            # Add picture to FLAC file
            audio.add_picture(picture)
            print("  Artwork picture object added to FLAC")
        else:
            print("  No artwork data to embed")
        
        # Save changes
        audio.save()
        print("  Metadata and artwork saved to FLAC file")
        
        # Verify embedding by reading it back
        try:
            audio_verify = FLAC(flac_path)
            pictures = audio_verify.pictures
            if pictures:
                print(f"  Verification: {len(pictures)} picture(s) found in file")
                return True
            else:
                print("  Verification: Warning - No pictures found after embedding")
                return False
        except Exception as verify_e:
            print(f"  Verification: Could not verify embedding ({verify_e})")
            return True  # Assume success if we can't verify
        
    except Exception as e:
        print(f"  Error embedding artwork/metadata: {e}")
        import traceback
        print(f"  Traceback: {traceback.format_exc()}")
        return False

def main():
    print("\n" * 30)  # Clear screen by pushing content down
    print("""\033[1m
 ██████╗ ██╗██████╗ ██████╗ ███████╗██████╗ 
 ██╔══██╗██║██╔══██╗██╔══██╗██╔════╝██╔══██╗
 ██████╔╝██║██████╔╝██████╔╝█████╗  ██████╔╝
 ██╔══██╗██║██╔═══╝ ██╔═══╝ ██╔══╝  ██╔══██╗
 ██║  ██║██║██║     ██║     ███████╗██║  ██║
 ╚═╝  ╚═╝╚═╝╚═╝     ╚═╝     ╚══════╝╚═╝  ╚═╝
    \033[0m""")
    print(" " * 4 + "\033[2m      a u t o m a t e d\033[0m")
    print("\n1. Open Apple Music. ")
    print("2. Set Apple Music volume to ~85-90%.")
    print("3. Start your playlist, and immediately PAUSE at 0:00.")
    print("4. Turn on Do Not Disturb.")
    print("5. Set system output to BlackHole 2ch.")

    
    controller = None
    try:
        # 1. Setup Controller
        try:
            controller = get_controller()
        except Exception as e:
            print(f"Error initializing controller: {e}")
            return

        if not os.path.exists(OUTPUT_DIR):
            os.makedirs(OUTPUT_DIR)

        # 2. Setup Audio Device
        device_id = None
        if platform.system() == "Darwin":
            # print("Checking for BlackHole 2ch...")
            dev_id, dev_info = get_audio_device("BlackHole 2ch")
            if dev_id is not None:
                # print(f"Found '{dev_info['name']}' at ID {dev_id}")
                device_id = dev_id
                # Check sample rate
                if int(dev_info['default_samplerate']) != SAMPLE_RATE:
                     print(f"WARNING: Device sample rate is {int(dev_info['default_samplerate'])}. Script expects {SAMPLE_RATE}.")
            else:
                print("BlackHole 2ch not found. Please install it.")
                # Optional: Allow manual selection
        
        elif platform.system() == "Windows":
            # Windows selection logic
            res, candidates = get_audio_device()
            if candidates:
                # Simple interactive selection
                try:
                    sel = input("Select input device number (default 1): ")
                    idx = int(sel) - 1 if sel.strip() else 0
                    if 0 <= idx < len(candidates):
                        device_id = candidates[idx][0]
                        print(f"Selected: {candidates[idx][1]['name']}")
                    else:
                        print("Invalid selection.")
                except ValueError:
                    print("Invalid input.")
            else:
                print("No suitable WASAPI devices found.")

        # Verify System Output (macOS)
        if platform.system() == "Darwin":
            try:
                # sd.default.device returns [input_idx, output_idx]
                default_output_index = sd.default.device[1]
                current_output = sd.query_devices(default_output_index)
                
                if "BlackHole 2ch" not in current_output['name']:
                    print("\n" + "\033[1;31m" + "!" * 60)
                    print(f"   Your Mac's sound output is set to: '{current_output['name']}'")
                    print("   Please change it to 'BlackHole 2ch' in System Settings.")
                    print("   (Otherwise the recording will be silent!)")
                    print("!" * 60 + "\033[0m\n")
            except Exception:
                pass

        if device_id is None:
            # print("Using default input device...")
            # device_id remains None, sounddevice uses default
            pass


        input("\nPress \033[4mENTER\033[0m to begin...\n\n")

        last_track_name = ""
        
        while True:
            # Metadata
            track_name = controller.get_track_name()
            artist_name = controller.get_artist_name()
            
            if not track_name:
                print("Could not get track info. Is the player active?")
                # Retry a few times?
                time.sleep(2)
                track_name = controller.get_track_name()
                if not track_name:
                    print("Still no track info. Exiting.")
                    break

            if track_name == last_track_name:
                print("Track name repeated. End of playlist? Exiting.")
                break
            
            last_track_name = track_name
            
            clean_artist = sanitize_filename(artist_name)
            clean_track = sanitize_filename(track_name)
            filename = f"{clean_artist} - {clean_track}.flac"
            
            # Check if file already exists
            if os.path.exists(os.path.join(OUTPUT_DIR, filename)):
                print(f"Skipping '{filename}' - already exists.")
                controller.next()
                time.sleep(2.0)
                continue

            full_path = os.path.join(OUTPUT_DIR, get_unique_filename(OUTPUT_DIR, filename))
            
            print(f"Track: {clean_artist} - {clean_track}")
            
            # Duration & Mode
            duration = controller.get_duration()
            use_silence = False
            if duration <= 0:
                print("Duration unknown. Using silence monitoring.")
                use_silence = True
                duration = 3600
            
            # Record
            recording_data = record_track_stream(duration, SAMPLE_RATE, CHANNELS, device_id, use_silence, controller)
            
            # Save
            if recording_data:
                print(f"Saving to {full_path}...")
                audio_array = np.concatenate(recording_data, axis=0)
                max_amp = np.max(np.abs(audio_array))
                if max_amp > 1.0:
                    print("\n" + "!" * 60)
                    print(f"⚠️  CLIPPING DETECTED (Max Amplitude: {max_amp:.2f})")
                    print("   The recording was too loud and has been automatically normalized.")
                    print("   > PLEASE LOWER YOUR APPLE MUSIC/SYSTEM VOLUME TO ~85-90% <")
                    print("!" * 60 + "\n")
                    audio_array = audio_array / max_amp
                
                # Ensure audio_array is float32 and in valid range [-1.0, 1.0]
                if audio_array.dtype != np.float32:
                    audio_array = audio_array.astype(np.float32)
                
                # Write FLAC file
                sf.write(full_path, audio_array, SAMPLE_RATE, format='FLAC')
                print(f"FLAC file saved: {os.path.basename(full_path)}")
                
                # Extract and embed artwork
                print("\nExtracting artwork and metadata...")
                artwork_data = controller.get_album_art()
                success = embed_artwork_and_metadata(full_path, artwork_data, track_name, artist_name)
                if success and artwork_data:
                    print("✓ Artwork and metadata embedded successfully\n")
                elif artwork_data:
                    print("⚠ Artwork extracted but embedding may have failed\n")
                else:
                    print("⚠ No artwork available for this track\n")
            else:
                print("Error: No audio recorded. Check your audio device and ensuring it is playing.")

            # Next
            print("Next track...")
            print("\n")  # Add spacing between tracks
            controller.next()
            time.sleep(2.0)

    except KeyboardInterrupt:
        print("\nStopping...")
        try:
            if controller:
                controller.pause()
        except:
            pass
    
    finally:
        abs_output_path = os.path.abspath(OUTPUT_DIR)
        if os.path.exists(abs_output_path):
            print(f"\nOpening output directory: {abs_output_path}")
            if platform.system() == "Darwin":
                os.system(f"open '{abs_output_path}'")
            elif platform.system() == "Windows":
                os.startfile(abs_output_path)

def get_controller():
    if platform.system() == "Darwin":
        return MacOSController()
    elif platform.system() == "Windows":
        return WindowsController()
    else:
        raise NotImplementedError(f"Unsupported OS: {platform.system()}")

if __name__ == "__main__":
    main()
