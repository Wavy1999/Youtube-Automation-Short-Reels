import subprocess
from mutagen.mp3 import MP3
import shutil
import os
import re
from pathlib import Path
from typing import List
from modules.niche_config import get_active_niche
from config.settings import (
    OUTPUT_DIR, VIDEO_WIDTH, VIDEO_HEIGHT, VIDEO_FPS,
    VIDEO_TARGET_DURATION, VIDEO_MAX_DURATION,
    FONT_SIZE, FONT_COLOR, FONT_BORDER_COLOR, FONT_BORDER_WIDTH,
    BACKGROUND_MUSIC_VOLUME,
)
from utils import get_logger
from modules.tiktok_karaoke import build_ass_subtitles,build_ass_from_script
from modules.srt_to_ass import convert_srt_to_ass
from modules.intro_outro import build_full_video,build_intro_scene,build_outro_scene,merge_intro_main_outro


log = get_logger("video_builder")

FFMPEG = shutil.which("ffmpeg") or r"C:\ffmpeg\ffmpeg-8.0.1-essentials_build\bin\ffmpeg.exe"
FFPROBE = shutil.which("ffprobe") or r"C:\ffmpeg\ffmpeg-8.0.1-essentials_build\bin\ffprobe.exe"


# ============================================================
# DURATION
# ============================================================

def get_media_duration(filepath: str) -> float:
    try:
        if filepath.lower().endswith(".mp3"):
            return MP3(filepath).info.length
        result = subprocess.run(
            [FFPROBE, "-v", "error",
             "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1",
             filepath],
            capture_output=True, text=True, timeout=30,
        )
        if result.returncode == 0:
            raw = result.stdout.strip()
            if raw:
                return float(raw)
    except Exception:
        pass
    return 0.0


# ============================================================
# BACKGROUND
# ============================================================

def create_color_background(duration: float, output_path: str, color: str = "black") -> str:
    cmd = [
        FFMPEG, "-y", "-f", "lavfi",
        "-i", f"color=c={color}:s={VIDEO_WIDTH}x{VIDEO_HEIGHT}:d={duration}:r={VIDEO_FPS}",
        "-c:v", "libx264", "-pix_fmt", "yuv420p",
        "-t", str(duration), output_path,
    ]
    subprocess.run(cmd, capture_output=True, timeout=120)
    return output_path


# ============================================================
# CLIP PREP
# ============================================================

def prepare_clip(clip_path: str, target_duration: float, output_path: str, clip_index: int = 0) -> str:
    """Scale, crop, Ken Burns zoom + fade for 9:16."""
    if clip_index % 2 == 0:
        zoom = f"zoompan=z='min(1.15,1+0.0003*on)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={int(target_duration * VIDEO_FPS)}:s={VIDEO_WIDTH}x{VIDEO_HEIGHT}:fps={VIDEO_FPS}"
    else:
        zoom = f"zoompan=z='max(1.0,1.15-0.0003*on)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={int(target_duration * VIDEO_FPS)}:s={VIDEO_WIDTH}x{VIDEO_HEIGHT}:fps={VIDEO_FPS}"

    fade = f"fade=t=in:st=0:d=0.4,fade=t=out:st={max(0, target_duration - 0.4)}:d=0.4"

    cmd = [
        FFMPEG, "-y", "-i", clip_path,
        "-vf", (
            f"scale={VIDEO_WIDTH}:{VIDEO_HEIGHT}:force_original_aspect_ratio=increase,"
            f"crop={VIDEO_WIDTH}:{VIDEO_HEIGHT},setsar=1,fps={VIDEO_FPS},{fade}"
        ),
        "-t", str(target_duration),
        "-c:v", "libx264", "-preset", "fast", "-pix_fmt", "yuv420p",
        "-an", "-r", str(VIDEO_FPS),
        output_path,
    ]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        if r.returncode == 0:
            return output_path
    except Exception as e:
        log.warning(f"Clip prepare failed: {e}")
    return ""


# ============================================================
# CLIP CONCAT
# ============================================================

def concatenate_clips(clip_paths: List[str], total_duration: float, output_path: str) -> str:
    if not clip_paths:
        log.warning("No clips — using colour background")
        return create_color_background(total_duration, output_path)

    clip_paths = [str(Path(c).resolve()) for c in clip_paths if os.path.exists(c)]
    if not clip_paths:
        return create_color_background(total_duration, output_path)

    log.info(f"Concatenating {len(clip_paths)} clip(s)")
    duration_per_clip = total_duration / len(clip_paths)
    prepared: List[str] = []

    for i, clip in enumerate(clip_paths):
        prep = str(OUTPUT_DIR / f"prep_{i}.mp4")
        r    = prepare_clip(clip, duration_per_clip, prep, clip_index=i)
        if r:
            prepared.append(r)

    if not prepared:
        return create_color_background(total_duration, output_path)

    concat_file = str(OUTPUT_DIR / "concat_list.txt")
    with open(concat_file, "w") as f:
        for c in prepared:
            f.write(f"file '{c}'\n")

    cmd = [
        FFMPEG, "-y", "-f", "concat", "-safe", "0", "-i", concat_file,
        "-c:v", "libx264", "-preset", "fast", "-pix_fmt", "yuv420p",
        "-r", str(VIDEO_FPS), "-t", str(total_duration),
        output_path,
    ]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        if r.returncode == 0:
            return output_path
    except Exception as e:
        log.error(f"Concat failed: {e}")

    return create_color_background(total_duration, output_path)


# ============================================================
# SRT FALLBACK
# ============================================================

def generate_subtitle_file(script: str, duration: float, output_path: str) -> str:
    """SRT fallback — 4 words per chunk, UPPERCASE."""
    words = script.split()
    if not words:
        return ""

    chunks = [
        " ".join(words[i:i + 4]).upper()
        for i in range(0, len(words), 4)
    ]
    tpc    = duration / len(chunks)
    lines  = []
    for i, chunk in enumerate(chunks):
        s = _fmt_srt(i * tpc)
        e = _fmt_srt(min((i + 1) * tpc, duration))
        lines.append(f"{i + 1}\n{s} --> {e}\n{chunk}\n")

    Path(output_path).write_text("\n".join(lines), encoding="utf-8")
    log.info(f"SRT fallback: {len(chunks)} segments")
    return output_path


def _fmt_srt(s: float) -> str:
    h  = int(s // 3600)
    m  = int((s % 3600) // 60)
    ss = int(s % 60)
    ms = int((s % 1) * 1000)
    return f"{h:02d}:{m:02d}:{ss:02d},{ms:03d}"


# ============================================================
# SUBTITLE PATH ESCAPING (Windows-safe for FFmpeg)
# ============================================================

def _escape_ass(path: str) -> str:
    # Always resolve to absolute path first
    p = str(Path(path).resolve())
    p = p.replace("\\", "/")
    # Escape Windows drive colon: D:/ -> D\:/
    p = re.sub(r"^([A-Za-z]):/", lambda m: m.group(1) + "\\:/", p)
    return p


# ============================================================
# MAIN BUILD
# ============================================================

def build_final_video(
    clips: List[str],
    voice_path: str,
    script: str,
    title: str = "",
    output_filename: str = "subs.mp4",
    bg_music_path: str = "",
) -> str:
    """
    Build final 9:16 YouTube Shorts video:
      1. Voice duration
      2. Clip concat with zoom/fade
      3. Voice + background music mix
      4. Moving-spotlight karaoke ASS subtitles
         (Anton Bold, ALL CAPS, one gold word at a time)
      5. Final render
    """
    # output_path = str(OUTPUT_DIR / output_filename)
    main_video_path = str(OUTPUT_DIR / "main_video.mp4")
    output_path = str(OUTPUT_DIR / output_filename)

    # ── 1. Voice duration ────────────────────────────────────
    voice_duration = get_media_duration(voice_path)
    if voice_duration <= 0:
        log.error("Could not read voice duration")
        return ""

    target_duration = min(voice_duration + 1.5, VIDEO_MAX_DURATION)
    log.info(f"Target duration: {target_duration:.1f}s")

    # ── 2. Base video ────────────────────────────────────────
    base_video = str(OUTPUT_DIR / "base_video.mp4")
    if clips:
        concatenate_clips(clips, target_duration, base_video)
    else:
        create_color_background(target_duration, base_video)

    # ── 3. Audio mix ─────────────────────────────────────────
    final_audio = voice_path
    if bg_music_path and os.path.exists(bg_music_path):
        mixed = str(OUTPUT_DIR / "mixed_audio.mp3")
        mix_cmd = [
            FFMPEG, "-y",
            "-i", voice_path, "-i", bg_music_path,
            "-filter_complex",
            f"[1:a]volume={BACKGROUND_MUSIC_VOLUME},"
            f"afade=t=in:st=0:d=1,"
            f"afade=t=out:st={max(0, target_duration - 2)}:d=2[bg];"
            f"[0:a]volume=1.0[voice];"
            f"[voice][bg]amix=inputs=2:duration=first:dropout_transition=2[out]",
            "-map", "[out]", "-c:a", "aac", "-b:a", "192k",
            "-t", str(target_duration), mixed,
        ]
        try:
            r = subprocess.run(mix_cmd, capture_output=True, text=True, timeout=60)
            if r.returncode == 0:
                final_audio = mixed
                log.info("Music mixed with voiceover")
            else:
                log.warning("Music mix failed — voice only")
        except Exception as e:
            log.warning(f"Music mix error: {e}")

    # ── 4. Karaoke ASS subtitles (spotlight style) ───────────
    ass_path = str(OUTPUT_DIR / "subtitles.ass")

    # Build evenly-spaced word timing from script + voice duration
    # (Whisper-accurate timing used when running the standalone pipeline)
    words_list = script.split()
    n = max(len(words_list), 1)
    dpw = voice_duration / n          # seconds per word

    word_dicts = [
        {
            "word":  word,
            "start": round(i * dpw, 3),
            "end":   round((i + 1) * dpw, 3),
        }
        for i, word in enumerate(words_list)
    ]

    try:
        build_ass_from_script(
            script=script,
            voice_duration=voice_duration,
            output_path=ass_path,
            tiktok_mode=True,
            enable_emphasis=True,
            auto_emotion_highlight=True,
        )
        log.info(f"Spotlight karaoke ASS generated: {ass_path}")
    except Exception as e:
        log.warning(f"Karaoke ASS failed: {e} — falling back to SRT->ASS")
        ass_path = ""

    # SRT → ASS fallback
    if not ass_path or not os.path.exists(ass_path):
        srt_path = str(OUTPUT_DIR / "subtitles.srt")
        generate_subtitle_file(script, voice_duration, srt_path)
        try:
            ass_path = convert_srt_to_ass(
                srt_path=srt_path,
                output_path=str(OUTPUT_DIR / "subtitles.ass"),
                karaoke_mode=False,
            )
            log.info(f"SRT→ASS fallback: {ass_path}")
        except Exception as e:
            log.warning(f"SRT→ASS failed: {e}")
            ass_path = ""

    # ── 5. Final render ──────────────────────────────────────
    use_subs = bool(ass_path and os.path.exists(ass_path))

    if use_subs:
        sub_filter = f"subtitles='{_escape_ass(ass_path)}'"
        render_cmd = [
            FFMPEG, "-y",
            "-i", base_video, "-i", final_audio,
            "-filter_complex", f"[0:v]{sub_filter}[v]",
            "-map", "[v]", "-map", "1:a",
            "-c:v", "libx264", "-preset", "medium", "-crf", "20",
            "-c:a", "aac", "-b:a", "192k",
            "-pix_fmt", "yuv420p", "-r", str(VIDEO_FPS),
            "-t", str(target_duration), "-movflags", "+faststart",
            main_video_path,
        ]
    else:
        log.warning("No subtitle file — building without subtitles")
        render_cmd = [
            FFMPEG, "-y",
            "-i", base_video, "-i", final_audio,
            "-map", "0:v", "-map", "1:a",
            "-c:v", "libx264", "-preset", "medium", "-crf", "20",
            "-c:a", "aac", "-b:a", "192k",
            "-pix_fmt", "yuv420p", "-r", str(VIDEO_FPS),
            "-t", str(target_duration), "-movflags", "+faststart",
            output_path,
        ]

    try:
        log.info("Rendering final video…")
        r = subprocess.run(render_cmd, capture_output=True, text=True, timeout=300)

        # If subtitle render failed, retry clean
        if r.returncode != 0 and use_subs:
            log.warning("Subtitle overlay failed — retrying without subtitles")
            r = subprocess.run([
                FFMPEG, "-y",
                "-i", base_video, "-i", final_audio,
                "-map", "0:v", "-map", "1:a",
                "-c:v", "libx264", "-preset", "medium", "-crf", "20",
                "-c:a", "aac", "-b:a", "192k",
                "-pix_fmt", "yuv420p", "-shortest",
                "-movflags", "+faststart", output_path,
            ], capture_output=True, text=True, timeout=300)

        # if r.returncode == 0 and os.path.exists(output_path):
        #     dur = get_media_duration(output_path)
        #     mb  = os.path.getsize(output_path) / (1024 * 1024)
        #     log.info(f"✅ Final video: {output_path} ({dur:.1f}s, {mb:.1f}MB)")
        #     return output_path
        if r.returncode == 0 and os.path.exists(main_video_path):

            niche = get_active_niche()

            log.info("Building intro scene...")
            intro_path = build_intro_scene(
                idea=title or script[:80],
                niche=niche,
            )

            log.info("Building outro scene...")
            outro_path = build_outro_scene(
                niche=niche,
            )

            log.info("Merging intro + main + outro...")

            final_video = merge_intro_main_outro(
                intro_path=intro_path,
                main_path=main_video_path,
                outro_path=outro_path,
                output_path=output_path,
                bg_music_path=bg_music_path,
                bg_music_volume=BACKGROUND_MUSIC_VOLUME,
            )

            dur = get_media_duration(final_video)
            mb = os.path.getsize(final_video) / (1024 * 1024)

            log.info(
                f"✅ Final video with intro/outro: "
                f"{final_video} ({dur:.1f}s, {mb:.1f}MB)"
            )
            return final_video
        else:
            log.error(f"FFmpeg error: {r.stderr[:500]}")

    except Exception as e:
        log.error(f"Video build failed: {e}")

    return ""


# ============================================================
# THUMBNAIL
# ============================================================

def extract_thumbnail(
    video_path: str,
    output_filename: str = "thumbnail.jpg",
    time_sec: float = 3.0,
) -> str:
    output_path = str(OUTPUT_DIR / output_filename)
    cmd = [FFMPEG, "-y", "-i", video_path,
           "-ss", str(time_sec), "-vframes", "1", "-q:v", "2", output_path]
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=30)
        if r.returncode == 0:
            log.info(f"Thumbnail: {output_path}")
            return output_path
    except Exception as e:
        log.warning(f"Thumbnail failed: {e}")
    return ""


# ============================================================
# CLEANUP
# ============================================================

def cleanup_temp_files():
    patterns = [
        "prep_*.mp4", "base_video.mp4", "concat_list.txt",
        "clip_*.mp4", "subtitles.srt", "subtitles.ass", "mixed_audio.mp3",
    ]
    for pat in patterns:
        for f in OUTPUT_DIR.glob(pat):
            try:
                f.unlink()
            except Exception:
                pass


if __name__ == "__main__":
    print("Video Builder loaded.")
    print(f"Output dir : {OUTPUT_DIR}")
    print(f"Resolution : {VIDEO_WIDTH}x{VIDEO_HEIGHT} @ {VIDEO_FPS}fps")
    print("Subtitle   : moving gold spotlight, Anton Bold, ALL CAPS")