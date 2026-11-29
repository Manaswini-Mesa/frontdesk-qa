"""Manual audit protocol: stratified sample of 120 true visitor segments (60 validation, 60 holdout),
blind to machine output and synthetic truth verdicts, plus the three agreement reports once labels exist.

Label files (written by the labelling page, saved by the annotators):
  data/manual_audit/annotator_1.json, annotator_2.json, adjudicated.json
  each: {"labels": [{"segment_id": ..., "S1": "PASS", ..., "S6": "NA", "note": ""}]}
"""
from __future__ import annotations

import random
from collections import defaultdict

from common import config
from common.config import DATA
from common.io import read_json, write_json
from eval.evaluate import STANDARDS, load_truth
from eval.metrics import cohen_kappa

MA = DATA / "manual_audit"


def build_sample(n_per_split: int = 60, seed: int = 11) -> dict:
    lines, segs, _ = load_truth()
    rng = random.Random(seed)
    sample = []
    for split in ("validation", "holdout"):
        days = {tuple(x) for x in config.pipeline()["splits"][split]}
        pool = [s for s in segs if s["type"] == "VISITOR" and (s["clinic"], s["date"]) in days]
        strata = defaultdict(list)
        for s in pool:
            hour = s["card"]["arrival_time"] // 3600 if "card" in s else 0
            key = (s["clinic"], "hard" if s["hard_cases"] else "plain", "am" if hour < 15 else "pm")
            strata[key].append(s)
        chosen = []
        keys = sorted(strata)
        for k in keys:
            rng.shuffle(strata[k])
        while len(chosen) < n_per_split and any(strata[k] for k in keys):
            for k in keys:
                if strata[k] and len(chosen) < n_per_split:
                    chosen.append(strata[k].pop())
        sample += [{"segment_id": s["segment_id"], "split": split, "clinic": s["clinic"], "date": s["date"]} for s in chosen]
    rng.shuffle(sample)
    # blind display: redacted text only, no roles, no verdicts
    from ingest.redact import redact_lines
    by_seg = defaultdict(list)
    for l in lines:
        by_seg[l["segment_id"]].append(l)
    out = []
    for item in sample:
        sl = [dict(l) for l in by_seg[item["segment_id"]]]
        redact_lines(sl)
        out.append({**item, "lines": [{"line_id": l["line_id"], "ts": l["ts"], "text": l["display_text"]} for l in sl]})
    write_json(MA / "sample.json", {"n": len(out), "items": out})
    return {"n": len(out)}


def _labels(name):
    p = MA / f"{name}.json"
    return {r["segment_id"]: r for r in read_json(p)["labels"]} if p.exists() else None


def agreement_report() -> dict:
    a1, a2, adj = _labels("annotator_1"), _labels("annotator_2"), _labels("adjudicated")
    _, _, verdicts = load_truth()
    truth = {(v["segment_id"], v["standard"]): v["verdict"] for v in verdicts}
    rep = {"status": "pending_human_labels" if not (a1 and a2) else "complete", "standards": {}}
    if not (a1 and a2):
        return rep
    common = sorted(set(a1) & set(a2))
    for std in STANDARDS:
        x = [a1[s][std] for s in common]
        y = [a2[s][std] for s in common]
        row = {"annotator_kappa": cohen_kappa(x, y), "annotator_agreement": sum(a == b for a, b in zip(x, y)) / max(1, len(x))}
        if adj:
            h = [adj[s][std] for s in common if s in adj]
            t = [truth[(s, std)] for s in common if s in adj]
            row["human_vs_synthetic_agreement"] = sum(a == b for a, b in zip(h, t)) / max(1, len(h))
        rep["standards"][std] = row
    rep["n"] = len(common)
    return rep
