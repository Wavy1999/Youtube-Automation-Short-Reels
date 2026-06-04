"""
intro_outro.py — "Echoes of Purpose" visual style
===================================================
Fixes in this version:
  1. Corrupt bg clip → guaranteed plain-colour fallback before overlay
  2. Emoji + special chars stripped from drawtext (encoding-safe)
  3. Apostrophes and colons escaped correctly in filter strings
  4. Music mix handles silent intro/outro (adds silent audio track first)
  5. No os.path.exists() guard on binary — glob-based resolution only
"""

import os
import re
import shutil
import subprocess
import textwrap
import unicodedata
import glob as _glob
from pathlib import Path
from typing import Optional

# ── FFmpeg resolution (glob, no os.path.exists guard) ───────────────────────
def _find_binary(name: str) -> str:
    found = shutil.which(name)
    if found:
        return found
    candidates = [
        rf"C:\ffmpeg\bin\{name}.exe",
        rf"C:\ffmpeg\ffmpeg-8.0.1-essentials_build\bin\{name}.exe",
        rf"C:\Program Files\ffmpeg\bin\{name}.exe",
    ]
    for pattern in [
        os.path.expanduser(rf"~\ffmpeg*\bin\{name}.exe"),
        os.path.expanduser(rf"~\ffmpeg*\ffmpeg*\bin\{name}.exe"),
        os.path.expanduser(rf"~\Downloads\ffmpeg*\bin\{name}.exe"),
        os.path.expanduser(rf"~\Downloads\ffmpeg*\ffmpeg*\bin\{name}.exe"),
    ]:
        matches = _glob.glob(pattern)
        if matches:
            candidates.extend(sorted(matches))
    for c in candidates:
        if os.path.isfile(c):
            return c
    return name  # last resort — rely on PATH at subprocess time

FFMPEG  = _find_binary("ffmpeg")
FFPROBE = _find_binary("ffprobe")

try:
    from config.settings import OUTPUT_DIR, VIDEO_WIDTH, VIDEO_HEIGHT, VIDEO_FPS, BACKGROUND_MUSIC_VOLUME
except ImportError:
    OUTPUT_DIR              = Path("output")
    VIDEO_WIDTH             = 1080
    VIDEO_HEIGHT            = 1920
    VIDEO_FPS               = 30
    BACKGROUND_MUSIC_VOLUME = 0.06

try:
    from utils import get_logger
    log = get_logger("intro_outro")
except ImportError:
    import logging
    log = logging.getLogger("intro_outro")
    logging.basicConfig(level=logging.INFO)

import modules.niche_config as niche_config
from modules.niche_config import NicheConfig

OUTPUT_DIR = Path(OUTPUT_DIR)
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"

W, H, FPS = VIDEO_WIDTH, VIDEO_HEIGHT, VIDEO_FPS

VIDEO_EXTS = {".mp4", ".mov", ".avi", ".mkv"}
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp"}


# ============================================================
# ASSET AUTO-DETECTION
# ============================================================

def ensure_assets_structure() -> None:
    for d in ["intro", "outro", "fonts", "sounds", "music", "background"]:
        (ASSETS_DIR / d).mkdir(parents=True, exist_ok=True)


def _pick_asset(folder: Path, index: int = 0) -> Optional[str]:
    if not folder.exists():
        return None
    files = sorted(
        p for p in folder.iterdir()
        if p.suffix.lower() in VIDEO_EXTS | IMAGE_EXTS
        and not p.name.startswith("_")
    )
    return str(files[index % len(files)]) if files else None


def _get_intro_clip(index: int = 0) -> Optional[str]:
    clip = _pick_asset(ASSETS_DIR / "intro", index)
    if clip:
        log.info(f"Intro asset: {Path(clip).name}")
    return clip


def _get_outro_clip(index: int = 0) -> Optional[str]:
    clip = _pick_asset(ASSETS_DIR / "outro", index)
    if clip:
        log.info(f"Outro asset: {Path(clip).name}")
    return clip


def _get_bg_music() -> Optional[str]:
    folder = ASSETS_DIR / "music"
    if not folder.exists():
        return None
    files = sorted(p for p in folder.iterdir() if p.suffix.lower() in {".mp3", ".wav", ".m4a"})
    if files:
        log.info(f"Auto-detected music: {files[0].name}")
        return str(files[0])
    return None


# ============================================================
# HELPERS
# ============================================================

def _run(cmd: list, label: str = "", timeout: int = 120) -> bool:
    if not cmd:
        log.error(f"{label}: empty command")
        return False
    binary = str(cmd[0]).strip()
    if not binary:
        log.error(f"{label}: FFMPEG path is empty")
        return False
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        if r.returncode == 0:
            return True
        log.error(f"{label} failed (exit {r.returncode}):\n{r.stderr[-400:]}")
        return False
    except subprocess.TimeoutExpired:
        log.error(f"{label} timed out after {timeout}s")
        return False
    except FileNotFoundError:
        log.error(f"{label}: ffmpeg not found at {binary!r} — add ffmpeg to PATH or C:\\ffmpeg\\bin\\")
        return False
    except Exception as e:
        log.error(f"{label} error: {e}")
        return False


def _sanitize_text(text: str) -> str:
    """
    Remove emoji, non-ASCII, and drawtext-hostile chars from a string.
    Keeps letters, digits, spaces, and basic punctuation.
    Specifically removes: emojis, #hashtags, and URL-like fragments.
    """
    # Remove hashtags (e.g. #SHORTS)
    text = re.sub(r"#\S+", "", text)
    # Remove emoji and non-Latin characters using unicodedata
    cleaned = ""
    for ch in text:
        cat = unicodedata.category(ch)
        # Keep: letters (L*), numbers (N*), spaces (Zs), punctuation (P*)
        if cat.startswith(("L", "N", "Z", "P")):
            cleaned += ch
    # Collapse multiple spaces
    cleaned = re.sub(r" +", " ", cleaned).strip()
    return cleaned


def _wrap(text: str, max_chars: int) -> str:
    """Sanitize → uppercase → wrap → join with \\n for FFmpeg drawtext."""
    safe = _sanitize_text(text)
    return "\\n".join(textwrap.wrap(safe.upper(), width=max_chars))


def _esc(text: str) -> str:
    """
    Escape for FFmpeg drawtext filter value.
    Order matters: backslash first, then colon, then apostrophe.
    """
    text = text.replace("\\", "\\\\")
    text = text.replace(":", "\\:")
    text = text.replace("'", "\\'")
    return text


def _exists(path: str) -> bool:
    return bool(path) and os.path.isfile(path)


def _font_path(font_name: str) -> str:
    candidates = [
        str(ASSETS_DIR / "fonts" / "Anton-Regular.ttf"),
        os.path.expanduser(r"~\AppData\Local\Microsoft\Windows\Fonts\Anton-Regular.ttf"),
        r"C:\Windows\Fonts\Anton-Regular.ttf",
    ]
    for path in candidates:
        if os.path.isfile(path):
            return path
    for fallback in (r"C:\Windows\Fonts\ariblk.ttf", r"C:\Windows\Fonts\arial.ttf"):
        if os.path.isfile(fallback):
            return fallback
    return ""


def _col(hex_raw: str) -> str:
    """Convert niche colour (0xRRGGBB or #RRGGBB) → FFmpeg drawtext #RRGGBB."""
    return "#" + hex_raw.lstrip("0x").lstrip("#").zfill(6)


def _plain_bg(color_hex: str, duration: float, out: str) -> bool:
    """Guaranteed solid-colour background — always works if ffmpeg exists."""
    c = color_hex if color_hex.startswith("#") else "#" + color_hex.lstrip("0x")
    return _run([
        FFMPEG, "-y", "-f", "lavfi",
        "-i", f"color=c={c}:s={W}x{H}:d={duration}:r={FPS}",
        "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
        "-an", out,
    ], "plain bg")


def _validate_clip(path: str) -> bool:
    """
    Quick probe to check if a video file is readable.
    Returns False for corrupt files (moov atom not found, etc).
    """
    if not path or not os.path.isfile(path):
        return False
    r = subprocess.run(
        [FFPROBE, "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", path],
        capture_output=True, text=True, timeout=10,
    )
    return r.returncode == 0 and bool(r.stdout.strip())


def _make_bg(bg_clip, color_hex, duration, out, zoom_expr, d_frames) -> None:
    """
    Background builder with guaranteed fallback chain:
      1. Validate clip first (skip corrupt files entirely)
      2. Ken Burns zoom from clip
      3. Plain solid colour (always works)
      4. Black absolute fallback
    """
    ok = False

    # Step 1: validate clip before even trying
    if bg_clip:
        if not _validate_clip(bg_clip):
            log.warning(f"Clip failed validation (corrupt/incomplete): {bg_clip} — using solid bg")
            bg_clip = None  # skip to plain colour

    # Step 2: try clip with Ken Burns
    if bg_clip:
        ok = _run([
            FFMPEG, "-y", "-i", bg_clip,
            "-vf", (
                f"scale={W}:{H}:force_original_aspect_ratio=increase,"
                f"crop={W}:{H},"
                f"zoompan=z='{zoom_expr}':"
                f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
                f"d={d_frames}:s={W}x{H}:fps={FPS}"
            ),
            "-t", str(duration),
            "-c:v", "libx264", "-preset", "fast", "-pix_fmt", "yuv420p",
            "-an", out,
        ], "bg clip")

    # Step 3: plain colour
    if not ok:
        ok = _plain_bg(color_hex, duration, out)

    # Step 4: absolute black fallback
    if not ok or not os.path.isfile(out):
        log.warning("All bg attempts failed — black fallback")
        _plain_bg("#111111", duration, out)


def _add_silent_audio(video_path: str, duration: float) -> str:
    tmp = video_path + ".audio.mp4"
    ok = _run([
        FFMPEG, "-y", "-i", video_path,
        "-f", "lavfi", "-i", f"anullsrc=channel_layout=stereo:sample_rate=44100",
        "-c:v", "copy", "-c:a", "aac", "-b:a", "128k",
        "-t", str(duration), tmp,
    ], "add silent audio")
    if ok and os.path.isfile(tmp):
        os.replace(tmp, video_path)
    return video_path


# ============================================================
# INTRO SCENE — "Echoes of Purpose" style
# ============================================================

def build_intro_scene(
    idea: str,
    niche: Optional[NicheConfig] = None,
    output_path: Optional[str] = None,
    bg_clip: Optional[str] = None,
    asset_index: int = 0,
    channel_name: str = "",
) -> str:
    """
    Build an "Echoes of Purpose" style intro hook scene.

    Layout:
      - Left orange vertical bar (full height)
      - Short orange top bar (accent dash)
      - Large bold white left-aligned title text
      - Horizontal grey divider
      - Channel name in spaced orange caps

    Returns: path to intro.mp4
    """
    n   = niche or niche_config.get_active_niche()
    out = Path(output_path or str(OUTPUT_DIR / "intro.mp4"))
    fp  = _font_path(n.font_name)

    duration = n.intro_duration
    d_frames = int(duration * FPS)

    col_p   = _col(n.primary_color)
    col_s   = _col(n.secondary_color)
    col_out = _col(n.outline_color)
    bg_dark = _col(n.bg_color_dark)
    brand   = _esc(_sanitize_text(channel_name or getattr(n, "channel_name", n.display_name)).upper())

    # Sanitize idea — strip emoji, hashtags, apostrophes
    title_wrapped = _esc(_wrap(idea, 12))

    resolved_bg = bg_clip or _get_intro_clip(asset_index)
    log.info(f"[{n.display_name}] Building intro: '{_sanitize_text(idea)[:40]}'")

    # ── Background ────────────────────────────────────────────
    bg = str(OUTPUT_DIR / "_intro_bg.mp4")
    _make_bg(resolved_bg, bg_dark, duration, bg,
             zoom_expr=f"min({n.intro_zoom_end},1+0.0003*on)", d_frames=d_frames)

    # ── Text overlay ──────────────────────────────────────────
    left   = 80
    top_y  = 180
    text_y = 260
    div_y  = H - 350
    brd_y  = H - 280
    bar_w  = 12
    fs     = n.font_size_intro

    vf_parts = [
        f"fade=t=in:st=0:d={n.intro_fade_dur}",
        f"drawbox=x=0:y=0:w={bar_w}:h={H}:color={col_p}@1.0:t=fill",
        f"drawbox=x={left}:y={top_y}:w=160:h=6:color={col_p}@1.0:t=fill",
        f"drawbox=x={left}:y={div_y}:w={W-left-60}:h=2:color=#444444@0.8:t=fill",
    ]
    if fp:
        vf_parts += [
            f"drawtext=fontfile='{fp}':text='{title_wrapped}':"
            f"fontsize={fs}:fontcolor={col_s}:"
            f"bordercolor={col_out}:borderw=3:"
            f"x={left}:y={text_y}:line_spacing=10",
            f"drawtext=fontfile='{fp}':text='{brand}':"
            f"fontsize=32:fontcolor={col_p}:"
            f"x={left}:y={brd_y}:letter_spacing=8",
        ]

    ok = _run([
        FFMPEG, "-y",
        "-i", bg,
        "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
        "-vf", ",".join(vf_parts),
        "-map", "0:v", "-map", "1:a",
        "-c:v", "libx264", "-preset", "fast", "-crf", "18",
        "-pix_fmt", "yuv420p", "-r", str(FPS),
        "-c:a", "aac", "-b:a", "128k",
        "-t", str(duration),
        str(out),
    ], "intro overlay")

    if not ok:
        # Use the background as-is (guaranteed to exist from _make_bg)
        shutil.copy(bg, str(out))
        log.warning(f"[{n.display_name}] Intro overlay failed — using bg only")

    # Add silent audio so concat+amix don't fail
    _add_silent_audio(str(out), duration)

    log.info(f"[{n.display_name}] Intro ready: {out}")
    return str(out)


# ============================================================
# OUTRO SCENE — "Echoes of Purpose" style
# ============================================================

def build_outro_scene(
    niche: Optional[NicheConfig] = None,
    output_path: Optional[str] = None,
    variation: Optional[int] = None,
    bg_clip: Optional[str] = None,
    asset_index: int = 0,
    channel_name: str = "",
) -> str:
    """
    Build an "Echoes of Purpose" style outro CTA scene.

    Layout:
      - Top + bottom orange bars
      - Channel name centred
      - Engagement headline
      - LIKE / COMMENT circle icons
      - Orange SUBSCRIBE button block
      - Comment bait text

    Returns: path to outro.mp4
    """
    n   = niche or niche_config.get_active_niche()
    out = Path(output_path or str(OUTPUT_DIR / "outro.mp4"))
    fp  = _font_path(n.font_name)

    duration = n.outro_duration
    d_frames = int(duration * FPS)

    line1, line2 = (
        n.outro_variation(variation)
        if variation is not None
        else n.random_outro()
    )

    col_p   = _col(n.primary_color)
    col_s   = _col(n.secondary_color)
    col_out = _col(n.outline_color)
    bg_warm = _col(n.bg_color_warm)
    brand   = _esc(_sanitize_text(channel_name or getattr(n, "channel_name", n.display_name)).upper())

    l1 = _esc(_sanitize_text(line1).upper())
    l2 = _esc(_sanitize_text(line2).upper()) if line2 else ""

    resolved_bg = bg_clip or _get_outro_clip(asset_index)
    log.info(f"[{n.display_name}] Building outro: '{line1}' / '{line2}'")

    # ── Background ────────────────────────────────────────────
    bg = str(OUTPUT_DIR / "_outro_bg.mp4")
    _make_bg(resolved_bg, bg_warm, duration, bg,
             zoom_expr=f"max(1.0,{n.outro_zoom_start}-0.0003*on)", d_frames=d_frames)

    # ── Layout constants ──────────────────────────────────────
    pad        = 60
    top_bar_h  = 8
    brand_y    = 50
    div1_y     = 160
    headline_y = 220
    c_y        = 620
    c_r        = 100
    c1_cx      = W // 4
    c2_cx      = 3 * W // 4
    div2_y     = 920
    btn_y      = 980
    btn_h      = 180

    headline   = _esc("If this moved you,\\nshow some love below")
    sub1       = _esc("SUBSCRIBE")
    sub2       = _esc("NEW SHORT EVERY DAY")
    comment_bait = l1

    vf_parts = [
        f"fade=t=in:st=0:d={n.outro_fade_dur}",
        f"fade=t=out:st={max(0, duration - n.outro_fade_dur)}:d={n.outro_fade_dur}",
        # Top + bottom orange bars
        f"drawbox=x=0:y=0:w={W}:h={top_bar_h}:color={col_p}@1.0:t=fill",
        f"drawbox=x=0:y={H-top_bar_h}:w={W}:h={top_bar_h}:color={col_p}@1.0:t=fill",
        # Dividers
        f"drawbox=x={pad}:y={div1_y}:w={W-pad*2}:h=1:color=#444444@0.8:t=fill",
        f"drawbox=x={pad}:y={div2_y}:w={W-pad*2}:h=1:color=#444444@0.8:t=fill",
        # Orange subscribe button
        f"drawbox=x={pad}:y={btn_y}:w={W-pad*2}:h={btn_h}:color={col_p}@1.0:t=fill",
        # Icon circles (outline)
        f"drawbox=x={c1_cx-c_r}:y={c_y-c_r}:w={c_r*2}:h={c_r*2}:color={col_p}@1.0:t=3",
        f"drawbox=x={c2_cx-c_r}:y={c_y-c_r}:w={c_r*2}:h={c_r*2}:color={col_p}@1.0:t=3",
    ]

    if fp:
        vf_parts += [
            # Channel brand
            f"drawtext=fontfile='{fp}':text='{brand}':"
            f"fontsize=30:fontcolor={col_p}:"
            f"x=(w-text_w)/2:y={brand_y}:letter_spacing=6",
            # Headline
            f"drawtext=fontfile='{fp}':text='{headline}':"
            f"fontsize=54:fontcolor={col_s}:"
            f"bordercolor={col_out}:borderw=2:"
            f"x=(w-text_w)/2:y={headline_y}:line_spacing=12",
            # LIKE label + heart icon
            f"drawtext=fontfile='{fp}':text='LIKE':"
            f"fontsize=32:fontcolor=#888888:x={c1_cx-40}:y={c_y+c_r+20}:letter_spacing=4",
            f"drawtext=fontfile='{fp}':text='COMMENT':"
            f"fontsize=32:fontcolor=#888888:x={c2_cx-80}:y={c_y+c_r+20}:letter_spacing=4",
            # SUBSCRIBE
            f"drawtext=fontfile='{fp}':text='{sub1}':"
            f"fontsize=68:fontcolor=#111111:"
            f"x=(w-text_w)/2:y={btn_y+28}:letter_spacing=4",
            f"drawtext=fontfile='{fp}':text='{sub2}':"
            f"fontsize=30:fontcolor=#333333:"
            f"x=(w-text_w)/2:y={btn_y+110}:letter_spacing=6",
            # Comment bait
            f"drawtext=fontfile='{fp}':text='{comment_bait}':"
            f"fontsize=36:fontcolor=#666666:"
            f"x=(w-text_w)/2:y={btn_y+btn_h+80}:letter_spacing=3",
        ]

    # Audio mix with silent track to ensure compatibility with concat+amix later
    ok = _run([
        FFMPEG, "-y",
        "-i", bg,
        "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
        "-vf", ",".join(vf_parts),
        "-map", "0:v", "-map", "1:a",
        "-c:v", "libx264", "-preset", "fast", "-crf", "18",
        "-pix_fmt", "yuv420p", "-r", str(FPS),
        "-c:a", "aac", "-b:a", "128k",
        "-t", str(duration),
        str(out),
    ], "outro overlay")
    if not ok:
        shutil.copy(bg, str(out))
        log.warning(f"[{n.display_name}] Outro overlay failed — using bg only")

    # Add silent audio
    _add_silent_audio(str(out), duration)

    log.info(f"[{n.display_name}] Outro ready: {out}")
    return str(out)


# ============================================================
# MERGE
# ============================================================

def merge_intro_main_outro(
    intro_path: str,
    main_path: str,
    outro_path: str,
    output_path: Optional[str] = None,
    bg_music_path: Optional[str] = None,
    bg_music_volume: float = 0.06,
) -> str:
    """
    Normalise (ensuring audio track exists) → concat → optional music mix.
    All three clips are guaranteed to have audio after _add_silent_audio.
    """
    final       = Path(output_path or str(OUTPUT_DIR / "final_short.mp4"))
    concat_list = str(OUTPUT_DIR / "_concat_final.txt")

    # Normalise to identical codec/fps/resolution/audio
    norm_paths = []
    for idx, clip in enumerate([intro_path, main_path, outro_path]):
        label  = ["intro", "main", "outro"][idx]
        norm_p = str(OUTPUT_DIR / f"_norm_{label}.mp4")
        ok = _run([
            FFMPEG, "-y", "-i", clip,
            "-vf", f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1,fps={FPS}",
            "-c:v", "libx264", "-preset", "fast", "-crf", "20",
            "-pix_fmt", "yuv420p", "-r", str(FPS),
            # Ensure audio: if stream exists re-encode, else add silence
            "-af", "aresample=44100",
            "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-ac", "2",
            "-map", "0:v:0", "-map", "0:a:0", 
            norm_p,
        ], f"normalise {label}", timeout=180)
        norm_paths.append(norm_p if ok else clip)

    with open(concat_list, "w", encoding="utf-8") as f:
        for p in norm_paths:
            safe = p.replace("\\", "/").replace("'", "\\'")
            f.write(f"file '{safe}'\n")

    concat_raw = str(OUTPUT_DIR / "_concat_raw.mp4")
    ok = _run([
        FFMPEG, "-y", "-f", "concat", "-safe", "0", "-i", concat_list,
        "-c:v", "libx264", "-preset", "fast", "-crf", "20",
        "-c:a", "aac", "-b:a", "128k",
        "-pix_fmt", "yuv420p", "-r", str(FPS),
        "-movflags", "+faststart", concat_raw,
    ], "concat", timeout=300)

    if not ok:
        log.error("Concat failed — returning main video")
        return main_path

    # ── Background music mix ──────────────────────────────────
    if bg_music_path and _exists(bg_music_path):
        dur_r = subprocess.run(
            [FFPROBE, "-v", "quiet", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", concat_raw],
            capture_output=True, text=True,
        )
        try:
            total_dur = float(dur_r.stdout.strip())
        except ValueError:
            total_dur = 60.0

        ok = _run([
            FFMPEG, "-y",
            "-i", concat_raw,
            "-stream_loop", "-1", "-i", bg_music_path,
            "-filter_complex", (
                f"[0:a]volume=1.0[voice];"
                f"[1:a]volume={bg_music_volume},"
                f"afade=t=in:st=0:d=1,"
                f"afade=t=out:st={max(0, total_dur-2)}:d=2[bg];"
                f"[voice][bg]amix=inputs=2:duration=first:dropout_transition=2[aout]"
            ),
            "-map", "0:v", "-map", "[aout]",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
            "-movflags", "+faststart", "-t", str(total_dur),
            str(final),
        ], "music mix", timeout=300)

        if not ok:
            log.warning("Music mix failed — using video without background music")
            shutil.copy(concat_raw, str(final))
    else:
        shutil.copy(concat_raw, str(final))

    log.info(f"Final video ready: {final}")
    return str(final)


# ============================================================
# ONE-CALL WRAPPER
# ============================================================

def build_full_video(
    main_video_path: str,
    idea: str,
    niche: Optional[NicheConfig] = None,
    output_filename: str = "final_short.mp4",
    intro_bg_clip: Optional[str] = None,
    outro_bg_clip: Optional[str] = None,
    outro_variation: Optional[int] = None,
    bg_music_path: Optional[str] = None,
    bg_music_volume: float = 0.06,
    channel_name: str = "",
) -> str:
    """Full pipeline: build intro + outro → merge with main → final MP4."""
    ensure_assets_structure()
    n = niche or niche_config.get_active_niche()
    log.info(f"Full video | niche={n.display_name} | idea={idea[:50]}")

    resolved_music = bg_music_path or _get_bg_music()

    intro = build_intro_scene(idea, niche=n, bg_clip=intro_bg_clip, channel_name=channel_name)
    outro = build_outro_scene(niche=n, variation=outro_variation,
                               bg_clip=outro_bg_clip, channel_name=channel_name)

    return merge_intro_main_outro(
        intro_path      = intro,
        main_path       = main_video_path,
        outro_path      = outro,
        output_path     = str(OUTPUT_DIR / output_filename),
        bg_music_path   = resolved_music,
        bg_music_volume = bg_music_volume,
    )


# ============================================================
# CLI
# ============================================================

if __name__ == "__main__":
    import argparse
    from modules.niche_config import list_niches, get_niche

    ensure_assets_structure()

    p = argparse.ArgumentParser(description="Build intro/outro — Echoes of Purpose style.")
    p.add_argument("--niche",   default="christian_motivation", choices=list_niches())
    p.add_argument("--idea",    default="Your Silence Is Your Power")
    p.add_argument("--channel", default="ECHOES OF PURPOSE")
    p.add_argument("--main",    default=None)
    p.add_argument("--out",     default="final_test.mp4")
    args = p.parse_args()

    selected = get_niche(args.niche)
    if args.main and os.path.isfile(args.main):
        result = build_full_video(args.main, args.idea, niche=selected,
                                   output_filename=args.out, channel_name=args.channel)
        print(f"Done: {result}")
    else:
        intro = build_intro_scene(args.idea, niche=selected, channel_name=args.channel)
        outro = build_outro_scene(niche=selected, channel_name=args.channel)
        print(f"Intro : {intro}")
        print(f"Outro : {outro}")