"""Anthropic client wrapper: JSON-schema structured output, disk cache keyed by
hash(model + system + prompt + schema), token/cost accounting.

Re-runs are free and identical: a cache hit never calls the API. With no
ANTHROPIC_API_KEY and no cached response, LLMUnavailable is raised and the
pipeline variant that needed it is reported as not run.
"""
from __future__ import annotations

import hashlib
import json
import os
import time
from dataclasses import dataclass, field
from pathlib import Path

from common import config
from common.config import ROOT


class LLMUnavailable(RuntimeError):
    pass


@dataclass
class Usage:
    calls: int = 0
    cache_hits: int = 0
    input_tokens: dict = field(default_factory=dict)
    output_tokens: dict = field(default_factory=dict)

    def add(self, model: str, inp: int, out: int):
        self.input_tokens[model] = self.input_tokens.get(model, 0) + inp
        self.output_tokens[model] = self.output_tokens.get(model, 0) + out

    def cost_inr(self) -> float:
        cfg = config.pipeline()["llm"]
        usd = 0.0
        for m, n in self.input_tokens.items():
            usd += n / 1e6 * cfg["pricing_usd_per_mtok"][m]["input"]
        for m, n in self.output_tokens.items():
            usd += n / 1e6 * cfg["pricing_usd_per_mtok"][m]["output"]
        return round(usd * cfg["usd_to_inr"], 2)


class LLMClient:
    def __init__(self, use_cache: bool = True, sample_tag: str = ""):
        cfg = config.pipeline()["llm"]
        self.cache_dir = ROOT / cfg["cache_dir"]
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.use_cache = use_cache
        self.usage = Usage()
        self._client = None
        self.max_tokens = cfg["max_tokens"]

    @staticmethod
    def available() -> bool:
        return bool(os.environ.get("ANTHROPIC_API_KEY"))

    def _api(self):
        if self._client is None:
            if not self.available():
                raise LLMUnavailable("ANTHROPIC_API_KEY is not set and the response is not cached")
            import anthropic
            self._client = anthropic.Anthropic()
        return self._client

    def _key(self, model, system, prompt, schema, sample):
        blob = json.dumps([model, system, prompt, schema, sample], sort_keys=True, ensure_ascii=False)
        return hashlib.sha256(blob.encode("utf-8")).hexdigest()

    def json_call(self, model: str, system: str, prompt: str, schema: dict, sample: int = 0) -> dict:
        """One structured call. `sample` distinguishes self-consistency votes in the cache."""
        key = self._key(model, system, prompt, schema, sample)
        path: Path = self.cache_dir / f"{key}.json"
        if self.use_cache and path.exists():
            self.usage.cache_hits += 1
            rec = json.loads(path.read_text(encoding="utf-8"))
            u = rec.get("usage", {})
            self.usage.add(rec.get("model", model), u.get("input", 0), u.get("output", 0))
            return rec["output"]
        client = self._api()
        t0 = time.time()
        response = client.messages.create(
            model=model,
            max_tokens=self.max_tokens,
            system=system,
            messages=[{"role": "user", "content": prompt}],
            output_config={"effort": "low", "format": {"type": "json_schema", "schema": schema}},
        )
        if response.stop_reason == "refusal":
            raise LLMUnavailable(f"model refused: {response.stop_details}")
        text = next(b.text for b in response.content if b.type == "text")
        output = json.loads(text)
        self.usage.calls += 1
        self.usage.add(model, response.usage.input_tokens, response.usage.output_tokens)
        path.write_text(json.dumps({"model": model, "output": output, "seconds": round(time.time() - t0, 2),
                                    "usage": {"input": response.usage.input_tokens, "output": response.usage.output_tokens}},
                                   ensure_ascii=False), encoding="utf-8")
        return output
