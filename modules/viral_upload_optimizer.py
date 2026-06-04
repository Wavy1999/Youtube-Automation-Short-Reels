import random
import re
from datetime import datetime, timedelta
from typing import Dict, List
from utils import get_logger

log = get_logger("viral_optimizer")


# ============================================================
# VIRAL TITLE ENGINE
# ============================================================

CLICK_TRIGGERS = [
    "shocking", "nobody saw this", "this changed everything",
    "you won't believe", "insane", "god revealed this",
    "viral", "breakthrough", "secret", "exposed", "truth"
]

def generate_titles(topic: str) -> List[str]:
    base = topic.strip().capitalize()

    templates = [
        f"Shocking truth about {base} #Shorts",
        f"This will change how you see {base} #Shorts",
        f"No one is talking about this: {base}",
        f"The truth about {base} (watch till end)",
        f"{base} explained in 30 seconds #Shorts",
        f"You NEED to see this about {base}",
        f"This secret about {base} is insane",
    ]

    return templates


def score_title(title: str) -> float:
    score = 50

    title_lower = title.lower()

    # CTR triggers
    for w in CLICK_TRIGGERS:
        if w in title_lower:
            score += 10

    # Shorts boost
    if "#shorts" in title_lower:
        score += 15

    # length optimization (best 40–70 chars)
    length = len(title)
    if 40 <= length <= 70:
        score += 15
    elif length < 40:
        score += 5
    else:
        score -= 10

    # curiosity boost
    if "?" in title:
        score += 8

    return min(score, 100)


def best_title(topic: str) -> Dict:
    titles = generate_titles(topic)

    ranked = sorted(
        [{"title": t, "score": score_title(t)} for t in titles],
        key=lambda x: x["score"],
        reverse=True
    )

    return ranked[0]


# ============================================================
# SEO DESCRIPTION ENGINE
# ============================================================

def generate_description(topic: str, script: str) -> str:
    clean_topic = topic.strip()

    return f"""
🔥 {clean_topic} explained in a powerful short.

This video reveals something most people never notice.

If this message spoke to you, watch until the end.

🙏 Faith. Truth. Motivation.

#Shorts #Motivation #Faith #Bible #Inspiration
""".strip()


# ============================================================
# HASHTAG ENGINE
# ============================================================

def generate_hashtags(topic: str) -> List[str]:
    base_tags = [
        "#Shorts",
        "#viral",
        "#motivation",
        "#faith",
        "#bible",
        "#christian",
        "#inspiration"
    ]

    topic_tags = [
        f"#{re.sub(r'[^a-zA-Z0-9]', '', topic).lower()}",
        "#god",
        "#jesus",
        "#truth"
    ]

    return list(set(base_tags + topic_tags))[:15]


# ============================================================
# POSTING TIME OPTIMIZER
# ============================================================

BEST_HOURS = [7, 9, 12, 15, 18, 21]

def best_post_time():
    now = datetime.now()

    # pick next best slot
    for hour in BEST_HOURS:
        candidate = now.replace(hour=hour, minute=0, second=0, microsecond=0)
        if candidate > now:
            return candidate

    # fallback tomorrow morning
    return now + timedelta(days=1, hours=7)


# ============================================================
# VIRAL SCORE PREDICTOR
# ============================================================

def predict_viral_score(title: str, script: str) -> float:
    score = 50

    # hook strength
    if len(script.split()) > 90:
        score += 10

    # engagement trigger
    if "?" in script:
        score += 10

    # emotional intensity
    emotional_words = [
        "god", "truth", "shocking", "breakthrough",
        "miracle", "insane", "you"
    ]

    for w in emotional_words:
        if w in script.lower():
            score += 3

    # title quality
    score += score_title(title) * 0.3

    return min(score, 100)


# ============================================================
# A/B TEST GENERATOR
# ============================================================

def generate_ab_variants(topic: str) -> Dict:
    titles = generate_titles(topic)

    best = sorted(
        [{"t": t, "s": score_title(t)} for t in titles],
        key=lambda x: x["s"],
        reverse=True
    )

    return {
        "A": best[0]["t"],
        "B": best[1]["t"] if len(best) > 1 else best[0]["t"]
    }


# ============================================================
# FULL PACKAGE BUILDER
# ============================================================

def build_upload_package(topic: str, script: str) -> Dict:
    title_obj = best_title(topic)

    package = {
        "title": title_obj["title"],
        "title_score": title_obj["score"],
        "description": generate_description(topic, script),
        "hashtags": generate_hashtags(topic),
        "upload_time": best_post_time().isoformat(),
        "viral_score": predict_viral_score(title_obj["title"], script),
        "ab_test": generate_ab_variants(topic)
    }

    log.info(f"🔥 Viral score predicted: {package['viral_score']:.1f}")

    return package


# ============================================================
# TEST RUN
# ============================================================

if __name__ == "__main__":
    topic = "AI replacing jobs"

    script = "God is preparing you for something greater. Trust the process. This is your season."

    result = build_upload_package(topic, script)

    print("\n🔥 VIRAL UPLOAD PACKAGE\n")
    for k, v in result.items():
        print(f"{k}: {v}")