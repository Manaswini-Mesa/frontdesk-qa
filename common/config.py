"""Config loading. Every threshold, model name and business word lives in config/*.yaml."""
from __future__ import annotations

import functools
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "config"
DATA = ROOT / "data"


@functools.lru_cache(maxsize=None)
def load_yaml(name: str) -> dict:
    path = CONFIG / name if not name.startswith("config/") else ROOT / name
    with open(path, encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def pipeline() -> dict:
    return load_yaml("pipeline.yaml")


def generator() -> dict:
    return load_yaml("generator.yaml")


def lexicon() -> dict:
    return load_yaml("lexicon.yaml")


def asr() -> dict:
    return load_yaml("asr_confusions.yaml")


def rubric_for_clinic(clinic: str) -> dict:
    return load_yaml(pipeline()["clinics"][clinic]["rubric"])


def rubric(business_type: str) -> dict:
    return load_yaml(f"rubric.{business_type}.yaml")


def all_clinic_days() -> list[tuple[str, str]]:
    out = []
    for split in pipeline()["splits"]:
        out += [tuple(x) for x in pipeline()["splits"][split]]
    return out


def split_of(clinic: str, date: str) -> str:
    for split, items in pipeline()["splits"].items():
        if [clinic, date] in items:
            return split
    return "unknown"


def roster(clinic: str) -> list[dict]:
    return generator()["clinics"][clinic]["roster"]


def receptionist_at(clinic: str, seconds: float) -> str:
    """Receptionist on shift at a time of day (seconds since midnight). Roster, never voice."""
    for r in roster(clinic):
        h0, m0 = map(int, r["start"].split(":"))
        h1, m1 = map(int, r["end"].split(":"))
        if h0 * 3600 + m0 * 60 <= seconds < h1 * 3600 + m1 * 60:
            return r["id"]
    return roster(clinic)[-1]["id"]
