# modules/music_manager.py

from pathlib import Path
import requests
import subprocess
import shutil
import random

PROJECT_ROOT = Path(__file__).resolve().parent.parent

MUSIC_DIR = PROJECT_ROOT / "assets" / "music"
MUSIC_FILE = MUSIC_DIR / "background_music.mp3"

FFPROBE = shutil.which("ffprobe")

# ==============================
# CONFIG (IMPORTANT)
# ==============================

PIXABAY_API_KEY = "56120987-840778bb455755422dcd267da"  # <-- put your API key here
PIXABAY_AUDIO_API = "https://pixabay.com/api/audio/"

# fallback local music (RECOMMENDED)
FALLBACK_LOCAL = MUSIC_DIR / "fallback.mp3"


# ==============================
# VALIDATION
# ==============================

def _is_valid_audio(path: Path) -> bool:
    """
    Verify audio file exists and is playable.
    """

    if not path.exists():
        return False

    if path.stat().st_size < 10000:
        return False

    if not FFPROBE:
        # if ffprobe not installed, assume valid if file exists
        return True

    try:
        result = subprocess.run(
            [
                FFPROBE,
                "-v", "error",
                "-show_entries", "stream=codec_type",
                "-of", "default=noprint_wrappers=1:nokey=1",
                str(path),
            ],
            capture_output=True,
            text=True,
            timeout=10,
        )

        return "audio" in result.stdout.lower()

    except Exception:
        return False


# ==============================
# PIXABAY AUTO DOWNLOAD
# ==============================

def _download_from_pixabay() -> bool:
    """
    Download random music from Pixabay API (recommended).
    """

    try:
        if not PIXABAY_API_KEY:
            print("⚠ Missing Pixabay API key.")
            return False

        print("Downloading music from Pixabay API...")

        params = {
            "key": PIXABAY_API_KEY,
            "q": "cinematic motivational",
            "per_page": 10,
            "order": "popular"
        }

        res = requests.get(PIXABAY_AUDIO_API, params=params, timeout=30)
        res.raise_for_status()

        data = res.json()

        if not data.get("hits"):
            print("No music found in Pixabay response.")
            return False

        track = random.choice(data["hits"])
        audio_url = track.get("audio")

        if not audio_url:
            print("No audio URL found.")
            return False

        print(f"Selected: {track.get('tags', 'unknown')}")

        audio_res = requests.get(audio_url, stream=True, timeout=60)
        audio_res.raise_for_status()

        MUSIC_DIR.mkdir(parents=True, exist_ok=True)

        with open(MUSIC_FILE, "wb") as f:
            for chunk in audio_res.iter_content(chunk_size=8192):
                if chunk:
                    f.write(chunk)

        return _is_valid_audio(MUSIC_FILE)

    except Exception as e:
        print(f"Pixabay download failed: {e}")
        return False


# ==============================
# FALLBACK SYSTEM
# ==============================

def _use_local_fallback() -> str:
    """
    Always-safe fallback music.
    """

    if _is_valid_audio(FALLBACK_LOCAL):
        return str(FALLBACK_LOCAL)

    return ""


# ==============================
# MAIN FUNCTION
# ==============================

def ensure_background_music(niche: str = "general") -> str:
    """
    Returns a valid music file path.

    Priority:
    1. Existing valid music
    2. Pixabay API download
    3. Local fallback
    4. Empty string (hard fail safe)
    """

    MUSIC_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Existing file
    if _is_valid_audio(MUSIC_FILE):
        print(f"✓ Using existing music: {MUSIC_FILE}")
        return str(MUSIC_FILE)

    print("No valid music found locally.")

    # 2. Try Pixabay download
    if _download_from_pixabay():
        print(f"✓ Downloaded music: {MUSIC_FILE}")
        return str(MUSIC_FILE)

    # 3. Fallback
    fallback = _use_local_fallback()
    if fallback:
        print(f"⚠ Using fallback music: {fallback}")
        return fallback

    # 4. Hard fail safe
    print("❌ No background music available.")
    return ""


# ==============================
# TEST RUN
# ==============================

if __name__ == "__main__":

    music = ensure_background_music()

    print("\nRESULT")
    print("------------------")
    print("Music Path:", music)
    print("Exists:", Path(music).exists() if music else False)