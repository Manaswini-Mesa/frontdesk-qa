# CLAUDE.md — non-negotiable rules for this repo

SPEC.md is the source of truth. These rules override convenience:

- Synthetic data and fictional names only. Never fetch or use real recordings.
- Redact before display: phone numbers → `98XX-XXXX`; names given after a name request → `[NAME]`. The app, reports and LLM prompts use only `display_text`.
- Every number (waits, durations, rates) is computed in code from labels. The LLM decides structure and judgement only. S1 is decided in code.
- Every LLM output cites `line_id`s, never free-text quotes. Validate every citation (`audit/evidence.py`).
- Ground truth (`data/truth/`) and manual-audit labels are read only inside `eval/` (and the generator that writes them).
- All thresholds, models, windows and rubric content live in `config/*.yaml`. No business-specific words in pipeline code (a test enforces it).
- Cache every LLM call by hash(model + prompt + schema). Fixed seeds. Re-runs must be free and identical.
- Before the first holdout run of an LLM variant, git-tag `eval-freeze`. Never tune on the holdout.
- Tests with every module; `make test` green before any change lands.
- Receptionist-level scores only with ≥ 15 interactions and always with a confidence interval. Coaching, not automated HR decisions.
- Never report a metric for a variant that did not run; say "not run".
