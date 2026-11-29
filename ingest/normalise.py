"""Stage 0b: norm_text (lowercase, ASR fixes, number words) and a light language tag."""
from __future__ import annotations

import re

from common import config

HINDI_MARKERS = {"hai", "hain", "kya", "nahi", "aap", "aapka", "aapki", "mera", "mujhe", "kar", "lete", "theek",
                 "baithiye", "bataiye", "abhi", "kitna", "haan", "ji", "ke", "ka", "ki", "se", "me", "hoon", "tha", "bhi"}
KANNADA_MARKERS = {"nanage", "ide", "eshtu", "aagutte", "sari", "kootkoltini", "banni", "heli", "swalpa", "kootkolli", "hesaru", "namaskara", "nanna"}
TELUGU_MARKERS = {"naaku", "undi", "entha", "avutundi", "sare", "kurchuntanu", "randi", "cheppandi", "konchem", "kurchondi", "peru", "namaskaram", "naa"}
EN_MARKERS = {"the", "you", "your", "is", "are", "we", "i", "have", "please", "can", "my", "for", "it", "today", "will"}
WORD = re.compile(r"[a-z']+")


def norm_text(text: str) -> str:
    t = text.lower()
    for wrong, right in config.asr()["fix"].items():
        t = t.replace(wrong, right)
    words = config.asr()["number_words"]
    t = " ".join(words.get(w, w) for w in t.split())
    return t


def language_tag(text: str) -> str:
    words = WORD.findall(text.lower())
    if not words:
        return "none"
    kn = sum(w in KANNADA_MARKERS for w in words)
    te = sum(w in TELUGU_MARKERS for w in words)
    hi = sum(w in HINDI_MARKERS for w in words)
    en = sum(w in EN_MARKERS for w in words)
    if kn >= 2 or (kn and kn >= te and kn >= hi):
        return "kannada"
    if te >= 2 or (te and te >= hi):
        return "telugu"
    if hi and en:
        return "hinglish"
    if hi:
        return "hindi_latin"
    return "english"
