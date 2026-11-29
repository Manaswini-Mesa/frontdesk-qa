"""Step 2: render a card into a labelled dialogue.

The default renderer is a deterministic template renderer driven by the phrase banks
in config/generator.yaml. It only emits behaviours the card lists. An optional LLM
renderer (render_with_llm) rewrites the template dialogue more naturally when an
API key is available; its output must pass validate.py like any other render.
"""
from __future__ import annotations

import random

from common import config


def _fill(text: str, card: dict, rng: random.Random, extra: dict | None = None) -> str:
    g = config.generator()
    biz = g["businesses"][card["business_type"]]
    rname = next(r["name"] for r in g["clinics"][card["clinic"]]["roster"] if r["id"] == card["receptionist_id"])
    values = {
        "name": card["persona"]["name"], "surname": card["persona"]["surname"], "phone": card["persona"]["phone"],
        "concern": card.setdefault("_concern", rng.choice(biz["concerns"])),
        "plan_stage": card.setdefault("_plan_stage", rng.choice(biz["plan_stages"])),
        "rname": rname, "n": rng.randint(10, 60), "m": rng.randint(1, 4),
    }
    values.update(extra or {})
    return text.format(**values)


class _Builder:
    def __init__(self, card: dict, rng: random.Random):
        self.card, self.rng, self.turns = card, rng, []
        self.visitor_role = "VISITOR"

    def say(self, role: str, bank_or_text, *tags, delay=None, kind="visitor"):
        text = self.rng.choice(bank_or_text) if isinstance(bank_or_text, list) else bank_or_text
        text = _fill(text, self.card, self.rng)
        if delay is None:
            delay = self.rng.randint(3, 9)
        self.turns.append({"role": role, "text": text, "tags": list(tags), "delay": delay, "kind": kind})

    def R(self, bank, *tags, delay=None):
        self.say("RECEPTIONIST", bank, *tags, delay=delay)

    def V(self, bank, *tags, delay=None):
        self.say(self.visitor_role, bank, *tags, delay=delay)


def render_template(card: dict, attempt: int = 0) -> list[dict]:
    from generator.cards import rng_for
    rng = rng_for("render", card["card_id"], attempt)
    g = config.generator()
    ph = g["phrases"]
    biz = g["businesses"][card["business_type"]]
    b = _Builder(card, rng)
    new = card["visitor_type"] == "new"

    # --- opening ------------------------------------------------------------
    plain_opener = rng.random() < 0.25
    if card["receptionist_first"]:
        b.R(ph["greeting"], "greeting", "first_response", delay=0)
    if card["companion"]:
        b.say("COMPANION", ph["companion_intro"], "opener", "visitor_type_cue_companion", delay=0 if not card["receptionist_first"] else 4)
    elif new:
        b.V(ph["opener_plain"] if plain_opener else ph["opener_new"], "opener", *([] if plain_opener else ["visitor_type_cue"]),
            delay=0 if not card["receptionist_first"] else 4)
    else:
        b.V(ph["opener_plain"] if plain_opener else ph["opener_returning"], "opener", *([] if plain_opener else ["visitor_type_cue"]),
            delay=0 if not card["receptionist_first"] else 4)

    if card["walk_out"]:
        half = card["wait_seconds"] // 2
        b.V(ph["walk_out_wait"], "walk_out", delay=half)
        b.V(ph["walk_out_leave"], "walk_out", delay=card["wait_seconds"] - half)
        return b.turns

    if not card["receptionist_first"]:
        first = ""
        if card["wait_seconds"] > 60 and card["apology_after_wait"]:
            first = rng.choice(ph["apology"]) + " "
            tags = ["first_response", "apology"]
        else:
            tags = ["first_response"]
        if card["greeted"]:
            first += rng.choice(ph["greeting"])
            tags.append("greeting")
        else:
            first += rng.choice(ph["neutral_first"])
        b.R(first, *tags, delay=card["wait_seconds"])

    if card["curt_line"]:
        b.R(ph["curt"], "curt")

    # --- intake / recognition ---------------------------------------------------
    if new:
        if card["concern_asked"]:
            b.R(ph["concern_ask"], "concern_ask")
            reply = rng.choice(ph["concern_reply"])
            if plain_opener and not card["companion"]:
                reply = "Pehli baar aayi hoon. " + reply
                b.V(reply, "concern_reply", "visitor_type_cue")
            else:
                b.V(reply, "concern_reply")
        elif plain_opener and not card["companion"]:
            b.V("Pehli baar aayi hoon, {concern} ke liye.", "visitor_type_cue")
        if card["details_captured"] or rng.random() < 0.5:
            b.R(ph["name_ask"], "name_ask")
            b.say("COMPANION" if card["companion"] else "VISITOR", ph["name_reply"], "name_reply", delay=rng.randint(2, 5))
        if card["details_captured"]:
            b.R(ph["phone_ask"], "phone_ask")
            b.V(ph["phone_reply"], "phone_reply", delay=rng.randint(2, 6))
    else:
        if plain_opener and not card["companion"]:
            b.V("Follow-up hai, last time aayi thi.", "visitor_type_cue")
        b.R(ph["name_ask"], "name_ask")
        b.say("COMPANION" if card["companion"] else "VISITOR", ph["name_reply"], "name_reply", delay=rng.randint(2, 5))
        if card["record_looked_up"]:
            b.R(ph["record_lookup"], "record_lookup", delay=rng.randint(4, 10))
        if card["plan_stage_acknowledged"]:
            b.R(ph["plan_ack"], "plan_ack", delay=rng.randint(5, 12))

    if "staff" in card["interruptions"]:
        exchange = rng.choice(ph["staff_interrupt"])
        for role, text in exchange:
            b.say(role, text, "staff_interrupt", kind="staff")

    # --- anchor action ---------------------------------------------------------------
    if card["self_request"]:
        b.V(biz["anchor_self_request"], "self_request")
        b.R(ph["agree_self_request"], "agree_self_request")
    elif card["anchor_offered"]:
        if card["anchor_wrong_type"]:
            bank, tag = biz["anchor_wrong"], "anchor_offer_wrong"
        elif new:
            bank = biz["anchor_new_paraphrase"] if card["anchor_paraphrase"] else biz["anchor_new_keyword"]
            tag = "anchor_offer"
        else:
            bank = biz["anchor_returning_paraphrase"] if card["anchor_paraphrase"] else biz["anchor_returning"]
            tag = "anchor_offer"
        extra = ["asr_keyword"] if "asr_keyword" in card["hard_cases"] else []
        extra += ["inaudible_target"] if card["inaudible_anchor"] else []
        b.R(bank, tag, *extra)
        if card["anchor_declined"]:
            b.V(ph["decline"], "decline")
            b.R(ph["decline_ack"], "decline_ack")
        else:
            b.V(ph["accept"], "accept")
    if new and card["next_step_explained"]:
        b.R(ph["next_step"], "next_step")

    # --- questions --------------------------------------------------------------------
    if card["has_question"]:
        qas = rng.sample(biz["qa"], k=1 if rng.random() < 0.7 else 2)
        for i, qa in enumerate(qas):
            b.V(qa["q"], "question")
            answered = card["questions_answered"] or i < len(qas) - 1
            if answered:
                b.R(qa["a"] if rng.random() < 0.7 else qa["route"], "answer")
            else:
                b.R(ph["dont_know"], "dont_know")

    if card["sarcasm"]:
        b.R(ph["sarcasm"], "sarcasm")

    b.R(ph["closing_r"], "closing")
    b.V(ph["closing_v"], "closing_v")

    if card["language_mix"] == "regional":
        _regionalise(b, card, rng)
    return b.turns


def _regionalise(b: _Builder, card: dict, rng: random.Random) -> None:
    lang = config.generator()["clinics"][card["clinic"]]["regional_language"]
    bank = config.generator()["regional"][lang]
    for t in b.turns:
        if t["role"] == "VISITOR" and ("opener" in t["tags"] or "closing_v" in t["tags"]):
            if "opener" in t["tags"]:
                t["text"] = _fill(bank["visitor"][0], card, rng)
                t["tags"] = [x for x in t["tags"] if x != "visitor_type_cue"] + ["regional"]
            else:
                t["text"] = _fill(bank["visitor"][2], card, rng)
                t["tags"].append("regional")
    first_r = next((t for t in b.turns if t["role"] == "RECEPTIONIST" and "greeting" in t["tags"]), None)
    if first_r is not None and "apology" not in first_r["tags"] and rng.random() < 0.5:
        t = first_r
        t["text"] = _fill(bank["receptionist"][0], card, rng)
        t["tags"].append("regional")
