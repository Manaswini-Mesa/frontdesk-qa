"""Stage 0: ingest -> normalise -> redact. Produces the line table every later stage uses."""
from __future__ import annotations

from pathlib import Path

from common import config
from common.config import DATA
from common.io import to_hms
from ingest.adapters import read_any
from ingest.normalise import language_tag, norm_text
from ingest.redact import redact_lines


def ingest_day(clinic: str, date: str, path: Path | None = None) -> list[dict]:
    path = path or DATA / "raw" / f"{clinic}_{date}.txt"
    rows = read_any(path)
    fmt = config.pipeline()["ingest"]["line_id_format"]
    lines = []
    prev_t = None
    for n, r in enumerate(rows, start=1):
        lines.append({
            "line_id": fmt.format(clinic=clinic, date=date.replace("-", ""), n=n),
            "clinic": clinic, "date": date, "n": n, "t": r["t"], "ts": to_hms(r["t"]),
            "gap": 0 if prev_t is None else r["t"] - prev_t,
            "raw_text": r["text"], "norm_text": norm_text(r["text"]), "lang": language_tag(r["text"]),
            "speaker_hint": r["speaker_hint"], "asr_confidence": r["confidence"],
        })
        prev_t = r["t"]
    redact_lines(lines)
    return lines
