"""Evidence validation: every cited line must exist in the segment and be spoken by a role
the standard accepts. An invalid citation turns the verdict into CANNOT_TELL (-> review)."""
from __future__ import annotations

ROLE_ALIASES = {"MIXED": {"RECEPTIONIST", "VISITOR", "COMPANION"}}


def validate_evidence(verdict: dict, seg_lines: list[dict], rubric: dict) -> dict:
    if verdict["verdict"] not in ("PASS", "FAIL"):
        verdict["evidence_valid"] = True
        return verdict
    std = next(s for s in rubric["standards"] if s["id"] == verdict["standard"])
    allowed = set(std["evidence_roles"])
    by_id = {l["line_id"]: l for l in seg_lines}
    ids = verdict.get("evidence_line_ids") or []
    problems = []
    if not ids:
        problems.append("no evidence cited")
    for lid in ids:
        ln = by_id.get(lid)
        if ln is None:
            problems.append(f"{lid} not in segment")
            continue
        roles = ROLE_ALIASES.get(ln["role"], {ln["role"]})
        if not roles & allowed:
            problems.append(f"{lid} spoken by {ln['role']}")
    if problems:
        verdict["original_verdict"] = verdict["verdict"]
        verdict["verdict"] = "CANNOT_TELL"
        verdict["evidence_valid"] = False
        verdict["evidence_problems"] = problems
    else:
        verdict["evidence_valid"] = True
    return verdict
