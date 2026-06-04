"""
TikTok-Style Karaoke Subtitle Pipeline  —  Christian Spotlight Edition
=======================================================================
Subtitle style matches christian_spotlight_karaoke.html:
  - 2-3 words shown per line (not the whole sentence)
  - ALL CAPS, Anton/Arial Bold font
  - White text with thick black outline + drop shadow
  - Active word = GOLD (#FFD700) + scale 110%
  - NO background box — clean floating text like top faith Shorts
  - Bottom-center positioning

Install:
    pip install faster-whisper

FFmpeg must be on PATH.

Usage:
    python modules/tiktok_karaoke.py input.mp4
    python modules/tiktok_karaoke.py input.mp4 --tiktok-mode --emphasis --emotion
"""

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path


# ============================================================
# DEPENDENCY CHECK
# ============================================================

def check_dependencies(exit_on_fail=True):
    missing = []
    try:
        subprocess.run(["ffmpeg", "-version"], capture_output=True, check=True)
    except (FileNotFoundError, subprocess.CalledProcessError):
        missing.append("ffmpeg  ->  https://ffmpeg.org or: choco install ffmpeg")
    try:
        import faster_whisper  # noqa
    except ImportError:
        missing.append("faster-whisper  ->  pip install faster-whisper")
    if missing:
        print("Missing dependencies:")
        for m in missing:
            print(f"   - {m}")
        if exit_on_fail:
            sys.exit(1)
    else:
        print("All dependencies found.")
    return missing


# ============================================================
# WORD SETS
# ============================================================

EMPHASIS_WORDS = {
    "never", "always", "every", "only", "just", "now", "stop", "wait",
    "listen", "remember", "important", "secret", "truth", "fact",
    "actually", "literally", "insane", "crazy", "shocking", "nobody",
    "everyone", "million", "billion", "first", "last", "biggest",
    "worst", "best", "most", "least", "free", "new", "god", "jesus",
    "faith", "prayer", "breakthrough", "purpose", "chosen", "amen",
}

EMOTION_WORDS = {
    "love", "hate", "fear", "angry", "happy", "sad", "excited",
    "amazing", "terrible", "horrible", "beautiful", "perfect", "awful",
    "incredible", "unbelievable", "impossible", "legendary", "epic",
    "devastating", "brilliant", "genius", "disaster", "miracle",
    "blessed", "glory", "grace", "mercy", "hope", "peace", "joy",
}

_SENTENCE_END = re.compile(r"[.!?]+$")


# ============================================================
# STEP 1: EXTRACT AUDIO
# ============================================================

def extract_audio(video_path, output_path):
    print(f"\n[1/4] Extracting audio from '{Path(video_path).name}'...")
    cmd = [
        "ffmpeg", "-y", "-i", video_path,
        "-vn", "-acodec", "pcm_s16le",
        "-ar", "16000", "-ac", "1",
        output_path,
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"Audio extraction failed:\n{result.stderr}")
    print(f"   Audio saved: {output_path}")
    return output_path


# ============================================================
# STEP 2: WHISPER TRANSCRIPTION
# ============================================================

def transcribe_with_whisper(audio_path, model_size="base", language=None):
    print(f"\n[2/4] Transcribing with Whisper (model={model_size})...")
    from faster_whisper import WhisperModel

    model = WhisperModel(model_size, device="cpu", compute_type="int8")
    segments, info = model.transcribe(
        audio_path,
        language=language,
        word_timestamps=True,
        vad_filter=True,
        vad_parameters={"min_silence_duration_ms": 300},
    )
    print(f"   Language: {info.language} (prob={info.language_probability:.2f})")

    words = []
    seg_count = 0
    for segment in segments:
        seg_count += 1
        if seg_count % 10 == 0:
            print(f"   ... {seg_count} segments, {len(words)} words so far")
        if segment.words is None:
            seg_words = segment.text.strip().split()
            if not seg_words:
                continue
            dur = (segment.end - segment.start) / len(seg_words)
            for i, w in enumerate(seg_words):
                words.append({
                    "word":  w,
                    "start": round(segment.start + i * dur, 3),
                    "end":   round(segment.start + (i + 1) * dur, 3),
                })
        else:
            for w in segment.words:
                words.append({
                    "word":  w.word.strip(),
                    "start": round(w.start, 3),
                    "end":   round(w.end, 3),
                })

    print(f"   Transcribed {len(words)} words across {seg_count} segment(s).")
    return words


# ============================================================
# STEP 3: SPOTLIGHT ASS BUILDER
# ============================================================

def seconds_to_ass_ts(t):
    """Float seconds -> ASS timestamp H:MM:SS.cc"""
    t = max(0.0, t)
    total_cs = int(round(t * 100))
    cs = total_cs % 100
    total_s = total_cs // 100
    s = total_s % 60
    m = (total_s // 60) % 60
    h = total_s // 3600
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def group_words_into_lines(words, max_words_per_line=3, max_gap_seconds=0.8):
    """
    Group words into SHORT lines — 2-3 words max.
    This is the key to the "pop-up word" faith Shorts style.
    Each group shows briefly then is replaced by the next group.
    Splits on: sentence punctuation, silence gap, or max word count.
    """
    if not words:
        return []

    lines = []
    current = [words[0]]

    for word in words[1:]:
        prev = current[-1]
        gap = word["start"] - prev["end"]
        ends_sent = bool(_SENTENCE_END.search(prev["word"].strip()))

        if len(current) >= max_words_per_line or gap > max_gap_seconds or ends_sent:
            lines.append(current)
            current = [word]
        else:
            current.append(word)

    if current:
        lines.append(current)

    return lines


def _build_spotlight_line(line_words, font_size, enable_emphasis, auto_emotion_highlight):
    """
    Build ASS spotlight karaoke text for one line.

    Style: Matches christian_spotlight_karaoke.html
      - ALL words in line shown at once (white, uppercase)
      - Active word = GOLD (#FFD700) + 110% scale
      - Instant snap (\\k hard-cut, not \\kf fill sweep)
      - After duration: word resets to white via {\\r}

    ASS colour BGR order:
      #FFD700 gold  = &H0000D7FF
      #FFFFFF white = &H00FFFFFF
    """
    parts = []
    for w in line_words:
        raw = w["word"]
        clean = re.sub(r"[^\w']", "", raw).lower()
        dur_cs = max(1, int(round((w["end"] - w["start"]) * 100)))
        display = raw.upper()

        is_emotion  = auto_emotion_highlight and clean in EMOTION_WORDS
        is_emphasis = enable_emphasis and clean in EMPHASIS_WORDS

        # if is_emotion:
        #     # Brighter gold + extra scale for emotion/faith words (GOD, BLESSED, etc.)
        #     # gold = "{\\1c&H0000D7FF&\\fscx125\\fscy125}"
        #     gold = "{\\fscx125\\fscy125}"
        # elif is_emphasis:
        #     # gold = "{\\1c&H0000D7FF&\\b1\\fscx118\\fscy118}"
        #     gold = "{\\b1\\fscx118\\fscy118}"
        # else:
        #     # Standard spotlight — white-to-gold snap matching .gold { transform: scale(1.1) }
        #     # gold = "{\\1c&H0000D7FF&\\fscx110\\fscy110}"
        #     gold = "{\\fscx110\\fscy110}"

        if is_emotion:
            parts.append(
                f"{{\\k{dur_cs}\\fscx125\\fscy125}}{display} "
            )

        elif is_emphasis:
            parts.append(
                f"{{\\k{dur_cs}\\b1\\fscx118\\fscy118}}{display} "
            )

        else:
            parts.append(
                f"{{\\k{dur_cs}\\fscx110\\fscy110}}{display} "
            )

        # reset = "{\\r}"
        # parts.append(f"{gold}{{\\k{dur_cs}}}{display}{reset} ")
        # parts.append(f"{gold}{{\\k{dur_cs}}}{display} ")

    return "".join(parts).rstrip()


def build_ass_subtitles(
    words,
    output_path,
    tiktok_mode=False,
    enable_emphasis=True,
    auto_emotion_highlight=True,
    font_size=60,
    max_words_per_line=3,
):
    """
    Build .ass subtitle file — Christian Spotlight Style.

    Visual style:
      Font        : Arial Bold (system font, closest to Anton)
      Text        : ALL CAPS, white, thick black outline
      Active word : Gold (#FFD700) + scale 110%
      Background  : NONE — clean floating text (no box)
      Outline     : Thick black (3.5px) — matches HTML -webkit-text-stroke
      Shadow      : Strong drop shadow — matches HTML text-shadow
      Position    : Bottom-center, higher margin for faith content
      Lines       : 2-3 words max — pop-up style, not full sentence

    ASS style notes:
      BorderStyle=1 = outline only (NO background box)
      Outline=3.5   = thick black stroke (matches 2.5px -webkit-text-stroke)
      Shadow=2      = drop shadow
      Bold=1        = bold weight
      Spacing=0.5   = slight letter spacing (matches letter-spacing:.4px)
    """
    print(f"\n[3/4] Building Christian spotlight ASS subtitle file...")

    if tiktok_mode:
        font_size = 62
        max_words_per_line = 3

    # Higher margin for faith content — subtitle sits in lower third
    # but not too low (avoid YouTube UI overlap)
    margin_v = 120 if tiktok_mode else 100

    ass_header = (
        "[Script Info]\n"
        "ScriptType: v4.00+\n"
        "PlayResX: 1080\n"
        "PlayResY: 1920\n"
        "ScaledBorderAndShadow: yes\n"
        "YCbCr Matrix: TV.709\n"
        "Collisions: Normal\n"
        "WrapStyle: 0\n"
        "\n"
        "[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, "
        "BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, "
        "BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
        # Style breakdown:
        # PrimaryColour   = &H00FFFFFF  white  (resting words)
        # SecondaryColour = &H0000D7FF  gold   (referenced by inline \\1c override)
        # OutlineColour   = &H00000000  black  (thick outline — no box, just stroke)
        # BackColour      = &H00000000  black  (unused — BorderStyle=1 has no box)
        # Bold=1, BorderStyle=1 (outline only, NO background box)
        # Outline=3.5, Shadow=2 for strong readability
        # Alignment=2 = bottom-center
        f"Style: Default,Arial,{font_size},"
        "&H00FFFFFF,"    # Primary = WHITE
        "&H0000D7FF,"    # Secondary = GOLD
        "&H00000000,"    # OutlineColour = black
        "&H00000000,"    # BackColour = unused
        "1,0,0,0,"       # Bold=1
        "100,100,"       # ScaleX, ScaleY
        "0.5,0,"         # Spacing, Angle
        "1,"             # BorderStyle=1 = outline only (NO BOX)
        "3.5,"           # Outline thickness
        "2,"             # Shadow depth
        "2,"             # Alignment = bottom-center
        f"40,40,{margin_v},1\n"
        "\n"
        "[Events]\n"
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    )

    lines = group_words_into_lines(words, max_words_per_line=max_words_per_line)
    dialogue_entries = []

    for line_words in lines:
        if not line_words:
            continue

        line_start = line_words[0]["start"]
        line_end   = line_words[-1]["end"]

        karaoke_text = _build_spotlight_line(
            line_words, font_size, enable_emphasis, auto_emotion_highlight
        )

        start_ts = seconds_to_ass_ts(line_start)
        end_ts   = seconds_to_ass_ts(line_end + 0.05)

        dialogue_entries.append(
            f"Dialogue: 0,{start_ts},{end_ts},Default,,0,0,0,,{karaoke_text}"
        )

    ass_content = ass_header + "\n".join(dialogue_entries) + "\n"

    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(ass_content)

    print(f"   ASS file saved: {output_path} ({len(dialogue_entries)} lines)")
    return output_path


# ============================================================
# STEP 4: RENDER VIDEO
# ============================================================

def _escape_ass_path(path):
    p = path.replace("\\", "/")
    p = re.sub(r"^([A-Za-z]):/", lambda m: m.group(1) + "\\:/", p)
    return p


def render_video(input_video, ass_path, output_path, tiktok_mode=False):
    print(f"\n[4/4] Rendering final video...")
    ass_esc = _escape_ass_path(ass_path)

    if tiktok_mode:
        vf = (
            "scale=1080:1920:force_original_aspect_ratio=increase,"
            "crop=1080:1920,"
            f"subtitles='{ass_esc}'"
        )
    else:
        vf = f"subtitles='{ass_esc}'"

    base_cmd = [
        "ffmpeg", "-y", "-i", input_video,
        "-c:v", "libx264", "-preset", "fast", "-crf", "18",
        "-c:a", "aac", "-b:a", "192k",
        "-movflags", "+faststart", "-pix_fmt", "yuv420p",
    ]

    result = subprocess.run(
        base_cmd + ["-vf", vf, output_path],
        capture_output=True, text=True,
    )

    if result.returncode != 0:
        print(f"   Subtitle burn-in failed - retrying without subtitles...")
        print(f"   FFmpeg error: {result.stderr[-400:]}")
        result = subprocess.run(base_cmd + [output_path], capture_output=True, text=True)
        if result.returncode != 0:
            raise RuntimeError(f"FFmpeg render failed:\n{result.stderr[-1000:]}")
        print("   Video rendered WITHOUT subtitles.")
    else:
        size_mb = os.path.getsize(output_path) / (1024 * 1024)
        print(f"   Output: '{output_path}' ({size_mb:.1f} MB)")

    return output_path


# ============================================================
# FULL PIPELINE
# ============================================================

def run_pipeline(
    input_video,
    output_video=None,
    model_size="base",
    language=None,
    tiktok_mode=False,
    enable_emphasis=True,
    auto_emotion_highlight=True,
    keep_temp=False,
):
    input_path = Path(input_video)
    if not input_path.exists():
        raise FileNotFoundError(f"Input video not found: {input_video}")

    if output_video is None:
        output_video = str(input_path.parent / f"{input_path.stem}_karaoke.mp4")

    transcript_path = input_path.parent / f"{input_path.stem}_transcript.json"
    ass_path        = input_path.parent / f"{input_path.stem}_karaoke.ass"

    print("=" * 60)
    print("  Christian Spotlight Karaoke Pipeline")
    print("=" * 60)
    print(f"  Input   : {input_video}")
    print(f"  Output  : {output_video}")
    print(f"  Model   : {model_size}")
    print(f"  Style   : 2-3 words/line, gold spotlight, no box")
    print("=" * 60)

    tmpdir_obj = tempfile.TemporaryDirectory()
    try:
        tmp = Path(tmpdir_obj.name)
        audio_path = str(tmp / "audio.wav")

        extract_audio(input_video, audio_path)
        words = transcribe_with_whisper(audio_path, model_size=model_size, language=language)

        if not words:
            raise ValueError("No words transcribed.")

        transcript_path.write_text(
            json.dumps(words, indent=2, ensure_ascii=False), encoding="utf-8"
        )

        build_ass_subtitles(
            words, str(ass_path),
            tiktok_mode=tiktok_mode,
            enable_emphasis=enable_emphasis,
            auto_emotion_highlight=auto_emotion_highlight,
        )

        render_video(input_video, str(ass_path), output_video, tiktok_mode=tiktok_mode)

    finally:
        if not keep_temp:
            tmpdir_obj.cleanup()

    print("\n" + "=" * 60)
    print(f"  Done! Output: {output_video}")
    print("=" * 60)
    return output_video


# ============================================================
# HELPER FOR video_builder.py
# ============================================================

# def build_ass_from_script(
#     script,
#     voice_duration,
#     output_path,
#     tiktok_mode=True,
#     enable_emphasis=True,
#     auto_emotion_highlight=True,
# ):
#     """
#     Build spotlight ASS from plain text script (no Whisper).
#     Timing approximated evenly per word.
#     Used by video_builder.py.
#     """
#     words_raw = script.split()
#     if not words_raw:
#         return ""

#     dur_per_word = voice_duration / max(len(words_raw), 1)
#     word_dicts = [
#         {
#             "word":  w,
#             "start": round(i * dur_per_word, 3),
#             "end":   round((i + 1) * dur_per_word, 3),
#         }
#         for i, w in enumerate(words_raw)
#     ]

#     return build_ass_subtitles(
#         word_dicts, output_path,
#         tiktok_mode=tiktok_mode,
#         enable_emphasis=enable_emphasis,
#         auto_emotion_highlight=auto_emotion_highlight,
#     )

def split_into_scenes(words):
    """
    Split script into 'visual scenes' based on:
    - punctuation
    - emotional shift words
    - topic transition keywords
    """

    scenes = []
    current = []

    SCENE_BREAKERS = {
        "but", "however", "then", "suddenly", "now", "meanwhile",
        "so", "because", "this means", "here's why"
    }

    for i, w in enumerate(words):
        clean = re.sub(r"[^\w']", "", w["word"]).lower()
        current.append(w)

        is_break = (
            w["word"].endswith((".", "!", "?")) or
            clean in SCENE_BREAKERS
        )

        if is_break and len(current) >= 3:
            scenes.append(current)
            current = []

    if current:
        scenes.append(current)

    return scenes

def build_ass_from_script(
    script,
    voice_duration,
    output_path,
    tiktok_mode=True,
    enable_emphasis=True,
    auto_emotion_highlight=True,
):
    """
    Viral-grade speech-aware timing engine (no Whisper fallback).
    Replaces flat timing with attention-based pacing.
    """

    words_raw = script.split()
    if not words_raw:
        return ""

    def _viral_weight(word: str, i: int, total: int) -> float:
        clean = re.sub(r"[^\w']", "", word).lower()

        weight = 1.0

        # 🔥 HOOK SPEED (first 15% = faster pacing for retention)
        if i < total * 0.15:
            weight *= 0.7

        # 🔥 EMOTION SLOWDOWN
        if clean in EMOTION_WORDS:
            weight *= 1.8

        # 🔥 EMPHASIS WORDS (faith / power words)
        if clean in EMPHASIS_WORDS:
            weight *= 1.5

        # 🔥 NATURAL WORD LENGTH EFFECT
        weight += min(len(clean) * 0.05, 0.5)

        # 🔥 PUNCTUATION DRAMATIC PAUSE
        if word.endswith((".", "!", "?")):
            weight *= 1.4

        return weight

    # --------------------------------------------------------
    # STEP 1: compute weights
    # --------------------------------------------------------
    weights = [
        _viral_weight(w, i, len(words_raw))
        for i, w in enumerate(words_raw)
    ]

    total_weight = sum(weights)

    # --------------------------------------------------------
    # STEP 2: distribute time based on attention flow
    # --------------------------------------------------------
    current_time = 0.0
    word_dicts = []

    for i, w in enumerate(words_raw):
        share = weights[i] / total_weight
        duration = voice_duration * share

        # 🔥 micro pause boost (viral pacing trick)
        if w.endswith((".", "!", "?")):
            duration += 0.12

        start = current_time
        end = current_time + duration
        current_time = end

        word_dicts.append({
            "word": w,
            "start": round(start, 3),
            "end": round(end, 3),
        })

    # --------------------------------------------------------
    # STEP 3: generate ASS
    # --------------------------------------------------------
    return build_ass_subtitles(
        word_dicts,
        output_path,
        tiktok_mode=tiktok_mode,
        enable_emphasis=enable_emphasis,
        auto_emotion_highlight=auto_emotion_highlight,
    )


# ============================================================
# CLI
# ============================================================

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Christian spotlight karaoke pipeline (Whisper + FFmpeg).",
    )
    parser.add_argument("input", help="Input video file")
    parser.add_argument("-o", "--output", default=None)
    parser.add_argument("--model", default="base",
        choices=["tiny", "base", "small", "medium", "large-v2", "large-v3"])
    parser.add_argument("--language", default=None)
    parser.add_argument("--tiktok-mode",  action="store_true")
    parser.add_argument("--emphasis",     action="store_true", default=True)
    parser.add_argument("--emotion",      action="store_true", default=True)
    parser.add_argument("--keep-temp",    action="store_true")
    parser.add_argument("--check",        action="store_true")

    args = parser.parse_args()
    check_dependencies(exit_on_fail=True)
    if args.check:
        sys.exit(0)

    try:
        run_pipeline(
            input_video=args.input,
            output_video=args.output,
            model_size=args.model,
            language=args.language,
            tiktok_mode=args.tiktok_mode,
            enable_emphasis=args.emphasis,
            auto_emotion_highlight=args.emotion,
            keep_temp=args.keep_temp,
        )
    except (FileNotFoundError, ValueError, RuntimeError) as e:
        print(f"\nError: {e}")
        sys.exit(1)