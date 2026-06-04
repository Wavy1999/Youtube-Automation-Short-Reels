#!/usr/bin/env python3
"""
Health Check for YouTube Shorts Automation
FIXED: No PATH dependency, Windows-safe, reliable FFmpeg + subprocess checks
"""

import subprocess
import sys
import os
import shutil
import requests
import asyncio
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

print("\n" + "=" * 60)
print("  YouTube Shorts Automation - Health Check (FIXED)")
print("=" * 60)

# ------------------------------------------------------
# 0. HARD-CODED RELIABLE PATHS (CRITICAL FIX)
# ------------------------------------------------------
FFMPEG = r"C:\ffmpeg\ffmpeg-8.0.1-essentials_build\bin\ffmpeg.exe"
FFPROBE = r"C:\ffmpeg\ffmpeg-8.0.1-essentials_build\bin\ffprobe.exe"

# Force subprocess to always see FFmpeg (important fix)
os.environ["PATH"] = os.path.dirname(FFMPEG) + ";" + os.environ.get("PATH", "")

# ------------------------------------------------------
# 1. Python Version
# ------------------------------------------------------
print("\n[1/9] Python Version:")
print(f"   Python {sys.version}")

if sys.version_info < (3, 10):
    print("   ⚠️ Python 3.10+ recommended")
else:
    print("   ✅ OK")

# ------------------------------------------------------
# 2. FFmpeg / FFprobe (FIXED - NO shutil.which RELIANCE)
# ------------------------------------------------------
print("\n[2/9] FFmpeg & ffprobe:")

def check_file(path, name):
    if os.path.exists(path):
        print(f"   ✅ {name} found: {path}")
        return True
    else:
        print(f"   ❌ {name} NOT FOUND: {path}")
        return False

ffmpeg_ok = check_file(FFMPEG, "ffmpeg")
ffprobe_ok = check_file(FFPROBE, "ffprobe")

# ------------------------------------------------------
# 3. Python Packages
# ------------------------------------------------------
print("\n[3/9] Python Packages:")

required_packages = [
    "requests",
    "edge_tts",
    "mutagen",
]

missing = []

for pkg in required_packages:
    try:
        __import__(pkg.replace("-", "_"))
        print(f"   ✅ {pkg}")
    except ImportError:
        print(f"   ❌ {pkg}")
        missing.append(pkg)

if missing:
    print("\n   Install missing packages:")
    print("   pip install " + " ".join(missing))

# ------------------------------------------------------
# 4. Ollama AI
# ------------------------------------------------------
print("\n[4/9] Ollama AI:")

try:
    resp = requests.post(
        "http://127.0.0.1:11434/api/generate",
        json={
            "model": "llama3",
            "prompt": "Say OK",
            "stream": False
        },
        timeout=10
    )

    if resp.status_code == 200:
        print("   ✅ Ollama is running")
        print("   Response:", resp.json().get("response", "")[:50])
    else:
        print("   ❌ Ollama error:", resp.status_code)

except requests.exceptions.ConnectionError:
    print("   ❌ Ollama NOT RUNNING")
    print("   FIX: run:")
    print("   C:\\Users\\christian.santos\\ollama\\ollama.exe serve")

# ------------------------------------------------------
# 5. edge-tts
# ------------------------------------------------------
print("\n[5/9] Voice Generation (edge-tts):")

try:
    import edge_tts

    async def test():
        tts = edge_tts.Communicate(
            "Hello test",
            "en-US-ChristopherNeural"
        )
        await tts.save("test.mp3")

    asyncio.run(test())

    if os.path.exists("test.mp3"):
        print("   ✅ edge-tts working")
        os.remove("test.mp3")
    else:
        print("   ❌ edge-tts failed")

except Exception as e:
    print("   ❌ edge-tts error:", e)

# ------------------------------------------------------
# 6. Output folder
# ------------------------------------------------------
print("\n[6/9] Output Folder:")

from config.settings import OUTPUT_DIR

try:
    OUTPUT_DIR.mkdir(exist_ok=True)

    test_file = OUTPUT_DIR / "test.tmp"
    test_file.write_text("ok")
    test_file.unlink()

    print(f"   ✅ Writable: {OUTPUT_DIR}")

except Exception as e:
    print("   ❌ Output error:", e)

# ------------------------------------------------------
# 7. FFmpeg Execution Test (FIXED - NO 'ffmpeg' STRING)
# ------------------------------------------------------
print("\n[7/9] FFmpeg Execution Test:")

if ffmpeg_ok:
    try:
        result = subprocess.run(
            [FFMPEG, "-version"],
            capture_output=True,
            text=True,
            timeout=10
        )

        if result.returncode == 0:
            print("   ✅ FFmpeg executes correctly")
        else:
            print("   ❌ FFmpeg execution failed")

    except Exception as e:
        print("   ❌ FFmpeg run failed:", e)
else:
    print("   ❌ Skipping FFmpeg test (not found)")

# ------------------------------------------------------
# FINAL SUMMARY
# ------------------------------------------------------
print("\n" + "=" * 60)
print("  Health Check Complete (FIXED VERSION)")
print("=" * 60)

print("\nKey Fixes Applied:")
print("- Removed dependency on 'ffmpeg' PATH")
print("- Forced direct binary usage")
print("- Eliminated shutil.which() false negatives")
print("- Windows-safe subprocess execution")

print("\nIf something fails:")
print("- FFmpeg → verify path above")
print("- Ollama → run serve command")
print("- Packages → pip install missing modules")

print("=" * 60)