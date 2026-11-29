"""Rules-only audit (ablation variant A) and the rule verdicts the hybrid judge is compared against.

Uses the rubric's synonyms_hint / progress_hint and generic lexicon cues. Keyword-only by design:
it is the floor that shows what an LLM judge adds.
"""
from __future__ import annotations

from common import config
from common.io import contains_any

R_ROLES = ("RECEPTIONIST", "MIXED")
V_ROLES = ("VISITOR", "COMPANION", "MIXED")


def visitor_type_rules(seg_lines: list[dict]) -> dict:
    lx = config.lexicon()
    ret_ev = [l["line_id"] for l in seg_lines if contains_any(l["norm_text"], lx["returning_cues"]) and l["role"] in V_ROLES]
    ret_ev += [l["line_id"] for l in seg_lines if l["role"] in R_ROLES and contains_any(l["norm_text"], lx["record_lookup"])]
    new_ev = [l["line_id"] for l in seg_lines if contains_any(l["norm_text"], lx["new_cues"])]
    intake = [l["line_id"] for l in seg_lines if l["role"] in R_ROLES and contains_any(l["norm_text"], lx["phone_ask"] + lx["concern_ask"])]
    if new_ev and not ret_ev:
        return {"visitor_type": "NEW", "evidence_line_ids": new_ev[:2], "confidence": 0.85}
    if ret_ev and not new_ev:
        return {"visitor_type": "RETURNING", "evidence_line_ids": ret_ev[:2], "confidence": 0.8}
    if intake and not ret_ev:
        return {"visitor_type": "NEW", "evidence_line_ids": intake[:2], "confidence": 0.6}
    return {"visitor_type": "UNKNOWN", "evidence_line_ids": [], "confidence": 0.3}


def _v(std, verdict, subs, ev, why, conf):
    return {"standard": std, "verdict": verdict, "sub_checks": subs, "evidence_line_ids": ev,
            "rationale": why, "confidence": conf, "model": "rules"}


def keyword_audit(seg_lines: list[dict], visitor_type: str, measures: dict, rubric: dict) -> list[dict]:
    lx = config.lexicon()
    aa = rubric["anchor_action"]
    th = rubric["thresholds"]
    R = [l for l in seg_lines if l["role"] in R_ROLES]
    V = [l for l in seg_lines if l["role"] in V_ROLES]
    last_two = [l["line_id"] for l in R[-2:]]
    def find(lines, cues):
        return [l for l in lines if contains_any(l["norm_text"], cues)]
    out = []
    vt = visitor_type

    # S2 intake
    if vt == "UNKNOWN":
        out.append(_v("S2", "CANNOT_TELL", {}, [], "Visitor type unknown.", 0.3))
    elif vt == "RETURNING":
        out.append(_v("S2", "NA", {}, [], "Returning visitor.", 0.8))
    else:
        g, c = find(R, lx["greeting"]), find(R, lx["concern_ask"])
        nm, ph = find(R, lx["name_request"]), find(R, lx["phone_ask"])
        ns = find(R, lx["next_step"])
        subs = {"greeted": bool(g), "concern_asked": bool(c), "name_captured": bool(nm), "phone_captured": bool(ph),
                "next_step_explained": bool(ns)}
        ok = all(subs[k] for k in ("greeted", "concern_asked", "name_captured", "phone_captured"))
        ev = [l["line_id"] for l in (g[:1] + c[:1] + nm[:1] + ph[:1])] or last_two
        out.append(_v("S2", "PASS" if ok else "FAIL", subs, ev if ok else (ev or last_two),
                      "All intake cues found." if ok else "Missing: " + ", ".join(k for k in subs if not subs[k] and k != "next_step_explained") + ".", 0.7))

    # S3 anchor
    if vt == "UNKNOWN":
        out.append(_v("S3", "CANNOT_TELL", {}, [], "Visitor type unknown.", 0.3))
    else:
        syn = aa["synonyms_hint"]
        offers = find(R, syn)
        v_asks = find([l for l in V if l["role"] != "MIXED"], syn)
        proactive = bool(offers) and (not v_asks or offers[0]["n"] < v_asks[0]["n"])
        progress = bool(find(offers, aa["progress_hint"]))
        if vt == "RETURNING":
            ok = proactive and progress
            why = "Progress check offered." if ok else ("Offered a baseline, not a progress check." if proactive else "No proactive offer found.")
        else:
            ok = proactive
            why = "Anchor offered." if ok else ("Only the visitor asked for it." if v_asks else "No anchor keyword found.")
        declined = bool(find(V, lx["decline"]))
        out.append(_v("S3", "PASS" if ok else "FAIL",
                      {"offered": bool(offers), "offered_proactively": proactive, "correct_type_for_visitor": progress if vt == "RETURNING" else True, "declined": declined},
                      [offers[0]["line_id"]] if (ok and offers) else last_two, why, 0.65))

    # S4 recognition
    if vt != "RETURNING":
        out.append(_v("S4", "NA" if vt == "NEW" else "CANNOT_TELL", {}, [], "Not a returning visitor." if vt == "NEW" else "Visitor type unknown.", 0.7 if vt == "NEW" else 0.3))
    else:
        rec = find(R, lx["record_lookup"])
        stage = [l for l in find(R, lx["plan_stage"]) if l not in rec or len(find([l], lx["plan_stage"]))]
        ok = bool(rec) and bool(stage)
        out.append(_v("S4", "PASS" if ok else "FAIL", {"record_looked_up": bool(rec), "plan_stage_acknowledged": bool(stage)},
                      [stage[0]["line_id"]] if ok else last_two, "Record and plan stage found." if ok else "Plan stage or record lookup missing.", 0.6))

    # S5 query handling
    qs = [l for l in V if l["role"] != "MIXED" and contains_any(l["norm_text"], ["?"])]
    if not qs:
        out.append(_v("S5", "NA", {}, [], "No visitor question.", 0.6))
    else:
        bad, ev = [], []
        for q in qs:
            nxt = next((l for l in R if l["n"] > q["n"]), None)
            if nxt is None or (contains_any(nxt["norm_text"], lx["dont_know"]) and not contains_any(nxt["norm_text"], lx["routing"])):
                bad.append(q)
                ev += [nxt["line_id"]] if nxt else []
            else:
                ev.append(nxt["line_id"])
        out.append(_v("S5", "FAIL" if bad else "PASS", {"all_questions_answered_or_routed": not bad}, ev or last_two,
                      "A question was not answered or routed." if bad else "Questions answered.", 0.6))

    # S6 tone
    if not R:
        out.append(_v("S6", "NA", {}, [], "No receptionist line.", 0.5))
    else:
        curt = find(R, lx["curt"])
        long_wait = measures["wait_seconds"] > th["s6_apology_after_wait_seconds"]
        first_r = next((l for l in R if l["role"] == "RECEPTIONIST"), None)
        apology = bool(first_r and contains_any(first_r["norm_text"], lx["apology"])) if long_wait else True
        ok = not curt and apology
        ev = [curt[0]["line_id"]] if curt else ([first_r["line_id"]] if first_r else last_two)
        out.append(_v("S6", "PASS" if ok else "FAIL",
                      {"no_curt_or_dismissive_line": not curt, "no_sarcasm": True, "apology_after_long_wait": apology},
                      ev, "Courteous." if ok else ("Curt line." if curt else "Long wait with no apology."), 0.6))
    return out
