import re
from pathlib import Path

import pytest

from audit.evidence import validate_evidence
from audit.measures import decide_s1, segment_measures
from common import config
from common.schemas import Rubric
from eval.metrics import boundary_f1, cohen_kappa
from generator.assemble import build_day, raw_text
from ingest.redact import redact_lines
from ingest.run import ingest_day

ROOT = Path(__file__).resolve().parent.parent
BUSINESS_WORDS = ["assessment", "x-ray", "check-up", "scalp", "dental", "physio", "mobility", "skin", "hair"]
PIPELINE_DIRS = ["ingest", "rules", "segment", "audit", "llm", "aggregate", "review", "pipeline", "common"]


@pytest.mark.parametrize("biz", ["skin_hair", "dental", "physio", "radiology"])
def test_rubric_complete(biz):
    r = Rubric.model_validate(config.rubric(biz))
    for s in r.standards:
        assert s.definition and s.pass_if and s.fail_if and s.evidence_required
        assert len(s.examples.pass_) >= 2 and len(s.examples.fail) >= 2


def test_no_business_words_in_pipeline_code():
    for d in PIPELINE_DIRS:
        for p in (ROOT / d).rglob("*.py"):
            text = p.read_text(encoding="utf-8").lower()
            for w in BUSINESS_WORDS:
                assert w not in text, f"{w!r} found in {p}"


def test_generator_is_deterministic():
    a = raw_text(build_day("PUN1", "2026-10-13")["lines"])
    b = raw_text(build_day("PUN1", "2026-10-13")["lines"])
    assert a == b


def test_generator_gate():
    from common.io import read_json
    rep = read_json(ROOT / "data" / "truth" / "generator_report.json")
    assert rep["render_validation_rate"] >= 0.98
    assert not rep["hard_cases_below_min"]


def test_no_unredacted_numbers_in_display_text():
    for clinic, date in config.all_clinic_days():
        for ln in ingest_day(clinic, date):
            assert not re.search(r"\d{6,}", ln["display_text"].replace(" ", "").replace("-", "")), ln["display_text"]


def test_name_after_request_is_redacted():
    lines = [{"raw_text": "Aapka naam bataiye?"}, {"raw_text": "Meera Iyer."}, {"raw_text": "Mera naam Rohan hai, number 98450 12345."}]
    redact_lines(lines)
    assert lines[1]["display_text"] == "[NAME]."
    assert "Rohan" not in lines[2]["display_text"] and "98XX-XXXX" in lines[2]["display_text"]


def _ln(i, t, role, text="x"):
    return {"line_id": f"L{i}", "t": t, "role": role, "raw_text": text, "segment_type": "VISITOR"}


def test_s1_is_computed_from_wait():
    rub = config.rubric("physio")
    seg = [_ln(1, 100, "VISITOR"), _ln(2, 190, "RECEPTIONIST")]
    m = segment_measures(seg, [{"segment_type": "PHONE", "t": 120}])
    assert m["wait_seconds"] == 90 and m["phone_during_wait"]
    assert decide_s1(m, rub)["verdict"] == "FAIL"
    seg2 = [_ln(1, 100, "RECEPTIONIST"), _ln(2, 104, "VISITOR")]
    m2 = segment_measures(seg2, [])
    assert m2["greeted_before_visitor_spoke"] and decide_s1(m2, rub)["verdict"] == "PASS"


def test_walk_out_fails_s1():
    m = segment_measures([_ln(1, 0, "VISITOR"), _ln(2, 150, "VISITOR")], [])
    assert not m["responded"] and decide_s1(m, config.rubric("dental"))["verdict"] == "FAIL"


def test_invalid_evidence_goes_to_cannot_tell():
    rub = config.rubric("physio")
    seg = [_ln(1, 0, "VISITOR"), _ln(2, 5, "RECEPTIONIST")]
    v = validate_evidence({"standard": "S3", "verdict": "PASS", "evidence_line_ids": ["L1"]}, seg, rub)
    assert v["verdict"] == "CANNOT_TELL" and v["original_verdict"] == "PASS"
    v = validate_evidence({"standard": "S3", "verdict": "PASS", "evidence_line_ids": ["L2"]}, seg, rub)
    assert v["verdict"] == "PASS"
    v = validate_evidence({"standard": "S3", "verdict": "FAIL", "evidence_line_ids": ["L9"]}, seg, rub)
    assert v["verdict"] == "CANNOT_TELL"


def test_metrics():
    assert cohen_kappa(["P", "F", "P", "F"], ["P", "F", "P", "F"]) == 1.0
    assert abs(cohen_kappa(["P", "P", "F", "F"], ["P", "F", "P", "F"])) < 1e-9
    r = boundary_f1([(0, 5), (7, 12)], [(0, 6), (8, 12)])
    assert r["f1"] == 1.0
