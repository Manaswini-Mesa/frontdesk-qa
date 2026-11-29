"""Stage 8: review queue + overrides. Overrides win in every report."""
from __future__ import annotations

import zlib
from datetime import datetime, timezone

from common import config
from common.config import DATA
from common.io import read_jsonl, write_jsonl

OVERRIDES = DATA / "review" / "overrides.jsonl"


def queue_reasons(v: dict) -> list[str]:
    cfg = config.pipeline()["audit"]
    reasons = []
    if v["verdict"] == "CANNOT_TELL":
        reasons.append("cannot_tell")
    if float(v.get("confidence", 1)) < cfg["review_below_confidence"] and v["verdict"] != "NA":
        reasons.append("low_confidence")
    if v["standard"] == "S3" and v.get("rule_verdict") and v.get("model") not in ("rules", "code") \
            and v["rule_verdict"] != v["verdict"]:
        reasons.append("critical_judge_vs_rules")
    if v.get("vote_disagreement"):
        reasons.append("s3_vote_disagreement")
    if v.get("evidence_valid") is False:
        reasons.append("invalid_evidence")
    h = zlib.crc32(f"{cfg['review_seed']}|{v['segment_id']}|{v['standard']}".encode()) / 2**32
    if h < cfg["review_qc_rate"] and v["verdict"] != "NA":
        reasons.append("random_qc")
    return reasons


def build_queue(verdicts: list[dict]) -> list[dict]:
    items = []
    for v in verdicts:
        r = queue_reasons(v)
        if r:
            items.append({"segment_id": v["segment_id"], "standard": v["standard"], "proposed": v["verdict"],
                          "confidence": v.get("confidence"), "reasons": r, "clinic": v["clinic"], "date": v["date"]})
    return items


def load_overrides() -> dict[tuple[str, str], dict]:
    return {(o["segment_id"], o["standard"]): o for o in read_jsonl(OVERRIDES)}


def add_override(segment_id: str, standard: str, verdict: str, reason: str, reviewer: str) -> None:
    rows = read_jsonl(OVERRIDES)
    rows = [r for r in rows if (r["segment_id"], r["standard"]) != (segment_id, standard)]
    rows.append({"segment_id": segment_id, "standard": standard, "verdict": verdict, "reason": reason,
                 "reviewer": reviewer, "at": datetime.now(timezone.utc).isoformat(timespec="seconds")})
    write_jsonl(OVERRIDES, rows)


def apply_overrides(verdicts: list[dict], overrides: dict) -> list[dict]:
    out = []
    for v in verdicts:
        o = overrides.get((v["segment_id"], v["standard"]))
        if o:
            v = dict(v, machine_verdict=v["verdict"], verdict=o["verdict"], reviewed_by=o["reviewer"], override_reason=o["reason"])
        out.append(v)
    return out
