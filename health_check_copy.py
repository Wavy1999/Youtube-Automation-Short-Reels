#!/usr/bin/env python3
"""
Health Check for YouTube Shorts Automation
==========================================
Path-independent: resolves FFmpeg via config/runtime.py
which checks PATH → env vars → known install locations.
"""

import subprocess
import sys
import os
import asyncio
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

print("\n" + "=" * 60)
print("  YouTube Shorts Automation — Health Check")
print("=" * 60)

PASS  = "   ✅"
FAIL  = "   ❌"
WARN  = "   ⚠️ "
results: dict[str, bool] = {}


# ============================================================
# HELPER
# ============================================================

def section(n: int, total: int, title: str):
    print(f"\n[{n}/{total}] {title}:")

def ok(msg: str):
    print(f"{PASS} {msg}")

def fail(msg: str):
    print(f"{FAIL} {msg}")

def warn(msg: str):
    print(f"{WARN} {msg}")


# ============================================================
# 1. Python version
# ============================================================
section(1, 9, "Python Version")
print(f"   Python {sys.version}")
if sys.version_info >= (3, 10):
    ok("Python 3.10+")
    results["python"] = True
else:
    warn("Python 3.10+ recommended — some features may break")
    results["python"] = False


# ============================================================
# 2. FFmpeg & FFprobe  (via config/runtime.py — no hardcoding)
# ============================================================
section(2, 9, "FFmpeg & FFprobe")

try:
    from config.runtime import FFMPEG, FFPROBE

    if FFMPEG and os.path.exists(FFMPEG):
        ok(f"ffmpeg  → {FFMPEG}")
        results["ffmpeg"] = True
    else:
        fail(f"ffmpeg not found (resolved to: {FFMPEG!r})")
        print("   Fix: set env var  FFMPEG_PATH=C:\\path\\to\\ffmpeg.exe")
        print("        or add path to config/runtime.py _FFMPEG_CANDIDATES")
        results["ffmpeg"] = False

    if FFPROBE and os.path.exists(FFPROBE):
        ok(f"ffprobe → {FFPROBE}")
        results["ffprobe"] = True
    else:
        fail(f"ffprobe not found (resolved to: {FFPROBE!r})")
        print("   Fix: set env var  FFPROBE_PATH=C:\\path\\to\\ffprobe.exe")
        results["ffprobe"] = False

except ImportError:
    fail("config/runtime.py not found")
    print("   Fix: create config/runtime.py (see docs)")
    results["ffmpeg"] = results["ffprobe"] = False


# ============================================================
# 3. FFmpeg execution test
# ============================================================
section(3, 9, "FFmpeg Execution Test")

if results.get("ffmpeg"):
    try:
        r = subprocess.run(
            [FFMPEG, "-version"],
            capture_output=True, text=True, timeout=10,
        )
        if r.returncode == 0:
            version_line = r.stdout.splitlines()[0] if r.stdout else "unknown"
            ok(f"Executes correctly — {version_line}")
            results["ffmpeg_exec"] = True
        else:
            fail(f"Returned exit code {r.returncode}")
            print(f"   stderr: {r.stderr[:200]}")
            results["ffmpeg_exec"] = False
    except Exception as e:
        fail(f"Execution error: {e}")
        results["ffmpeg_exec"] = False
else:
    warn("Skipping execution test — binary not found")
    results["ffmpeg_exec"] = False


# ============================================================
# 4. Python packages
# ============================================================
section(4, 9, "Python Packages")

PACKAGES = [
    ("requests",      "requests"),
    ("edge_tts",      "edge-tts"),
    ("mutagen",       "mutagen"),
    ("faster_whisper","faster-whisper"),
]

missing_pkgs = []
for import_name, pip_name in PACKAGES:
    try:
        __import__(import_name)
        ok(pip_name)
    except ImportError:
        fail(f"{pip_name}  →  pip install {pip_name}")
        missing_pkgs.append(pip_name)

results["packages"] = len(missing_pkgs) == 0
if missing_pkgs:
    print(f"\n   Install all missing:  pip install {' '.join(missing_pkgs)}")


# ============================================================
# 5. Ollama AI
# ============================================================
section(5, 9, "Ollama AI")

try:
    import requests as _req
    resp = _req.post(
        "http://127.0.0.1:11434/api/generate",
        json={"model": "llama3", "prompt": "Say OK", "stream": False},
        timeout=10,
    )
    if resp.status_code == 200:
        reply = resp.json().get("response", "")[:60]
        ok(f"Ollama running — response: {reply}")
        results["ollama"] = True
    else:
        fail(f"Ollama returned HTTP {resp.status_code}")
        results["ollama"] = False
except Exception as e:
    fail(f"Ollama not reachable — {type(e).__name__}")
    print("   Fix: open a terminal and run:")
    print("        ollama serve")
    print("   Then in another terminal:")
    print("        ollama pull llama3")
    results["ollama"] = False


# ============================================================
# 6. edge-tts voice generation
# ============================================================
section(6, 9, "Voice Generation (edge-tts)")

try:
    import edge_tts

    async def _test_tts():
        tts = edge_tts.Communicate("Health check OK", "en-US-ChristopherNeural")
        await tts.save("_health_test.mp3")

    asyncio.run(_test_tts())

    if os.path.exists("_health_test.mp3"):
        size = os.path.getsize("_health_test.mp3")
        os.remove("_health_test.mp3")
        if size > 0:
            ok("edge-tts generated audio successfully")
            results["tts"] = True
        else:
            fail("edge-tts produced an empty file")
            results["tts"] = False
    else:
        fail("edge-tts produced no output file")
        results["tts"] = False

except ImportError:
    fail("edge-tts not installed  →  pip install edge-tts")
    results["tts"] = False
except Exception as e:
    fail(f"edge-tts error: {e}")
    results["tts"] = False


# ============================================================
# 7. Pexels API key
# ============================================================
section(7, 9, "Pexels API Key")

try:
    from config.settings import PEXELS_API_KEY
    if PEXELS_API_KEY and PEXELS_API_KEY not in ("", "YOUR_PEXELS_KEY"):
        # Quick live check
        try:
            import requests as _req
            r = _req.get(
                "https://api.pexels.com/videos/search",
                headers={"Authorization": PEXELS_API_KEY},
                params={"query": "nature", "per_page": 1},
                timeout=8,
            )
            if r.status_code == 200:
                ok("Pexels API key valid")
                results["pexels"] = True
            elif r.status_code == 401:
                fail("Pexels API key rejected (401 Unauthorized)")
                results["pexels"] = False
            else:
                warn(f"Pexels returned HTTP {r.status_code}")
                results["pexels"] = False
        except Exception:
            warn("Could not reach Pexels API — check internet connection")
            results["pexels"] = False
    else:
        fail("PEXELS_API_KEY not set in config/settings.py")
        print("   Fix: get a free key at https://www.pexels.com/api/")
        results["pexels"] = False
except ImportError:
    fail("config/settings.py not found")
    results["pexels"] = False


# ============================================================
# 8. Output folder
# ============================================================
section(8, 9, "Output Folder")

try:
    from config.settings import OUTPUT_DIR as _OUT
    out = Path(_OUT)
    out.mkdir(parents=True, exist_ok=True)
    test_file = out / "_health_test.tmp"
    test_file.write_text("ok")
    test_file.unlink()
    ok(f"Writable: {out}")
    results["output_dir"] = True
except Exception as e:
    fail(f"Output folder error: {e}")
    results["output_dir"] = False


# ============================================================
# 9. Asset folders
# ============================================================
section(9, 9, "Asset Folders")

ASSET_FOLDERS = {
    "assets/fonts":  "Anton-Regular.ttf for subtitles",
    "assets/intro":  "intro background clips",
    "assets/outro":  "outro background clips",
    "assets/music":  "background music",
    "assets/sounds": "cinematic sound effects",
}

base = Path(__file__).resolve().parent
all_assets_ok = True

for folder, description in ASSET_FOLDERS.items():
    path = base / folder
    if path.exists():
        files = [f for f in path.iterdir() if not f.name.startswith("_")]
        count = len(files)
        if count > 0:
            ok(f"{folder}/  ({count} file{'s' if count != 1 else ''}) — {description}")
        else:
            warn(f"{folder}/  exists but EMPTY — {description}")
            all_assets_ok = False
    else:
        warn(f"{folder}/  not found — {description}")
        all_assets_ok = False

results["assets"] = all_assets_ok


# ============================================================
# SUMMARY
# ============================================================
print("\n" + "=" * 60)
print("  Summary")
print("=" * 60)

labels = {
    "python":       "Python 3.10+",
    "ffmpeg":       "FFmpeg found",
    "ffprobe":      "FFprobe found",
    "ffmpeg_exec":  "FFmpeg executes",
    "packages":     "Python packages",
    "ollama":       "Ollama AI",
    "tts":          "Voice (edge-tts)",
    "pexels":       "Pexels API",
    "output_dir":   "Output folder",
    "assets":       "Asset folders",
}

passed = 0
failed = 0
for key, label in labels.items():
    status = results.get(key, False)
    icon   = "✅" if status else "❌"
    print(f"  {icon}  {label}")
    if status:
        passed += 1
    else:
        failed += 1

print(f"\n  {passed}/{passed + failed} checks passed")

if failed == 0:
    print("\n  🚀 Pipeline is ready to run!")
else:
    print(f"\n  ⚠️  Fix the {failed} failing check(s) above before running.")

print("=" * 60 + "\n")