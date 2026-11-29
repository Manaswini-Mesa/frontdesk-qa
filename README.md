# Front-Desk Conversation Auto-QA

**Live app:** https://frontdesk-qa.vercel.app · **Spec:** [SPEC.md](SPEC.md) · **Evaluation:** [reports/eval.md](reports/eval.md) · **Where it breaks:** [reports/where_it_breaks.md](reports/where_it_breaks.md)

**Used inside:** the [Lumen Imaging RIS](https://github.com/Manaswini-Mesa/radiology-ris) ([live](https://radiology-ris-iota.vercel.app/#/qa/conversations)) — its QA section shows this engine's scorecard for a radiology reception desk, run on `config/rubric.radiology.yaml` with no code changes (rules-only: 96% boundary F1, 79% verdict agreement on that desk).

> **[Placeholder — my healthcare front-desk story]** At [hospital / clinic], I [your role]. Front-desk quality was judged by a manager
> listening to a handful of calls a month, so the real patterns — waits during lunch cover, returning patients never offered a
> follow-up check — stayed invisible. This engine reads every conversation from one unlabelled desk recording, audits it against a
> rubric anyone can edit, and tells the manager what to fix first. It was tuned on skin and dental clinics, then tested on a
> physiotherapy clinic it had never seen.

## The problem

Clinic reception desks are recorded, but the transcript arrives as **one continuous stream per desk per day**: timestamps, no speaker
labels, no breaks between visitors, one-sided phone calls and staff chatter mixed in, ASR errors, and code-switched English / Hindi /
Hinglish with some Kannada or Telugu. Managers audit 1–2% by hand. This engine:

1. splits the stream into segments and sets aside phone calls, staff chatter and background (`VISITOR / PHONE / STAFF / BACKGROUND`),
2. labels who said each line (receptionist, visitor, companion, colleague, receptionist-on-phone, mixed …),
3. audits each visitor interaction against a **rubric YAML** (six standards; the anchor action is the one that converts), and
4. produces a clinic scorecard with real (redacted) verbatims, coaching cards and a review queue — all measured against ground truth.

The client is fictional (**Lumen Clinics**: skin & hair in Bengaluru, dental in Pune, physiotherapy in Hyderabad). **All data is synthetic.**

## Three headline numbers (holdout = unseen physiotherapy clinic, variant A)

| | |
|---|---|
| **96%** interaction boundary F1 | one stream → 140+ interactions/day, ±1 line |
| **100% / 91%** phone-call precision / recall | one-sided calls set aside, incl. calls taken mid-wait |
| **85%** verdict agreement vs synthetic truth | rules-only floor; target 88% needs the LLM variants |

Full table, ablations, per-standard kappa, per-hard-case accuracy and error origins: [reports/eval.md](reports/eval.md).

### Honest status

| Part | Status |
|---|---|
| Synthetic generator (9 clinic-days, 415 interactions, 15 hard cases ≥ 9× each, 100% card-vs-render validation) | ✅ done |
| Ingest, normalise, redaction (no 6+ digit runs, names after a name request → `[NAME]`) | ✅ done, tested |
| Variant **A** rules-only pipeline + eval harness | ✅ run on all 9 clinic-days |
| Variants **B/C/D** (LLM segmenter, Sonnet re-tag, Haiku judge, Sonnet escalation, S3 3-vote) | ✅ implemented and tested end-to-end with a fake client · ⏳ **not run** — needs `ANTHROPIC_API_KEY` |
| Manual audit (120 stratified segments, blind labelling page, kappa report) | ✅ tooling · ⏳ **human labels pending** |
| App (10 pages, drill-down everywhere, review overrides change every number) | ✅ live |

No LLM metric anywhere in this repo is estimated or invented: variants that did not run say "not run".

| Holdout target | Variant A | Target | |
|---|---|---|---|
| Boundary F1 | 96.1% | ≥ 90% | ✅ |
| Phone precision / recall | 100% / 91.2% | ≥ 95% / 90% | ✅ |
| Speaker accuracy | 85.2% | ≥ 92% | ❌ rules can't resolve turn order in short replies |
| Visitor type | 97.8% | ≥ 90% | ✅ |
| Verdict agreement | 85.1% | ≥ 88% | ❌ paraphrase, sarcasm, speaker errors |
| Min kappa per standard | 0.45 (S5) | ≥ 0.70 | ❌ |
| Evidence validity | 100% | ≥ 95% | ✅ |
| Cost / runtime per clinic-day | ₹0 / < 1 s | ≤ ₹40 / ≤ 3 min | ✅ |

Caveat: the synthetic dialogues are template-rendered, which makes the rules floor unrealistically high on clean cases. Real
ceiling-mic audio is noisier; a deployment needs a real-audio pilot and the client's own manual audit before any number is quoted.

## How it works

```
raw transcript ─► 0 ingest/normalise/redact ─► 1 rule priors ─► 2 LLM segmenter+speakers (60-line windows, 15 overlap, stitched)
                                                     └─ hints ───┘            │
                                              3 consistency pass (Sonnet re-tags doubtful segments)
                                                                              │
             set aside: PHONE / STAFF / BACKGROUND ◄──────────────────────────┤
                                                                              ▼
       4 visitor type ─► 5 measures (waits, in code) ─► 6 audit judge (Haiku, cites line ids) ─► 7 escalation (Sonnet, S3 3-vote)
                                                                              │         ▲ rubric YAML
                                                    8 review queue ◄──────────┤
                                                    9 scorecard / coaching / heatmap ◄── overrides win
```

- **Hybrid:** rules propose, the LLM decides structure and judgement, **code computes every number** (S1 is decided in code from the measured wait).
- **Evidence by line id:** every verdict cites `line_id`s; citations are validated (exists in segment, right speaker role) or the verdict becomes `CANNOT_TELL` → review.
- **Config, not code:** `config/rubric.<business>.yaml` holds standards, anchor action, examples, thresholds and version; a test fails if pipeline code contains business words.
- **Cache:** every LLM call is cached by `sha256(model + prompt + schema)`; re-runs are free and identical. Structured JSON output via `output_config.format`.
- **Privacy by design:** the model only ever sees redacted `display_text`.

## Run it

Python 3.11+ (`pip install -e .` or `pip install pyyaml pydantic anthropic pytest`). `make` targets, or `python run.py <target>` on Windows:

```bash
make data      # generate 9 clinic-days + ground truth           (python run.py data)
make nightly   # variants A–D; B–D need ANTHROPIC_API_KEY         (python run.py nightly)
make eval      # reports/eval.md, where_it_breaks.md, audit sample
make export    # web/data/*.json
make test      # 14 tests incl. a fake-client run of variant D
make demo      # eval + export + serve the app on http://localhost:8765
```

To fill in variants B–D: `export ANTHROPIC_API_KEY=...` then `make nightly eval export`. Models: `claude-haiku-5-5` (default),
`claude-sonnet-5-5` (re-tag, escalation); prices and the INR rate live in `config/pipeline.yaml`.

## The app (https://frontdesk-qa.vercel.app)

| Page | For |
|---|---|
| Day scorecard — pass rates, top problems ranked by miss rate × severity, verbatims, worst hours, fix-first | Clinic manager |
| Day timeline — the day as a ribbon; phone calls hatched, staff dotted; click to open | Everyone |
| Interaction explorer — filters, inferred speakers, highlighted evidence, verdict cards | Manager, QA |
| Transcript — raw stream vs structured | Demo |
| Coaching cards — 2 strengths + 1 habit, own quotes, 90% CI, ≥ 15 interactions | Receptionist |
| Clinic heatmap — clinic × standard | Regional head |
| Review queue — accept / override with reason; overrides change every number | QA auditor |
| Labelling tool — blind, one radio group per standard, exports labels | Annotators |
| Accuracy — targets, ablations A–D, kappa, hard cases, error origins, where it breaks | Reviewers |
| Rubric — the three business YAMLs; "a new desk is a new YAML file" | Everyone |

## Synthetic data

`generator/`: seeded **scenario cards** (truth lives on the card) → template **render** into a labelled Hinglish dialogue using only behaviours on
the card → **validate** by re-deriving every flag from the text (re-render ≤ 3×, else drop) → **noise** (ASR confusions 8%, truncation 4%,
merged speakers 2%, `[inaudible]` 2%, background 3%, ±2 s jitter) → **assemble** on a day timeline with phone calls, staff chatter and
background → strip labels. Truth is written to `data/truth/` and is read only by `eval/`.

Planted stories: Pune dental rarely offers returning patients the recall check; Bengaluru waits spike 13:00–15:00; Hyderabad tone slips after
18:00; one Bengaluru receptionist never acknowledges plan stage. Splits: **dev** = Bengaluru + Pune days 1–2, **validation** = day 3,
**holdout** = Hyderabad physio days 1–3 (unseen business type).

## Privacy, purpose and assumptions

- Synthetic data and fictional names only; no real recordings were used.
- Redact before display (`98XX-XXXX`, `[NAME]`); raw text stays in the restricted store; retention configurable (default 30 days).
- Purpose limitation: service-quality coaching only. **Scores support coaching, not automated HR decisions.**
- Receptionists are identified by shift roster, never by voice; per-person scores need ≥ 15 interactions and always show a confidence interval.
- Deployment prerequisites: recording-notice signage at the desk; review by the client's counsel under India's DPDP Act, 2023.
- Text-only demo: the audio adapter (STT + diarisation → vendor JSON) is an interface stub.

## Repo layout

```
config/      rubrics (3), pipeline, generator, lexicon, ASR confusions
generator/   cards, render, validate, noise, assemble
ingest/      adapters (text, vendor JSON, audio stub), normalise, redact
rules/       stage-1 features, rule segmenter, keyword audit (variant A)
llm/         client + cache, prompts/, fewshots/, JSON schemas
segment/     stage 2 windows + stitching, stage 3 consistency
audit/       measures (S1 in code), judge + escalation + voting, evidence check
review/      queue + overrides        aggregate/  scores, coaching, heatmap, memo
eval/        metrics, evaluation, manual audit, reports
pipeline/    nightly orchestrator (variants A–D), web export
web/         static app (Vercel)       reports/   eval, where it breaks, findings memo, demo script
```
