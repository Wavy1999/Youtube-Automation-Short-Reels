"""
╔══════════════════════════════════════════════════════════════╗
║  YouTube Shorts Automation - Main Pipeline Runner           ║
║  Runs the complete automation: Trend → Script → Video → Upload  ║
║  100% FREE tools only                                       ║
╚══════════════════════════════════════════════════════════════╝
"""

import os
import sys
import time
import random
import json
import argparse
from datetime import datetime
from pathlib import Path
from modules.video_builder import (
    build_final_video,
    extract_thumbnail,
    cleanup_temp_files
)
from modules.music_manager import ensure_background_music

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent))

from config.settings import NICHES, OUTPUT_DIR, VIDEOS_PER_DAY
from modules.trend_scraper import get_all_trends
from modules.ai_engine import (
    generate_viral_idea,
    generate_script,
    optimize_hook,
    generate_seo,
    generate_search_keywords,
)
from modules.voice_generator import generate_voice
from modules.footage_fetcher import fetch_footage_for_keywords
from modules.video_builder import build_final_video, extract_thumbnail, cleanup_temp_files
from modules.youtube_upload import upload_video, set_thumbnail
from modules.analytics_engine import record_video, refresh_all_stats, generate_ai_feedback
from modules.script_quality import validate_script, improve_script
from utils import get_logger

FFMPEG_DIR = r"C:\ffmpeg\ffmpeg-8.0.1-essentials_build\bin"
os.environ["PATH"] = FFMPEG_DIR + ";" + os.environ["PATH"]

log = get_logger("main")


# ============================================================
# CLEAN OUTPUT
# ============================================================

def clean_output_dir():
    cleanup_temp_files()
    for ext in ["*.mp3", "*.wav"]:
        for f in OUTPUT_DIR.glob(ext):
            try:
                f.unlink()
            except Exception:
                pass


# ============================================================
# PIPELINE
# ============================================================

def create_single_video(niche: dict | None = None, dry_run: bool = False) -> dict:

    result = {
        "success": False,
        "niche": "",
        "idea": "",
        "video_path": "",
        "video_id": "",
        "error": "",
    }

    try:
        # ── Step 0 ──
        clean_output_dir()

        # ── Step 1: Pick niche ──
        if niche is None:
            niche = random.choice(NICHES)

        result["niche"] = niche["name"]

        log.info("=" * 60)
        log.info(f"NICHE: {niche['name']}")
        log.info("=" * 60)

        # ── Step 2: Trends ──
        log.info("Step 1/8: Discovering trends...")
        try:
            trends = get_all_trends(subreddits=niche.get("subreddits", []))
            if not trends:
                trends = [{"title": kw, "score": 50} for kw in niche.get("keywords", [])[:10]]
        except Exception as e:
            log.warning(f"Trend fetch error: {e}")
            trends = [{"title": kw, "score": 50} for kw in niche.get("keywords", [])[:10]]

        # ── Step 3: Idea ──
        log.info("Step 2/8: Generating viral idea...")
        idea = generate_viral_idea(trends, niche)

        if not idea:
            result["error"] = "Failed to generate idea"
            return result

        result["idea"] = idea
        log.info(f"Idea: {idea}")

        # ── Step 4: Script ──
        log.info("Step 3/8: Generating script...")
        script = generate_script(idea)

        if not script or len(script) < 20:
            result["error"] = "Failed to generate script"
            return result

        # ── Step 5: Optimize hook ──
        log.info("Step 4/8: Optimizing hook...")
        script = optimize_hook(script)

        # ── Step 5b: Quality ──
        log.info("Step 5/8: Quality check...")
        quality = validate_script(script)

        if not quality["approved"]:
            script = improve_script(script, quality.get("issues", []))
            quality = validate_script(script)

        log.info(f"Script quality: {quality['score']}%")

        # ── Step 6: SEO ──
        log.info("Step 6/8: Generating SEO...")
        seo = generate_seo(idea, script)

        # ── Step 7: Voice ──
        log.info("Step 7/8: Generating voice...")
        voice_path = generate_voice(script, "voice.mp3")

        if not voice_path:
            result["error"] = "Voice generation failed"
            return result

        # ── Step 8: Footage ──
        log.info("Step 8/8: Fetching footage...")
        keywords = generate_search_keywords(script)
        clips = fetch_footage_for_keywords(keywords, clips_per_keyword=1)

        # ── Background music ──
        bg_music = ensure_background_music()

        # ── FINAL STEP: Build video ──
        log.info("Building final video...")

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        video_filename = f"short_{timestamp}.mp4"

        video_path = build_final_video(
            clips=clips,
            voice_path=voice_path,
            script=script,
            title=seo.get("title", idea),
            output_filename=video_filename,
            bg_music_path=bg_music,
        )

        if not video_path:
            result["error"] = "Video build failed"
            return result

        result["video_path"] = video_path

        # ── Thumbnail ──
        thumb_path = extract_thumbnail(video_path, f"thumb_{timestamp}.jpg")

        # ── Upload ──
        if dry_run:
            result["success"] = True
            result["video_id"] = "DRY_RUN"
            log.info("DRY RUN complete")
        else:
            video_id = upload_video(
                video_path=video_path,
                title=seo.get("title", idea),
                description=seo.get("description", ""),
                tags=seo.get("tags", []),
            )

            if video_id:
                result["success"] = True
                result["video_id"] = video_id

                if thumb_path:
                    set_thumbnail(video_id, thumb_path)

                record_video(
                    video_id=video_id,
                    title=seo.get("title", idea),
                    idea=idea,
                    niche=niche["name"],
                    script=script,
                    seo_data=seo,
                )

                log.info(f"Uploaded: https://youtube.com/shorts/{video_id}")
            else:
                result["error"] = "Upload failed"

    except Exception as e:
        log.error(f"Pipeline error: {e}", exc_info=True)
        result["error"] = str(e)

    finally:
        cleanup_temp_files()

    return result

if __name__ == "__main__":

    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["single", "batch", "analytics", "test"], default="test")
    parser.add_argument("--count", type=int, default=1)
    parser.add_argument("--dry-run", action="store_true")

    args = parser.parse_args()

    if args.mode == "test":
        print("🔥 TEST MODE STARTED")
        result = create_single_video(dry_run=True)
        print("RESULT:")
        print(json.dumps(result, indent=2))

    elif args.mode == "single":
        result = create_single_video(dry_run=args.dry_run)
        print(json.dumps(result, indent=2))

    elif args.mode == "batch":
        for i in range(args.count):
            print(f"\n--- VIDEO {i+1} ---")
            result = create_single_video(dry_run=args.dry_run)
            print(result["success"], result["idea"])

    elif args.mode == "analytics":
        print("Running analytics...")
        refresh_all_stats()
        feedback = generate_ai_feedback()
        print(feedback)