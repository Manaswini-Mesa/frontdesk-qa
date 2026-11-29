"""Step 5: lay dialogues, phone calls, staff chatter and background on a day timeline,
strip labels into the raw transcript, and write ground truth separately."""
from __future__ import annotations

import json
import random

from common import config
from common.io import to_hms, to_seconds
from generator.cards import make_cards, rng_for, truth_verdicts
from generator.noise import apply_noise
from generator.render import _fill, render_template
from generator.validate import validate


def _line(t, text, role, seg, stype, parent=None, tags=None, card=None):
    return {"t": t, "text": text, "role": role, "segment_id": seg, "segment_type": stype,
            "parent_segment": parent, "tags": list(tags or []), "noise": [],
            "card_id": card["card_id"] if card else None, "card_tags": list(card["hard_cases"]) if card else []}


def _phone_call(card_like: dict, rng: random.Random, start: int, seg: str, parent: str | None, budget: int | None):
    ph = config.generator()["phrases"]
    lines, t = [], start
    n_mid = rng.randint(2, 4)
    texts = [rng.choice(ph["phone_open"])] + rng.sample(ph["phone_mid"], n_mid) + [rng.choice(ph["phone_close"])]
    gaps = [rng.randint(5, 11) for _ in texts]
    if budget is not None:
        while sum(gaps[1:]) > budget and len(texts) > 3:
            texts.pop(-2)
            gaps.pop(-2)
        scale = min(1.0, budget / max(1, sum(gaps[1:])))
        gaps = [max(4, int(x * scale)) for x in gaps]
    for i, text in enumerate(texts):
        if i:
            t += gaps[i]
        lines.append(_line(t, _fill(text, card_like, rng), "RECEPTIONIST_ON_PHONE", seg, "PHONE", parent, ["phone"]))
    return lines, t


def build_day(clinic: str, date: str) -> dict:
    g = config.generator()
    rubric = config.rubric_for_clinic(clinic)
    rng = rng_for("assemble", clinic, date)
    cards = make_cards(clinic, date)
    open_t = to_seconds(g["open_time"])
    lines: list[dict] = []
    segments: list[dict] = []
    render_log = {"cards": 0, "valid_first_try": 0, "valid": 0, "dropped": []}
    seg_n = {"v": 0, "p": 0, "s": 0, "b": 0}

    def new_seg(kind):
        seg_n[kind] += 1
        return f"{clinic}-{date}-{kind}{seg_n[kind]:03d}"

    cursor = open_t
    gaps = []
    nested_phone_budget = 0
    for card in cards:
        render_log["cards"] += 1
        turns = None
        for attempt in range(3):
            candidate = render_template(card, attempt)
            if not validate(card, candidate):
                turns = candidate
                render_log["valid"] += 1
                if attempt == 0:
                    render_log["valid_first_try"] += 1
                break
        if turns is None:
            render_log["dropped"].append({"card_id": card["card_id"], "mismatch": validate(card, candidate)})
            continue
        if "back_to_back" in card["hard_cases"]:
            start = cursor + rng.randint(3, 15)
        else:
            start = max(card["arrival_time"], cursor + rng.randint(25, 90))
        if start - cursor > 150:
            gaps.append((cursor, start))
        seg = new_seg("v")
        t = start
        seg_lines = []
        first_visitor_t = None
        for turn in turns:
            t += turn["delay"]
            if turn["kind"] == "staff":
                sseg = card.setdefault("_staff_seg", new_seg("s"))
                seg_lines.append(_line(t, turn["text"], turn["role"], sseg, "STAFF", seg, turn["tags"], card))
                continue
            if first_visitor_t is None and turn["role"] in ("VISITOR", "COMPANION"):
                first_visitor_t = t
            seg_lines.append(_line(t, turn["text"], turn["role"], seg, "VISITOR", None, turn["tags"], card))
        if "phone" in card["interruptions"]:
            # receptionist takes a call while the visitor waits
            first_r = next(l for l in seg_lines if "first_response" in l["tags"])
            budget = first_r["t"] - first_visitor_t - 12
            pseg = new_seg("p")
            plines, _ = _phone_call(card, rng, first_visitor_t + 6, pseg, seg, budget)
            seg_lines += plines
            nested_phone_budget += 1
        lines += seg_lines
        segments.append({"segment_id": seg, "clinic": clinic, "date": date, "type": "VISITOR",
                         "visitor_type": card["visitor_type"].upper(), "receptionist_id": card["receptionist_id"],
                         "hard_cases": card["hard_cases"], "card_id": card["card_id"], "parent_segment": None,
                         "wait_seconds_card": card["wait_seconds"], "card": {k: v for k, v in card.items() if not k.startswith("_")}})
        if "_staff_seg" in card:
            segments.append({"segment_id": card["_staff_seg"], "clinic": clinic, "date": date, "type": "STAFF",
                             "parent_segment": seg, "visitor_type": None, "receptionist_id": card["receptionist_id"], "hard_cases": []})
        if "phone" in card["interruptions"]:
            segments.append({"segment_id": pseg, "clinic": clinic, "date": date, "type": "PHONE",
                             "parent_segment": seg, "visitor_type": None, "receptionist_id": card["receptionist_id"], "hard_cases": []})
        cursor = max(l["t"] for l in seg_lines)

    # standalone phone calls and staff chatter in the gaps between visitors
    vol = g["volumes"]
    n_phone = vol["phone_calls_per_day"] - nested_phone_budget
    rng.shuffle(gaps)
    events = ["phone"] * max(0, n_phone) + ["staff"] * vol["staff_chatter_per_day"]
    for kind, (g0, g1) in zip(events, gaps):
        start = g0 + rng.randint(15, 40)
        recept = config.receptionist_at(clinic, start)
        card_like = {"card_id": "x", "clinic": clinic, "business_type": config.pipeline()["clinics"][clinic]["business_type"],
                     "receptionist_id": recept, "hard_cases": [],
                     "persona": {"name": rng.choice(g["people"]["first_names"]), "surname": "", "phone": f"98{rng.randint(100, 999)} {rng.randint(10000, 99999)}"}}
        if kind == "phone":
            seg = new_seg("p")
            plines, _ = _phone_call(card_like, rng, start, seg, None, g1 - start - 20)
            lines += plines
            segments.append({"segment_id": seg, "clinic": clinic, "date": date, "type": "PHONE", "parent_segment": None,
                             "visitor_type": None, "receptionist_id": recept, "hard_cases": []})
        else:
            seg = new_seg("s")
            exchange = rng.choice(g["phrases"]["staff_chatter"])
            t = start
            for role, text in exchange:
                lines.append(_line(t, _fill(text, card_like, rng), role, seg, "STAFF"))
                t += rng.randint(3, 7)
            segments.append({"segment_id": seg, "clinic": clinic, "date": date, "type": "STAFF", "parent_segment": None,
                             "visitor_type": None, "receptionist_id": recept, "hard_cases": []})

    lines.sort(key=lambda l: (l["t"], 0 if l["segment_type"] == "VISITOR" else 1))

    # background lines (TV, token calls) sprinkled through the day
    n_bg = max(3, int(len(lines) * g["noise"]["background_line_rate"]))
    bg_lines = []
    for _ in range(n_bg):
        anchor = rng.choice(lines)
        seg = new_seg("b")
        text = _fill(rng.choice(g["phrases"]["background"]), {"card_id": "x", "clinic": clinic, "business_type": "skin_hair",
                     "receptionist_id": config.roster(clinic)[0]["id"], "persona": {"name": "", "surname": "", "phone": ""}}, rng)
        parent = anchor["segment_id"] if anchor["segment_type"] == "VISITOR" else None
        bg_lines.append(_line(anchor["t"] + 1, text, "BACKGROUND", seg, "BACKGROUND", parent, ["background"]))
        segments.append({"segment_id": seg, "clinic": clinic, "date": date, "type": "BACKGROUND", "parent_segment": parent,
                         "visitor_type": None, "receptionist_id": None, "hard_cases": []})
    lines = sorted(lines + bg_lines, key=lambda l: l["t"])

    lines = apply_noise(lines, rng_for("noise", clinic, date))

    # assign stable ids
    fmt = config.pipeline()["ingest"]["line_id_format"]
    for n, ln in enumerate(lines, start=1):
        ln["line_id"] = fmt.format(clinic=clinic, date=date.replace("-", ""), n=n)
        ln["ts"] = to_hms(ln["t"])

    # segment spans, true measures and truth verdicts
    by_seg: dict[str, list[dict]] = {}
    for ln in lines:
        by_seg.setdefault(ln["segment_id"], []).append(ln)
    verdicts = []
    for s in segments:
        sl = by_seg.get(s["segment_id"], [])
        s["start_line"], s["end_line"] = (sl[0]["line_id"], sl[-1]["line_id"]) if sl else (None, None)
        s["n_lines"] = len(sl)
        if s["type"] != "VISITOR":
            continue
        card = s.pop("card")
        s["true_wait_seconds"] = _true_wait(sl, card)
        tv = truth_verdicts(card, rubric)
        ev = _evidence(sl)
        for std, v in tv.items():
            verdicts.append({"segment_id": s["segment_id"], "clinic": clinic, "date": date, "standard": std,
                             "verdict": v["verdict"], "sub_checks": v["sub_checks"],
                             "evidence_line_ids": ev.get(std, []) if v["verdict"] in ("PASS", "FAIL") else [],
                             "rubric_version": rubric["version"]})
    return {"lines": lines, "segments": segments, "verdicts": verdicts, "cards": cards, "render_log": render_log}


def _true_wait(sl: list[dict], card: dict) -> int:
    if card["receptionist_first"]:
        return 0
    v = next((l for l in sl if l["role"] in ("VISITOR", "COMPANION", "MIXED")), None)
    r = next((l for l in sl if "first_response" in l["tags"]), None)
    if v is None:
        return 0
    if r is None:
        return int(sl[-1]["t"] - v["t"])
    return int(max(0, r["t"] - v["t"]))


def _evidence(sl: list[dict]) -> dict[str, list[str]]:
    def ids(*tags):
        return [l["line_id"] for l in sl if set(tags) & set(l["tags"])]
    r_lines = [l["line_id"] for l in sl if l["role"] in ("RECEPTIONIST", "MIXED")]
    last_two = r_lines[-2:]
    first_v = next((l["line_id"] for l in sl if l["role"] in ("VISITOR", "COMPANION", "MIXED")), None)
    first_r = next((l["line_id"] for l in sl if "first_response" in l["tags"]), None)
    ev = {
        "S1": [x for x in (first_v, first_r) if x],
        "S2": ids("greeting", "concern_ask", "name_ask", "phone_ask") or last_two,
        "S3": ids("anchor_offer") or ids("anchor_offer_wrong", "agree_self_request") or last_two,
        "S4": ids("plan_ack", "record_lookup") or last_two,
        "S5": ids("answer", "dont_know"),
        "S6": ids("curt", "sarcasm") or ([first_r] if first_r else []) or last_two,
    }
    return ev


def raw_text(lines: list[dict]) -> str:
    return "\n".join(f"[{l['ts']}] {l['text']}" for l in lines) + "\n"


def vendor_json(lines: list[dict], rng: random.Random) -> str:
    """Vendor-style JSON: start/end, confidences and unreliable speaker clusters."""
    utts = []
    for l in lines:
        true_r = l["role"] in ("RECEPTIONIST", "RECEPTIONIST_ON_PHONE")
        spk = "spk_0" if true_r else "spk_1"
        if rng.random() < 0.15:  # ceiling-mic diarisation often merges people
            spk = "spk_1" if spk == "spk_0" else "spk_0"
        dur = max(1.0, len(l["text"].split()) * 0.4)
        utts.append({"start": float(l["t"]), "end": float(l["t"]) + round(dur, 1), "text": l["text"],
                     "confidence": round(rng.uniform(0.55, 0.98), 2), "speaker": spk})
    return json.dumps({"utterances": utts}, ensure_ascii=False, indent=1)
