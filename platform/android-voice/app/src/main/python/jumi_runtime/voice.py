"""Voice input/output and speech processing.

Language detection and normalisation for the three input modes Jumi must
handle: Bangla script, Banglish (Bangla in Latin letters), and English.

This module does NOT do ASR or TTS - those are Android platform services
(android.speech.SpeechRecognizer / TextToSpeech) reached from Kotlin. What
lives here is the text-side work that must be identical on every platform:
detecting the language, normalising the transcript, and choosing the reply
language.

Banglish detection is a token-vote, not a guess: a transcript is Banglish
when it contains Latin-script Bangla function words and no Bangla script.
That is deterministic and testable, which matters because a wrong language
choice makes Jumi answer in the wrong language.
"""

from __future__ import annotations

import re
import unicodedata

BANGLA_RANGE = (0x0980, 0x09FF)

# High-frequency Banglish function words. Deliberately small and specific:
# a broad list would misclassify English sentences that happen to contain
# one borrowed word.
BANGLISH_MARKERS = frozenset(
    {
        "ami", "tumi", "apni", "amar", "tomar", "ki", "kemon", "kore", "koro",
        "korbo", "korte", "kotha", "bolo", "bolun", "dao", "dite", "hobe",
        "hoy", "hoyeche", "hoyni", "na", "nai", "ache", "achhe", "nei",
        "ekta", "koto", "kothay", "keno", "kivabe", "bhai", "vai", "dada",
        "khub", "onek", "valo", "bhalo", "kharap", "ekhon", "pore", "ager",
        "likhe", "lekho", "rakho", "rakhbo", "dekho", "dekhao", "chai",
        "lagbe", "hobe", "kaj", "kajta", "shobdo", "shobdo", "bazar",
        "hisab", "taka", "tk", "kemon", "achen", "asen",
    }
)

# Words that are Banglish markers but also common English words. Excluded
# from the vote so "note" or "na" alone cannot flip an English sentence.
AMBIGUOUS = frozenset({"na", "no", "note", "tk", "pore", "kaj", "ache"})


def has_bangla_script(text: str) -> bool:
    return any(BANGLA_RANGE[0] <= ord(ch) <= BANGLA_RANGE[1] for ch in text)


def detect_language(text: str) -> str:
    """Return 'bn', 'banglish', or 'en'.

    Order matters: Bangla script wins outright, then a Banglish token vote,
    then English.
    """
    if not isinstance(text, str) or not text.strip():
        return "en"
    if has_bangla_script(text):
        return "bn"

    tokens = re.findall(r"[a-z']+", text.lower())
    if not tokens:
        return "en"
    votes = sum(1 for t in tokens if t in BANGLISH_MARKERS and t not in AMBIGUOUS)
    # Two independent markers, or one marker in a very short utterance.
    if votes >= 2 or (votes == 1 and len(tokens) <= 3):
        return "banglish"
    return "en"


def normalize(text: str) -> str:
    """Normalise a transcript without changing its meaning.

    NFC so Bangla conjuncts compare equal, whitespace collapsed, control
    characters stripped. No transliteration: turning Banglish into Bangla
    script is a model job, not a regex job, and doing it here would corrupt
    names.
    """
    if not isinstance(text, str):
        return ""
    out = unicodedata.normalize("NFC", text)
    out = "".join(ch for ch in out if ch == "\n" or not unicodedata.category(ch).startswith("C"))
    out = re.sub(r"[ \t]+", " ", out)
    return out.strip()


def reply_language(requested: str, detected: str) -> str:
    """Which language to answer in.

    An explicit user preference wins; otherwise mirror the input. Banglish
    input gets a Bangla-script reply, because that is what a Bangla-first
    assistant should do.
    """
    if requested in ("bn", "en"):
        return requested
    if detected == "bn":
        return "bn"
    if detected == "banglish":
        return "bn"
    return "en"


def is_bangla_first(text: str) -> bool:
    return detect_language(text) in ("bn", "banglish")
