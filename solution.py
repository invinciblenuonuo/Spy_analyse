import os
import datetime
import sys
import time
import shutil
from pydub import AudioSegment
import webrtcvad
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

# --- Configuration ---
# You can change the target folder here
TARGET_AUDIO_FOLDER = os.path.join(os.path.dirname(__file__), 'audio_files')
VAD_AGGRESSIVENESS = 1  # Range from 0 (least aggressive) to 3 (most aggressive)
SUPPORTED_FORMATS = ('.wav', '.mp3', '.flac', '.ogg', '.m4a')
# --- End Configuration ---

def check_ffmpeg():
    """Checks for ffmpeg and ffprobe, required by pydub."""
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        print("---")
        print("ERROR: ffmpeg/ffprobe not found. These are required by 'pydub' to process non-WAV audio files.")
        print("Please install ffmpeg and add it to your system's PATH.")
        print("Download: https://ffmpeg.org/download.html")
        print("---")
        sys.exit(1)

def has_voice(file_path):
    """Checks if an audio file contains human voice."""
    try:
        audio = AudioSegment.from_file(file_path)
    except Exception as e:
        print(f"[Error] Could not process file {os.path.basename(file_path)}: {e}")
        return False

    if audio.frame_rate != 16000:
        audio = audio.set_frame_rate(16000)
    if audio.channels != 1:
        audio = audio.set_channels(1)
    if audio.sample_width != 2:
        audio = audio.set_sample_width(2)

    vad = webrtcvad.Vad(VAD_AGGRESSIVENESS)
    frame_duration_ms = 30
    frame_size = int(16000 * (frame_duration_ms / 1000.0) * 2)
    num_speech_frames = 0
    total_frames = 0

    offset = 0
    while offset + frame_size <= len(audio.raw_data):
        frame = audio.raw_data[offset:offset+frame_size]
        total_frames += 1
        if vad.is_speech(frame, 16000):
            num_speech_frames += 1
        offset += frame_size

    if total_frames > 0 and (num_speech_frames / total_frames) > 0.1:
        return True
    return False

def process_and_rename_file(file_path):
    """Processes a single audio file for voice and renames it if needed."""
    filename = os.path.basename(file_path)
    folder_path = os.path.dirname(file_path)

    if not filename.lower().endswith(SUPPORTED_FORMATS):
        return # Not a supported audio file

    # Avoid processing files that have already been renamed by this script
    if filename.startswith('人声_'):
        return

    print(f"\n[Processing] New file detected: {filename}")
    time.sleep(1) # Wait a moment to ensure the file is fully written

    if has_voice(file_path):
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        new_filename = f"人声_{timestamp}.wav"
        new_file_path = os.path.join(folder_path, new_filename)

        counter = 1
        while os.path.exists(new_file_path):
            new_filename = f"人声_{timestamp}_{counter}.wav"
            new_file_path = os.path.join(folder_path, new_filename)
            counter += 1

        print(f"  -> Voice detected. Converting and renaming to: {new_filename}")
        try:
            audio = AudioSegment.from_file(file_path)
            audio.export(new_file_path, format="wav")
            os.remove(file_path)
        except Exception as e:
            print(f"  -> [Error] Failed to convert/rename {filename}: {e}")
    else:
        print("  -> No voice detected.")

class AudioFileHandler(FileSystemEventHandler):
    """Handles file system events for newly created audio files."""
    def on_created(self, event):
        if not event.is_directory and event.src_path.lower().endswith(SUPPORTED_FORMATS):
            process_and_rename_file(event.src_path)

def initial_scan(folder_path):
    """Scans the folder on startup for any existing files that need processing."""
    print("--- Performing initial scan of the folder ---")
    for filename in os.listdir(folder_path):
        file_path = os.path.join(folder_path, filename)
        if os.path.isfile(file_path):
            process_and_rename_file(file_path)
    print("--- Initial scan complete. Monitoring for new files... ---")

if __name__ == "__main__":
    check_ffmpeg()

    if not os.path.exists(TARGET_AUDIO_FOLDER):
        print(f"Target folder '{TARGET_AUDIO_FOLDER}' not found, creating it.")
        os.makedirs(TARGET_AUDIO_FOLDER)

    # Perform an initial scan of the directory
    initial_scan(TARGET_AUDIO_FOLDER)

    # Set up the watchdog observer
    event_handler = AudioFileHandler()
    observer = Observer()
    observer.schedule(event_handler, TARGET_AUDIO_FOLDER, recursive=False)
    observer.start()

    print(f"\nMonitoring folder: {os.path.abspath(TARGET_AUDIO_FOLDER)}")
    print("Press Ctrl+C to stop the script.")

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        observer.stop()
    observer.join()
    print("\nMonitoring stopped. Goodbye!")