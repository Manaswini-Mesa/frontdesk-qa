"""Stage 5: deterministic measures, computed in code from labels. Never by the LLM.

Also decides S1 (acknowledge promptly) — S1 is a pure function of the measured wait.
"""
from __future__ import annotations

VISITOR_SIDE = ("VISITOR", "COMPANION")
IN_PERSON_R = ("RECEPTIONIST",)


def segment_measures(seg_lines: list[dict], child_lines: list[dict]) -> dict:
    """seg_lines: lines of one VISITOR segment; child_lines: PHONE/STAFF/BG lines with this parent."""
    first_v = next((l for l in seg_lines if l["role"] in VISITOR_SIDE), None)
    if first_v is None:
        first_v = next((l for l in seg_lines if l["role"] == "MIXED"), None)
    first_r = next((l for l in seg_lines if l["role"] in IN_PERSON_R), None)
    m = {
        "first_visitor_line": first_v["line_id"] if first_v else None,
        "first_visitor_t": first_v["t"] if first_v else None,
        "first_receptionist_line": first_r["line_id"] if first_r else None,
        "first_receptionist_t": first_r["t"] if first_r else None,
        "greeted_before_visitor_spoke": bool(first_r and first_v and first_r["t"] <= first_v["t"]
                                             and seg_lines.index(first_r) < seg_lines.index(first_v)),
        "responded": first_r is not None,
        "start_t": seg_lines[0]["t"], "end_t": seg_lines[-1]["t"],
        "duration_seconds": seg_lines[-1]["t"] - seg_lines[0]["t"],
        "n_lines": len(seg_lines),
        "visitor_questions": sum(1 for l in seg_lines if l["role"] in VISITOR_SIDE and "?" in l["raw_text"]),
        "hour": int(seg_lines[0]["t"] // 3600),
    }
    if first_v is None:
        m["wait_seconds"] = 0
    elif m["greeted_before_visitor_spoke"]:
        m["wait_seconds"] = 0
    elif first_r is None:
        m["wait_seconds"] = seg_lines[-1]["t"] - first_v["t"]
    else:
        m["wait_seconds"] = max(0, first_r["t"] - first_v["t"])
    lo = first_v["t"] if first_v else None
    hi = first_r["t"] if first_r else (seg_lines[-1]["t"] if seg_lines else None)
    m["phone_during_wait"] = bool(lo is not None and any(
        c["segment_type"] == "PHONE" and lo <= c["t"] <= hi for c in child_lines))
    return m


def decide_s1(m: dict, rubric: dict) -> dict:
    th = rubric["thresholds"]
    if m["first_visitor_line"] is None:
        return {"standard": "S1", "verdict": "CANNOT_TELL", "sub_checks": {}, "evidence_line_ids": [],
                "rationale": "No visitor line identified in the segment.", "confidence": 0.3, "model": "code"}
    ok = m["responded"] and m["wait_seconds"] <= th["s1_pass_seconds"]
    severe = m["wait_seconds"] > th["s1_high_severity_seconds"]
    ev = [x for x in (m["first_visitor_line"], m["first_receptionist_line"]) if x]
    if not m["responded"]:
        why = f"Visitor left after {m['wait_seconds']} s with no in-person response."
    elif m["greeted_before_visitor_spoke"]:
        why = "Receptionist greeted the visitor before they spoke."
    else:
        why = f"First in-person response after {m['wait_seconds']} s" + (" (phone call during the wait)." if m["phone_during_wait"] else ".")
    return {"standard": "S1", "verdict": "PASS" if ok else "FAIL",
            "sub_checks": {"greeted_before_visitor_spoke": m["greeted_before_visitor_spoke"],
                           "responded_within_threshold": ok, "severe_wait": severe},
            "evidence_line_ids": ev, "rationale": why, "confidence": 0.95, "model": "code"}
