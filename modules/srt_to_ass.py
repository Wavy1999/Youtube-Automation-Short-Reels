"""
SRT to ASS Subtitle Converter
Converts .srt subtitle files to .ass (Advanced SubStation Alpha) format.
Supports karaoke mode with word-by-word timing using {\\k} tags.

Usage:
    python srt_to_ass.py input.srt                        # Normal mode
    python srt_to_ass.py input.srt --karaoke              # Karaoke mode
    python srt_to_ass.py input.srt -o output.ass          # Custom output
    python srt_to_ass.py input.srt --karaoke -o out.ass   # Karaoke + custom output

FFmpeg usage after conversion:
    ffmpeg -i input.mp4 -vf "subtitles=output.ass" output.mp4
"""

import re
import sys
import argparse
from pathlib import Path


# ============================================================
# ASS HEADER TEMPLATE
# ============================================================

ASS_HEADER = """\
[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
ScaledBorderAndShadow: yes
YCbCr Matrix: TV.709
Collisions: Normal

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Anton,78,&H00FFFFFF,&H0000FFFF,&H00000000,&H80000000,1,0,0,0,100,100,0,0,1,8,0,5,50,50,180,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


# ============================================================
# SRT PARSER
# ============================================================

def parse_srt(srt_path: str) -> list[dict]:
    """
    Parse an .srt file into a list of subtitle blocks.
    Each block: { index, start, end, text }
    """
    with open(srt_path, "r", encoding="utf-8-sig") as f:
        content = f.read()

    # Split into blocks by double newline
    blocks = re.split(r"\n\s*\n", content.strip())
    subtitles = []

    for block in blocks:
        lines = block.strip().splitlines()
        if len(lines) < 3:
            continue

        # Index line
        try:
            index = int(lines[0].strip())
        except ValueError:
            continue

        # Timestamp line
        ts_match = re.match(
            r"(\d{2}:\d{2}:\d{2},\d{3})\s*-->\s*(\d{2}:\d{2}:\d{2},\d{3})",
            lines[1].strip()
        )
        if not ts_match:
            continue

        start_ts = ts_match.group(1)
        end_ts = ts_match.group(2)

        # Text lines (multiline support)
        text_lines = lines[2:]
        text = "\n".join(text_lines).strip()

        subtitles.append({
            "index": index,
            "start": start_ts,
            "end": end_ts,
            "text": text,
        })

    return subtitles


# ============================================================
# TIMESTAMP CONVERSION
# ============================================================

def srt_ts_to_ass(ts: str) -> str:
    """
    Convert SRT timestamp (00:00:01,000) to ASS timestamp (0:00:01.00).
    ASS uses centiseconds (2 decimal places), SRT uses milliseconds (3).
    """
    ts = ts.replace(",", ".")
    h, m, rest = ts.split(":")
    s, ms = rest.split(".")
    cs = int(ms[:3]) // 10  # milliseconds → centiseconds
    return f"{int(h)}:{int(m):02d}:{int(s):02d}.{cs:02d}"


def ts_to_seconds(ts: str) -> float:
    """Convert SRT timestamp string to total seconds (float)."""
    ts = ts.replace(",", ".")
    h, m, rest = ts.split(":")
    s, ms = rest.split(".")
    return int(h) * 3600 + int(m) * 60 + int(s) + int(ms[:3]) / 1000


# ============================================================
# TEXT FORMATTING
# ============================================================

def srt_text_to_ass(text: str) -> str:
    """
    Convert SRT text to ASS text format.
    - Replace newlines with \\N
    - Strip basic HTML tags (optional)
    """
    # Replace line breaks
    text = text.replace("\r\n", "\\N").replace("\n", "\\N")

    # Convert basic HTML tags to ASS override codes
    text = re.sub(r"<b>(.*?)</b>", r"{\\b1}\1{\\b0}", text, flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r"<i>(.*?)</i>", r"{\\i1}\1{\\i0}", text, flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r"<u>(.*?)</u>", r"{\\u1}\1{\\u0}", text, flags=re.IGNORECASE | re.DOTALL)

    # Strip any remaining HTML tags
    text = re.sub(r"<[^>]+>", "", text)

    return text


# ============================================================
# KARAOKE MODE
# ============================================================

def text_to_karaoke(text: str, duration_seconds: float) -> str:
    """
    Convert a subtitle line to ASS karaoke format using {\\k} tags.
    Approximates per-word timing evenly across the subtitle duration.

    ASS karaoke: {\\k<centiseconds>}word
    Example: {\\k20}Hello {\\k30}world
    """
    # Flatten multiline to single line for karaoke
    flat_text = text.replace("\\N", " ").replace("\n", " ")
    words = flat_text.split()

    if not words:
        return text

    total_cs = int(duration_seconds * 100)  # total centiseconds
    per_word_cs = max(1, total_cs // len(words))
    remainder_cs = total_cs - (per_word_cs * len(words))

    karaoke_parts = []
    for i, word in enumerate(words):
        # Add any leftover centiseconds to the last word
        k_val = per_word_cs + (remainder_cs if i == len(words) - 1 else 0)
        karaoke_parts.append(f"{{\\k{k_val}}}{word}")

    return " ".join(karaoke_parts)


# ============================================================
# MAIN CONVERTER
# ============================================================

def convert_srt_to_ass(
    srt_path: str | Path,
    output_path: str | Path | None = None,
    karaoke_mode: bool = False
):
    srt_path = Path(srt_path)

    if not srt_path.exists():
        raise FileNotFoundError(f"SRT file not found: {srt_path}")
    
    # Auto-generate output path
    output_path = Path(output_path) if output_path else srt_path.with_suffix(".ass")

    # Parse SRT
    subtitles = parse_srt(str(srt_path))
    if not subtitles:
        raise ValueError(f"No subtitles found in: {srt_path}")

    print(f"Parsed {len(subtitles)} subtitle block(s) from '{srt_path.name}'")
    if karaoke_mode:
        print("Karaoke mode: ON — generating word-by-word timing")

    # Build ASS events
    dialogue_lines = []
    for sub in subtitles:
        start_ass = srt_ts_to_ass(sub["start"])
        end_ass = srt_ts_to_ass(sub["end"])

        duration_s = ts_to_seconds(sub["end"]) - ts_to_seconds(sub["start"])

        if karaoke_mode:
            text = text_to_karaoke(sub["text"], duration_s)
        else:
            text = srt_text_to_ass(sub["text"])

        dialogue_lines.append(
            f"Dialogue: 0,{start_ass},{end_ass},Default,,0,0,0,,{text}"
        )

    # Write ASS file
    ass_content = ASS_HEADER + "\n".join(dialogue_lines) + "\n"
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(ass_content)

    print(f"✅ ASS file saved: '{output_path}'")
    if karaoke_mode:
        print("   Karaoke tags: {\\k<cs>}word — compatible with FFmpeg ass filter")
    print(f"\nFFmpeg usage:")
    print(f"   ffmpeg -i input.mp4 -vf \"subtitles={output_path.name}\" output.mp4")

    return str(output_path)


# ============================================================
# ALSO PATCH INTO video_builder.py (drop-in replacement)
# ============================================================

def convert_srt_for_video_builder(srt_path: str, karaoke_mode: bool = False) -> str:
    """
    Convenience wrapper for use inside video_builder.py.
    Converts the SRT at srt_path to ASS and returns the ASS path.

    Usage in video_builder.py:
        from srt_to_ass import convert_srt_for_video_builder
        ass_path = convert_srt_for_video_builder(srt_path)
        # then use ass_path in your ffmpeg -vf subtitles= command
    """
    ass_path = Path(srt_path).with_suffix(".ass")
    return convert_srt_to_ass(srt_path, str(ass_path), karaoke_mode=karaoke_mode)


# ============================================================
# CLI
# ============================================================

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Convert .srt subtitles to .ass format with optional karaoke mode."
    )
    parser.add_argument("input", help="Path to input .srt file")
    parser.add_argument(
        "-o", "--output",
        default=None,
        help="Path to output .ass file (default: same name as input)"
    )
    parser.add_argument(
        "--karaoke",
        action="store_true",
        default=False,
        help="Enable karaoke mode: word-by-word {\\k} timing tags"
    )

    args = parser.parse_args()

    try:
        result = convert_srt_to_ass(
            srt_path=args.input,
            output_path=args.output,
            karaoke_mode=args.karaoke,
        )
    except (FileNotFoundError, ValueError) as e:
        print(f"❌ Error: {e}")
        sys.exit(1)
