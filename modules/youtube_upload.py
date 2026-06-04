import os
import pickle
from typing import Optional, List, Dict
from functools import lru_cache

from config.settings import (
    YOUTUBE_CLIENT_SECRET_FILE,
    YOUTUBE_TOKEN_FILE,
)
from utils import get_logger

log = get_logger("youtube")

# ============================================================
# CONSTANTS
# ============================================================

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube"
]

YOUTUBE_SERVICE = None  # cached client


# ============================================================
# AUTH SYSTEM (CACHED + SAFE)
# ============================================================

@lru_cache(maxsize=1)
def get_authenticated_service():
    """Return cached YouTube service (prevents re-auth every upload)."""
    global YOUTUBE_SERVICE

    if YOUTUBE_SERVICE:
        return YOUTUBE_SERVICE

    try:
        from google_auth_oauthlib.flow import InstalledAppFlow
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from googleapiclient.discovery import build
    except ImportError:
        log.error(
            "Install dependencies:\n"
            "pip install google-api-python-client google-auth-oauthlib google-auth-httplib2"
        )
        return None

    creds = None

    # Load saved token
    if os.path.exists(YOUTUBE_TOKEN_FILE):
        try:
            with open(YOUTUBE_TOKEN_FILE, "rb") as f:
                creds = pickle.load(f)
        except Exception:
            creds = None

    # Refresh or re-auth
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
            except Exception:
                creds = None

        if not creds:
            if not os.path.exists(YOUTUBE_CLIENT_SECRET_FILE):
                log.error("Missing client_secret.json")
                return None

            flow = InstalledAppFlow.from_client_secrets_file(
                YOUTUBE_CLIENT_SECRET_FILE,
                SCOPES
            )
            creds = flow.run_local_server(port=8090)

        with open(YOUTUBE_TOKEN_FILE, "wb") as f:
            pickle.dump(creds, f)

    YOUTUBE_SERVICE = build("youtube", "v3", credentials=creds)
    return YOUTUBE_SERVICE


# ============================================================
# VALIDATION LAYER (IMPORTANT FOR VIRAL SYSTEMS)
# ============================================================

def validate_video_meta(title: str, description: str):
    if len(title) > 100:
        raise ValueError("Title too long (max 100 chars)")
    if len(description) > 5000:
        raise ValueError("Description too long")


def enforce_shorts_format(title: str, description: str, is_short: bool):
    if not is_short:
        return title, description

    if "#Shorts" not in title:
        title = f"{title} #Shorts"

    if "#Shorts" not in description:
        description += "\n\n#Shorts"

    return title, description


# ============================================================
# MAIN UPLOADER
# ============================================================

def upload_video(
    video_path: str,
    title: str,
    description: str,
    tags: Optional[List[str]] = None,
    category_id: str = "28",
    privacy: str = "public",
    is_short: bool = True,
) -> Optional[str]:

    from googleapiclient.http import MediaFileUpload
    from googleapiclient.errors import HttpError

    youtube = get_authenticated_service()
    if not youtube:
        return None

    if not os.path.exists(video_path):
        log.error(f"Video not found: {video_path}")
        return None

    # validate
    validate_video_meta(title, description)

    # enforce shorts format
    title, description = enforce_shorts_format(title, description, is_short)

    tags = tags or ["shorts", "viral", "motivation"]

    body = {
        "snippet": {
            "title": title,
            "description": description,
            "tags": tags[:30],
            "categoryId": category_id,
        },
        "status": {
            "privacyStatus": privacy,
            "selfDeclaredMadeForKids": False,
        },
    }

    media = MediaFileUpload(
        video_path,
        mimetype="video/mp4",
        resumable=True,
        chunksize=1024 * 1024,
    )

    try:
        log.info(f"🚀 Uploading: {title}")

        request = youtube.videos().insert(
            part="snippet,status",
            body=body,
            media_body=media,
        )

        response = None
        while response is None:
            status, response = request.next_chunk()
            if status:
                log.info(f"Progress: {int(status.progress() * 100)}%")

        video_id = response["id"]
        log.info(f"✅ Uploaded: https://youtube.com/shorts/{video_id}")

        return video_id

    except HttpError as e:
        log.error(f"YouTube API error: {e}")
    except Exception as e:
        log.error(f"Upload failed: {e}")

    return None


# ============================================================
# THUMBNAIL
# ============================================================

def set_thumbnail(video_id: str, thumbnail_path: str) -> bool:
    from googleapiclient.http import MediaFileUpload

    youtube = get_authenticated_service()
    if not youtube:
        return False

    if not os.path.exists(thumbnail_path):
        return False

    try:
        youtube.thumbnails().set(
            videoId=video_id,
            media_body=MediaFileUpload(thumbnail_path),
        ).execute()

        log.info(f"Thumbnail set: {video_id}")
        return True

    except Exception as e:
        log.warning(f"Thumbnail error: {e}")
        return False


# ============================================================
# ANALYTICS
# ============================================================

def get_channel_analytics() -> Dict:
    youtube = get_authenticated_service()
    if not youtube:
        return {}

    try:
        res = youtube.channels().list(
            part="statistics,snippet",
            mine=True
        ).execute()

        item = res["items"][0]
        stats = item["statistics"]

        return {
            "name": item["snippet"]["title"],
            "subs": stats.get("subscriberCount"),
            "views": stats.get("viewCount"),
            "videos": stats.get("videoCount"),
        }

    except Exception as e:
        log.warning(f"Analytics failed: {e}")
        return {}