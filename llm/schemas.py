"""JSON schemas sent to the API as structured-output formats (explicit, no $refs)."""
from common.schemas import ROLES, SEGMENT_TYPES

SEGMENTER = {
    "type": "object",
    "properties": {"lines": {"type": "array", "items": {
        "type": "object",
        "properties": {
            "line_id": {"type": "string"},
            "segment": {"type": "string"},
            "segment_type": {"type": "string", "enum": SEGMENT_TYPES},
            "parent_segment": {"type": ["string", "null"]},
            "role": {"type": "string", "enum": ROLES},
            "role_confidence": {"type": "number"},
        },
        "required": ["line_id", "segment", "segment_type", "parent_segment", "role", "role_confidence"],
        "additionalProperties": False,
    }}},
    "required": ["lines"],
    "additionalProperties": False,
}

VISITOR_TYPE = {
    "type": "object",
    "properties": {
        "visitor_type": {"type": "string", "enum": ["NEW", "RETURNING", "UNKNOWN"]},
        "evidence_line_ids": {"type": "array", "items": {"type": "string"}},
        "confidence": {"type": "number"},
    },
    "required": ["visitor_type", "evidence_line_ids", "confidence"],
    "additionalProperties": False,
}

JUDGE = {
    "type": "object",
    "properties": {
        "verdicts": {"type": "array", "items": {
            "type": "object",
            "properties": {
                "standard": {"type": "string", "enum": ["S1", "S2", "S3", "S4", "S5", "S6"]},
                "verdict": {"type": "string", "enum": ["PASS", "FAIL", "NA", "CANNOT_TELL"]},
                "sub_checks": {"type": "array", "items": {
                    "type": "object",
                    "properties": {"name": {"type": "string"}, "value": {"type": "boolean"}},
                    "required": ["name", "value"], "additionalProperties": False}},
                "evidence_line_ids": {"type": "array", "items": {"type": "string"}},
                "rationale": {"type": "string"},
                "confidence": {"type": "number"},
            },
            "required": ["standard", "verdict", "sub_checks", "evidence_line_ids", "rationale", "confidence"],
            "additionalProperties": False,
        }},
        "apology_after_long_wait": {"type": ["boolean", "null"]},
    },
    "required": ["verdicts", "apology_after_long_wait"],
    "additionalProperties": False,
}
