"""The nightly run for one clinic-day, in one of four ablation variants.

A  rules only (stage 1 priors + keyword audit)
B  LLM only (stages 2 and 6, no rule priors, no consistency pass, no escalation)
C  hybrid, Haiku only (priors as hints, consistency re-tag with Haiku, no escalation)
D  hybrid with escalation (Sonnet re-tag, Sonnet escalation, S3 3-sample vote)  <- proposed system

S1 and every number are computed in code for all variants. Evaluation never feeds back into this file.
"""
from __future__ import annotations

import argparse
import copy
import time

from audit.evidence import validate_evidence
from audit.judge import judge_segment, llm_visitor_type
from audit.measures import decide_s1, segment_measures
from common import config
from common.config import DATA
from common.io import write_json
from ingest.run import ingest_day
from llm.client import LLMClient, LLMUnavailable
from rules.features import add_features
from rules.keyword_audit import keyword_audit, visitor_type_rules
from rules.segmenter import segment_rules
from segment.consistency import retag
from segment.llm_segmenter import llm_segment

VARIANTS = ["A", "B", "C", "D"]
LINE_KEEP = ["line_id", "n", "t", "ts", "display_text", "lang", "segment", "segment_type", "parent_segment",
             "role", "role_confidence", "flagged", "source", "rule_type", "rule_role"]


def run_day(clinic: str, date: str, variant: str, client: LLMClient | None = None) -> dict:
    t0 = time.time()
    rubric = config.rubric_for_clinic(clinic)
    lines = ingest_day(clinic, date)
    add_features(lines)
    rules = segment_rules(copy.deepcopy(lines))
    for ln, r in zip(lines, rules):
        ln.update(rule_type=r["segment_type"], rule_role=r["role"], rule_role_conf=r["role_confidence"],
                  rule_boundary_conf=r["rule_boundary_conf"], rule_segment=r["segment"])
    cfg = config.pipeline()
    if variant == "A":
        for ln, r in zip(lines, rules):
            ln.update(segment=r["segment"], segment_type=r["segment_type"], parent_segment=r["parent_segment"],
                      role=r["role"], role_confidence=r["role_confidence"], flagged=False, source="rules")
    else:
        client = client or LLMClient()
        base, esc = cfg["llm"]["default_model"], cfg["llm"]["escalation_model"]
        llm_segment(lines, client, base, with_hints=(variant != "B"))
        for ln in lines:
            ln.setdefault("source", base)
        if variant in ("C", "D"):
            retag(lines, client, esc if variant == "D" else base, with_hints=True)

    # ---- segments -----------------------------------------------------------------------------
    by_seg: dict[str, list[dict]] = {}
    for ln in lines:
        by_seg.setdefault(ln["segment"], []).append(ln)
    children: dict[str, list[dict]] = {}
    for ln in lines:
        if ln.get("parent_segment"):
            children.setdefault(ln["parent_segment"], []).append(ln)

    segments, verdicts = [], []
    for seg_id, sl in by_seg.items():
        stype = sl[0]["segment_type"]
        seg = {"segment_id": seg_id, "clinic": clinic, "date": date, "type": stype,
               "start_line": sl[0]["line_id"], "end_line": sl[-1]["line_id"], "start_t": sl[0]["t"], "end_t": sl[-1]["t"],
               "parent_segment": sl[0].get("parent_segment"), "n_lines": len(sl),
               "receptionist_id": config.receptionist_at(clinic, sl[0]["t"]), "rubric_version": rubric["version"]}
        if stype != "VISITOR":
            segments.append(seg)
            continue
        vis_lines = [l for l in sl if l["segment_type"] == "VISITOR"]
        m = segment_measures(vis_lines, children.get(seg_id, []))
        rvt = visitor_type_rules(vis_lines)
        if variant == "A":
            vt = rvt
        else:
            vt = llm_visitor_type(vis_lines, rubric, client, cfg["llm"]["default_model"])
        rule_v = {v["standard"]: v for v in keyword_audit(vis_lines, vt["visitor_type"], m, rubric)}
        s1 = decide_s1(m, rubric)
        if variant == "A":
            vs = rule_v
            meta = {"escalated": []}
        else:
            vs, meta = judge_segment(vis_lines, rubric, vt["visitor_type"], m, rule_v, client,
                                     escalate=(variant == "D"), flagged=any(l.get("flagged") for l in vis_lines))
            for std in ("S2", "S3", "S4", "S5", "S6"):
                vs.setdefault(std, {"standard": std, "verdict": "CANNOT_TELL", "sub_checks": {}, "evidence_line_ids": [],
                                    "rationale": "Judge returned no verdict.", "confidence": 0.0, "model": "none"})
            if vt["visitor_type"] == "UNKNOWN":
                for std in ("S2", "S3", "S4"):
                    vs[std].update(verdict="CANNOT_TELL", rationale="Visitor type unknown. " + vs[std].get("rationale", ""))
        all_v = {"S1": s1, **{k: v for k, v in vs.items() if k != "S1"}}
        for std in ("S1", "S2", "S3", "S4", "S5", "S6"):
            v = validate_evidence(dict(all_v[std]), vis_lines, rubric)
            v.update(segment_id=seg_id, clinic=clinic, date=date, rubric_version=rubric["version"], variant=variant,
                     escalated=bool(v.get("escalated")), rule_verdict=rule_v.get(std, {}).get("verdict") if std != "S1" else "PASS" if s1["verdict"] == "PASS" else s1["verdict"],
                     reviewed_by=None)
            verdicts.append(v)
        seg.update(visitor_type=vt["visitor_type"], visitor_type_evidence=vt["evidence_line_ids"],
                   visitor_type_confidence=vt["confidence"], measures=m, escalated=meta.get("escalated", []),
                   flagged=any(l.get("flagged") for l in vis_lines))
        segments.append(seg)

    usage = client.usage if client else None
    return {
        "clinic": clinic, "date": date, "variant": variant, "rubric_version": rubric["version"],
        "business_type": rubric["business_type"],
        "lines": [{k: ln.get(k) for k in LINE_KEEP} for ln in lines],
        "segments": segments, "verdicts": verdicts,
        "usage": {"calls": usage.calls, "cache_hits": usage.cache_hits, "input_tokens": usage.input_tokens,
                  "output_tokens": usage.output_tokens, "cost_inr": usage.cost_inr()} if usage else
                 {"calls": 0, "cache_hits": 0, "input_tokens": {}, "output_tokens": {}, "cost_inr": 0.0},
        "runtime_seconds": round(time.time() - t0, 2),
    }


def run_all(variants: list[str], use_cache: bool = True) -> dict:
    status = {}
    for variant in variants:
        status[variant] = {"ran": [], "skipped": []}
        for clinic, date in config.all_clinic_days():
            client = LLMClient(use_cache=use_cache) if variant != "A" else None
            try:
                res = run_day(clinic, date, variant, client)
            except LLMUnavailable as exc:
                status[variant]["skipped"].append({"clinic": clinic, "date": date, "reason": str(exc)})
                continue
            write_json(DATA / "out" / variant / f"{clinic}_{date}.json", res)
            status[variant]["ran"].append([clinic, date])
    write_json(DATA / "out" / "run_status.json", status)
    return status


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--variants", default="A,B,C,D")
    ap.add_argument("--no-cache", action="store_true")
    a = ap.parse_args()
    st = run_all(a.variants.split(","), use_cache=not a.no_cache)
    for v, s in st.items():
        print(f"variant {v}: ran {len(s['ran'])} clinic-days, skipped {len(s['skipped'])}"
              + (f" ({s['skipped'][0]['reason']})" if s["skipped"] else ""))
