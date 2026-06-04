"""
niche_config.py
===============
Single source of truth for every niche.
Add a new niche by adding one dict to NICHES — nothing else changes.

Each niche defines:
  - identity    : slug, display name, content language
  - visuals     : colours, font, background style
  - intro       : duration, effect, watermark symbol
  - outro       : CTA variations, duration
  - audio       : optional sound asset names (resolved against assets/sounds/)
  - script      : tone, curiosity words, structure keywords
  - stock       : default Pexels/Pixabay search keywords
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any
from pathlib import Path

ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"


# ============================================================
# NICHE DATACLASS
# ============================================================

@dataclass
class NicheConfig:
    # ── identity ─────────────────────────────────────────────
    slug:          str          # unique key, e.g. "christian_motivation"
    display_name:  str          # e.g. "Christian Motivation"
    channel_name:  str = ""     # shown in branding e.g. "ECHOES OF PURPOSE"
    channel_sub:   str = ""     # subtitle tag e.g. "MOTIVATION"

    # ── visuals ──────────────────────────────────────────────
    primary_color:   str = "0xFFD700"   # FFmpeg hex  (active / accent)
    secondary_color: str = "0xFFFFFF"   # text colour
    bg_color_dark:   str = "0x0a0a0f"   # intro background
    bg_color_warm:   str = "0x1a0f05"   # outro background
    font_name:       str = "Anton"
    font_size_intro: int = 88
    font_size_outro_l1: int = 92
    font_size_outro_l2: int = 68
    watermark_symbol: str = "✝"         # large faint bg symbol
    outline_color:   str = "0x000000"
    outline_width:   int = 4

    # ── intro ────────────────────────────────────────────────
    intro_duration:  float = 1.8        # seconds
    intro_max_chars: int   = 16         # chars per wrapped line
    intro_zoom_end:  float = 1.08       # Ken Burns end scale
    intro_fade_dur:  float = 0.35

    # ── outro ────────────────────────────────────────────────
    outro_duration:  float = 2.5
    outro_zoom_start: float = 1.08
    outro_fade_dur:  float = 0.40
    outro_variations: List[tuple] = field(default_factory=list)
    # Each tuple: (line1, line2)

    # ── audio assets (filenames under assets/sounds/) ────────
    sound_impact: str = ""     # e.g. "cinematic_impact.mp3"
    sound_whoosh: str = ""     # e.g. "rise_whoosh.mp3"

    # ── script engine ────────────────────────────────────────
    script_tone:        str = "motivational"
    min_words:          int = 70
    max_words:          int = 130
    hook_max_words:     int = 8
    curiosity_words:    List[str] = field(default_factory=list)
    open_loop_phrases:  List[str] = field(default_factory=list)
    structure_keywords: Dict[str, List[str]] = field(default_factory=dict)
    # structure_keywords keys: "pain", "lesson", "hope", "verse" (or equivalents)

    # ── stock footage ────────────────────────────────────────
    default_keywords:   List[str] = field(default_factory=list)

    # ── voice ────────────────────────────────────────────────
    voice_name:  str = "en-US-ChristopherNeural"
    voice_rate:  str = "+10%"
    voice_pitch: str = "+5Hz"

    # ── AI prompt fragments ──────────────────────────────────
    system_prompt_suffix: str = ""   # appended to the AI script prompt

    # ── helpers ──────────────────────────────────────────────

    @property
    def sound_impact_path(self) -> str:
        p = ASSETS_DIR / "sounds" / self.sound_impact
        return str(p) if self.sound_impact and p.exists() else ""

    @property
    def sound_whoosh_path(self) -> str:
        p = ASSETS_DIR / "sounds" / self.sound_whoosh
        return str(p) if self.sound_whoosh and p.exists() else ""

    def random_outro(self) -> tuple:
        import random
        return random.choice(self.outro_variations) if self.outro_variations else ("FOLLOW FOR MORE", "NEW CONTENT DAILY")

    def outro_variation(self, index: int) -> tuple:
        if not self.outro_variations:
            return ("FOLLOW FOR MORE", "NEW CONTENT DAILY")
        return self.outro_variations[index % len(self.outro_variations)]


# ============================================================
# NICHE REGISTRY
# ============================================================

NICHES: Dict[str, NicheConfig] = {}

def register(cfg: NicheConfig) -> NicheConfig:
    NICHES[cfg.slug] = cfg
    return cfg

def get_niche(slug: str) -> NicheConfig:
    if slug not in NICHES:
        raise KeyError(
            f"Unknown niche '{slug}'. Available: {list(NICHES.keys())}"
        )
    return NICHES[slug]

def list_niches() -> List[str]:
    return list(NICHES.keys())


# ============================================================
# ── NICHE 1: Christian Motivation ────────────────────────────
# ============================================================

register(NicheConfig(
    slug         = "christian_motivation",
    display_name = "Christian Motivation",
    channel_name = "ECHOES OF PURPOSE",
    channel_sub  = "FAITH",

    primary_color    = "0xE8690B",   # orange — matches Echoes of Purpose brand
    secondary_color  = "0xFFFFFF",   # white
    bg_color_dark    = "0x111111",   # near-black
    bg_color_warm    = "0x111111",   # same dark for outro
    font_name        = "Anton",
    watermark_symbol = "\u271d",     # ✝

    intro_duration   = 1.8,
    intro_max_chars  = 16,

    outro_duration   = 2.5,
    outro_variations = [
        ("AMEN \U0001f64f",       "FOLLOW FOR DAILY FAITH"),
        ("GOD BLESS YOU",         "SUBSCRIBE FOR MORE MESSAGES"),
        ("TYPE AMEN",             "IF YOU BELIEVE"),
        ("KEEP THE FAITH",        "FOLLOW FOR MORE"),
        ("SHARE THIS",            "WITH SOMEONE WHO NEEDS IT"),
    ],

    sound_impact = "cinematic_impact.mp3",
    sound_whoosh = "rise_whoosh.mp3",

    script_tone       = "emotional Christian motivational",
    curiosity_words   = [
        "secret", "hidden", "revealed", "what if", "imagine",
        "you are not alone", "god is", "god knows", "god sees",
        "this verse", "breakthrough", "miracle", "faith",
        "answered prayer", "god is working", "don't ignore this",
    ],
    open_loop_phrases = [
        "but then", "the weird part", "what happened next",
        "here's the twist", "nobody expected",
    ],
    structure_keywords = {
        "pain":   ["pain", "struggle", "hurt", "broken", "hard", "giving up"],
        "lesson": ["learn", "truth", "purpose", "prepare", "shape", "teach"],
        "hope":   ["hope", "breakthrough", "closer", "change", "light", "restore"],
        "verse":  ["verse says", "scripture", "romans", "jeremiah", "psalm",
                   "proverbs", "john", "isaiah", "matthew", "philippians"],
    },
    default_keywords = [
        "golden light rays", "dramatic sky clouds", "person praying silhouette",
        "sunrise mountain", "cross church light", "hands prayer",
        "walking path light", "dove flying sky", "open bible light",
        "waterfall nature peaceful",
    ],

    voice_name  = "en-US-ChristopherNeural",
    voice_rate  = "+10%",
    voice_pitch = "+5Hz",

    system_prompt_suffix = (
        "Include ONE Bible verse naturally. "
        "Structure: pain/struggle → lesson/purpose → hope → verse."
    ),
))


# ============================================================
# ── NICHE 2: Fitness Motivation ──────────────────────────────
# ============================================================

register(NicheConfig(
    slug         = "fitness_motivation",
    display_name = "Fitness Motivation",

    primary_color    = "0xFF4500",   # orange-red
    secondary_color  = "0xFFFFFF",
    bg_color_dark    = "0x0f0a00",
    bg_color_warm    = "0x1a0800",
    font_name        = "Anton",
    watermark_symbol = "\u26a1",     # ⚡

    intro_duration   = 1.5,
    intro_max_chars  = 14,

    outro_duration   = 2.0,
    outro_variations = [
        ("FOLLOW FOR",          "DAILY WORKOUTS"),
        ("DROP A FIRE",         "IF YOU NEEDED THIS"),
        ("TAG SOMEONE",         "WHO NEEDS TO HEAR THIS"),
        ("NO EXCUSES",          "FOLLOW FOR MORE"),
        ("SAVE THIS",           "FOR YOUR NEXT WORKOUT"),
    ],

    sound_impact = "impact_hard.mp3",
    sound_whoosh = "whoosh_fast.mp3",

    script_tone       = "high-energy fitness motivational",
    curiosity_words   = [
        "secret", "hidden", "mistake", "transform", "burn", "never",
        "science says", "most people", "only 1%", "no one tells you",
        "fastest way", "proven", "results",
    ],
    open_loop_phrases = [
        "but here's the thing", "most people quit here",
        "the secret is", "what nobody tells you",
    ],
    structure_keywords = {
        "pain":   ["tired", "weak", "stuck", "plateau", "giving up", "slow"],
        "lesson": ["train", "discipline", "habit", "consistent", "method"],
        "hope":   ["stronger", "results", "transform", "goal", "achieve"],
        "hook":   ["reps", "sets", "protein", "calories", "muscle"],
    },
    default_keywords = [
        "gym workout", "running athlete", "muscle training",
        "sunrise run", "weight lifting", "sports motivation",
        "athletic performance", "bodybuilder training",
        "boxing workout", "outdoor exercise",
    ],

    voice_name  = "en-US-GuyNeural",
    voice_rate  = "+15%",
    voice_pitch = "+0Hz",

    system_prompt_suffix = (
        "Be punchy and high-energy. "
        "Include a specific fitness tip or stat. "
        "End with a call-to-action challenge."
    ),
))


# ============================================================
# ── NICHE 3: Mental Health & Mindfulness ─────────────────────
# ============================================================

register(NicheConfig(
    slug         = "mental_health",
    display_name = "Mental Health & Mindfulness",

    primary_color    = "0x7EB8F7",   # soft blue
    secondary_color  = "0xFFFFFF",
    bg_color_dark    = "0x050a14",
    bg_color_warm    = "0x071020",
    font_name        = "Anton",
    watermark_symbol = "\u2728",     # ✨

    intro_duration   = 2.0,
    intro_max_chars  = 18,

    outro_duration   = 3.0,
    outro_variations = [
        ("YOU ARE NOT ALONE",   "FOLLOW FOR DAILY SUPPORT"),
        ("SAVE THIS",           "FOR HARD DAYS"),
        ("SHARE WITH SOMEONE",  "WHO NEEDS THIS TODAY"),
        ("BE KIND TO YOURSELF", "FOLLOW FOR MORE"),
        ("YOU GOT THIS",        "ONE DAY AT A TIME"),
    ],

    sound_impact = "soft_chime.mp3",
    sound_whoosh = "breeze_whoosh.mp3",

    script_tone       = "calm, empathetic, reassuring",
    curiosity_words   = [
        "anxiety", "burnout", "overthinking", "heal", "inner peace",
        "trauma", "self-love", "boundaries", "toxic", "therapy",
        "dopamine", "cortisol", "nervous system", "triggers",
    ],
    open_loop_phrases = [
        "and here's why", "the real reason", "what actually helps",
        "most people don't know", "science explains",
    ],
    structure_keywords = {
        "pain":   ["anxiety", "stress", "overwhelmed", "exhausted", "struggling"],
        "lesson": ["understand", "recognize", "heal", "practice", "mindful"],
        "hope":   ["peace", "calm", "better", "recover", "thrive", "balance"],
        "tip":    ["breathe", "journal", "therapy", "rest", "self-care"],
    },
    default_keywords = [
        "peaceful nature meditation", "calm ocean waves", "forest walk",
        "sunrise yoga", "breathing exercise", "mindfulness person",
        "peaceful sky clouds", "candle meditation", "journaling person",
        "self care morning routine",
    ],

    voice_name  = "en-US-JennyNeural",
    voice_rate  = "-5%",
    voice_pitch = "-2Hz",

    system_prompt_suffix = (
        "Use a calm, empathetic tone. "
        "Include one practical tip. "
        "Never be alarmist — always end with hope."
    ),
))


# ============================================================
# ── NICHE 4: Business & Wealth ───────────────────────────────
# ============================================================

register(NicheConfig(
    slug         = "business_wealth",
    display_name = "Business & Wealth",

    primary_color    = "0xFFD700",   # gold
    secondary_color  = "0xFFFFFF",
    bg_color_dark    = "0x080808",
    bg_color_warm    = "0x0f0f00",
    font_name        = "Anton",
    watermark_symbol = "\U0001f4b0",  # 💰

    intro_duration   = 1.5,
    intro_max_chars  = 15,

    outro_duration   = 2.0,
    outro_variations = [
        ("FOLLOW FOR",          "DAILY MONEY TIPS"),
        ("SAVE THIS",           "YOU WILL NEED IT"),
        ("SHARE WITH A FRIEND", "WHO WANTS TO BE RICH"),
        ("COMMENT YOUR GOAL",   "BELOW"),
        ("FOLLOW NOW",          "THANK ME LATER"),
    ],

    sound_impact = "cash_register.mp3",
    sound_whoosh = "rise_whoosh.mp3",

    script_tone       = "confident, direct, wealth-focused",
    curiosity_words   = [
        "rich", "wealthy", "millionaire", "passive income", "invest",
        "most people", "banks don't tell you", "secret", "compound",
        "assets", "liabilities", "cash flow", "mindset", "broke",
    ],
    open_loop_phrases = [
        "here's the truth", "rich people know", "poor people think",
        "the difference is", "most people miss this",
    ],
    structure_keywords = {
        "pain":   ["broke", "debt", "poor", "struggling", "paycheck"],
        "lesson": ["invest", "asset", "passive", "compound", "mindset"],
        "hope":   ["rich", "wealthy", "freedom", "retire", "million"],
        "stat":   ["percent", "million", "billion", "years", "monthly"],
    },
    default_keywords = [
        "businessman success", "luxury lifestyle", "money cash",
        "stock market chart", "entrepreneur working",
        "office skyscraper", "luxury car city",
        "investment growth", "rich lifestyle", "startup team",
    ],

    voice_name  = "en-US-GuyNeural",
    voice_rate  = "+8%",
    voice_pitch = "+0Hz",

    system_prompt_suffix = (
        "Include one specific money fact or statistic. "
        "Be direct — no fluff. "
        "End with an action step the viewer can take today."
    ),
))


# ============================================================
# ── NICHE 5: Relationships & Love ────────────────────────────
# ============================================================

register(NicheConfig(
    slug         = "relationships",
    display_name = "Relationships & Love",

    primary_color    = "0xFF69B4",   # hot pink
    secondary_color  = "0xFFFFFF",
    bg_color_dark    = "0x14050a",
    bg_color_warm    = "0x1a0510",
    font_name        = "Anton",
    watermark_symbol = "\u2764",     # ❤

    intro_duration   = 1.8,
    intro_max_chars  = 16,

    outro_duration   = 2.5,
    outro_variations = [
        ("FOLLOW FOR",          "DAILY RELATIONSHIP TIPS"),
        ("SAVE THIS",           "FOR SOMEONE YOU LOVE"),
        ("TAG YOUR PARTNER",    "RIGHT NOW"),
        ("SHARE IF YOU AGREE",  ""),
        ("FOLLOW FOR MORE",     "LOVE ADVICE"),
    ],

    sound_impact = "soft_impact.mp3",
    sound_whoosh = "breeze_whoosh.mp3",

    script_tone       = "warm, relatable, emotionally resonant",
    curiosity_words   = [
        "love", "toxic", "attachment", "red flag", "green flag",
        "narcissist", "trauma bond", "real love", "soulmate",
        "communication", "trust", "boundaries", "healing",
    ],
    open_loop_phrases = [
        "here's the truth", "most people don't realize",
        "healthy relationships", "this is why",
    ],
    structure_keywords = {
        "pain":   ["hurt", "toxic", "lonely", "heartbreak", "betrayal"],
        "lesson": ["communicate", "boundaries", "trust", "respect", "heal"],
        "hope":   ["love", "happy", "healthy", "together", "grow", "thrive"],
        "tip":    ["partner", "relationship", "date", "couple", "together"],
    },
    default_keywords = [
        "couple sunset", "romantic dinner", "couple walking",
        "love heart", "wedding couple", "hands holding",
        "couple laughing", "family together", "romantic landscape",
        "couple embrace",
    ],

    voice_name  = "en-US-JennyNeural",
    voice_rate  = "+5%",
    voice_pitch = "+3Hz",

    system_prompt_suffix = (
        "Be relatable and emotionally warm. "
        "Include one psychology-backed relationship insight. "
        "End with a reflective question."
    ),
))


# ============================================================
# ACTIVE NICHE SELECTOR
# ============================================================

def get_active_niche() -> NicheConfig:
    """
    Returns the currently active niche.
    Reads from settings.py ACTIVE_NICHE if available,
    otherwise defaults to christian_motivation.
    """
    try:
        from config.settings import ACTIVE_NICHE
        return get_niche(ACTIVE_NICHE)
    except (ImportError, KeyError, AttributeError):
        return get_niche("christian_motivation")


if __name__ == "__main__":
    print(f"Registered niches: {list_niches()}\n")
    for slug, cfg in NICHES.items():
        print(f"  {cfg.display_name}")
        print(f"    Voice     : {cfg.voice_name}")
        print(f"    Color     : {cfg.primary_color}")
        print(f"    Keywords  : {cfg.default_keywords[:3]}")
        print(f"    Outros    : {len(cfg.outro_variations)}")
        print()