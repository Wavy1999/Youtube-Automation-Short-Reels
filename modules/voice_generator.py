import asyncio
import subprocess
import sys
import os
from pathlib import Path
from config.settings import VOICE_NAME, OUTPUT_DIR
from utils import get_logger

log = get_logger("voice_gen")


async def _generate_voice_async(text: str, output_path: str, voice: str):
    import edge_tts

    communicate = edge_tts.Communicate(text, voice)
    await communicate.save(output_path)


def _chunk_text(text: str, max_chars: int = 250):
    """Prevent edge-tts failure on long scripts"""
    words = text.split()
    chunks = []
    current = ""

    for w in words:
        if len(current) + len(w) < max_chars:
            current += " " + w
        else:
            chunks.append(current.strip())
            current = w

    if current:
        chunks.append(current.strip())

    return chunks


def generate_voice(script: str, output_filename: str = "voice.mp3") -> str:
    output_path = str(OUTPUT_DIR / output_filename)
    voice = VOICE_NAME

    log.info(f"Generating voice using {voice}")
    log.info(f"Words: {len(script.split())}")

    try:
        chunks = _chunk_text(script)

        temp_files = []

        for i, chunk in enumerate(chunks):
            temp_file = str(OUTPUT_DIR / f"_temp_voice_{i}.mp3")
            asyncio.run(_generate_voice_async(chunk, temp_file, voice))
            temp_files.append(temp_file)

        # merge audio chunks
        if len(temp_files) > 1:
            concat_file = OUTPUT_DIR / "voice_concat.txt"

            with open(concat_file, "w") as f:
                for t in temp_files:
                    f.write(f"file '{t}'\n")

            subprocess.run([
                "ffmpeg", "-y",
                "-f", "concat",
                "-safe", "0",
                "-i", str(concat_file),
                "-c", "copy",
                output_path
            ], check=True)

        else:
            os.rename(temp_files[0], output_path)

        # cleanup
        for t in temp_files:
            if os.path.exists(t):
                os.remove(t)

        log.info(f"Voice saved: {output_path}")

        return output_path

    except Exception as e:
        log.error(f"Voice generation failed: {e}")
        return ""