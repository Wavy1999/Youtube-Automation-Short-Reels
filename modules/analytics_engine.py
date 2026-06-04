# analytics_engine.py
"""
Analytics Engine (Improved) - Kept mostly original, works with any niche.
"""
import json
import os
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional
from config.settings import OUTPUT_DIR, LOGS_DIR
from utils import get_logger

log = get_logger("analytics")
ANALYTICS_FILE = str(LOGS_DIR / "video_analytics.json")
PERFORMANCE_FILE = str(LOGS_DIR / "performance_history.json")
REFRESH_COOLDOWN_HOURS = 2

def load_analytics() -> list:
    try:
        if os.path.exists(ANALYTICS_FILE):
            with open(ANALYTICS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
    except Exception:
        pass
    return []

def save_analytics(data: list):
    try:
        with open(ANALYTICS_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, default=str)
    except Exception as e:
        log.error(f"Failed to save analytics: {e}")

def calculate_viral_score(views: int, likes: int, comments: int, age_hours: float) -> float:
    if age_hours <= 0:
        age_hours = 1
    engagement = likes * 3 + comments * 5
    velocity = views / age_hours
    engagement_rate = (engagement / max(views, 1)) * 100
    score = min(velocity / 10, 40) + min(engagement_rate * 2, 40) + min(views / 1000, 20)
    return round(min(score, 100), 1)

def get_video_age_hours(created_at: str) -> float:
    try:
        created = datetime.fromisoformat(created_at)
        return (datetime.now() - created).total_seconds() / 3600
    except Exception:
        return 1.0

def record_video(video_id: str, title: str, idea: str, niche: str, script: str, seo_data: dict, hook: str = "") -> dict:
    now = datetime.now()
    entry = {
        "video_id": video_id, "title": title, "idea": idea, "niche": niche,
        "hook": hook or script[:120], "script_preview": script[:300], "word_count": len(script.split()),
        "seo": seo_data, "created_at": now.isoformat(), "upload_hour": now.hour, "upload_day": now.strftime("%A"),
        "views": 0, "likes": 0, "comments": 0, "watch_time_hours": 0, "ctr": 0, "retention_rate": 0,
        "viral_score": 0, "trend": "new", "views_history": [], "last_checked": None, "peak_views_per_hour": 0,
    }
    data = load_analytics()
    data.append(entry)
    save_analytics(data)
    log.info(f"Recorded video: {video_id} — {title}")
    return entry

def update_video_stats(video_id: str, stats: dict):
    data = load_analytics()
    now = datetime.now().isoformat()
    for entry in data:
        if entry.get("video_id") != video_id:
            continue
        prev_views = entry.get("views", 0)
        new_views = stats.get("views", prev_views)
        new_likes = stats.get("likes", entry.get("likes", 0))
        new_comments = stats.get("comments", entry.get("comments", 0))
        history = entry.get("views_history", [])
        history.append({"timestamp": now, "views": new_views})
        if len(history) > 50:
            history = history[-50:]
        trend = _calculate_trend(history)
        age_hours = get_video_age_hours(entry.get("created_at", now))
        viral_score = calculate_viral_score(new_views, new_likes, new_comments, age_hours)
        prev_peak = entry.get("peak_views_per_hour", 0)
        peak_vph = prev_peak
        if len(history) >= 2:
            try:
                delta_views = new_views - history[-2].get("views", 0)
                t1 = datetime.fromisoformat(history[-1]["timestamp"])
                t2 = datetime.fromisoformat(history[-2]["timestamp"])
                delta_hours = max((t1 - t2).total_seconds() / 3600, 0.01)
                peak_vph = max(prev_peak, delta_views / delta_hours)
            except Exception:
                pass
        entry.update({
            "views": new_views, "likes": new_likes, "comments": new_comments,
            "watch_time_hours": stats.get("watch_time_hours", entry.get("watch_time_hours", 0)),
            "ctr": stats.get("ctr", entry.get("ctr", 0)), "retention_rate": stats.get("retention_rate", entry.get("retention_rate", 0)),
            "viral_score": viral_score, "trend": trend, "views_history": history,
            "peak_views_per_hour": round(peak_vph, 1), "last_checked": now,
        })
        break
    save_analytics(data)

def _calculate_trend(history: list) -> str:
    if len(history) < 3:
        return "new"
    recent = [h["views"] for h in history[-3:]]
    deltas = [recent[i+1] - recent[i] for i in range(len(recent)-1)]
    avg_delta = sum(deltas) / len(deltas)
    if avg_delta > 50:
        return "rising"
    elif avg_delta > -10:
        return "stable"
    else:
        return "declining"

def _should_refresh(entry: dict) -> bool:
    last = entry.get("last_checked")
    if not last:
        return True
    try:
        delta = datetime.now() - datetime.fromisoformat(last)
        return delta.total_seconds() > REFRESH_COOLDOWN_HOURS * 3600
    except Exception:
        return True

def fetch_youtube_stats(video_ids: list) -> dict:
    try:
        from modules.youtube_upload import get_authenticated_service
        youtube = get_authenticated_service()
        if not youtube:
            return {}
        stats = {}
        for i in range(0, len(video_ids), 50):
            batch = video_ids[i:i+50]
            response = youtube.videos().list(part="statistics,contentDetails", id=",".join(batch)).execute()
            for item in response.get("items", []):
                vid = item["id"]
                s = item.get("statistics", {})
                stats[vid] = {"views": int(s.get("viewCount",0)), "likes": int(s.get("likeCount",0)), "comments": int(s.get("commentCount",0))}
        return stats
    except Exception as e:
        log.warning(f"Stats fetch failed: {e}")
        return {}

def refresh_all_stats():
    data = load_analytics()
    if not data:
        return
    to_refresh = [e["video_id"] for e in data if e.get("video_id") and _should_refresh(e)]
    if not to_refresh:
        log.info("All videos refreshed recently — skipping.")
        return
    log.info(f"Refreshing stats for {len(to_refresh)} video(s)...")
    stats = fetch_youtube_stats(to_refresh)
    for vid, s in stats.items():
        update_video_stats(vid, s)

def get_performance_summary() -> dict:
    data = load_analytics()
    if not data:
        return {"total_videos": 0}
    total_views = sum(e.get("views",0) for e in data)
    total_likes = sum(e.get("likes",0) for e in data)
    total_comments = sum(e.get("comments",0) for e in data)
    avg_views = total_views / len(data)
    avg_viral = sum(e.get("viral_score",0) for e in data) / len(data)
    by_views = sorted(data, key=lambda x: x.get("views",0), reverse=True)
    niche_stats = {}
    for e in data:
        n = e.get("niche", "unknown")
        if n not in niche_stats:
            niche_stats[n] = {"videos":0, "views":0, "likes":0, "viral_avg":0}
        niche_stats[n]["videos"] += 1
        niche_stats[n]["views"] += e.get("views",0)
        niche_stats[n]["likes"] += e.get("likes",0)
        niche_stats[n]["viral_avg"] += e.get("viral_score",0)
    for n in niche_stats:
        count = niche_stats[n]["videos"]
        niche_stats[n]["avg_views"] = round(niche_stats[n]["views"] / count)
        niche_stats[n]["viral_avg"] = round(niche_stats[n]["viral_avg"] / count, 1)
    best_niche = max(niche_stats, key=lambda n: niche_stats[n]["views"]) if niche_stats else "N/A"
    hour_views = {}
    for e in data:
        h = e.get("upload_hour", -1)
        if h >= 0:
            hour_views[h] = hour_views.get(h,0) + e.get("views",0)
    best_hour = max(hour_views.items(), key=lambda item: item[1])[0] if hour_views else None
    trends = {"rising":0, "stable":0, "declining":0, "new":0}
    for e in data:
        t = e.get("trend", "new")
        trends[t] = trends.get(t,0) + 1
    week_ago = datetime.now() - timedelta(days=7)
    recent_videos = [e for e in data if e.get("created_at") and datetime.fromisoformat(e["created_at"]) > week_ago]
    recent_views = sum(e.get("views",0) for e in recent_videos)
    return {
        "total_videos": len(data), "total_views": total_views, "total_likes": total_likes,
        "total_comments": total_comments, "avg_views_per_video": round(avg_views),
        "avg_viral_score": round(avg_viral,1), "best_niche": best_niche, "best_upload_hour": best_hour,
        "niche_performance": niche_stats, "trend_breakdown": trends, "recent_7d_videos": len(recent_videos),
        "recent_7d_views": recent_views, "top_videos": by_views[:5], "worst_videos": by_views[-3:],
        "rising_videos": [e for e in data if e.get("trend") == "rising"][:3],
    }

def generate_ai_feedback() -> str:
    from modules.ai_engine import ask_ollama
    summary = get_performance_summary()
    if summary.get("total_videos",0) == 0:
        return "No videos yet."
    prompt = f"""Analyze this Christian motivation channel data and give feedback:
{json.dumps(summary, indent=2)}
Provide: What's working, what's not, 3 recommendations, 5 video ideas."""
    feedback = ask_ollama(prompt)
    # save to history
    entry = {"timestamp": datetime.now().isoformat(), "summary": summary, "feedback": feedback}
    try:
        history = []
        if os.path.exists(PERFORMANCE_FILE):
            with open(PERFORMANCE_FILE, "r") as f:
                history = json.load(f)
        history.append(entry)
        history = history[-30:]
        with open(PERFORMANCE_FILE, "w") as f:
            json.dump(history, f, indent=2)
    except Exception as e:
        log.warning(f"Could not save feedback: {e}")
    return feedback

def print_dashboard():
    s = get_performance_summary()
    if s.get("total_videos",0) == 0:
        print("No videos yet.")
        return
    print("\n" + "="*55)
    print("  📊 Christian Motivation Analytics Dashboard")
    print("="*55)
    print(f"  Total videos   : {s['total_videos']}")
    print(f"  Total views    : {s['total_views']:,}")
    print(f"  Avg views/vid  : {s['avg_views_per_video']:,}")
    print(f"  Best hour      : {s.get('best_upload_hour', '?')}:00")
    print(f"  Last 7 days    : {s['recent_7d_videos']} videos · {s['recent_7d_views']:,} views")
    print("="*55)

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--dashboard", action="store_true")
    parser.add_argument("--feedback", action="store_true")
    args = parser.parse_args()
    if args.dashboard:
        print_dashboard()
    if args.feedback:
        print(generate_ai_feedback())
    if not any(vars(args).values()):
        print_dashboard()