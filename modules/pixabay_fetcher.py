
import requests
from typing import List
from config.settings import PIXABAY_API_KEY
from utils import get_logger

log = get_logger("pixabay")


# 🎯 Convert Bible/motivation script intent → visual query
def build_spiritual_query(query: str) -> str:
    q = query.lower()

    mapping = {
        "god": "sunlight clouds heaven",
        "jesus": "cross sunrise silhouette",
        "prayer": "hands praying candle light",
        "faith": "walking alone sunset road",
        "hope": "sunrise mountain light rays",
        "fear": "dark room light breaking through",
        "struggle": "storm ocean waves dark sky",
        "breakthrough": "light breaking darkness",
        "blessing": "peaceful nature sunrise field",
        "miracle": "heaven light rays dramatic sky",
        "waiting": "lonely bench sunset",
        "strength": "mountain climber sunrise",
        "bible": "open book candle light",
        "verse": "ancient book close up dramatic lighting"
    }

    for key, value in mapping.items():
        if key in q:
            return value

    # default fallback for motivational content
    return "sunrise hope silhouette walking road"


def search_pixabay_videos(query: str, count: int = 3) -> List[dict]:
    """Search Pixabay for free stock videos (Christian optimized)."""

    if PIXABAY_API_KEY == "YOUR_PIXABAY_KEY":
        log.warning("Pixabay API key not set.")
        return []

    # ✝️ convert query into spiritual visual language
    optimized_query = build_spiritual_query(query)

    url = "https://pixabay.com/api/videos/"
    params = {
        "key": PIXABAY_API_KEY,
        "q": optimized_query,
        "per_page": count,
        "safesearch": "true",
        "video_type": "film",
    }

    try:
        resp = requests.get(url, params=params, timeout=15)

        if resp.status_code != 200:
            log.error(f"Pixabay error: {resp.status_code}")
            return []

        data = resp.json()

        videos = []
        for hit in data.get("hits", []):
            vids = hit.get("videos", {})
            medium = vids.get("medium", vids.get("small", {}))

            if medium.get("url"):
                videos.append({
                    "id": hit.get("id"),
                    "url": medium["url"],
                    "width": medium.get("width", 0),
                    "height": medium.get("height", 0),
                    "duration": hit.get("duration", 0),
                    "tags": hit.get("tags", "")
                })

        log.info(f"Pixabay found {len(videos)} videos for '{optimized_query}'")
        return videos

    except Exception as e:
        log.error(f"Pixabay search failed: {e}")
        return []


def search_pixabay_images(query: str, count: int = 3) -> List[dict]:
    """Search Pixabay images for Bible verse backgrounds."""

    if PIXABAY_API_KEY == "YOUR_PIXABAY_KEY":
        return []

    optimized_query = build_spiritual_query(query)

    url = "https://pixabay.com/api/"
    params = {
        "key": PIXABAY_API_KEY,
        "q": optimized_query,
        "per_page": count,
        "safesearch": "true",
        "image_type": "photo",
        "orientation": "vertical",
    }

    try:
        resp = requests.get(url, params=params, timeout=15)

        if resp.status_code != 200:
            return []

        data = resp.json()

        return [
            {
                "id": hit.get("id"),
                "url": hit.get("largeImageURL", ""),
                "url_medium": hit.get("webformatURL", ""),
                "tags": hit.get("tags", "")
            }
            for hit in data.get("hits", [])
        ]

    except Exception as e:
        log.error(f"Pixabay image search failed: {e}")
        return []


if __name__ == "__main__":
    test_query = "God gives strength in hard times"
    results = search_pixabay_videos(test_query, count=3)

    for v in results:
        print(f"ID: {v['id']} | Duration: {v['duration']}s | Tags: {v.get('tags')}")