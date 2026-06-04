import requests
import time
import hashlib
import random
from typing import List, Optional
from dataclasses import dataclass, field
from utils import get_logger

log = get_logger("trends")

# ============================================================
# DATA MODEL
# ============================================================

@dataclass
class TrendItem:
    source: str
    title: str
    score: int = 0
    comments: int = 0
    url: str = ""
    subreddit: str = ""
    _cache_score: Optional[float] = field(default=None, repr=False)

    def compute_score(self) -> float:
        if self._cache_score is not None:
            return self._cache_score
        base = float(self.score) + (self.comments * 2)
        source_weight = {
            "reddit": 1.0,
            "hackernews": 1.15,
            "google_trends": 1.35,
            "fallback": 0.8
        }.get(self.source, 1.0)

        title = self.title.lower()
        boost = 1.0
        # Christian/Motivation keywords boost
        viral_keywords = {
            "god": 0.25, "jesus": 0.25, "bible": 0.25, "faith": 0.20,
            "breakthrough": 0.20, "miracle": 0.20, "prayer": 0.15,
            "hope": 0.15, "love": 0.10, "truth": 0.10
        }
        for k, v in viral_keywords.items():
            if k in title:
                boost += v
        self._cache_score = base * source_weight * boost
        return self._cache_score


# ============================================================
# SAFE REQUEST (with short timeouts)
# ============================================================

def safe_get(url: str, timeout: int = 8, retries: int = 2) -> Optional[requests.Response]:
    """Fetch URL with short timeout and retries; returns None on failure."""
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Accept": "application/json,text/html",
        "Accept-Language": "en-US,en;q=0.9"
    }
    for attempt in range(retries):
        try:
            resp = requests.get(url, headers=headers, timeout=timeout)
            if resp.status_code == 200:
                return resp
            # Reddit often returns 429/403 without proper OAuth – treat as failure
            if resp.status_code in (403, 429):
                log.debug(f"Rate limited or blocked: {url}")
                return None
        except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as e:
            log.debug(f"Request failed (attempt {attempt+1}): {e}")
        except Exception as e:
            log.debug(f"Unexpected error: {e}")
        time.sleep(0.5)
    return None


# ============================================================
# SCRAPERS (with graceful fail)
# ============================================================

def fetch_reddit(subreddits: List[str], limit: int = 8) -> List[TrendItem]:
    items = []
    for sub in subreddits[:3]:  # limit to 3 subreddits to avoid too many requests
        url = f"https://www.reddit.com/r/{sub}/hot.json?limit={limit}"
        resp = safe_get(url)
        if not resp:
            continue
        try:
            data = resp.json()
            for child in data.get("data", {}).get("children", []):
                post = child.get("data", {})
                title = post.get("title", "")
                if not title:
                    continue
                items.append(TrendItem(
                    source="reddit",
                    subreddit=sub,
                    title=title,
                    score=post.get("score", 0),
                    comments=post.get("num_comments", 0),
                    url=post.get("url", "")
                ))
        except Exception as e:
            log.warning(f"Failed to parse Reddit response: {e}")
        time.sleep(0.5)  # polite delay
    return items


def fetch_hackernews(limit: int = 8) -> List[TrendItem]:
    items = []
    resp = safe_get("https://hacker-news.firebaseio.com/v0/topstories.json", timeout=5)
    if not resp:
        return items
    try:
        story_ids = resp.json()[:limit]
        for sid in story_ids:
            item_url = f"https://hacker-news.firebaseio.com/v0/item/{sid}.json"
            r = safe_get(item_url, timeout=4)
            if r:
                data = r.json()
                title = data.get("title", "")
                if title:
                    items.append(TrendItem(
                        source="hackernews",
                        title=title,
                        score=data.get("score", 0),
                        comments=data.get("descendants", 0),
                        url=data.get("url", "")
                    ))
            time.sleep(0.2)
    except Exception as e:
        log.warning(f"HackerNews error: {e}")
    return items


def fetch_google_trends(limit: int = 8) -> List[TrendItem]:
    """Fetch Google Trends RSS feed."""
    url = "https://trends.google.com/trends/trendingsearches/daily/rss?geo=US"
    resp = safe_get(url, timeout=6)
    items = []
    if not resp:
        return items
    try:
        import xml.etree.ElementTree as ET
        root = ET.fromstring(resp.text)
        for item in root.findall(".//item")[:limit]:
            title_elem = item.find("title")
            if title_elem is not None and title_elem.text:
                items.append(TrendItem(
                    source="google_trends",
                    title=title_elem.text,
                    score=100  # default high score
                ))
    except Exception as e:
        log.warning(f"Google Trends parse error: {e}")
    return items


# ============================================================
# FALLBACK – ALWAYS WORKS
# ============================================================

def fallback_trends() -> List[TrendItem]:
    """Generate Christian/Motivation trending topics when APIs fail."""
    log.info("Using fallback trend topics (no internet or APIs blocked)")
    topics = [
        "God's plan for your life",
        "This Bible verse will change everything",
        "Morning prayer that works miracles",
        "Trust God in hard times",
        "Breakthrough is coming",
        "Faith over fear",
        "Jesus loves you – here's proof",
        "How to pray when you don't know what to say",
        "The power of forgiveness",
        "Hope for today"
    ]
    # Shuffle and assign scores
    random.shuffle(topics)
    return [TrendItem(source="fallback", title=t, score=random.randint(60, 95)) for t in topics[:10]]


# ============================================================
# DEDUPLICATION & RANKING
# ============================================================

def hash_title(title: str) -> str:
    return hashlib.md5(title.lower().strip().encode()).hexdigest()


def deduplicate(items: List[TrendItem]) -> List[TrendItem]:
    seen = set()
    out = []
    for i in items:
        h = hash_title(i.title)
        if h not in seen:
            seen.add(h)
            out.append(i)
    return out


def rank(items: List[TrendItem]) -> List[TrendItem]:
    return sorted(items, key=lambda x: x.compute_score(), reverse=True)


# ============================================================
# MAIN ENGINE
# ============================================================

def get_all_trends(subreddits: Optional[List[str]] = None) -> List[TrendItem]:
    """
    Fetch trends from Reddit, HackerNews, Google Trends.
    Returns at least the fallback topics if everything fails.
    """
    if subreddits is None:
        subreddits = ["Christianity", "Bible", "GetMotivated", "faith", "spirituality"]

    log.info("Fetching trends (timeout: 8s per source)...")
    all_items = []

    # Try each source; any exception is caught and we continue
    try:
        all_items.extend(fetch_reddit(subreddits))
    except Exception as e:
        log.warning(f"Reddit fetch failed: {e}")

    try:
        all_items.extend(fetch_hackernews())
    except Exception as e:
        log.warning(f"HackerNews fetch failed: {e}")

    try:
        all_items.extend(fetch_google_trends())
    except Exception as e:
        log.warning(f"Google Trends fetch failed: {e}")

    # If we got nothing from APIs, use fallback
    if not all_items:
        all_items = fallback_trends()
    else:
        # Ensure we have at least 5 items; add fallback if too few
        if len(all_items) < 5:
            log.info("Too few external trends, adding fallback topics")
            all_items.extend(fallback_trends()[:5])

    unique = deduplicate(all_items)
    ranked = rank(unique)
    log.info(f"Returning {len(ranked)} trend topics")
    return ranked[:20]  # limit to 20


# ============================================================
# TEST
# ============================================================
if __name__ == "__main__":
    trends = get_all_trends()
    print("\n🔥 TOP TRENDS (Christian/Motivation)\n" + "="*50)
    for i, t in enumerate(trends[:8], 1):
        print(f"{i}. [{t.source}] {t.title} (score: {t.compute_score():.0f})")