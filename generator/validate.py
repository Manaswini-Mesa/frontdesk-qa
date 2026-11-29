"""Step 3: re-derive every card flag from the rendered dialogue TEXT and compare.

The validator never reads turn tags; it matches receptionist/visitor lines against
the phrase banks. A mismatch means the render added or dropped a behaviour.
"""
from __future__ import annotations

import functools
import re

from common import config


@functools.lru_cache(maxsize=None)
def _pattern(template: str) -> re.Pattern:
    # literal parts must match exactly; {placeholders} match any filled value
    parts = re.split(r"\{[a-z_]+\}", template.lower())
    return re.compile(".+?".join(re.escape(p) for p in parts))


def _has(turns, role, bank) -> bool:
    pats = [_pattern(b) for b in bank]
    for t in turns:
        if role and t["role"] != role:
            continue
        text = t["text"].lower()
        if any(p.search(text) for p in pats):
            return True
    return False


def derive_flags(card: dict, turns: list[dict]) -> dict:
    g = config.generator()
    ph = g["phrases"]
    biz = g["businesses"][card["business_type"]]
    reg = g["regional"].get(g["clinics"][card["clinic"]]["regional_language"] or "", {})
    R = "RECEPTIONIST"
    greet_bank = ph["greeting"] + reg.get("receptionist", [])[:1]
    offer_bank = biz["anchor_new_keyword"] + biz["anchor_new_paraphrase"] + biz["anchor_returning"] + biz["anchor_returning_paraphrase"]
    flags = {
        "greeted": _has(turns, R, greet_bank),
        "concern_asked": _has(turns, R, ph["concern_ask"]),
        "details_captured": _has(turns, R, ph["phone_ask"]),
        "next_step_explained": _has(turns, R, ph["next_step"]),
        "anchor_offered": _has(turns, R, offer_bank + biz["anchor_wrong"]),
        "anchor_wrong_type": _has(turns, R, biz["anchor_wrong"]),
        "self_request": _has(turns, None, biz["anchor_self_request"]),
        "anchor_declined": _has(turns, None, ph["decline"]),
        "record_looked_up": _has(turns, R, ph["record_lookup"]),
        "plan_stage_acknowledged": _has(turns, R, ph["plan_ack"]),
        "curt_line": _has(turns, R, ph["curt"]),
        "sarcasm": _has(turns, R, ph["sarcasm"]),
        "apology_after_wait": _has(turns, R, ph["apology"]),
        "walk_out": _has(turns, None, ph["walk_out_leave"]),
    }
    return flags


CHECKED = ["greeted", "concern_asked", "details_captured", "next_step_explained", "anchor_offered",
           "anchor_wrong_type", "self_request", "anchor_declined", "record_looked_up",
           "plan_stage_acknowledged", "curt_line", "sarcasm", "apology_after_wait", "walk_out"]


def validate(card: dict, turns: list[dict]) -> list[str]:
    """Return the list of flags where render and card disagree (empty = valid)."""
    flags = derive_flags(card, turns)
    expected = dict(card)
    if card["visitor_type"] == "returning":
        expected["details_captured"] = False
    return [k for k in CHECKED if bool(flags[k]) != bool(expected[k])]
