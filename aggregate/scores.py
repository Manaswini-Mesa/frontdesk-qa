"""Stage 9: aggregation — clinic-day scorecards, receptionist coaching cards, clinic x standard heatmap.

Every number keeps the segment ids behind it so the app can drill down.
"""
from __future__ import annotations

import math
import statistics
from collections import defaultdict

from common import config

STANDARDS = ["S1", "S2", "S3", "S4", "S5", "S6"]


def wilson(passed: int, n: int, level: float = 0.90) -> tuple[float, float]:
    if n == 0:
        return (0.0, 1.0)
    z = {0.90: 1.6449, 0.95: 1.96}[level]
    p = passed / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    a = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return ((c - a) / d, (c + a) / d)


def _std_meta(rubric):
    return {s["id"]: s for s in rubric["standards"]}


def day_scorecard(day: dict, verdicts: list[dict]) -> dict:
    rubric = config.rubric_for_clinic(day["clinic"])
    meta = _std_meta(rubric)
    weights = rubric["severity_weights"]
    lines = {l["line_id"]: l for l in day["lines"]}
    segs = {s["segment_id"]: s for s in day["segments"] if s["type"] == "VISITOR"}
    rates, problems = {}, []
    for std in STANDARDS:
        vs = [v for v in verdicts if v["standard"] == std and v["verdict"] in ("PASS", "FAIL")]
        passed = [v for v in vs if v["verdict"] == "PASS"]
        failed = [v for v in vs if v["verdict"] == "FAIL"]
        rate = len(passed) / len(vs) if vs else None
        rates[std] = {"name": meta[std]["name"], "applicable": len(vs), "passed": len(passed), "rate": rate,
                      "cannot_tell": sum(v["verdict"] == "CANNOT_TELL" for v in verdicts if v["standard"] == std),
                      "fail_segments": [v["segment_id"] for v in failed]}
        if vs:
            miss = len(failed) / len(vs)
            sev = meta[std]["severity"]
            verbatims = []
            for v in failed:
                for lid in v.get("evidence_line_ids", [])[:1]:
                    if lid in lines and lines[lid]["role"] in ("RECEPTIONIST", "MIXED"):
                        verbatims.append({"line_id": lid, "segment_id": v["segment_id"], "ts": lines[lid]["ts"],
                                          "text": lines[lid]["display_text"], "rationale": v.get("rationale", "")})
                if len(verbatims) >= config.pipeline()["aggregate"]["verbatims_per_problem"]:
                    break
            problems.append({"standard": std, "name": meta[std]["name"], "severity": sev, "miss_rate": miss,
                             "score": miss * weights[sev], "misses": len(failed), "applicable": len(vs), "verbatims": verbatims})
    problems.sort(key=lambda p: -p["score"])
    by_hour = defaultdict(lambda: [0, 0])
    for v in verdicts:
        if v["verdict"] in ("PASS", "FAIL") and v["segment_id"] in segs:
            h = segs[v["segment_id"]]["measures"]["hour"]
            by_hour[h][0] += v["verdict"] == "PASS"
            by_hour[h][1] += 1
    hours = {h: {"rate": p / n, "n": n} for h, (p, n) in sorted(by_hour.items())}
    waits = [s["measures"]["wait_seconds"] for s in segs.values() if s["measures"]["first_visitor_line"]]
    worst = sorted(hours.items(), key=lambda kv: kv[1]["rate"])[:2]
    return {
        "clinic": day["clinic"], "date": day["date"], "visitors": len(segs), "rates": rates,
        "problems": problems[:3], "all_problems": problems, "hours": hours,
        "worst_hours": [h for h, _ in worst],
        "wait_median": statistics.median(waits) if waits else None,
        "wait_p90": sorted(waits)[int(0.9 * (len(waits) - 1))] if waits else None,
        "phone_calls": sum(1 for s in day["segments"] if s["type"] == "PHONE"),
        "fix_first": _fix_first(problems[:3], rubric),
    }


def _fix_first(problems, rubric) -> list[str]:
    tips = {
        "S1": "Acknowledge walk-ins within a minute, even mid-call: a nod or 'one minute please' counts once you speak to them.",
        "S2": "Use a four-step intake for every new visitor: greet, ask the concern, take name, take phone.",
        "S3": f"Offer the anchor every time: '{rubric['anchor_action']['new']}' for new, '{rubric['anchor_action']['returning']}' for returning visitors.",
        "S4": "Open the visitor's record and say where they are in the plan before anything else.",
        "S5": "Never end on 'I don't know' - route the question to a named person.",
        "S6": "After any wait over a minute, start with an apology; keep replies polite under pressure.",
    }
    return [f"{p['standard']} {p['name']}: {tips[p['standard']]}" for p in problems if p["miss_rate"] > 0.1]


def receptionist_cards(days: list[dict], verdicts: list[dict]) -> list[dict]:
    pcfg = config.pipeline()["aggregate"]
    seg_owner, lines = {}, {}
    for d in days:
        for s in d["segments"]:
            if s["type"] == "VISITOR":
                seg_owner[s["segment_id"]] = s["receptionist_id"]
        for l in d["lines"]:
            lines[l["line_id"]] = l
    by_person = defaultdict(list)
    for v in verdicts:
        if v["segment_id"] in seg_owner:
            by_person[seg_owner[v["segment_id"]]].append(v)
    cards = []
    for person, vs in sorted(by_person.items()):
        clinic = person.split("-")[0]
        rubric = config.rubric_for_clinic(clinic)
        meta = _std_meta(rubric)
        min_n = int(rubric["thresholds"]["min_interactions_per_person"])
        n_inter = len({v["segment_id"] for v in vs})
        name = next(r["name"] for r in config.roster(clinic) if r["id"] == person)
        per_std = {}
        for std in STANDARDS:
            sv = [v for v in vs if v["standard"] == std and v["verdict"] in ("PASS", "FAIL")]
            p = sum(v["verdict"] == "PASS" for v in sv)
            lo, hi = wilson(p, len(sv), pcfg["ci_level"])
            per_std[std] = {"n": len(sv), "rate": p / len(sv) if sv else None, "ci": [lo, hi]}
        def quote(std, verdict):
            for v in vs:
                if v["standard"] == std and v["verdict"] == verdict:
                    for lid in v.get("evidence_line_ids", []):
                        l = lines.get(lid)
                        if l and l["role"] == "RECEPTIONIST" and "[inaudible]" not in l["display_text"]:
                            return {"line_id": lid, "segment_id": v["segment_id"], "text": l["display_text"], "ts": l["ts"]}
            return None
        ranked = sorted([s for s in STANDARDS if per_std[s]["n"] >= 5], key=lambda s: -(per_std[s]["rate"] or 0))
        strengths = [{"standard": s, "name": meta[s]["name"], **per_std[s], "quote": quote(s, "PASS")} for s in ranked[:2]]
        weights = rubric["severity_weights"]
        habit_std = max(ranked, key=lambda s: (1 - (per_std[s]["rate"] or 0)) * weights[meta[s]["severity"]]) if ranked else None
        habit = {"standard": habit_std, "name": meta[habit_std]["name"], **per_std[habit_std], "quote": quote(habit_std, "FAIL")} if habit_std else None
        cards.append({"receptionist_id": person, "name": name, "clinic": clinic, "interactions": n_inter,
                      "eligible": n_inter >= min_n, "min_required": min_n, "per_standard": per_std,
                      "strengths": strengths, "habit": habit})
    return cards


def heatmap(days: list[dict], verdicts_by_day: dict) -> dict:
    """Clinic x standard pass rate across the period, plus latest day vs earlier days."""
    out = {}
    for clinic in sorted({d["clinic"] for d in days}):
        cdays = sorted(d["date"] for d in days if d["clinic"] == clinic)
        row = {}
        for std in STANDARDS:
            def rate(dates):
                vs = [v for dt in dates for v in verdicts_by_day[(clinic, dt)] if v["standard"] == std and v["verdict"] in ("PASS", "FAIL")]
                return (sum(v["verdict"] == "PASS" for v in vs) / len(vs)) if vs else None, len(vs)
            r, n = rate(cdays)
            latest, _ = rate(cdays[-1:])
            earlier, _ = rate(cdays[:-1])
            row[std] = {"rate": r, "n": n, "delta": (latest - earlier) if latest is not None and earlier is not None else None}
        out[clinic] = row
    return out
