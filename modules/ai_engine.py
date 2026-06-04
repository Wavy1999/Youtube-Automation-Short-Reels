# ai_engine.py
"""
AI Engine - Local Ollama Integration (Faith/Motivation Niche)
Handles all AI generation: ideas, scripts, SEO, hook optimization.
100% FREE - runs on your computer via Ollama.
"""

import requests
import json
import re
import random
from typing import Optional
from config.settings import OLLAMA_URL, OLLAMA_MODEL, CONTENT_LANGUAGE
from utils import get_logger

log = get_logger("ai_engine")

_recent_ideas: list[str] = []

# ============================================================
# CORE OLLAMA CALL
# ============================================================
def ask_ollama(
    prompt: str,
    max_retries: int = 3,
    temperature: float = 0.85,
    max_tokens: int = 1500,
) -> str:
    for attempt in range(max_retries):
        try:
            resp = requests.post(
                OLLAMA_URL,
                json={
                    "model": OLLAMA_MODEL,
                    "prompt": prompt,
                    "stream": False,
                    "options": {
                        "temperature": temperature,
                        "top_p": 0.92,
                        "top_k": 40,
                        "repeat_penalty": 1.15,
                        "num_predict": max_tokens,
                    },
                },
                timeout=180,
            )
            if resp.status_code == 200:
                return resp.json().get("response", "").strip()
            else:
                log.warning(f"Ollama status {resp.status_code} on attempt {attempt+1}")
        except requests.exceptions.ConnectionError:
            log.error("Cannot connect to Ollama. Run: ollama serve")
            break
        except Exception as e:
            log.warning(f"Ollama attempt {attempt+1} error: {e}")
        if attempt < max_retries - 1:
            import time
            time.sleep(2 ** attempt)
    return ""

def _clean_line(line: str) -> str:
    line = re.sub(r'\*{1,3}', '', line)
    line = re.sub(r'#{1,6}\s*', '', line)
    line = re.sub(r'^\d+[\.\)]\s*', '', line)
    line = re.sub(r'\[.*?\]', '', line)
    line = re.sub(r'\(.*?\)', '', line)
    return line.strip().strip('"').strip("'").strip("-").strip("`")

def _strip_hindi(text: str) -> str:
    return "".join(c for c in text if not ('\u0900' <= c <= '\u097F')).strip()

def _remove_labels(text: str) -> str:
    lines = []
    for line in text.splitlines():
        cleared = re.sub(r'^\s*(PAIN|LESSON|HOPE|VERSE|SCRIPT|INTRO|OUTRO)\s*[:\-]?\s*', '', line, flags=re.IGNORECASE)
        cleared = re.sub(r'\[.*?\]', '', cleared)
        cleared = re.sub(r'^[0-9]+[\.\)]\s*', '', cleared)
        cleared = cleared.strip()
        if cleared:
            lines.append(cleared)
    return " ".join(lines).strip()

def _count_words(text: str) -> int:
    return len(text.split())

# ============================================================
# IDEA GENERATION (Faith/Motivation)
# ============================================================
_HOOK_PATTERNS = [
    "God is preparing you for something greater.",
    "You are not behind. You are being redirected.",
    "The devil attacks hardest right before your breakthrough.",
    "This Bible verse will hit different when you're struggling.",
    "If you're going through hard times, God sent you this video.",
]

_IDEA_FALLBACKS = [
    "God Is Preparing You For Something Greater",
    "You Are Not Behind — You Are Being Redirected",
    "Don't Quit, You Are Closer Than You Think",
    "This Bible Verse Will Change Your Life",
    "God's Plan For You Is Greater Than Your Pain",
]

def generate_viral_idea(trending_topics: list, niche: dict) -> str:
    global _recent_ideas
      
    def safe_title(t):
        if isinstance(t, dict):
            return t.get("title", str(t))
        return getattr(t, "title", str(t))

    topics_text = "\n".join([f"- {safe_title(t)}" for t in trending_topics[:10]])
    niche_name = niche.get("name", "Motivation & Faith")
    keywords = ", ".join(niche.get("keywords", []))

    exclusions = ""
    if _recent_ideas:
        recent_str = "\n".join([f"- {i}" for i in _recent_ideas[-5:]])
        exclusions = f"\n\nDO NOT use these already-used ideas:\n{recent_str}"

    prompt = f"""You are a viral YouTube Shorts strategist for CHRISTIAN MOTIVATION content.

TRENDING RIGHT NOW:
{topics_text}

NICHE: {niche_name}
KEYWORDS: {keywords}{exclusions}

Generate ONE viral YouTube Shorts idea for Christian/Motivation niche.

REQUIREMENTS:
- Must feel like a personal message from God
- Must create emotional urgency and hope
- Stop the scroll with bold faith-based statement
- Under 12 words
- Use power words: God, Jesus, Bible, breakthrough, miracle, promise, faith
- ENGLISH only
- Must be uplifting and factual (based on Scripture)

EXAMPLES:
- "God Is Preparing You For Something Greater"
- "This Bible Verse Will Change Your Life"
- "Don't Quit, You Are Closer Than You Think"
- "God's Plan For You Is Greater Than Your Pain"

Return ONLY the idea title. One line. No quotes."""
    idea = ask_ollama(prompt, temperature=0.9)
    if idea:
        idea = _clean_line(idea.split("\n")[0])
        idea = _strip_hindi(idea)
        idea = re.sub(r'^(Title|Idea|Video)\s*[:\-]\s*', '', idea, flags=re.IGNORECASE)

    if not idea or _count_words(idea) < 4:
        unused = [f for f in _IDEA_FALLBACKS if f not in _recent_ideas]
        idea = unused[0] if unused else random.choice(_IDEA_FALLBACKS)
        log.warning(f"Using fallback idea: {idea}")

    _recent_ideas.append(idea)
    if len(_recent_ideas) > 20:
        _recent_ideas = _recent_ideas[-20:]

    log.info(f"Generated idea: {idea}")
    return idea

# ============================================================
# SCRIPT GENERATION (Christian Motivation)
# ============================================================
def generate_script(idea: str) -> str:
    """
    Generate a script with structure: Pain → Lesson → Hope → Verse
    45-55 seconds, 120-150 words.
    """
    prompt = f"""You are a viral Christian motivational scriptwriter.
Your videos follow this exact 4-part structure:

VIDEO IDEA: {idea}

Write a script with these sections (Write ONLY continuous spoken narration (no section labels)):

1. PAIN (2 sentences): A relatable struggle or pain point. Use "you" statements.
   Example: "You feel like giving up. Nothing seems to work anymore."

2. LESSON (3 sentences): A truth or biblical principle that addresses the pain.
   Example: "But pain is not your enemy. It's the teacher that prepares you for purpose."

3. HOPE (2-3 sentences): Encouragement, breakthrough promise, light at the end.
   Example: "God is closer than you think. Your situation is about to change."

4. 4. VERSE (1 Bible verse, spoken naturally in narration)
    Example: "As Romans 8:28 says, 'And we know that in all things God works for the good of those who love him.'"

RULES:
- MUST be introduced like spoken speech
- Always start with:
  "In [Book Chapter:Verse], the Bible says that..."
- OR: "The Bible says in [Book Chapter:Verse] that..."
- MUST NOT just list the verse
- Must flow naturally into encouragement
- Keep it 1–2 sentences only
- Must match the message of the video

Now write the script:"""
    script = ask_ollama(prompt, temperature=0.8, max_tokens=600)
    if not script:
        script = _fallback_script(idea)
    # Clean and return
    script = _remove_labels(script)
    script = _strip_hindi(script)
    return script

def _fallback_script(idea: str) -> str:
    return f"""You feel stuck, like nothing is working. That pain is real, and it hurts. But here's the truth – every struggle is preparing you for something greater. Your pain has a purpose. It's shaping you, strengthening you. God hasn't forgotten you. Right now, He is working behind the scenes. Your breakthrough is closer than you think. Keep going. As Romans 8:28 says, 'And we know that in all things God works for the good of those who love him.'"""

def _extend_script(idea: str, partial: str) -> str:
    prompt = f"""Extend this script to 130 words while keeping the Christian motivational tone: {partial}"""
    extended = ask_ollama(prompt, temperature=0.7, max_tokens=400)
    return extended if _count_words(extended) > _count_words(partial) else partial

# ============================================================
# HOOK OPTIMIZATION
# ============================================================
# def optimize_hook(script: str) -> str:
#     sentences = re.split(r'(?<=[.!?])\s+', script.strip())
#     current_hook = sentences[0] if sentences else script[:80]
#     rest = " ".join(sentences[1:]) if len(sentences) > 1 else ""

#     prompt = f"""Write 3 better hooks for this Christian motivational video. Current: "{current_hook}"
# Each hook: under 12 words, bold, faith-based, creates urgency. Return ONLY numbered list."""
#     response = ask_ollama(prompt, temperature=0.95, max_tokens=200)
#     hooks = []
#     for line in response.split("\n"):
#         line = _clean_line(line).strip()
#         line = re.sub(r'^\d+[\.\)]\s*', '', line).strip()
#         if line and 4 < _count_words(line) <= 15:
#             hooks.append(line)
#     if hooks:
#         best_hook = hooks[0]  # pick first
#         log.info(f"Optimized hook: {best_hook}")
#         return f"{best_hook} {rest}" if rest else best_hook
#     return script

def _validate_word_count(script: str) -> str:
    words = script.split()
    if 120 <= len(words) <= 150:
        return script
    return _fallback_script("adjusted")


def optimize_hook(script: str) -> str:
    sentences = re.split(r'(?<=[.!?])\s+', script.strip())
    current_hook = sentences[0] if sentences else script[:80]
    rest = " ".join(sentences[1:]) if len(sentences) > 1 else ""

    prompt = f"""
Write 3 improved hooks for a Christian motivational video.

RULES:
- DO NOT add intro text (no "here are", "sure", "okay")
- DO NOT explain anything
- ONLY output hooks
- One hook per line
- Max 12 words each
- Must be emotionally powerful and faith-based

Current hook: "{current_hook}"

FORMAT:
1. ...
2. ...
3. ...
"""

    response = ask_ollama(prompt, temperature=0.9, max_tokens=180)

    if not response:
        return script

    hooks = []

    banned_prefixes = (
        "here", "sure", "okay", "of course", "these", "below",
        "revised", "hooks", "i will", "let me"
    )

    for line in response.split("\n"):
        line = _clean_line(line)
        if not line:
            continue

        lower = line.lower().strip()

        # 🔥 remove AI assistant chatter
        if any(lower.startswith(p) for p in banned_prefixes):
            continue

        # remove numbering
        line = re.sub(r'^\d+[\.\)]\s*', '', line).strip()

         # final validation
        if (
            4 < _count_words(line) <= 12
            and not line.lower().startswith(("here", "sure", "okay"))
        ):
            hooks.append(line)

    if hooks:
        best_hook = hooks[0]
        log.info(f"Optimized hook: {best_hook}")
        # return f"{best_hook}. {rest}" if rest else best_hook
        return best_hook + ". " + rest if rest else best_hook

    return script

# ============================================================
# SEO GENERATION (Christian)
# ============================================================
_TITLE_FORMULAS = [
    "🙏 {idea} #Shorts",
    "🔥 {idea} #Shorts",
    "✨ {idea} #Shorts",
    "✝️ {idea} #Shorts",
    "💪 {idea} #Shorts",
]
_DEFAULT_TAGS = ["shorts", "christian", "motivation", "bible verse", "faith", "god", "jesus", "inspiration", "hope", "prayer", "amen"]

def generate_seo(idea: str, script: str) -> dict:
    prompt = f"""Generate YouTube SEO for a Christian Motivation Short.
VIDEO: {idea}
SCRIPT: {script[:200]}

Return EXACTLY:
TITLE: [emoji + title under 60 chars + #Shorts]
DESCRIPTION: [2-3 sentences with keywords. End with 5 hashtags]
TAGS: [15 comma-separated tags]"""
    response = ask_ollama(prompt, temperature=0.75, max_tokens=300)

    formula = random.choice(_TITLE_FORMULAS)
    short_idea = idea[:50]
    default_title = formula.format(idea=short_idea)
    seo = {
        "title": default_title,
        "description": f"{idea}. This message will encourage your faith. Watch until the end for a blessing. #Shorts #Christian #Motivation #Bible #Faith",
        "tags": _DEFAULT_TAGS.copy(),
        "hashtags": ["#Shorts", "#Christian", "#Motivation", "#Bible", "#Faith"],
    }
    if response:
        for line in response.split("\n"):
            line = line.strip()
            upper = line.upper()
            if upper.startswith("TITLE:"):
                val = line.split(":", 1)[1].strip()
                if val and 5 < len(val) < 100:
                    if "#Shorts" not in val:
                        val += " #Shorts"
                    seo["title"] = val
            elif upper.startswith("DESCRIPTION:"):
                val = line.split(":", 1)[1].strip()
                if val and len(val) > 20:
                    seo["description"] = val
            elif upper.startswith("TAGS:"):
                val = line.split(":", 1)[1].strip()
                tags = [t.strip().lower() for t in val.split(",") if t.strip()]
                if len(tags) >= 5:
                    merged = list(dict.fromkeys(tags + _DEFAULT_TAGS))
                    seo["tags"] = merged[:30]
    return seo

# ============================================================
# STOCK FOOTAGE KEYWORDS (Christian Visuals)
# ============================================================
_KEYWORD_POOLS = {
    "prayer": ["praying hands sunrise", "candle light bible", "woman praying silhouette", "hands folded worship", "kneeling church"],
    "faith": ["cross on hill", "walking on road alone", "light breaking through clouds", "open bible nature", "person looking at sunrise"],
    "hope": ["sunrise over mountains", "dove flying sky", "ray of light forest", "field of flowers morning", "child looking up"],
    "struggle": ["storm waves crashing", "dark silhouette rain", "man walking alone rain", "broken chain", "cracked earth"],
    "breakthrough": ["light breaking darkness", "door opening sunlight", "eagle flying storm", "sunset after storm", "prison cell opening"],
    "default": ["cross silhouette sunset", "hands praying light", "bible open candle", "church interior", "peaceful nature sunrise"],
}

def generate_search_keywords(script: str) -> list[str]:
    prompt = f"""Generate 5 specific stock footage keywords for Christian motivation video.
SCRIPT: {script[:300]}
Each term: 2-4 words, visual, filmable. Examples: "praying hands sunrise", "cross on hill", "light breaking through clouds"
Return only 5 terms, one per line."""
    response = ask_ollama(prompt, temperature=0.6, max_tokens=120)
    keywords = []
    if response:
        for line in response.split("\n"):
            kw = line.strip().lower()
            kw = re.sub(r'^\d+[\.\)]\s*', '', kw).strip('"')
            if 2 < len(kw) < 40 and 2 <= _count_words(kw) <= 4:
                keywords.append(kw)
            if len(keywords) == 5:
                break
    if len(keywords) < 5:
        script_lower = script.lower()
        pool_key = "default"
        for topic in _KEYWORD_POOLS:
            if topic in script_lower:
                pool_key = topic
                break
        fallback_pool = [k for k in _KEYWORD_POOLS[pool_key] if k not in keywords]
        keywords.extend(fallback_pool)
    # deduplicate, keep 5
    seen = set()
    unique = []
    for kw in keywords:
        if kw not in seen:
            seen.add(kw)
            unique.append(kw)
        if len(unique) == 5:
            break
    while len(unique) < 5:
        for extra in _KEYWORD_POOLS["default"]:
            if extra not in unique:
                unique.append(extra)
                if len(unique) == 5:
                    break
    return unique

# ============================================================
# TITLE VARIANTS
# ============================================================
def generate_title_variants(idea: str, count: int = 3) -> list[str]:
    prompt = f"Generate {count} different YouTube Shorts titles for: '{idea}'. Each under 60 chars, end with #Shorts, different emojis."
    response = ask_ollama(prompt, temperature=0.95, max_tokens=200)
    variants = []
    for line in response.split("\n"):
        title = _clean_line(line)
        if title and len(title) > 10:
            if "#Shorts" not in title:
                title += " #Shorts"
            variants.append(title)
        if len(variants) == count:
            break
    if not variants:
        emojis = ["🙏", "🔥", "✨"]
        variants = [f"{e} {idea[:50]} #Shorts" for e in emojis[:count]]
    return variants

if __name__ == "__main__":
    print("Testing Ollama connection...")
    result = ask_ollama("Say exactly: AI Engine is working correctly.", max_retries=1)
    print(f"✅ {result}" if result else "❌ Ollama not running")