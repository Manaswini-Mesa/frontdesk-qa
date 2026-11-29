"""Stage 3: deterministic consistency check, then one re-tag call per doubtful visitor segment."""
from __future__ import annotations

from pathlib import Path

from common import config
from llm import schemas
from llm.client import LLMClient
from segment.llm_segmenter import _fmt_line

PROMPTS = Path(__file__).resolve().parent.parent / "llm"
V_SIDE = {"VISITOR", "COMPANION", "MIXED"}
R_SIDE = {"RECEPTIONIST", "MIXED"}


def doubtful_segments(lines: list[dict]) -> list[str]:
    by_seg: dict[str, list[dict]] = {}
    for ln in lines:
        if ln["segment_type"] == "VISITOR":
            by_seg.setdefault(ln["segment"], []).append(ln)
    out = []
    for seg, sl in by_seg.items():
        roles = [l["role"] for l in sl]
        has_r = any(r in R_SIDE for r in roles)
        has_v = any(r in V_SIDE for r in roles)
        longest, run = 1, 1
        for a, b in zip(roles, roles[1:]):
            run = run + 1 if a == b else 1
            longest = max(longest, run)
        if not (has_r and has_v) or longest >= 6 or any(l.get("flagged") for l in sl):
            out.append(seg)
    return out


def retag(lines: list[dict], client: LLMClient, model: str, with_hints: bool) -> int:
    ctx = config.pipeline()["llm"]["retag_context_lines"]
    prompt_t = (PROMPTS / "prompts" / "segmenter.md").read_text(encoding="utf-8")
    fewshots = (PROMPTS / "fewshots" / "segmenter.md").read_text(encoding="utf-8")
    idx = {l["line_id"]: i for i, l in enumerate(lines)}
    n_calls = 0
    for seg in doubtful_segments(lines):
        members = [i for i, l in enumerate(lines) if l["segment"] == seg or l.get("parent_segment") == seg]
        lo, hi = max(0, members[0] - ctx), min(len(lines), members[-1] + ctx + 1)
        body = "\n".join(_fmt_line(lines[i], with_hints, context=not (members[0] <= i <= members[-1])) for i in range(lo, hi))
        prompt = prompt_t.replace("{fewshots}", fewshots).replace("{window}", body)
        out = client.json_call(model, "You re-check one doubtful stretch. Output only the JSON requested.", prompt, schemas.SEGMENTER)
        n_calls += 1
        tags = {t["line_id"]: t for t in out["lines"]}
        main_local = _main_local(tags, [lines[i]["line_id"] for i in members])
        for i in members:
            t = tags.get(lines[i]["line_id"])
            if t is None:
                continue
            ln = lines[i]
            ln["role"], ln["role_confidence"] = t["role"], float(t["role_confidence"])
            if t["segment"] != main_local and t["segment_type"] != "VISITOR":
                ln["segment_type"] = t["segment_type"]
                ln["segment"] = f"{seg}-{t['segment']}"
                ln["parent_segment"] = seg
            ln["source"] = "retag"
    return n_calls


def _main_local(tags: dict, ids: list[str]) -> str | None:
    counts: dict[str, int] = {}
    for lid in ids:
        t = tags.get(lid)
        if t and t["segment_type"] == "VISITOR":
            counts[t["segment"]] = counts.get(t["segment"], 0) + 1
    return max(counts, key=counts.get) if counts else None
