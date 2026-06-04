import os
import shutil
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent

def check_ffmpeg():
    ffmpeg = shutil.which("ffmpeg")
    ffprobe = shutil.which("ffprobe")

    print("\n[FFMPEG CHECK]")
    print("ffmpeg:", ffmpeg)
    print("ffprobe:", ffprobe)

    if not ffmpeg or not ffprobe:
        print("❌ FFmpeg missing!")
        return False

    print("✅ FFmpeg OK")
    return True


def check_folders():
    print("\n[FOLDER CHECK]")

    folders = [
        "assets",
        "assets/intro",
        "assets/outro",
        "assets/fonts",
        "output",
    ]

    ok = True

    for f in folders:
        path = PROJECT_ROOT / f
        if not path.exists():
            print("❌ Missing:", f)
            ok = False
        else:
            print("✅ Exists:", f)

    return ok


def check_assets():
    print("\n[ASSET CHECK]")

    required_files = [
        "assets/intro/_intro_bg.mp4",
    ]

    ok = True

    for f in required_files:
        path = PROJECT_ROOT / f
        if not path.exists():
            print("⚠️ Missing:", f)
            ok = False
        else:
            print("✅ Found:", f)

    return ok


def check_python_imports():
    print("\n[IMPORT CHECK]")

    try:
        import modules.intro_outro
        print("✅ intro_outro OK")
    except Exception as e:
        print("❌ intro_outro FAILED:", e)
        return False

    try:
        import modules.video_builder
        print("✅ video_builder OK")
    except Exception as e:
        print("❌ video_builder FAILED:", e)
        return False

    return True


if __name__ == "__main__":
    results = [
        check_ffmpeg(),
        check_folders(),
        check_assets(),
        check_python_imports(),
    ]

    print("\n====================")
    if all(results):
        print("🎉 SYSTEM READY - No critical issues found")
    else:
        print("⚠️ SYSTEM HAS ISSUES - Fix before running main.py")