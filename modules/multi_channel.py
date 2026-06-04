# multi_channel.py
import json, os, sys
from pathlib import Path
from typing import List, Dict
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from config.settings import NICHES, BASE_DIR
from utils import get_logger
log = get_logger("multi_channel")
CHANNELS_CONFIG_FILE = str(BASE_DIR / "config" / "channels.json")

DEFAULT_CHANNELS = [
    {"id": "channel_1", "name": "Faith & Motivation", "niche_index": 0,
     "client_secret": "config/client_secret_ch1.json", "token_file": "config/youtube_token_ch1.json",
     "videos_per_day": 4, "enabled": True},
]

def load_channels_config() -> List[Dict]:
    if os.path.exists(CHANNELS_CONFIG_FILE):
        try:
            with open(CHANNELS_CONFIG_FILE, "r") as f:
                return json.load(f)
        except Exception:
            pass
    return DEFAULT_CHANNELS

def save_channels_config(channels: List[Dict]):
    with open(CHANNELS_CONFIG_FILE, "w") as f:
        json.dump(channels, f, indent=2)

def init_channels_config():
    if not os.path.exists(CHANNELS_CONFIG_FILE):
        save_channels_config(DEFAULT_CHANNELS)
        log.info(f"Created default channels config: {CHANNELS_CONFIG_FILE}")

def get_enabled_channels() -> List[Dict]:
    channels = load_channels_config()
    # filter to only existing niche indices
    valid = []
    for ch in channels:
        if ch.get("enabled") and ch.get("niche_index", 0) < len(NICHES):
            valid.append(ch)
        elif ch.get("enabled"):
            log.warning(f"Channel {ch['name']} has invalid niche index, disabling")
            ch["enabled"] = False
    return valid

def run_multi_channel_batch(dry_run: bool = False):
    from main import create_single_video
    import config.settings as settings
    channels = get_enabled_channels()
    if not channels:
        log.warning("No enabled channels")
        return []
    results = []
    for ch in channels:
        niche = NICHES[ch["niche_index"]]
        original_secret = settings.YOUTUBE_CLIENT_SECRET_FILE
        original_token = settings.YOUTUBE_TOKEN_FILE
        ch_secret = str(BASE_DIR / ch["client_secret"])
        ch_token = str(BASE_DIR / ch["token_file"])
        if os.path.exists(ch_secret):
            settings.YOUTUBE_CLIENT_SECRET_FILE = ch_secret
            settings.YOUTUBE_TOKEN_FILE = ch_token
        else:
            log.warning(f"No credentials for {ch['name']}, skipping")
            continue
        result = create_single_video(niche=niche, dry_run=dry_run)
        result["channel"] = ch["name"]
        results.append(result)
        settings.YOUTUBE_CLIENT_SECRET_FILE = original_secret
        settings.YOUTUBE_TOKEN_FILE = original_token
    log.info(f"Batch complete: {sum(1 for r in results if r['success'])}/{len(results)} videos")
    return results

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--init", action="store_true")
    parser.add_argument("--list", action="store_true")
    parser.add_argument("--run", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if args.init:
        init_channels_config()
    elif args.list:
        channels = load_channels_config()
        for ch in channels:
            status = "ENABLED" if ch.get("enabled") else "disabled"
            niche = NICHES[ch["niche_index"]]["name"] if ch["niche_index"] < len(NICHES) else "INVALID"
            print(f"[{status}] {ch['name']} → {niche}")
    elif args.run:
        run_multi_channel_batch(dry_run=args.dry_run)