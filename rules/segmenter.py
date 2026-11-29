"""Stage 1b: rule priors -> segment types, boundaries and a speaker prior for every line.

Used two ways: as hints in the LLM segmenter prompt, and on its own as ablation variant A.
Output per line: segment, segment_type, parent_segment, role, role_confidence, rule_boundary_conf.
"""
from __future__ import annotations

from common import config
from common.io import contains_any
from rules.features import add_features


def _seg_id(clinic, date, kind, n):
    return f"{clinic}-{date}-{kind}{n:03d}"


def segment_rules(lines: list[dict]) -> list[dict]:
    if lines and "f" not in lines[0]:
        add_features(lines)
    rc = config.pipeline()["rules"]
    lx = config.lexicon()
    clinic, date = lines[0]["clinic"], lines[0]["date"]
    counters = {"v": 0, "p": 0, "s": 0, "b": 0}

    def new(kind):
        counters[kind] += 1
        return _seg_id(clinic, date, kind, counters[kind])

    n = len(lines)
    stype = [None] * n
    # ---- pass 1: background, phone runs, staff runs ------------------------------------------
    i = 0
    while i < n:
        f = lines[i]["f"]
        if f["background"]:
            stype[i] = ("BACKGROUND", new("b"))
            i += 1
            continue
        if f["phone_open"]:
            seg = new("p")
            j = i
            while j < n and j - i < rc["phone_max_lines"]:
                fj = lines[j]["f"]
                if j > i and (fj["v_score"] > fj["r_score"] or fj["greeting"] or fj["opener"] or fj["background"]):
                    break
                if j > i and fj["gap"] < rc["phone_line_gap_min"] - 1:
                    break
                stype[j] = ("PHONE", seg)
                j += 1
                if fj["phone_close"]:
                    break
            i = j
            continue
        if f["staff"]:
            seg = new("s")
            stype[i] = ("STAFF", seg)
            j = i + 1
            while j < n and j - i < rc["staff_max_lines"] and lines[j]["f"]["gap"] <= 10 \
                    and lines[j]["f"]["n_words"] <= 8 and not lines[j]["f"]["greeting"] \
                    and lines[j]["f"]["v_score"] == 0 and lines[j]["f"]["r_score"] <= 1 and not lines[j]["f"]["question"]:
                stype[j] = ("STAFF", seg)
                j += 1
            i = j
            continue
        i += 1

    # ---- pass 2: visitor segments over the remaining lines ---------------------------------------
    cur = None
    closed = True
    cur_has_r = False
    last_t = None
    for i, ln in enumerate(lines):
        if stype[i] is not None:
            continue
        f = ln["f"]
        gap = 0 if last_t is None else ln["t"] - last_t
        start = False
        if cur is None:
            start = True
        elif closed and (gap >= rc["boundary_gap_soft"] or f["greeting"] or f["opener"]):
            start = True
        elif not closed and gap >= 180:
            start = True
        elif not closed and cur_has_r and gap >= rc["boundary_gap_strong"] and (f["greeting"] or f["opener"]):
            start = True
        if start:
            cur = new("v")
            closed, cur_has_r = False, False
            ln["rule_boundary_conf"] = 0.9 if (gap >= rc["boundary_gap_strong"] or f["greeting"]) else 0.6
        stype[i] = ("VISITOR", cur)
        if f["closing_r"]:
            closed = True
        if f["closing_v"] and (closed or contains_any(ln["norm_text"], ["baad me", "later", "kal aa"])):
            closed = True
        if f["r_score"] > f["v_score"] or f["greeting"]:
            cur_has_r = True
        last_t = ln["t"]

    for i, ln in enumerate(lines):
        ln["segment_type"], ln["segment"] = stype[i]
        ln["parent_segment"] = None
        ln.setdefault("rule_boundary_conf", 0.0)

    # ---- parents: a non-visitor run sandwiched inside one visitor segment ----------------------------
    for i, ln in enumerate(lines):
        if ln["segment_type"] == "VISITOR":
            continue
        prev = next((lines[k]["segment"] for k in range(i - 1, -1, -1) if lines[k]["segment_type"] == "VISITOR"), None)
        nxt = next((lines[k]["segment"] for k in range(i + 1, n) if lines[k]["segment_type"] == "VISITOR"), None)
        if prev is not None and prev == nxt:
            ln["parent_segment"] = prev

    _assign_roles(lines, lx)
    return lines


def _assign_roles(lines: list[dict], lx: dict) -> None:
    prev_role_in_seg: dict[str, str] = {}
    prev_line_in_seg: dict[str, dict] = {}
    for ln in lines:
        f, st, seg = ln["f"], ln["segment_type"], ln["segment"]
        if st == "BACKGROUND":
            role, conf = "BACKGROUND", 0.9
        elif st == "PHONE":
            role, conf = "RECEPTIONIST_ON_PHONE", 0.85
        elif st == "STAFF":
            t = ln["norm_text"]
            if seg not in prev_role_in_seg:
                role = "RECEPTIONIST" if any(t.startswith(c) for c in lx["staff_receptionist_start"]) else "OTHER_STAFF"
            else:
                role = "OTHER_STAFF" if prev_role_in_seg[seg] == "RECEPTIONIST" else "RECEPTIONIST"
            conf = 0.6
        elif f["inaudible"]:
            role, conf = "UNKNOWN", 0.3
        else:
            prev_role = prev_role_in_seg.get(seg)
            prev_line = prev_line_in_seg.get(seg)
            r, v = f["r_score"] + 2 * f["greeting"] + f["closing_r"], f["v_score"] + f["opener"] + f["closing_v"] * 0.5
            if prev_line is not None and prev_line["f"]["name_request"] and f["n_words"] <= 5:
                role, conf = "VISITOR", 0.8
            elif f["digits"] and f["n_words"] <= 5:
                role, conf = "VISITOR", 0.8
            elif r > v:
                role, conf = "RECEPTIONIST", min(0.95, 0.6 + 0.1 * (r - v))
            elif v > r:
                role, conf = "VISITOR", min(0.95, 0.6 + 0.1 * (v - r))
            elif f["question"] and prev_role == "RECEPTIONIST" and f["r_score"] == 0:
                role, conf = "VISITOR", 0.55
            elif prev_role is None:
                role, conf = "VISITOR", 0.5
            else:
                role = "VISITOR" if prev_role in ("RECEPTIONIST",) else "RECEPTIONIST"
                conf = 0.45
            if role == "VISITOR" and f["companion"]:
                role, conf = "COMPANION", 0.7
        ln["role"], ln["role_confidence"] = role, round(conf, 2)
        if role not in ("UNKNOWN", "BACKGROUND"):
            prev_role_in_seg[seg] = "VISITOR" if role == "COMPANION" else role
            prev_line_in_seg[seg] = ln
