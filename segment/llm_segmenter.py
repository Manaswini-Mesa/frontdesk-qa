"""Stage 2: LLM segmenter + speaker tagger over sliding windows, then stitching.

Windows of N lines with K overlap. Each line takes its label from the window in which it is most
central. Local segment ids are merged across windows with union-find when they share lines.
Lines where the LLM disagrees with a high-confidence rule prior are flagged for stage 3.
"""
from __future__ import annotations

from pathlib import Path

from common import config
from llm import schemas
from llm.client import LLMClient

PROMPTS = Path(__file__).resolve().parent.parent / "llm"


def _fmt_line(ln: dict, with_hints: bool, context: bool = False) -> str:
    hint = f" hint={ln.get('rule_type', '?')}/{ln.get('rule_role', '?')}" if with_hints else ""
    ctx = " context" if context else ""
    return f"{ln['line_id']} [{ln['ts']}]{hint}{ctx} | {ln['display_text']}"


def windows(n: int, size: int, overlap: int) -> list[tuple[int, int]]:
    if n <= size:
        return [(0, n)]
    step = size - overlap
    out, s = [], 0
    while True:
        e = min(n, s + size)
        out.append((s, e))
        if e == n:
            return out
        s += step


class _UF:
    def __init__(self):
        self.p = {}

    def find(self, x):
        self.p.setdefault(x, x)
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]
            x = self.p[x]
        return x

    def union(self, a, b):
        self.p[self.find(a)] = self.find(b)


def llm_segment(lines: list[dict], client: LLMClient, model: str, with_hints: bool) -> list[dict]:
    cfg = config.pipeline()["llm"]
    prompt_t = (PROMPTS / "prompts" / "segmenter.md").read_text(encoding="utf-8")
    fewshots = (PROMPTS / "fewshots" / "segmenter.md").read_text(encoding="utf-8")
    wins = windows(len(lines), cfg["window_lines"], cfg["window_overlap"])
    per_window: list[dict[str, dict]] = []
    for wi, (s, e) in enumerate(wins):
        body = "\n".join(_fmt_line(l, with_hints) for l in lines[s:e])
        prompt = prompt_t.replace("{fewshots}", fewshots).replace("{window}", body)
        out = client.json_call(model, "You label transcripts. Output only the JSON requested.", prompt, schemas.SEGMENTER)
        tags = {t["line_id"]: t for t in out["lines"]}
        per_window.append(tags)

    uf = _UF()
    best: dict[str, tuple[float, int]] = {}
    for wi, (s, e) in enumerate(wins):
        centre = (s + e - 1) / 2
        for idx in range(s, e):
            lid = lines[idx]["line_id"]
            tag = per_window[wi].get(lid)
            if tag is None:
                continue
            uf.find((wi, tag["segment"]))
            d = abs(idx - centre)
            if lid not in best or d < best[lid][0]:
                best[lid] = (d, wi)
    # merge local segments that label the same line in two windows
    for idx, ln in enumerate(lines):
        owners = [(wi, per_window[wi][ln["line_id"]]) for wi, (s, e) in enumerate(wins)
                  if s <= idx < e and ln["line_id"] in per_window[wi]]
        for (wa, ta), (wb, tb) in zip(owners, owners[1:]):
            if ta["segment_type"] == tb["segment_type"]:
                uf.union((wa, ta["segment"]), (wb, tb["segment"]))

    clinic, date = lines[0]["clinic"], lines[0]["date"]
    names: dict = {}
    counters = {"VISITOR": 0, "PHONE": 0, "STAFF": 0, "BACKGROUND": 0}
    prefix = {"VISITOR": "v", "PHONE": "p", "STAFF": "s", "BACKGROUND": "b"}
    for ln in lines:
        if ln["line_id"] not in best:
            ln.update(segment=None, segment_type="VISITOR", role="UNKNOWN", role_confidence=0.0, parent_segment=None)
            ln["flagged"] = True
            continue
        wi = best[ln["line_id"]][1]
        tag = per_window[wi][ln["line_id"]]
        root = uf.find((wi, tag["segment"]))
        if root not in names:
            counters[tag["segment_type"]] += 1
            names[root] = f"{clinic}-{date}-{prefix[tag['segment_type']]}{counters[tag['segment_type']]:03d}"
        ln["segment"], ln["segment_type"] = names[root], tag["segment_type"]
        ln["role"], ln["role_confidence"] = tag["role"], float(tag["role_confidence"])
        ln["_parent_local"] = (wi, tag["parent_segment"]) if tag.get("parent_segment") else None
    for ln in lines:
        pl = ln.pop("_parent_local", None)
        ln["parent_segment"] = names.get(uf.find(pl)) if pl else None
    # fill segment for untagged lines from previous line
    prev = None
    for ln in lines:
        if ln["segment"] is None:
            ln["segment"] = prev or f"{clinic}-{date}-v000"
        prev = ln["segment"] if ln["segment_type"] == "VISITOR" else prev
    _flag_disagreements(lines)
    return lines


def _flag_disagreements(lines: list[dict]) -> None:
    hi = config.pipeline()["rules"]["high_confidence"]
    prev_v = None
    for ln in lines:
        flag = ln.get("flagged", False)
        if ln.get("rule_role_conf", 0) >= hi and ln.get("rule_role") and ln["rule_role"] != ln["role"]:
            flag = True
        if ln["segment_type"] == "VISITOR":
            if ln.get("rule_boundary_conf", 0) >= hi and prev_v is not None and prev_v["segment"] == ln["segment"]:
                flag = True
            prev_v = ln
        ln["flagged"] = flag
