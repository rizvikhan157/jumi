"""Bangla-first on-device emotion detection (video roadmap).

Lexicon-based, on-device, no model needed. Returns one of:
sad | angry | confused | excited | neutral
"""

from __future__ import annotations

_LEXICON: dict[str, tuple[str, ...]] = {
    "sad": ("mon kharap", "kosto", "dukkho", "sad", "tired", "klanto", "afflicted", "মন খারাপ", "কষ্ট", "দুঃখ"),
    "angry": ("rag", "angry", "birokto", "birokto", "rege", "boka", "রাগ", "বিরক্ত", "বোকা"),
    "confused": ("confused", "bujlam na", "bujhlam na", "ki bolo", "bujhte parlam na", "বুঝলাম না", "বুঝতে পারলাম না"),
    "excited": ("wow", "amazing", "great", "awesome", "finally", "bhai josh", "ওয়াও", "জোস", "দারুণ"),
}


def detect_emotion(text: str) -> str:
    t = str(text).lower()
    best, best_hits = "neutral", 0
    for emotion, words in _LEXICON.items():
        hits = sum(1 for w in words if w in t)
        if hits > best_hits:
            best, best_hits = emotion, hits
    return best
