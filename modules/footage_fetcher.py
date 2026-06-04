# footage_fetcher.py
"""
Stock Footage Fetcher - Pexels + Pixabay fallback, Christian visual mapping.
"""
import requests, os, time, json, hashlib
from pathlib import Path
from typing import List, Optional
from config.settings import PEXELS_API_KEY, OUTPUT_DIR, VIDEO_WIDTH, VIDEO_HEIGHT
from utils import get_logger
from modules.ai_engine import ask_ollama

log = get_logger("footage")
RETRY_ATTEMPTS = 3
RETRY_BACKOFF = 2.0
MIN_FILE_BYTES = 50000
RATE_LIMIT_PAUSE = 0.5
CACHE_FILE = OUTPUT_DIR / ".pexels_cache.json"

class TTLCache:
    def __init__(self, ttl_seconds=3600):
        self.ttl = ttl_seconds
        self.cache = {}
    def get(self, key):
        item = self.cache.get(key)
        if not item:
            return None
        value, timestamp = item
        if time.time() - timestamp > self.ttl:
            del self.cache[key]
            return None
        return value
    def set(self, key, value):
        self.cache[key] = (value, time.time())
CACHE = TTLCache(ttl_seconds=3600)

def _load_cache() -> dict:
    try:
        if CACHE_FILE.exists():
            return json.loads(CACHE_FILE.read_text(encoding="utf-8"))
    except Exception:
        pass
    return {}

def _save_cache(cache: dict):
    try:
        CACHE_FILE.write_text(json.dumps(cache, indent=2), encoding="utf-8")
    except Exception as e:
        log.warning(f"Cache save failed: {e}")

def _cache_key(query: str, count: int, orientation: str) -> str:
    return hashlib.md5(f"{query}|{count}|{orientation}".encode()).hexdigest()

def _get_with_retry(url: str, headers: dict, params: dict, timeout=15) -> Optional[requests.Response]:
    delay = RETRY_BACKOFF
    for attempt in range(1, RETRY_ATTEMPTS+1):
        try:
            resp = requests.get(url, headers=headers, params=params, timeout=timeout)
            if resp.status_code == 200:
                return resp
            if resp.status_code == 429:
                wait = float(resp.headers.get("Retry-After", delay))
                log.warning(f"Rate limited — waiting {wait:.1f}s")
                time.sleep(wait)
                delay *= 2
                continue
            if resp.status_code >= 500:
                time.sleep(delay)
                delay *= 2
                continue
            log.warning(f"Pexels error {resp.status_code}: {resp.text[:200]}")
            return None
        except Exception as e:
            log.warning(f"Request error: {e}")
        time.sleep(delay)
        delay *= 2
    return None

def search_pexels_videos(query: str, count: int = 3, orientation="portrait", min_duration=5, max_duration=30, use_cache=True) -> List[dict]:
    if not PEXELS_API_KEY or PEXELS_API_KEY == "YOUR_PEXELS_KEY":
        return []
    cache = _load_cache()
    key = _cache_key(query, count, orientation)
    if use_cache and key in cache:
        log.info(f"Cache hit for '{query}'")
        return cache[key]
    resp = _get_with_retry("https://api.pexels.com/v1/videos/search", {"Authorization": PEXELS_API_KEY},
                           {"query": query, "orientation": orientation, "per_page": min(count*3,80), "size": "medium"})
    if not resp:
        return []
    videos = []
    seen = set()
    for video in resp.json().get("videos", []):
        if len(videos) >= count:
            break
        vid_id = video.get("id")
        if vid_id in seen:
            continue
        seen.add(vid_id)
        duration = video.get("duration",0)
        if not (min_duration <= duration <= max_duration):
            continue
        files = sorted(video.get("video_files",[]), key=lambda vf: -( (vf.get("height",0) > vf.get("width",0))*10_000_000 + ({"uhd":3_000_000,"hd":2_000_000,"sd":0}.get(vf.get("quality","sd"),0)) + vf.get("width",0)*vf.get("height",0) ))
        if files:
            best = files[0]
            videos.append({"id": vid_id, "url": best.get("link"), "width": best.get("width"), "height": best.get("height"), "duration": duration, "quality": best.get("quality")})
    if use_cache and videos:
        cache[key] = videos
        _save_cache(cache)
    log.info(f"Found {len(videos)} videos for '{query}'")
    return videos

def download_video(url: str, filename: str) -> str:
    output_path = OUTPUT_DIR / filename
    for attempt in range(1, RETRY_ATTEMPTS+1):
        try:
            log.info(f"Downloading {filename} (attempt {attempt})")
            resp = requests.get(url, stream=True, timeout=60)
            resp.raise_for_status()
            tmp = output_path.with_suffix(".tmp")
            with open(tmp, "wb") as f:
                for chunk in resp.iter_content(chunk_size=65536):
                    f.write(chunk)
            if tmp.stat().st_size < MIN_FILE_BYTES:
                tmp.unlink()
                log.warning("File too small")
                return ""
            tmp.rename(output_path)
            log.info(f"Saved {filename}")
            return str(output_path)
        except Exception as e:
            log.warning(f"Download error: {e}")
        time.sleep(RETRY_BACKOFF * attempt)
    return ""

def fetch_footage_for_keywords(keywords: List[str], clips_per_keyword: int = 1) -> List[str]:
    downloaded = []
    seen_ids = set()
    for i, kw in enumerate(keywords):
        cached = CACHE.get(kw)
        if cached:
            videos = cached
        else:
            videos = search_pexels_videos(kw, count=clips_per_keyword)
            CACHE.set(kw, videos)
        if not videos:
            try:
                from modules.pixabay_fetcher import search_pixabay_videos
                videos = search_pixabay_videos(kw, count=clips_per_keyword)
                log.info(f"Pixabay fallback for '{kw}'")
            except ImportError:
                pass
        for j, video in enumerate(videos):
            if video.get("id") in seen_ids:
                continue
            seen_ids.add(video["id"])
            path = download_video(video["url"], f"clip_{i}_{j}_{int(time.time())}.mp4")
            if path:
                downloaded.append(path)
        if i < len(keywords)-1:
            time.sleep(RATE_LIMIT_PAUSE)
    return downloaded

def generate_visual_keywords(script: str) -> list:
    prompt = f"""Extract 5-8 stock footage keywords for Christian motivation video.
SCRIPT: {script}
Return ONLY a JSON list of 2-4 word visual scenes (e.g., "praying hands sunrise", "cross on hill")."""
    response = ask_ollama(prompt)
    try:
        return json.loads(response)
    except:
        return ["praying hands sunrise", "cross silhouette sunset", "light breaking through clouds", "open bible candle", "person walking alone road"]

SPIRITUAL_MAP = {
    "god": "sunlight clouds heaven rays", "jesus": "cross silhouette sunset", "prayer": "hands praying candle light",
    "faith": "walking road sunrise", "hope": "sunrise mountain light rays", "struggle": "storm ocean waves",
    "breakthrough": "light breaking darkness", "blessing": "peaceful nature sunrise field", "miracle": "heaven light dramatic sky"
}
def enhance_spiritual_keyword(kw: str) -> str:
    for key, val in SPIRITUAL_MAP.items():
        if key in kw.lower():
            return val
    return kw

def resolve_keywords(keywords: List[str], script: str | None) -> List[str]:
    if script and not keywords:
        keywords = generate_visual_keywords(script)
    return [enhance_spiritual_keyword(kw) for kw in keywords]

if __name__ == "__main__":
    test_kw = ["praying hands", "cross", "sunrise hope"]
    clips = fetch_footage_for_keywords(test_kw, 1)
    print(f"Downloaded {len(clips)} clips")