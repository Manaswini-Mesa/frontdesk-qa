"""Step 1: seeded, deterministic scenario cards. The card is the source of truth."""
from __future__ import annotations

import random
import zlib

from common import config
from common.io import to_seconds

HOUR_WEIGHTS = {10: 0.8, 11: 1.2, 12: 1.2, 13: 1.0, 14: 0.9, 15: 0.8, 16: 0.9, 17: 1.2, 18: 1.3, 19: 0.9}


def rng_for(*parts) -> random.Random:
    seed = config.generator()["seed"]
    key = "|".join(str(p) for p in (seed, *parts))
    return random.Random(zlib.crc32(key.encode("utf-8")))


def effective_rates(clinic: str, hour: int, receptionist: str) -> dict:
    g = config.generator()
    rates = dict(g["base_rates"])
    for story in g["planted_stories"]:
        if story["clinic"] != clinic:
            continue
        if "hours" in story and not (story["hours"][0] <= hour < story["hours"][1]):
            continue
        if "receptionist" in story and story["receptionist"] != receptionist:
            continue
        rates.update(story["override"])
    return rates


def _arrivals(rng: random.Random, n: int) -> list[int]:
    hours = list(HOUR_WEIGHTS)
    weights = [HOUR_WEIGHTS[h] for h in hours]
    times = []
    for _ in range(n):
        h = rng.choices(hours, weights)[0]
        times.append(h * 3600 + rng.randint(0, 3599))
    close = to_seconds(config.generator()["close_time"])
    return sorted(min(t, close - 25 * 60) for t in times)


def _hard_case_plan(clinic: str, date: str, n: int, rng: random.Random) -> list[list[str]]:
    g = config.generator()
    tags = list(g["hard_cases"]["tags"])
    day_idx = g["days"].index(date)
    clinic_idx = list(g["clinics"]).index(clinic)
    has_regional = g["clinics"][clinic]["regional_language"] is not None
    k = round(g["hard_cases"]["rate"] * n)
    offset = (day_idx * 5 + clinic_idx * 3) % len(tags)
    chosen = [tags[(offset + i) % len(tags)] for i in range(k)]
    if not has_regional:
        chosen = ["companion" if t == "regional" else t for t in chosen]
    else:
        chosen.append("regional")
    plan: list[list[str]] = [[] for _ in range(n)]
    slots = list(range(1, n))  # visitor 0 cannot be back_to_back
    rng.shuffle(slots)
    for tag, idx in zip(chosen, slots):
        plan[idx].append(tag)
    return plan


def make_cards(clinic: str, date: str) -> list[dict]:
    g = config.generator()
    cfg = g["clinics"][clinic]
    rng = rng_for("cards", clinic, date)
    n = rng.randint(*cfg["visitors_per_day"])
    arrivals = _arrivals(rng, n)
    plan = _hard_case_plan(clinic, date, n, rng)
    people = g["people"]
    business = cfg["business_type"]
    cards = []
    for i, (arr, forced) in enumerate(zip(arrivals, plan)):
        receptionist = config.receptionist_at(clinic, arr)
        hour = arr // 3600
        r = effective_rates(clinic, hour, receptionist)
        p = lambda key: rng.random() < r[key]  # noqa: E731
        vtype = "returning" if rng.random() < r["returning_share"] else "new"
        if "wrong_anchor" in forced:
            vtype = "returning"
        card = {
            "card_id": f"{clinic}-{date}-c{i + 1:03d}",
            "clinic": clinic,
            "business_type": business,
            "date": date,
            "arrival_time": arr,
            "visitor_type": vtype,
            "persona": {"name": rng.choice(people["first_names"]), "surname": rng.choice(people["surnames"]),
                        "phone": f"98{rng.randint(10, 99)}{rng.randint(0, 9)} {rng.randint(10000, 99999)}"},
            "language_mix": "hinglish",
            "receptionist_id": receptionist,
            "receptionist_first": p("receptionist_first"),
            "greeted": p("greeted"),
            "concern_asked": p("concern_asked") if vtype == "new" else False,
            "details_captured": p("details_captured") if vtype == "new" else False,
            "next_step_explained": p("next_step_explained") if vtype == "new" else False,
            "anchor_offered": p("anchor_offered_new" if vtype == "new" else "anchor_offered_returning"),
            "anchor_declined": False,
            "anchor_wrong_type": False,
            "anchor_paraphrase": False,
            "self_request": False,
            "record_looked_up": p("record_looked_up") if vtype == "returning" else False,
            "plan_stage_acknowledged": False,
            "has_question": p("has_question"),
            "questions_answered": True,
            "curt_line": p("curt_line"),
            "sarcasm": False,
            "wait_seconds": 0,
            "apology_after_wait": False,
            "interruptions": [],
            "hard_cases": list(forced),
            "walk_out": False,
            "inaudible_anchor": False,
            "companion": False,
        }
        if card["anchor_offered"]:
            card["anchor_declined"] = p("anchor_declined")
        if vtype == "returning" and card["record_looked_up"]:
            card["plan_stage_acknowledged"] = p("plan_stage_acknowledged")
        if card["has_question"]:
            card["questions_answered"] = p("questions_answered")
        if card["receptionist_first"]:
            card["greeted"] = True
        # wait time
        long_wait = p("long_wait")
        if card["receptionist_first"]:
            card["wait_seconds"] = 0
        elif long_wait:
            card["wait_seconds"] = rng.randint(68, 230)
        else:
            card["wait_seconds"] = rng.randint(3, 40)
        if card["wait_seconds"] > 60:
            card["apology_after_wait"] = p("apology_after_wait")
        _apply_forced(card, forced, rng)
        _derive_tags(card)
        cards.append(card)
    return cards


def _apply_forced(card: dict, forced: list[str], rng: random.Random) -> None:
    for tag in forced:
        if tag == "paraphrase_anchor":
            card.update(anchor_offered=True, anchor_paraphrase=True, anchor_wrong_type=False, self_request=False)
        elif tag == "self_request":
            card.update(anchor_offered=False, self_request=True, anchor_declined=False)
        elif tag == "offered_declined":
            card.update(anchor_offered=True, anchor_declined=True, self_request=False)
        elif tag == "wrong_anchor":
            card.update(visitor_type="returning", anchor_offered=True, anchor_wrong_type=True, anchor_declined=False)
        elif tag == "back_to_back":
            card.update(receptionist_first=False, greeted=False, wait_seconds=rng.randint(3, 25), apology_after_wait=False)
        elif tag == "nested_phone":
            card.update(receptionist_first=False, wait_seconds=rng.randint(70, 170))
            card["apology_after_wait"] = rng.random() < 0.5
            card["interruptions"].append("phone")
        elif tag == "companion":
            card["companion"] = True
        elif tag == "staff_interrupt":
            card["interruptions"].append("staff")
        elif tag == "sarcasm":
            card["sarcasm"] = True
        elif tag == "no_apology":
            card.update(receptionist_first=False, wait_seconds=rng.randint(75, 200), apology_after_wait=False)
        elif tag == "asr_keyword":
            card.update(anchor_offered=True, anchor_paraphrase=False, anchor_wrong_type=False, self_request=False)
        elif tag == "regional":
            card["language_mix"] = "regional"
        elif tag == "walk_out":
            card.update(walk_out=True, receptionist_first=False, greeted=False, wait_seconds=rng.randint(90, 200),
                        anchor_offered=False, self_request=False, has_question=False, curt_line=False,
                        concern_asked=False, details_captured=False, next_step_explained=False,
                        record_looked_up=False, plan_stage_acknowledged=False, apology_after_wait=False,
                        anchor_declined=False, anchor_wrong_type=False, anchor_paraphrase=False, interruptions=[])
        elif tag == "inaudible":
            card.update(anchor_offered=True, inaudible_anchor=True, self_request=False)
    if card["visitor_type"] == "new":
        card.update(anchor_wrong_type=False, record_looked_up=False, plan_stage_acknowledged=False)
    else:
        card.update(concern_asked=False, details_captured=False, next_step_explained=False)
    if card["anchor_wrong_type"]:
        card["anchor_paraphrase"] = False


def _derive_tags(card: dict) -> None:
    tags = card["hard_cases"]
    if card["anchor_offered"] and card["anchor_declined"] and "offered_declined" not in tags:
        tags.append("offered_declined")
    if card["wait_seconds"] > 60 and not card["apology_after_wait"] and not card["walk_out"] and "no_apology" not in tags:
        tags.append("no_apology")


def truth_verdicts(card: dict, rubric: dict) -> dict[str, dict]:
    """Ground-truth verdict per standard, derived only from the card."""
    th = rubric["thresholds"]
    new = card["visitor_type"] == "new"
    out: dict[str, dict] = {}
    wait = card["wait_seconds"]
    s1 = "FAIL" if card["walk_out"] else ("PASS" if wait <= th["s1_pass_seconds"] else "FAIL")
    out["S1"] = {"verdict": s1, "sub_checks": {"greeted_before_visitor_spoke": card["receptionist_first"],
                                                 "responded_within_threshold": s1 == "PASS"}}
    if new:
        subs = {"greeted": card["greeted"], "concern_asked": card["concern_asked"],
                "name_captured": card["details_captured"], "phone_captured": card["details_captured"],
                "next_step_explained": card["next_step_explained"]}
        ok = all(subs[k] for k in ("greeted", "concern_asked", "name_captured", "phone_captured"))
        out["S2"] = {"verdict": "PASS" if ok else "FAIL", "sub_checks": subs}
    else:
        out["S2"] = {"verdict": "NA", "sub_checks": {}}
    offered_ok = card["anchor_offered"] and not card["anchor_wrong_type"] and not card["self_request"]
    s3 = "PASS" if offered_ok else "FAIL"
    if card["inaudible_anchor"]:
        s3 = "CANNOT_TELL"
    out["S3"] = {"verdict": s3, "sub_checks": {"offered": card["anchor_offered"],
                                               "offered_proactively": card["anchor_offered"] and not card["self_request"],
                                               "correct_type_for_visitor": not card["anchor_wrong_type"],
                                               "declined": card["anchor_declined"]}}
    if not new:
        ok = card["record_looked_up"] and card["plan_stage_acknowledged"]
        out["S4"] = {"verdict": "PASS" if ok else "FAIL",
                     "sub_checks": {"record_looked_up": card["record_looked_up"],
                                    "plan_stage_acknowledged": card["plan_stage_acknowledged"]}}
    else:
        out["S4"] = {"verdict": "NA", "sub_checks": {}}
    if card["has_question"]:
        out["S5"] = {"verdict": "PASS" if card["questions_answered"] else "FAIL",
                     "sub_checks": {"all_questions_answered_or_routed": card["questions_answered"]}}
    else:
        out["S5"] = {"verdict": "NA", "sub_checks": {}}
    if card["walk_out"]:
        out["S6"] = {"verdict": "NA", "sub_checks": {}}
    else:
        long_wait = wait > th["s6_apology_after_wait_seconds"]
        apology_ok = (not long_wait) or card["apology_after_wait"]
        ok = not card["curt_line"] and not card["sarcasm"] and apology_ok
        out["S6"] = {"verdict": "PASS" if ok else "FAIL",
                     "sub_checks": {"no_curt_or_dismissive_line": not card["curt_line"],
                                    "no_sarcasm": not card["sarcasm"], "apology_after_long_wait": apology_ok}}
    return out
