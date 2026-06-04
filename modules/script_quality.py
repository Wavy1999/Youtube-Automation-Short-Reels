"""
Viral Script Engine v2 - Refactored System
Clean architecture for YouTube Shorts script validation + improvement.
Christian motivational niche — Pain → Lesson → Hope → Verse structure.
"""

import re
from dataclasses import dataclass, field
from typing import List, Dict, Optional

from modules.ai_engine import ask_ollama
from utils import get_logger

log = get_logger("viral_engine")


# ============================================================
# CONSTANTS
# ============================================================

MIN_WORDS         = 70
MAX_WORDS         = 130
IDEAL_HOOK_MAX    = 8      # words
MAX_AVG_SENTENCE  = 15     # words — pacing guard
APPROVAL_SCORE    = 80
RETRY_SCORE       = 60

CURIOSITY_WORDS = [
    "secret", "hidden", "revealed", "what if", "imagine",
    "you are not alone", "god is", "god knows", "god sees",
    "this verse", "breakthrough", "miracle", "faith",
    "answered prayer", "god is working", "don't ignore this",
]

OPEN_LOOP_PHRASES = [
    "but then", "the weird part", "what happened next",
    "here's the twist", "nobody expected",
]

FILLER_WORDS = [
    "basically", "actually", "literally", "kind of", "sort of",
    "you know", "um", "uh",
    # NOTE: "like" removed — too many false positives in faith content
]

# Structure keywords for check_structure()
_PAIN_KW    = ["pain", "struggle", "hurt", "broken", "hard", "giving up", "suffering", "lost"]
_LESSON_KW  = ["learn", "truth", "purpose", "prepare", "shape", "teach", "grow", "refine"]
_HOPE_KW    = ["hope", "breakthrough", "closer", "change", "light", "restore", "rise", "heal"]
_VERSE_KW   = ["verse says", "scripture", "romans", "jeremiah", "psalm", "proverbs",
               "john", "isaiah", "matthew", "philippians", "corinthians"]


# ============================================================
# DATA STRUCTURE
# ============================================================

@dataclass
class ScriptFeatures:
    word_count:      int
    sentence_count:  int
    hook_words:      int
    has_question:    bool
    filler_words:    List[str]
    curiosity_score: int
    open_loop:       bool
    avg_sentence_len: float


# ============================================================
# HELPERS
# ============================================================

def _split_sentences(text: str) -> List[str]:
    """Split on . ! ? and return non-empty fragments."""
    return [s.strip() for s in re.split(r"[.!?]+", text) if s.strip()]


def _has_filler(text: str) -> List[str]:
    """Return filler words found using whole-word matching."""
    lower = text.lower()
    return [w for w in FILLER_WORDS if re.search(rf"\b{re.escape(w)}\b", lower)]


# ============================================================
# FEATURE EXTRACTION
# ============================================================

def extract_features(script: str) -> ScriptFeatures:
    words     = script.split()
    sentences = _split_sentences(script)
    hook      = sentences[0] if sentences else ""

    avg_len = (
        sum(len(s.split()) for s in sentences) / len(sentences)
        if sentences else 0.0
    )

    # Engagement question — look in the last sentence, not a fixed char slice
    has_question = "?" in (sentences[-1] if sentences else "")

    return ScriptFeatures(
        word_count       = len(words),
        sentence_count   = len(sentences),
        hook_words       = len(hook.split()),
        has_question     = has_question,
        filler_words     = _has_filler(script),
        curiosity_score  = sum(1 for w in CURIOSITY_WORDS if w in script.lower()),
        open_loop        = any(p in script.lower() for p in OPEN_LOOP_PHRASES),
        avg_sentence_len = round(avg_len, 1),
    )


# ============================================================
# SCORING ENGINE  (max = 100)
# ============================================================

def score_script(f: ScriptFeatures) -> int:
    """
    Scoring breakdown (sums to exactly 100):
      Word count    20 pts
      Hook length   20 pts
      Question      15 pts
      Curiosity     15 pts  (3 pts each, capped at 5 matches)
      Open loop     15 pts
      Pacing        10 pts
      No filler      5 pts
    """
    score = 0

    if MIN_WORDS <= f.word_count <= MAX_WORDS:
        score += 20

    if f.hook_words <= IDEAL_HOOK_MAX:
        score += 20

    if f.has_question:
        score += 15

    score += min(f.curiosity_score * 3, 15)   # was *5 → max 20, now *3 → max 15

    if f.open_loop:
        score += 15

    if f.avg_sentence_len <= MAX_AVG_SENTENCE:
        score += 10

    if not f.filler_words:
        score += 5

    return score


# ============================================================
# ISSUE BUILDER
# ============================================================

def build_issues(f: ScriptFeatures) -> List[str]:
    issues = []

    if f.word_count < MIN_WORDS:
        issues.append(f"Too short ({f.word_count} words) — expand to {MIN_WORDS}–{MAX_WORDS}")
    elif f.word_count > MAX_WORDS:
        issues.append(f"Too long ({f.word_count} words) — trim to {MIN_WORDS}–{MAX_WORDS}")

    if f.hook_words > IDEAL_HOOK_MAX:
        issues.append(f"Hook too long ({f.hook_words} words) — cut to under {IDEAL_HOOK_MAX}")

    if not f.has_question:
        issues.append("Add an engagement question at the end")

    if f.filler_words:
        issues.append(f"Remove filler words: {', '.join(f.filler_words)}")

    if f.avg_sentence_len > MAX_AVG_SENTENCE:
        issues.append(
            f"Sentences too long (avg {f.avg_sentence_len:.1f} words) — "
            f"aim for under {MAX_AVG_SENTENCE}"
        )

    return issues


# ============================================================
# STRUCTURE CHECK  (Pain → Lesson → Hope → Verse)
# ============================================================

def check_structure(script: str) -> Dict:
    """
    Verify the Christian motivational four-part structure.
    Now wired into quality_gate so it affects the score.
    """
    lower = script.lower()

    pain_score   = sum(1 for w in _PAIN_KW   if w in lower)
    lesson_score = sum(1 for w in _LESSON_KW  if w in lower)
    hope_score   = sum(1 for w in _HOPE_KW    if w in lower)
    verse_score  = sum(1 for w in _VERSE_KW   if w in lower)

    return {
        "has_pain":    pain_score   >= 1,
        "has_lesson":  lesson_score >= 1,
        "has_hope":    hope_score   >= 1,
        "has_verse":   verse_score  >= 1,
        "total_score": pain_score + lesson_score + hope_score + verse_score,
        "missing": [
            label for label, present in [
                ("pain/struggle",  pain_score   >= 1),
                ("lesson/purpose", lesson_score >= 1),
                ("hope/blessing",  hope_score   >= 1),
                ("Bible verse",    verse_score  >= 1),
            ] if not present
        ],
    }


# ============================================================
# QUALITY GATE
# ============================================================

def quality_gate(script: str) -> Dict:
    f         = extract_features(script)
    score     = score_script(f)
    structure = check_structure(script)
    issues    = build_issues(f)

    # Add missing structure elements to issues
    if structure["missing"]:
        issues.append(f"Missing structure elements: {', '.join(structure['missing'])}")

    # Structure penalty — deduct 5 pts per missing element (max -20)
    structure_penalty = len(structure["missing"]) * 5
    final_score = max(0, score - structure_penalty)

    if final_score >= APPROVAL_SCORE:
        status = "approve"
    elif final_score >= RETRY_SCORE:
        status = "retry"
    else:
        status = "reject"

    approved = final_score >= APPROVAL_SCORE

    log.info(
        f"Script score: {final_score} (raw {score} - penalty {structure_penalty}) "
        f"| Status: {status}"
    )
    for issue in issues:
        log.debug(f"  ✗ {issue}")

    return {
        "score":     final_score,
        "raw_score": score,
        "status":    status,
        "approved":  approved,
        "issues":    issues,
        "structure": structure,
        "features":  f,
    }


# Alias used by older callers
validate_script = quality_gate


# ============================================================
# CLEAN AI OUTPUT
# ============================================================

def clean_script_output(text: str) -> str:
    """
    Strip AI preamble lines and normalise whitespace.
    Preserves intentional sentence breaks (does NOT join all lines).
    """
    bad_starts = (
        "here", "sure", "of course", "rewritten",
        "final", "this is", "below", "your script",
        "output:", "script:", "---",
    )

    cleaned_lines = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if any(stripped.lower().startswith(b) for b in bad_starts):
            continue
        cleaned_lines.append(stripped)

    # Join with single space but keep sentence-ending punctuation intact
    result = " ".join(cleaned_lines)
    result = re.sub(r"\s+", " ", result).strip()
    return result


# ============================================================
# AI REFINER
# ============================================================

def improve_script(
    script: str,
    issues: Optional[List[str]] = None,
) -> str:
    """
    Ask AI to fix specific issues.
    Uses the caller-supplied issues list if provided;
    otherwise derives them from the script.
    """
    f = extract_features(script)

    # Use caller-supplied issues if given, otherwise build fresh ones
    active_issues = issues if issues is not None else build_issues(f)

    if not active_issues:
        log.info("No issues to fix — returning original script")
        return script

    issues_text = "\n".join(f"- {i}" for i in active_issues)

    prompt = f"""You are a viral YouTube Shorts script optimizer for Christian motivational content.

TASK: Rewrite the script fixing ALL issues listed below.

ISSUES TO FIX:
{issues_text}

RULES:
- Output ONLY the script — no labels, no explanations, no preamble
- {MIN_WORDS}–{MAX_WORDS} words total
- Opening hook under {IDEAL_HOOK_MAX} words
- End with an engagement question
- Include ONE Bible verse naturally woven in
- Structure: pain/struggle → lesson/purpose → hope → Bible verse
- Emotional Christian motivational tone
- Short punchy sentences (avg under {MAX_AVG_SENTENCE} words)
- No filler words

CURRENT SCRIPT:
{script}

OUTPUT (script only):"""

    result = ask_ollama(prompt)
    cleaned = clean_script_output(result)

    if len(cleaned.split()) >= MIN_WORDS:
        log.info("Script improved by AI")
        return cleaned

    log.warning("AI improvement returned too-short result — keeping original")
    return script


# ============================================================
# AUTO IMPROVEMENT LOOP
# ============================================================

def auto_improve(script: str, max_attempts: int = 3) -> str:
    """
    Iteratively improve the script until it passes the quality gate
    or max_attempts is reached.

    Keeps the best-scoring version seen across all attempts,
    so a bad late iteration doesn't replace a good earlier one.
    """
    best_script = script
    best_score  = quality_gate(script)["score"]

    for attempt in range(1, max_attempts + 1):
        result  = quality_gate(script)
        log.info(f"Auto-improve attempt {attempt}/{max_attempts} — score {result['score']}")

        if result["status"] == "approve":
            log.info("Script approved — stopping early")
            return script

        # Pass the current issue list to the refiner
        improved = improve_script(script, issues=result["issues"])
        improved_result = quality_gate(improved)

        # Only adopt the improved version if it's actually better
        if improved_result["score"] > best_score:
            best_script = improved
            best_score  = improved_result["score"]
            log.info(f"  ✓ Score improved to {best_score}")
        else:
            log.info(f"  ✗ No improvement ({improved_result['score']} ≤ {best_score})")

        script = improved   # keep iterating from latest regardless

    log.info(f"Auto-improve done — best score: {best_score}")
    return best_script


# ============================================================
# MAIN (TEST)
# ============================================================

if __name__ == "__main__":
    test_script = (
        "This AI just replaced 1000 employees overnight. "
        "A major tech company deployed an AI system that handles support. "
        "Customer satisfaction went up by 30 percent. Nobody noticed. "
        "What job will AI replace next?"
    )

    print("=" * 60)
    print("Original Script:")
    print(test_script)

    result = quality_gate(test_script)
    print(f"\nScore: {result['score']}  |  Status: {result['status']}")
    print(f"Structure: {result['structure']}")
    if result["issues"]:
        print("Issues:")
        for i in result["issues"]:
            print(f"  ✗ {i}")

    print("\n" + "=" * 60)
    improved = auto_improve(test_script)
    print("Improved Script:")
    print(improved)

    final = quality_gate(improved)
    print(f"\nFinal Score: {final['score']}  |  Status: {final['status']}")