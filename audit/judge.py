"""Stages 4, 6, 7: LLM visitor type, audit judge, escalation and S3 self-consistency voting."""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import yaml

from common import config
from llm import schemas
from llm.client import LLMClient

PROMPTS = Path(__file__).resolve().parent.parent / "llm" / "prompts"
SYSTEM = "You audit front-desk conversations against a rubric. Output only the JSON requested."


def _segment_text(seg_lines: list[dict]) -> str:
    return "\n".join(f"{l['line_id']} | {l['ts']} | {l['role']} | {l['display_text']}" for l in seg_lines)


def _rubric_text(rubric: dict) -> str:
    keep = []
    for s in rubric["standards"]:
        keep.append({k: v for k, v in s.items() if k not in ("evidence_roles",)})
    anchor = {"new": rubric["anchor_action"]["new"], "returning": rubric["anchor_action"]["returning"]}
    return yaml.safe_dump({"anchor_action": anchor, "thresholds": rubric["thresholds"], "standards": keep},
                          sort_keys=False, allow_unicode=True, width=120)


def llm_visitor_type(seg_lines, rubric, client: LLMClient, model: str) -> dict:
    prompt = (PROMPTS / "visitor_type.md").read_text(encoding="utf-8") \
        .replace("{business}", f"{rubric['display_name']}; anchor action for new visitors: {rubric['anchor_action']['new']}") \
        .replace("{segment}", _segment_text(seg_lines))
    return client.json_call(model, SYSTEM, prompt, schemas.VISITOR_TYPE)


def llm_judge(seg_lines, rubric, visitor_type, measures, client: LLMClient, model: str, sample: int = 0) -> dict:
    prompt = (PROMPTS / "judge.md").read_text(encoding="utf-8") \
        .replace("{rubric_version}", rubric["version"]) \
        .replace("{rubric}", _rubric_text(rubric)) \
        .replace("{visitor_type}", visitor_type) \
        .replace("{measures}", json.dumps({k: measures[k] for k in ("wait_seconds", "responded", "greeted_before_visitor_spoke",
                                                                   "phone_during_wait", "visitor_questions", "duration_seconds")})) \
        .replace("{segment}", _segment_text(seg_lines))
    out = client.json_call(model, SYSTEM, prompt, schemas.JUDGE, sample=sample)
    verdicts = {}
    for v in out["verdicts"]:
        v = dict(v)
        v["sub_checks"] = {s["name"]: s["value"] for s in v["sub_checks"]}
        v["model"] = model
        verdicts[v["standard"]] = v
    return {"verdicts": verdicts, "apology_after_long_wait": out.get("apology_after_long_wait")}


def judge_segment(seg_lines, rubric, visitor_type, measures, rule_verdicts: dict, client: LLMClient,
                  escalate: bool, flagged: bool) -> tuple[dict, dict]:
    """Returns (verdicts by standard for S2-S6, meta)."""
    cfg = config.pipeline()
    base_model, esc_model = cfg["llm"]["default_model"], cfg["llm"]["escalation_model"]
    first = llm_judge(seg_lines, rubric, visitor_type, measures, client, base_model)
    verdicts = {k: v for k, v in first["verdicts"].items() if k != "S1"}
    meta = {"apology_after_long_wait": first["apology_after_long_wait"], "escalated": [], "s3_votes": None}
    for v in verdicts.values():
        v["escalated"] = False
    if not escalate:
        return verdicts, meta
    thr = cfg["audit"]["escalate_below_confidence"]
    need = []
    for std, v in verdicts.items():
        rv = rule_verdicts.get(std, {}).get("verdict")
        if v["confidence"] < thr or (rv and rv != v["verdict"]) or (std == "S3" and flagged):
            need.append(std)
    if not need:
        return verdicts, meta
    second = llm_judge(seg_lines, rubric, visitor_type, measures, client, esc_model)
    for std in need:
        if std in second["verdicts"]:
            nv = second["verdicts"][std]
            nv["escalated"] = True
            verdicts[std] = nv
    meta["escalated"] = need
    if second["apology_after_long_wait"] is not None:
        meta["apology_after_long_wait"] = second["apology_after_long_wait"]
    if "S3" in need:
        votes = [second["verdicts"].get("S3", {}).get("verdict")]
        for k in range(1, cfg["audit"]["s3_votes"]):
            votes.append(llm_judge(seg_lines, rubric, visitor_type, measures, client, esc_model, sample=k)["verdicts"].get("S3", {}).get("verdict"))
        top, n = Counter(votes).most_common(1)[0]
        meta["s3_votes"] = votes
        verdicts["S3"]["verdict"] = top
        verdicts["S3"]["vote_disagreement"] = n < len(votes)
    return verdicts, meta
