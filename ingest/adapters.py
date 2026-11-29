"""Stage 0a: input adapters. Each returns a list of {t, text, speaker_hint, confidence}."""
from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import Protocol

from common.io import to_seconds

log = logging.getLogger(__name__)
TS = re.compile(r"^\[(\d{2}:\d{2}:\d{2})\]\s?(.*)$")


def read_plain_text(path: Path) -> list[dict]:
    """`[HH:MM:SS] text` per line. Lines without a timestamp are attached to the previous line."""
    out: list[dict] = []
    for i, raw in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), start=1):
        if not raw.strip():
            continue
        m = TS.match(raw)
        if m:
            out.append({"t": to_seconds(m.group(1)), "text": m.group(2).strip(), "speaker_hint": None, "confidence": None})
        elif out:
            log.warning("line %d has no timestamp; attached to previous line", i)
            out[-1]["text"] += " " + raw.strip()
        else:
            log.warning("line %d has no timestamp and no previous line; dropped", i)
    return out


def read_vendor_json(path: Path) -> list[dict]:
    """Vendor JSON: speaker clusters are kept only as hints, never trusted as roles."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return [{"t": int(u["start"]), "text": u["text"].strip(), "speaker_hint": u.get("speaker"),
             "confidence": u.get("confidence")} for u in data["utterances"]]


class AudioAdapter(Protocol):
    """Stub interface: speech-to-text + diarisation that emits the vendor JSON shape.
    Not implemented in this build (text-only demo)."""

    def transcribe(self, audio_path: Path) -> dict: ...


def read_any(path: Path) -> list[dict]:
    path = Path(path)
    if path.suffix == ".json":
        return read_vendor_json(path)
    return read_plain_text(path)
