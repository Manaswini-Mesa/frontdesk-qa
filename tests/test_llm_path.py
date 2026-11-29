"""Exercises the LLM variants end to end with a fake Anthropic client: windows, stitching,
consistency re-tag, visitor type, judge, escalation, S3 voting, evidence validation and the cache.
No network, no API key."""
import json
import re
from types import SimpleNamespace

from llm import schemas
from llm.client import LLMClient
from pipeline.nightly import run_day

LINE = re.compile(r"^(\w+-\d{8}-\d{4}) \[[\d:]+\](?: hint=(\w+)/(\w+))?(?: context)? \|", re.M)
SEG_LINE = re.compile(r"^(\w+-\d{8}-\d{4}) \| [\d:]+ \| (\w+) \|", re.M)


class FakeMessages:
    def __init__(self):
        self.calls = []

    def create(self, model, max_tokens, system, messages, output_config):
        prompt = messages[0]["content"]
        schema = output_config["format"]["schema"]
        self.calls.append(model)
        if schema == schemas.SEGMENTER:
            out, seg, prev = [], 0, None
            for lid, typ, role in LINE.findall(prompt):
                typ, role = typ or "VISITOR", role or "UNKNOWN"
                if typ != prev:
                    seg += 1
                    prev = typ
                out.append({"line_id": lid, "segment": f"x{seg}", "segment_type": typ, "parent_segment": None,
                            "role": role, "role_confidence": 0.9})
            body = {"lines": out}
        elif schema == schemas.VISITOR_TYPE:
            ids = [m[0] for m in SEG_LINE.findall(prompt)]
            body = {"visitor_type": "NEW", "evidence_line_ids": ids[:1], "confidence": 0.8}
        else:
            r_ids = [lid for lid, role in SEG_LINE.findall(prompt) if role == "RECEPTIONIST"]
            body = {"verdicts": [{"standard": s, "verdict": "PASS", "sub_checks": [{"name": "x", "value": True}],
                                  "evidence_line_ids": r_ids[:1], "rationale": "fake", "confidence": 0.65}
                                 for s in ("S1", "S2", "S3", "S4", "S5", "S6")],
                    "apology_after_long_wait": None}
        return SimpleNamespace(stop_reason="end_turn", stop_details=None,
                               content=[SimpleNamespace(type="text", text=json.dumps(body))],
                               usage=SimpleNamespace(input_tokens=1000, output_tokens=100))


def _client(tmp_path):
    c = LLMClient()
    c.cache_dir = tmp_path
    fake = SimpleNamespace(messages=FakeMessages())
    c._client = fake
    return c, fake


def test_variant_d_runs_with_fake_client(tmp_path):
    c, fake = _client(tmp_path)
    res = run_day("HYD1", "2026-10-13", "D", c)
    visitor = [s for s in res["segments"] if s["type"] == "VISITOR"]
    assert visitor, "segments produced"
    s1 = [v for v in res["verdicts"] if v["standard"] == "S1"]
    assert all(v["model"] == "code" for v in s1), "S1 is decided in code, never by the LLM"
    assert "claude-sonnet-5-5" in fake.messages.calls, "low confidence (0.65) must escalate to Sonnet"
    assert any(s["escalated"] for s in visitor)
    assert res["usage"]["cost_inr"] > 0
    # second run: everything from cache, identical output, no new API calls
    n = len(fake.messages.calls)
    c2, fake2 = _client(tmp_path)
    res2 = run_day("HYD1", "2026-10-13", "D", c2)
    assert fake2.messages.calls == [] and c2.usage.cache_hits > 0
    assert [v["verdict"] for v in res2["verdicts"]] == [v["verdict"] for v in res["verdicts"]]
    assert n > 0


def test_variant_b_uses_no_rule_hints(tmp_path):
    c, fake = _client(tmp_path)
    res = run_day("PUN1", "2026-10-13", "B", c)
    assert set(fake.messages.calls) == {"claude-haiku-5-5"}
    assert res["variant"] == "B"
