# settings.py (final updates)
import os
from pathlib import Path
try:
    from dotenv import load_dotenv
    _env_path = Path(__file__).resolve().parent.parent / ".env"
    if _env_path.exists():
        load_dotenv(_env_path)
except ImportError:
    pass

BASE_DIR = Path(__file__).resolve().parent.parent
ASSETS_DIR = BASE_DIR / "assets"
OUTPUT_DIR = BASE_DIR / "output"
TEMPLATES_DIR = BASE_DIR / "templates"
LOGS_DIR = BASE_DIR / "logs"
for d in [ASSETS_DIR, OUTPUT_DIR, TEMPLATES_DIR, LOGS_DIR]:
    d.mkdir(exist_ok=True)

PEXELS_API_KEY = os.getenv("PEXELS_API_KEY", "")
PIXABAY_API_KEY = os.getenv("PIXABAY_API_KEY", "")
YOUTUBE_CLIENT_SECRET_FILE = str(BASE_DIR / "config" / "client_secret.json")
YOUTUBE_TOKEN_FILE = str(BASE_DIR / "config" / "youtube_token.json")
OLLAMA_URL = "http://localhost:11434/api/generate"
OLLAMA_MODEL = "llama3"
CONTENT_LANGUAGE = "english"
VOICE_NAME = "en-US-ChristopherNeural"
VOICE_RATE = "+10%"
VOICE_PITCH = "+5Hz"
VIDEO_WIDTH = 1080
VIDEO_HEIGHT = 1920
VIDEO_FPS = 30
VIDEO_MAX_DURATION = 59
VIDEO_TARGET_DURATION = 35
FONT_SIZE = 78
FONT_COLOR = "white"
ACTIVE_WORD_COLOR = "#FFD700"
FONT_BORDER_COLOR = "black"
FONT_BORDER_WIDTH = 6
SUBTITLE_STYLE = "karaoke"
SUBTITLE_POSITION = "bottom"
SUBTITLE_FONT = "Anton"
BACKGROUND_MUSIC_VOLUME = 0.06
VOICE_VOLUME = 1.0

NICHES = [
    {
        "name": "Motivation & Faith",
        "description": " Motivational content with Bible verses and life-changing messages.",
        "keywords": [
            "bible verse",
            "god's plan",
            "faith over fear",
            "jesus loves you",
            "morning prayer",
            "breakthrough",
            "miracle",
        ],
        "video_formats": [
            "Bible Verse Explained",
            "God's Message For You",
            "Daily Prayer",
            "Faith Testimony",
        ],
        "hooks": [
            "You feel like giving up? Here's why you shouldn't.",
            "Pain is preparing you for your purpose.",
            "This lesson changed everything for me.",
            "Hope is closer than you think.",
            "God's promise for your darkest hour.",
        ],
        "subreddits": [
            "Christianity",
            "Bible",
            "GetMotivated",
            "faith",
            "spirituality",
        ],
    },
]
VIDEOS_PER_DAY = 4
SCHEDULE_INTERVAL_HOURS = 2
UPLOAD_HOUR_START = 7
UPLOAD_HOUR_END = 21
LOG_FILE = str(LOGS_DIR / "automation.log")
LOG_LEVEL = "INFO"
ENABLE_CACHE = True
ENABLE_DEBUG_LOGS = True
FAIL_ON_EMPTY_CLIPS = False

# Active niche for intro/outro styling
ACTIVE_NICHE = "christian_motivation"

# New subtitle settings used by tiktok_karaoke.py
ACTIVE_WORD_COLOR = "#FFD700"
SUBTITLE_FONT     = "Anton"
SUBTITLE_STYLE    = "karaoke"
SUBTITLE_POSITION = "bottom"

# Feature flags
ENABLE_CACHE       = True
ENABLE_DEBUG_LOGS  = True
FAIL_ON_EMPTY_CLIPS = False
VOICE_VOLUME       = 1.0