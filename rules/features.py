"""Stage 1a: cheap per-line features from lexicon cues (config/lexicon.yaml)."""
from __future__ import annotations

import re

from common import config
from common.io import contains_any

DIGITS = re.compile(r"\d(?:[\s-]?\d){5,}")


def line_features(line: dict) -> dict:
    lx = config.lexicon()
    t = line["norm_text"]
    f = {
        "gap": line["gap"],
        "greeting": bool(contains_any(t, lx["greeting"])),
        "closing_r": bool(contains_any(t, lx["closing_receptionist"])),
        "closing_v": bool(contains_any(t, lx["closing_visitor"])),
        "opener": bool(contains_any(t, lx["visitor_opener"])),
        "phone_open": bool(contains_any(t, lx["phone_open"])),
        "phone_close": bool(contains_any(t, lx["phone_close"])),
        "staff": bool(contains_any(t, lx["staff_address"])),
        "background": bool(contains_any(t, lx["background"])),
        "question": "?" in t,
        "digits": bool(DIGITS.search(line["raw_text"])),
        "inaudible": "[inaudible]" in t,
        "r_score": sum(c in t for c in lx["receptionist_cues"]),
        "v_score": sum(c in t for c in lx["visitor_cues"]),
        "companion": bool(contains_any(t, lx["companion_cues"])),
        "name_request": bool(contains_any(t, lx["name_request"])),
        "n_words": len(t.split()),
    }
    return f


def add_features(lines: list[dict]) -> None:
    for ln in lines:
        ln["f"] = line_features(ln)
