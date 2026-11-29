"""Pydantic schemas: rubric validation and every structured LLM output."""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator

SegmentType = Literal["VISITOR", "PHONE", "STAFF", "BACKGROUND"]
Role = Literal["RECEPTIONIST", "VISITOR", "COMPANION", "OTHER_STAFF",
               "RECEPTIONIST_ON_PHONE", "BACKGROUND", "MIXED", "UNKNOWN"]
Verdict = Literal["PASS", "FAIL", "NA", "CANNOT_TELL"]
VisitorType = Literal["NEW", "RETURNING", "UNKNOWN"]
ROLES = list(Role.__args__)
SEGMENT_TYPES = list(SegmentType.__args__)
STANDARDS = ["S1", "S2", "S3", "S4", "S5", "S6"]


# ---------------------------------------------------------------- rubric
class Examples(BaseModel):
    pass_: list[str] = Field(alias="pass", min_length=2)
    fail: list[str] = Field(min_length=2)


class Standard(BaseModel):
    id: str
    name: str
    applies_to: list[Literal["new", "returning"]] = Field(min_length=1)
    definition: str
    sub_checks: list[str] = Field(min_length=1)
    pass_if: list[str] = Field(min_length=1)
    fail_if: list[str] = Field(min_length=1)
    evidence_required: str
    evidence_roles: list[str] = Field(min_length=1)
    severity: Literal["critical", "high", "medium"]
    examples: Examples
    required_sub_checks: Optional[list[str]] = None
    decided_in_code: bool = False
    applies_when: Optional[str] = None


class AnchorAction(BaseModel):
    new: str
    returning: str
    synonyms_hint: list[str] = Field(min_length=1)
    progress_hint: list[str] = Field(min_length=1)


class Rubric(BaseModel):
    rubric_id: str
    version: str
    business_type: str
    display_name: str
    severity_weights: dict[str, int]
    thresholds: dict[str, float]
    anchor_action: AnchorAction
    standards: list[Standard]

    @field_validator("standards")
    @classmethod
    def six_standards(cls, v):
        ids = [s.id for s in v]
        if ids != STANDARDS:
            raise ValueError(f"expected standards {STANDARDS}, got {ids}")
        return v


# ---------------------------------------------------------------- LLM outputs
class LineTag(BaseModel):
    line_id: str
    segment: str
    segment_type: SegmentType
    parent_segment: Optional[str] = None
    role: Role
    role_confidence: float = Field(ge=0, le=1)


class SegmenterOutput(BaseModel):
    lines: list[LineTag]


class VisitorTypeOutput(BaseModel):
    visitor_type: VisitorType
    evidence_line_ids: list[str]
    confidence: float = Field(ge=0, le=1)


class StandardVerdict(BaseModel):
    standard: str
    verdict: Verdict
    sub_checks: dict[str, bool]
    evidence_line_ids: list[str]
    rationale: str
    confidence: float = Field(ge=0, le=1)


class JudgeOutput(BaseModel):
    verdicts: list[StandardVerdict]
    apology_after_long_wait: Optional[bool] = None
