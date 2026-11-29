"""python -m generator.run : build 9 clinic-days of synthetic desk transcripts + ground truth."""
from __future__ import annotations

import hashlib
from collections import Counter

from common import config
from common.config import DATA
from common.io import write_json, write_jsonl
from generator.assemble import build_day, raw_text, vendor_json
from generator.cards import rng_for

TRUTH_LINE_FIELDS = ["line_id", "clinic", "date", "t", "ts", "text", "segment_id", "segment_type", "role",
                     "parent_segment", "tags", "noise", "card_id", "merged_roles"]


def main() -> dict:
    raw_dir, truth_dir = DATA / "raw", DATA / "truth"
    raw_dir.mkdir(parents=True, exist_ok=True)
    truth_dir.mkdir(parents=True, exist_ok=True)
    all_lines, all_segs, all_verdicts = [], [], []
    tag_counts: Counter = Counter()
    log = {"cards": 0, "valid": 0, "valid_first_try": 0, "dropped": []}
    digests = {}
    for clinic, date in config.all_clinic_days():
        day = build_day(clinic, date)
        for k in ("cards", "valid", "valid_first_try"):
            log[k] += day["render_log"][k]
        log["dropped"] += day["render_log"]["dropped"]
        text = raw_text(day["lines"])
        (raw_dir / f"{clinic}_{date}.txt").write_text(text, encoding="utf-8", newline="\n")
        digests[f"{clinic}_{date}"] = hashlib.sha256(text.encode()).hexdigest()[:16]
        if (clinic, date) == ("BLR1", "2026-10-14"):
            (raw_dir / f"{clinic}_{date}.vendor.json").write_text(
                vendor_json(day["lines"], rng_for("vendor", clinic, date)), encoding="utf-8", newline="\n")
        for ln in day["lines"]:
            row = {k: ln.get(k) for k in TRUTH_LINE_FIELDS}
            row["clinic"], row["date"], row["raw_text"] = clinic, date, row.pop("text")
            all_lines.append(row)
        all_segs += day["segments"]
        all_verdicts += day["verdicts"]
        for s in day["segments"]:
            tag_counts.update(s.get("hard_cases", []))

    write_jsonl(truth_dir / "lines.jsonl", all_lines)
    write_jsonl(truth_dir / "segments.jsonl", all_segs)
    write_jsonl(truth_dir / "verdicts.jsonl", all_verdicts)
    _write_parquet(truth_dir, all_lines, all_segs, all_verdicts)

    visitors = [s for s in all_segs if s["type"] == "VISITOR"]
    summary = {
        "clinic_days": len(digests),
        "lines": len(all_lines),
        "visitor_segments": len(visitors),
        "phone_segments": sum(s["type"] == "PHONE" for s in all_segs),
        "staff_segments": sum(s["type"] == "STAFF" for s in all_segs),
        "background_segments": sum(s["type"] == "BACKGROUND" for s in all_segs),
        "render_validation_rate": round(log["valid"] / max(1, log["cards"]), 4),
        "render_valid_first_try": round(log["valid_first_try"] / max(1, log["cards"]), 4),
        "dropped_cards": log["dropped"],
        "hard_case_counts": dict(sorted(tag_counts.items())),
        "hard_cases_below_min": [t for t in config.generator()["hard_cases"]["tags"]
                                 if tag_counts[t] < config.generator()["hard_cases"]["min_per_tag"]],
        "digests": digests,
        "planted_stories": _planted_summary(all_segs, all_verdicts),
    }
    write_json(DATA / "truth" / "generator_report.json", summary)
    return summary


def _planted_summary(segs, verdicts):
    vmap = {(v["segment_id"], v["standard"]): v["verdict"] for v in verdicts}
    def rate(filter_fn, std):
        vals = [vmap[(s["segment_id"], std)] for s in segs if s["type"] == "VISITOR" and filter_fn(s)
                and vmap[(s["segment_id"], std)] in ("PASS", "FAIL")]
        return {"n": len(vals), "pass_rate": round(sum(v == "PASS" for v in vals) / max(1, len(vals)), 3)}
    hour = lambda s: int(s["card"]["arrival_time"] // 3600) if "card" in s else None  # noqa: E731
    def seg_hour(s):
        return s.get("wait_hour")
    out = {
        "pune_returning_S3": rate(lambda s: s["clinic"] == "PUN1" and s["visitor_type"] == "RETURNING", "S3"),
        "other_returning_S3": rate(lambda s: s["clinic"] != "PUN1" and s["visitor_type"] == "RETURNING", "S3"),
        "blr_R2_S4": rate(lambda s: s.get("receptionist_id") == "BLR1-R2", "S4"),
        "blr_R1_S4": rate(lambda s: s.get("receptionist_id") == "BLR1-R1", "S4"),
        "hyd_S6": rate(lambda s: s["clinic"] == "HYD1", "S6"),
        "hyd_S2": rate(lambda s: s["clinic"] == "HYD1", "S2"),
    }
    return out


def _write_parquet(truth_dir, lines, segs, verdicts):
    try:
        import pandas as pd
    except ImportError:  # parquet is optional; jsonl is the canonical truth
        return
    import json as _json
    def flat(rows):
        return [{k: (_json.dumps(v, ensure_ascii=False) if isinstance(v, (list, dict)) else v) for k, v in r.items()} for r in rows]
    try:
        pd.DataFrame(flat(lines)).to_parquet(truth_dir / "lines.parquet", index=False)
        pd.DataFrame(flat(segs)).to_parquet(truth_dir / "segments.parquet", index=False)
        pd.DataFrame(flat(verdicts)).to_parquet(truth_dir / "verdicts.parquet", index=False)
    except Exception as exc:  # e.g. pyarrow parquet DLL blocked by OS policy
        print(f"[generator] parquet skipped ({type(exc).__name__}); jsonl truth written")


if __name__ == "__main__":
    import json
    s = main()
    print(json.dumps({k: v for k, v in s.items() if k != "digests"}, indent=1))
