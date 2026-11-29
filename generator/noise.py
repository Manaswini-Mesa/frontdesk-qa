"""Step 4: ASR-style noise. Operates on the day's line list before line ids exist.

Lines carrying evidence tags for a verdict are protected from truncation and random
[inaudible] so the card-derived truth stays judgeable; hard cases attack them on purpose.
"""
from __future__ import annotations

import random
import re

from common import config

PROTECTED = {"greeting", "concern_ask", "name_ask", "phone_ask", "anchor_offer", "anchor_offer_wrong",
             "record_lookup", "plan_ack", "answer", "dont_know", "curt", "sarcasm", "apology",
             "self_request", "agree_self_request", "first_response", "question", "visitor_type_cue",
             "decline", "next_step", "opener", "walk_out"}


def _mangle(text: str, word: str, choices: list[str], rng: random.Random) -> str:
    pattern = re.compile(re.escape(word), re.IGNORECASE)
    return pattern.sub(lambda _m: rng.choice(choices), text, count=1)


def apply_noise(lines: list[dict], rng: random.Random) -> list[dict]:
    g = config.generator()["noise"]
    asr = config.asr()
    conf, extra = asr["generator"], asr["generator_extra"]

    # 1. ASR confusions on domain words (forced on asr_keyword anchor lines)
    for ln in lines:
        low = ln["text"].lower()
        forced = "asr_keyword" in ln["tags"]
        for word, choices in conf.items():
            if word in low and (forced or rng.random() < g["asr_domain_word_rate"]):
                pool = choices + (extra.get(word, []) if forced else [])
                ln["text"] = _mangle(ln["text"], word, pool, rng)
                ln["noise"].append("asr")
                low = ln["text"].lower()

    # 2. forced inaudible for the inaudible hard case
    for ln in lines:
        if "inaudible_target" in ln["tags"]:
            ln["text"] = "[inaudible]"
            ln["noise"].append("inaudible")

    # 3. truncation and random inaudible on unprotected lines
    for ln in lines:
        if ln["segment_type"] == "VISITOR" and PROTECTED & set(ln["tags"]):
            continue
        r = rng.random()
        words = ln["text"].split()
        if r < g["truncation_rate"] and len(words) > 3:
            ln["text"] = " ".join(words[: max(2, int(len(words) * rng.uniform(0.5, 0.8)))])
            ln["noise"].append("truncated")
        elif r < g["truncation_rate"] + g["inaudible_rate"]:
            ln["text"] = "[inaudible]"
            ln["noise"].append("inaudible")

    # 4. merged-speaker lines (forced for merged_line cards, plus a random rate)
    merged: list[dict] = []
    i = 0
    while i < len(lines):
        a = lines[i]
        b = lines[i + 1] if i + 1 < len(lines) else None
        can = (b is not None and a["segment_id"] == b["segment_id"] and a["segment_type"] == "VISITOR"
               and a["role"] != b["role"] and b["t"] - a["t"] <= 9
               and "first_response" not in b["tags"] and "inaudible_target" not in a["tags"] + b["tags"])
        want = can and (("merged_line" in a["card_tags"] and not a.get("_merged_done"))
                        or rng.random() < g["merged_line_rate"])
        if want:
            m = dict(a)
            m["text"] = a["text"].rstrip(".") + " " + b["text"]
            m["role"] = "MIXED"
            m["tags"] = a["tags"] + b["tags"]
            m["noise"] = a["noise"] + b["noise"] + ["merged"]
            m["merged_roles"] = [a["role"], b["role"]]
            merged.append(m)
            for ln in lines:
                if ln["segment_id"] == a["segment_id"]:
                    ln["_merged_done"] = True
            i += 2
        else:
            merged.append(a)
            i += 1

    # 5. timestamp jitter, keeping order
    j = config.generator()["noise"]["timestamp_jitter_seconds"]
    prev = 0
    for ln in merged:
        t = ln["t"] + rng.randint(-j, j)
        t = max(t, prev)
        ln["t"] = t
        prev = t
    return merged
