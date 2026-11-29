"""Stage 0c: redaction into display_text. The UI and reports only ever see display_text."""
from __future__ import annotations

import re

from common import config

PHONE = re.compile(r"(?<!\d)(?:\+?91[\s-]?)?\d(?:[\s-]?\d){5,}(?!\d)")
STOP = {"mera", "naam", "hai", "my", "name", "is", "i'm", "nanna", "hesaru", "naa", "peru", "ji", "haan",
        "okay", "hello", "hi", "sir", "ma'am", "please", "thank", "you", "lumen", "clinics"}
NAME_AFTER = re.compile(r"((?i:mera naam|my name is|i'm|nanna hesaru|naa peru))\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)")


def redact_phone(text: str) -> str:
    return PHONE.sub("98XX-XXXX", text)


def redact_name_reply(text: str) -> str:
    """Line spoken right after a name request: capitalised tokens that are not stopwords become [NAME]."""
    def repl(m):
        return m.group(0) if m.group(0).lower() in STOP else "[NAME]"
    out = re.sub(r"\b[A-Z][a-z]+\b", repl, text)
    return re.sub(r"\[NAME\](\s+\[NAME\])+", "[NAME]", out)


def redact_lines(lines: list[dict]) -> None:
    """Adds display_text in place. Uses norm_text-independent rules so nothing leaks."""
    cues = config.lexicon()["name_request"]
    prev_requested = False
    for ln in lines:
        text = redact_phone(ln["raw_text"])
        text = NAME_AFTER.sub(lambda m: m.group(1) + " [NAME]", text)
        if prev_requested and len(text.split()) <= 6:
            text = redact_name_reply(text)
        ln["display_text"] = text
        prev_requested = any(c in ln["raw_text"].lower() for c in cues)
