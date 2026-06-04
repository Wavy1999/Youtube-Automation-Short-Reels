import os
import shutil

def find_ffmpeg():
    return (
        shutil.which("ffmpeg")
        or os.getenv("FFMPEG_PATH")
        or r"C:\ffmpeg\bin\ffmpeg.exe"
    )

def find_ffprobe():
    return (
        shutil.which("ffprobe")
        or os.getenv("FFPROBE_PATH")
        or r"C:\ffmpeg\bin\ffprobe.exe"
    )

FFMPEG = find_ffmpeg()
FFPROBE = find_ffprobe()

if not FFMPEG:
    print("⚠️ FFmpeg not found (video features will fail)")