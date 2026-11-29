# Front-Desk Conversation Auto-QA — Use Case, Specs and Claude Code Prompt

Nov 29, 2026

## 1. The generalised use case

Build an engine that turns a single, unlabelled front-desk recording into audited visitor interactions and a scorecard. The engine is driven by a rubric file, so the same code serves any walk-in front desk where reception must drive one key next step.

### The problem in one paragraph

Many consumer health and wellness businesses record their reception desks, but the transcript arrives as one continuous stream. It has timestamps but no speaker labels and no breaks between visitors, and phone calls are mixed in. Nobody can review it at scale, so managers audit perhaps 1–2% of conversations by hand. The questions are always the same: were visitors attended quickly, were new visitors taken through intake, did reception push the one step that converts them, and was the tone right?

### The fictional client: Lumen Clinics

- A chain of 14 outpatient specialty clinics (skin and hair, dental, physiotherapy) across Bengaluru, Pune and Hyderabad.
- Each clinic has one reception desk with one or two receptionists, open 10:00–20:00, with about 40–70 walk-ins and returning visitors a day.
- Each desk records a ceiling microphone feed. A speech-to-text vendor returns one timestamped transcript per desk per day, in English, Hindi, Hinglish and some Kannada or Telugu.
- The conversion step reception must push is the **anchor action**: a free baseline assessment for new visitors, and a progress re-assessment for returning ones.

### Why the anchor action matters

Every business of this kind has one step that turns a walk-in into a treated, paying customer: a diagnostic, a check-up, a test or an assessment. Reception is the first person who can push it. A desk that skips it on returning visitors quietly loses retention, because the visitor never sees their progress measured.

### The same engine at other front desks

Only the rubric file changes between businesses; the pipeline does not.

| Front desk | Anchor action for new visitors | Anchor action for returning visitors |
| --- | --- | --- |
| Hair-loss clinic or store | Free scalp test | Repeat scalp test to measure progress |
| Skin clinic | Skin analysis | Progress photo review |
| Dental clinic | Free check-up and X-ray | Six-monthly recall check |
| Optical store | Eye test | Prescription re-check |
| Diagnostics lab walk-in | Health package recommendation | Repeat test due reminder |
| Physiotherapy centre | Posture or mobility assessment | Progress re-assessment |
| Hospital OPD registration | Registration and triage questions | Follow-up slot booking |

## 2. Scope, users, deliverables and targets

The build covers text transcripts from 3 clinics over 3 days, scores every visitor interaction, and proves agreement with a double-annotated manual audit of at least 120 interactions. One whole clinic and one whole day are held out and never seen while tuning.

### Users and what each one needs

| User | Question they bring | What they get |
| --- | --- | --- |
| Clinic manager | How did my desk do yesterday, and what should I fix? | Daily scorecard, top three problems with verbatims, worst hours |
| Regional operations head | Which clinics and standards are slipping this week? | Clinic × standard heatmap and week-on-week trend |
| Receptionist | What should I do differently? | Personal coaching card: two strengths and one habit to change, each with their own quote |
| QA auditor | Which machine verdicts need a human? | Review queue with evidence and a one-click override |

### In scope

- Text transcripts with `[HH:MM:SS]` timestamps, no speaker labels, mixed languages.
- An optional audio path behind an adapter (speech-to-text plus diarisation), stubbed with clear interfaces but not required for the demo.
- Segmentation, phone-call separation, speaker attribution, visitor type, rubric audit, scorecard, coaching cards, review queue and evaluation.

### Out of scope

- Real visitor recordings or any real personal data.
- Live streaming; batch nightly runs only.
- Voice or face biometrics; receptionists are identified by shift roster, never by voice print.
- Automated HR decisions. Scores support coaching, and the README says so.

### Deliverables

| # | Deliverable | Proven by |
| --- | --- | --- |
| 1 | Clinic-level scorecard with the top reception problems and real verbatims | Every quote links to its line; every number drills down to interactions |
| 2 | Audit verdicts matching a manual audit of at least 40 conversations (this build: 120+) | Agreement and Cohen's kappa per standard on dev and holdout |
| 3 | Working pipeline that splits interactions, separates speakers and sets phone calls aside | Stage metrics against labelled ground truth |
| 4 | Coaching cards and review queue | Demo walkthrough; review edits flow back into reports |
| 5 | Evaluation report with ablations and cost | `reports/eval.md`, rules vs LLM vs hybrid |

### Success targets (holdout set)

| Measure | Target |
| --- | --- |
| Interaction boundary F1 (±1 line tolerance) | ≥ 0.90 |
| Phone calls set aside: precision / recall | ≥ 0.95 / ≥ 0.90 |
| Line-level speaker accuracy | ≥ 92% |
| Visitor type (new vs returning) accuracy | ≥ 90% |
| Verdict agreement with manual audit, all standards | ≥ 88% |
| Cohen's kappa per standard | ≥ 0.70 |
| Evidence validity: cited quote exists and supports the verdict | ≥ 95% |
| Cost per clinic-day | ≤ ₹40 of API spend |
| Runtime per clinic-day | ≤ 3 minutes with a warm cache |

Human annotators typically agree with each other at well under 100% on tone. If inter-annotator kappa on a standard is below 0.7, report it, and do not expect the machine to beat it.

## 3. Input reality, privacy and consent

Real desk transcripts are much messier than clean dialogue, so the build must expect eight kinds of mess and four kinds of segment, and it must redact personal data before anything is shown.

### What a desk transcript actually looks like

| Mess | What it looks like | What the pipeline must do |
| --- | --- | --- |
| No speaker labels | Every line is just `[time] words` | Infer speaker from words, turn order and context |
| No boundaries | Visitors run into each other, sometimes seconds apart | Detect starts and ends from greetings, closings, gaps and topic shifts |
| One-sided phone calls | Only the receptionist's half is audible, with gaps | Detect and set aside, including calls taken mid-interaction |
| Staff chatter | Receptionist talking to a colleague or doctor ("Sir, next patient ready hai") | Classify as staff, not as a visitor |
| ASR errors | Domain words mangled ("assessment" → "a sessment"), numbers garbled, lines cut off | Fuzzy matching; never rely on a single exact keyword |
| Code-switching | English, Hindi, Hinglish, some Kannada or Telugu, often in one sentence | Multilingual cues and an LLM that reads all of them |
| Merged speakers | Two people's words fused into one line during overlap | Allow a line to be marked `MIXED`; never force a single speaker |
| Background speech | TV, a doctor calling a name, a second visitor talking in the queue | Classify as background; exclude from audits |

Segment types the engine outputs: `VISITOR`, `PHONE`, `STAFF`, `BACKGROUND`. Only `VISITOR` segments are audited.

### Input formats (adapters)

- **Plain text**: one line per utterance, `[HH:MM:SS] text`. Lines without a timestamp are kept, attached to the previous line and logged.
- **Vendor JSON**: utterances with start and end times, optional word confidences and optional speaker clusters (`spk_0`, `spk_1`). When clusters exist, they are a hint, never trusted blindly, because ceiling-mic diarisation often merges people.
- **Audio (stub)**: an interface for speech-to-text plus diarisation that outputs the vendor JSON shape. Not needed for the demo.

### Privacy and consent

Desk conversations can include names, phone numbers and health complaints, which makes them sensitive personal data. India's Digital Personal Data Protection Act, 2023 governs how such data is collected and used. A real deployment must be reviewed by the client's counsel; this build follows these working rules:

- **Synthetic only**: no real recordings are used in this build.
- **Redact before display**: phone numbers become `98XX-XXXX`, and names said after a name request become `[NAME]`. Raw text stays in a restricted store, and the UI and reports only ever show redacted text.
- **Purpose limitation**: the data is used for service-quality coaching only, and the README states it.
- **Retention**: raw transcripts are configurable for deletion after N days (default 30); scores and redacted quotes are kept.
- **Signage assumption**: the client displays recording-notice signage at the desk. Flag this as a deployment prerequisite.
- **Staff fairness**: receptionist scores come from the shift roster. Any score shown per person needs at least 15 interactions, and confidence is always shown.

## 4. The standards rubric as config

The rubric is a YAML file with six standards. Each standard has a definition, who it applies to, sub-checks, pass rules, required evidence, and pass and fail examples. The audit judge is never asked a question the rubric does not define.

Every verdict is one of four values: `PASS`, `FAIL`, `NA` (not applicable to this visitor) or `CANNOT_TELL` (audio too broken to judge). `CANNOT_TELL` is never counted as a pass or a fail; it goes to the review queue.

### The six standards

| ID | Standard | Applies to | Pass rule | Severity |
| --- | --- | --- | --- | --- |
| S1 | Acknowledge promptly | All visitors | First in-person response ≤ 60 s after the visitor's first words, or a greeting before they speak; phone talk does not count | High if > 180 s |
| S2 | New-visitor intake | New | Greeting + asks the concern + captures name and phone; "explains next step" is a scored sub-check, not required to pass | High |
| S3 | Anchor action | New and returning | New: offers the baseline assessment in any wording. Returning: offers the progress re-assessment. Offered-then-declined still passes; a visitor asking for it themselves does not | Critical |
| S4 | Returning-visitor recognition | Returning | Looks up the record and acknowledges where they are in their plan ("third month", "your kit is ready") | Medium |
| S5 | Query handling | Visitors who ask a question | Every question is answered or routed to the right person; "I don't know" with no routing fails | Medium |
| S6 | Tone | All visitors | No curt, dismissive or sarcastic replies; after a wait over 60 s, an apology or acknowledgement | High |

The anchor action is critical because it drives conversion and retention. The scorecard always ranks problems by miss rate × severity weight (critical 3, high 2, medium 1).

### What one standard looks like in the file

```yaml
- id: S3
  name: Anchor action pushed
  applies_to: [new, returning]
  definition: >
    Reception proactively offers the anchor action: the free baseline
    assessment for new visitors, the progress re-assessment for returning ones.
  anchor_action:
    new: "free baseline assessment"
    returning: "progress re-assessment"
    synonyms_hint: ["assessment", "check-up", "analysis", "machine se check", "camera se photo"]
  pass_if:
    - receptionist offers it, in any wording, before the visitor leaves the desk
    - offered and the visitor declines (record decline reason)
  fail_if:
    - never offered
    - only the visitor mentions it and reception merely agrees
    - offered to a returning visitor as a new baseline instead of a progress check
  evidence_required: one receptionist quote that contains the offer, or the last two receptionist lines when failing
  severity: critical
  examples:
    pass:
      - "Pehle ek free assessment kar lete hain, das minute lagenge."
      - "Teen mahine ho gaye, progress check kar lete hain, compare ho jayega."
    fail:
      - visitor: "Mujhe assessment karwana hai."  receptionist: "Haan theek hai, baithiye."
```

The synonyms hint helps the rules baseline; the LLM judge reads the definition and examples, so paraphrases are caught.

### Rubric design rules

- Every standard is a yes/no question a human auditor can answer from the transcript alone.
- Every standard names its evidence, so a verdict without a quote is invalid.
- Thresholds (60 s, 180 s, minimum interactions per person) live in the file, not in code.
- The rubric carries a version number. Every verdict stores the rubric version it was judged under, so trends survive rubric changes.

## 5. Pipeline architecture

Ten stages run nightly per desk. Rules feed the LLM as hints, only visitor segments reach the audit judge, and the rubric file is the only business-specific input.

```mermaid
flowchart TD
  A[Desk recording transcript<br/>one stream, timestamps only, no speakers] --> B[0 Ingest, normalise, redact<br/>line IDs, ASR fixes, redacted display text]
  B --> C[1 Rule priors<br/>cues, gaps, speaker hints]
  B --> D[2 LLM segmenter and speakers<br/>60-line windows, JSON per line]
  C -- hints --> D
  D --> E[3 Consistency pass<br/>Sonnet re-tags doubtful segments]
  E --> X[Set aside<br/>PHONE, STAFF, BACKGROUND]
  E --> F[4-5 Visitor type and measures<br/>new or returning; wait computed in code]
  F --> G[6-7 Audit judge and escalation<br/>Haiku, Sonnet on doubt, cites line IDs]
  R[Rubric YAML<br/>six standards, editable] --> G
  G --> H[8 Review queue<br/>CANNOT_TELL, low confidence, QC]
  G --> I[9 Scorecard and app<br/>rankings, verbatims, coaching]
  H -- overrides --> I
  J[Evaluation, offline only<br/>truth, manual audit, ablations] -. feeds the accuracy page .-> I
```

Phone calls, staff chatter and background are set aside after the consistency pass. Review overrides flow into the scorecard, and evaluation reads outputs offline without ever feeding the pipeline.

## 6. Stage-by-stage specs

The pipeline is hybrid. Fast rules propose, an LLM decides on structure and judgement, and deterministic code computes every number such as wait times. Every LLM output cites line IDs rather than free text, so evidence can always be checked.

### Stage 0: Ingest, normalise, redact

- Parse with the adapter for the input format; give every line a stable `line_id` (`<clinic>-<date>-<n>`).
- Keep raw text; add `norm_text`: lowercase, fixed ASR-confusion dictionary ("a sessment" → "assessment"), number words to digits for detection only.
- Tag each line's language mix (English / Hindi-Latin / Hinglish / Kannada / Telugu) with a light script-and-lexicon detector.
- Redact phone numbers and post-name-request names into `display_text`. Detection uses `norm_text`; the UI only ever sees `display_text`.

### Stage 1: Rule priors

Cheap features for every line: gap from the previous line, greeting cue, closing cue, visitor-opener cue, phone-open and phone-close cues, staff-address cue ("sir, next patient"), question mark, digits spoken. From these, rules propose candidate boundaries, candidate segment types and a speaker prior per line. Rules also run alone as the **rules-only baseline** for the ablation.

### Stage 2: LLM segmenter and speaker tagger (one call per window)

- Slide a window of 60 lines with 15 lines of overlap across the day.
- The prompt contains the window, the rule priors as hints, segment-type and role definitions, and 4 hand-written examples covering nested phone calls, back-to-back visitors and staff chatter.
- The model tags every line; the output is strict JSON:

```json
{"lines": [
  {"line_id": "BLR1-20261014-0412", "segment": "v17", "segment_type": "VISITOR",
   "role": "RECEPTIONIST", "role_confidence": 0.93},
  {"line_id": "BLR1-20261014-0413", "segment": "p05", "segment_type": "PHONE",
   "parent_segment": "v17", "role": "RECEPTIONIST_ON_PHONE", "role_confidence": 0.88}
]}
```

- Roles: `RECEPTIONIST`, `VISITOR`, `COMPANION` (someone with the visitor), `OTHER_STAFF`, `RECEPTIONIST_ON_PHONE`, `BACKGROUND`, `MIXED`, `UNKNOWN`.
- **Stitching**: lines in overlap zones are decided by the window in which they sit more centrally. Segment IDs across windows are merged when they share lines.
- **Disagreement flag**: where the LLM and the rule prior disagree on a boundary or role with high rule confidence, the line is flagged for the stage 3 pass.

### Stage 3: Consistency pass

Per visitor segment, run a deterministic check: a segment needs at least one receptionist line and one visitor line, and long single-speaker runs are suspicious. Segments that fail, or that carry flagged lines, get one re-tag call with Sonnet that sees the whole segment plus 10 lines of context on each side.

### Stage 4: Visitor type

From the segment, classify the visitor as `NEW`, `RETURNING` or `UNKNOWN`, citing line IDs ("third month", "follow-up", "pehli baar"). `UNKNOWN` makes S2, S3 and S4 `CANNOT_TELL` unless the transcript clearly settles it.

### Stage 5: Deterministic measures

Computed in code from the labels, never by the LLM: first visitor line time, first in-person receptionist response, wait seconds, any phone call overlapping the wait, segment duration and number of visitor questions (lines with question form and a visitor role).

### Stage 6: Audit judge

- One call per visitor segment. Input: the rubric, the segment lines with IDs and roles, the stage 5 measures, and the visitor type.
- Output per standard: `verdict`, `sub_checks`, `evidence_line_ids`, `rationale` (one sentence) and `confidence`.
- **S1 is decided in code** from the measured wait; the judge only adds whether an apology followed a long wait (for S6).
- **Evidence validation**: every cited line must exist in the segment and be spoken by the role the standard needs. An invalid citation makes the verdict `CANNOT_TELL` and sends it to review.

### Stage 7: Escalation and self-consistency

- First pass with `claude-haiku-5-5`.
- Escalate to `claude-sonnet-5-5` when confidence is below 0.7, a rule verdict disagrees, or the standard is critical (S3) and the segment has a flagged line.
- For S3 on escalated segments, sample three times and take the majority; disagreement among the samples goes to review.
- Cache every call by a hash of the prompt and the model.

### Stage 8: Review queue

Items: `CANNOT_TELL`, confidence below 0.6, judge-vs-rules disagreement on critical standards, and a random 5% of everything for quality control. A reviewer sees the redacted segment, highlighted evidence and the proposed verdict, and accepts or overrides with a reason. Overrides win in all reports, and the best ones become new few-shot examples after the eval freeze.

### Stage 9: Aggregation

- Per clinic-day: pass rate per standard, problems ranked by miss rate × severity, 2–3 verbatims per problem, pass rate by hour, and median and 90th-percentile wait.
- Per receptionist (from roster time slots): shown only with at least 15 interactions, with a 90% confidence interval.
- Per week: clinic × standard heatmap and week-on-week change.

## 7. Synthetic data and the manual audit protocol

The generator produces 9 clinic-days, about 400 visitor interactions, from scenario cards. The truth comes from the card, never from the rendered text. A separate human manual audit of 120+ interactions tests both the machine and the rubric itself.

### How the generator works

1. **Scenario card** (deterministic, seeded): clinic, arrival time, visitor type, persona, language mix, and a yes/no flag for every rubric sub-check (greeted, concern asked, details captured, anchor offered, offered-then-declined, curt line, apology after wait), plus any hard-case tags and phone or staff interruptions.
2. **Render** (LLM): the card becomes a short Hinglish dialogue with `R:` and `V:` labels, in the clinic's vocabulary. The prompt forbids adding behaviours the card does not list.
3. **Validate** (separate LLM call plus rules): a checker reads the rendered dialogue and re-derives every flag. A mismatch triggers a re-render, up to 3 times, then the card is dropped and logged.
4. **Noise**: the noise injector applies ASR confusions, truncations, merged-speaker lines, inaudible markers, background lines and timestamp jitter at configured rates.
5. **Assemble**: dialogues, phone calls and staff chatter are laid on a day timeline with realistic gaps. Labels are stripped to make the raw transcript, and ground truth is written separately.

Render and validation outputs are cached, so the same seed always produces the same day.

### Volumes and splits

| Split | Clinic-days | Purpose |
| --- | --- | --- |
| Dev | Bengaluru skin and hair, Pune dental: days 1–2 (4 clinic-days) | Build rules, prompts and few-shots |
| Validation | Bengaluru and Pune: day 3 (2 clinic-days) | Tune thresholds; pick escalation settings |
| Holdout | Hyderabad physiotherapy: days 1–3 (3 clinic-days) | Final numbers only: unseen clinic, unseen vocabulary, unseen rubric anchor action |

The holdout uses a different business type on purpose. If the engine only works where it was tuned, this split exposes it.

### Planted stories (so the scorecards have findings)

- Pune dental almost never offers returning patients the recall check.
- Bengaluru waits spike 13:00–15:00 when one receptionist covers lunch and phones.
- Hyderabad intake is strong, but tone slips after 18:00.
- One Bengaluru receptionist handles the desk without greeting returning visitors by plan stage.

### Hard-case catalogue (each appears at least 6 times across the 9 days)

| Tag | What happens | Tests |
| --- | --- | --- |
| `paraphrase_anchor` | Anchor offered without its keyword | Judge reads meaning, not keywords |
| `self_request` | Visitor asks for the anchor; reception just agrees | Speaker accuracy feeding S3 |
| `offered_declined` | Offered, visitor says no | S3 still passes |
| `wrong_anchor` | Returning visitor offered a new baseline, not a progress check | S3 nuance |
| `back_to_back` | Next visitor speaks within 20 s, no greeting | Boundaries |
| `nested_phone` | Receptionist takes a call while a visitor waits | Phone detection and S1 |
| `companion` | A parent or spouse speaks for the visitor | Roles beyond two people |
| `staff_interrupt` | Doctor or colleague interrupts mid-interaction | `STAFF` detection |
| `sarcasm` | Dismissive tone with polite words | S6 beyond lexicons |
| `no_apology` | Long wait, no acknowledgement | S6 sub-check |
| `merged_line` | Two speakers fused in one line | `MIXED` role |
| `asr_keyword` | Key word mangled by ASR | Robustness |
| `regional` | A stretch in Kannada or Telugu (Latin script) | Multilingual handling |
| `walk_out` | Visitor leaves before being attended | S1 fail with no reply at all |
| `inaudible` | Key stretch unreadable | `CANNOT_TELL`, not a guess |

### Ground-truth files

- `lines.parquet`: line_id, clinic, date, t, raw_text, segment_id, segment_type, role, parent_segment.
- `segments.parquet`: segment_id, type, start/end line, visitor_type, receptionist_id (from roster), hard_case tags.
- `verdicts.parquet`: segment_id, standard, verdict, sub-checks, evidence line IDs.

The app and pipeline never read these files; only `eval/` does.

### Manual audit protocol

Synthetic truth tells you whether the machine matches the plan. A human audit tells you whether the rubric is clear enough for people to agree. Both are reported.

1. **Sample**: 120 visitor segments, stratified by clinic, hour and hard-case tag; 60 from validation and 60 from holdout.
2. **Guidelines**: a 2-page `annotation_guide.md` derived from the rubric, with the same examples.
3. **Two annotators**, blind to machine output and synthetic truth. You plus one peer; if no peer is available, you twice with a gap of at least 5 days, and say so.
4. **Tool**: a Streamlit labelling page showing the redacted segment and one radio group per standard.
5. **Adjudicate** disagreements together; record the final label and the reason.
6. **Report three agreements**: annotator vs annotator (rubric clarity), human vs synthetic truth (generator quality), and machine vs adjudicated human (the headline number).

## 8. Evaluation

Each stage is measured on its own, so errors can be traced to where they start. Four pipeline variants are compared to show what the LLM adds and what it costs. Headline numbers come from the holdout clinic only.

### Metrics per stage

| Stage | Metric | Definition |
| --- | --- | --- |
| Segmentation | Boundary F1 (±1 line) | Predicted start and end lines vs truth, with one line of tolerance |
| Segmentation | Exact-segment rate | Visitor segments whose line set matches truth exactly |
| Segment type | Precision / recall per type | `VISITOR`, `PHONE`, `STAFF`, `BACKGROUND`, by line overlap |
| Phone handling | Nested-call recall | Calls inside a visitor segment that were set aside and linked to their parent |
| Speakers | Line accuracy; macro F1 by role | Over lines inside true visitor segments |
| Visitor type | Accuracy | New vs returning vs unknown |
| Wait time | Mean absolute error in seconds | Computed wait vs true wait |
| Audit | Agreement and Cohen's kappa per standard | Against adjudicated human labels and against synthetic truth |
| Evidence | Validity rate | Cited lines exist, have the right role, and support the verdict (checked by rules plus a 50-item human spot check) |
| Calibration | Accuracy by confidence bucket | Should rise with confidence; report expected calibration error |
| Stability | Verdict flip rate | Same input run twice with cache off; target ≤ 3% |
| Hard cases | Accuracy per hard-case tag | Shows exactly which situations break the system |

### Ablations

| Variant | What it is | Why it is there |
| --- | --- | --- |
| A. Rules only | Stage 1 priors plus keyword audit | The floor; what a no-AI approach gets |
| B. LLM only | Stage 2 and 6 without rule priors | Shows whether priors help |
| C. Hybrid, Haiku | Full pipeline, no escalation | Cheapest AI option |
| D. Hybrid with escalation | Full pipeline with Sonnet escalation and S3 voting | Proposed system |

Report every metric for every variant, plus cost per clinic-day and runtime. The story is the trade-off: how much accuracy each rupee buys.

### Error analysis

- For every holdout disagreement, record the stage where it started (segmentation, speaker, visitor type or judgement) and the hard-case tag.
- Publish the top 10 failures with transcript excerpts in `reports/where_it_breaks.md`.
- Show a confusion table: error-origin stage × standard.

### Freeze rule

Prompts, few-shots, rules and thresholds are frozen and git-tagged `eval-freeze` before the holdout is run for the first time. Any change after that means a new tag and a second, clearly labelled holdout run. Both are reported.

## 9. Outputs, repo, tech stack and build phases

The build ends as a nine-page Streamlit app over a DuckDB file, produced by one `make nightly` command, and is built in eleven gated phases.

### App pages

| Page | For | Shows |
| --- | --- | --- |
| 1. Day scorecard | Clinic manager | Pass rate per standard, top problems ranked by miss rate × severity with verbatims, worst hours, "fix first" actions |
| 2. Day timeline | Everyone | Ribbon of the day: each visitor as a block coloured by misses, phone calls hatched, staff chatter dotted; click to open |
| 3. Interaction explorer | Manager, QA | Filters by standard, visitor type, hour and receptionist; segment view with roles, highlighted evidence and verdict cards with rationale and confidence |
| 4. Transcript | Demo | Raw stream vs structured stream, side by side |
| 5. Coaching cards | Receptionist | Two strengths and one habit, each with their own quote; shown only at 15+ interactions |
| 6. Clinic heatmap | Regional head | Clinic × standard pass rate for the week, with week-on-week arrows |
| 7. Review queue | QA auditor | Pending items, evidence, accept or override with reason |
| 8. Labelling tool | You and a peer | Blind manual audit, one radio group per standard |
| 9. Accuracy | Reviewers of the project | Stage metrics, ablations, kappa tables, per-hard-case accuracy, cost, top failures |

All text shown is redacted `display_text`. Every number drills down to the segments behind it.

### Output tables

- `segments`: segment_id, clinic, date, start, end, type, parent_segment, visitor_type, receptionist_id, rubric_version.
- `line_labels`: line_id, segment_id, role, role_confidence, source (rules / haiku / sonnet / review).
- `verdicts`: segment_id, standard, verdict, sub_checks (JSON), evidence_line_ids, rationale, confidence, model, escalated, reviewed_by.
- `daily_scores`: clinic, date, standard, applicable, passed, rate, severity_weighted_rank.

### Tech stack

Python 3.11, uv, DuckDB, pandas, Pydantic, PyYAML, Anthropic Python SDK (`claude-haiku-5-5`, `claude-sonnet-5-5`), Streamlit, Plotly, scikit-learn (kappa and F1), pytest, Makefile.

### Repo layout

```
frontdesk-qa/
├── CLAUDE.md  SPEC.md  Makefile  pyproject.toml
├── config/
│   ├── rubric.skin_hair.yaml  rubric.dental.yaml  rubric.physio.yaml
│   ├── pipeline.yaml          # windows, thresholds, escalation, models
│   ├── generator.yaml         # clinics, days, rates, hard cases, seeds
│   └── asr_confusions.yaml
├── generator/                 # cards, render, validate, noise, assemble
├── ingest/                    # adapters, normalise, redact
├── rules/                     # stage 1 priors + rules-only baseline
├── llm/                       # client, cache, prompts/, fewshots/, schemas
├── segment/                   # stage 2 windows, stitching, stage 3
├── audit/                     # visitor type, measures, judge, evidence check, escalation
├── review/                    # queue storage
├── aggregate/                 # scores, coaching, heatmap
├── eval/                      # metrics, ablations, agreement, reports
├── app/                       # Streamlit pages 1–9
├── data/{raw,truth,cache,manual_audit}/
├── reports/
└── tests/
```

### Build phases and gates

1. **P0 Scaffold**: repo, configs, CLAUDE.md, SPEC.md, Makefile. *Gate*: `make test` green.
2. **P1 Rubric**: three rubric files and a schema validator. *Gate*: every standard has definition, applies_to, pass_if, fail_if, evidence and two examples each way.
3. **P2 Generator**: cards, render, validate, noise, assemble for 9 clinic-days. *Gate*: card-vs-render validation ≥ 98%; every hard case appears ≥ 6 times; same seed gives identical files.
4. **P3 Ingest and redact**. *Gate*: zero unredacted numbers in `display_text` (test scans for 6+ digit runs).
5. **P4 Rules baseline (variant A)** and the eval harness. *Gate*: every metric computes on dev.
6. **P5 LLM segmenter and speakers** (stages 2–3). *Gate*: dev boundary F1 ≥ 0.90; phone recall ≥ 0.90.
7. **P6 Visitor type, measures and judge** (stages 4–7). *Gate*: evidence validity ≥ 95% on dev; S1 computed only in code.
8. **P7 Manual audit**: labelling page; you and a peer label 120 segments. *Gate*: inter-annotator kappa reported per standard.
9. **P8 Freeze and holdout**: tag `eval-freeze`; run variants A–D on validation and holdout. *Gate*: `reports/eval.md` complete.
10. **P9 App and aggregation**: pages 1–7 and 9, review queue, coaching cards. *Gate*: every number drills down; review overrides change reports.
11. **P10 Story**: README, findings memo, where-it-breaks, demo script. *Gate*: a stranger runs `make demo` and sees the app in under 10 minutes using cached LLM responses.

## 10. The complete Claude Code prompt

Paste everything in the block below into Claude Code in an empty folder. It is self-contained; sections 1–9 above are the longer rationale behind it.

````markdown
# Build: Front-Desk Conversation Auto-QA (portfolio prototype)

## Your role and working agreement
You are a senior applied-AI engineer. Build a production-shaped prototype in phases P0 to P10 (listed at the end). After each phase, stop and report: what you built, test results, the key metrics, risks and open questions. Wait for me to say "continue". Before P0, ask me at most 6 clarifying questions, only where this brief is genuinely ambiguous. Copy this prompt into SPEC.md in the repo and treat it as the source of truth.

## The problem
Consumer health and wellness businesses record their reception desks. The transcript arrives as ONE continuous stream per desk per day: timestamps, no speaker labels, no breaks between visitors, phone calls and staff chatter mixed in, ASR errors, code-switched English/Hindi/Hinglish with some Kannada or Telugu in Latin script. Nobody can review it at scale.

Build an engine that (1) splits the stream into segments and sets aside phone calls, staff chatter and background, (2) labels who said each line, (3) audits each visitor interaction against a configurable rubric, and (4) produces a clinic scorecard with real verbatims, all with measured accuracy against a manual audit.

The client is FICTIONAL: Lumen Clinics, 14 outpatient specialty clinics (skin and hair, dental, physiotherapy) in Bengaluru, Pune and Hyderabad. One desk per clinic, open 10:00 to 20:00, 40 to 70 visitors a day. The key step reception must push is the ANCHOR ACTION: a free baseline assessment for new visitors and a progress re-assessment for returning visitors. Only the rubric file changes between business types; the code must not contain any business-specific words outside config/.

## Non-negotiable rules
- Use only synthetic data and fictional names. Never fetch or use real recordings.
- Redact before display: phone numbers become 98XX-XXXX; names given after a name request become [NAME]. The app and reports show only display_text.
- Every number (wait time, durations, rates) is computed in code from labels. The LLM decides structure and judgement only.
- Every LLM output cites line_ids, never free-text quotes. Validate every citation.
- Ground truth (data/truth/) and manual audit labels are read only inside eval/.
- All thresholds, models, windows and rubric content live in config/*.yaml.
- Cache every LLM call by hash(model + prompt). Fixed seeds. Re-runs must be free and identical.
- Before the first holdout run, git-tag eval-freeze. Never tune on the holdout.
- Tests with every module; make test green before any phase ends.
- Receptionist-level scores appear only with 15+ interactions and always with a confidence interval. Scores are for coaching, not automated HR decisions; say so in the README.

## Tech stack
Python 3.11, uv, DuckDB, pandas, Pydantic v2, PyYAML, Anthropic Python SDK, Streamlit, Plotly, scikit-learn, pytest, Makefile. Models: claude-haiku-5-5 (default), claude-sonnet-5-5 (escalation and re-tagging). Read ANTHROPIC_API_KEY from env.

## Segment types and roles
Segment types: VISITOR, PHONE, STAFF, BACKGROUND. Only VISITOR segments are audited. A PHONE segment taken during a visitor interaction has parent_segment set to that visitor segment.
Line roles: RECEPTIONIST, VISITOR, COMPANION, OTHER_STAFF, RECEPTIONIST_ON_PHONE, BACKGROUND, MIXED, UNKNOWN.

## Rubric (config/rubric.<business>.yaml; build skin_hair, dental, physio)
Verdicts: PASS, FAIL, NA, CANNOT_TELL. CANNOT_TELL is never counted as pass or fail and goes to review.
Each standard has: id, name, applies_to, definition, sub_checks, pass_if, fail_if, evidence_required, severity (critical 3, high 2, medium 1), 2+ pass and 2+ fail examples, and a synonyms_hint used only by the rules baseline. The rubric has a version; every verdict stores it.
- S1 Acknowledge promptly (all visitors): first in-person receptionist response <= 60 s after the visitor's first line, or a greeting before they speak. Phone talk does not count. Severity high; flag > 180 s. Decided in CODE from the measured wait.
- S2 New-visitor intake (new): greeting + asks the concern + captures name and phone. Sub-check (not required): explains the next step. High.
- S3 Anchor action (new and returning): new = offers the baseline assessment in any wording; returning = offers the progress re-assessment. Offered-then-declined passes. A visitor requesting it themselves with reception merely agreeing fails. Offering a returning visitor a new baseline instead of a progress check fails. Critical.
- S4 Returning-visitor recognition (returning): looks up the record and acknowledges plan stage. Medium.
- S5 Query handling (visitors who ask a question): each question answered or routed; "I don't know" without routing fails. Medium.
- S6 Tone (all): no curt, dismissive or sarcastic replies; after a wait > 60 s, an apology or acknowledgement. High.
Anchor actions: skin_hair = skin and hair analysis / progress photo review; dental = check-up and X-ray / recall check; physio = mobility assessment / progress re-assessment.

## Synthetic data (generator/)
Pipeline: scenario card (seeded, deterministic) -> render with LLM into an R:/V: labelled Hinglish dialogue using only behaviours on the card -> validate with a separate LLM call plus rules that re-derive every flag (re-render up to 3 times, else drop and log) -> noise injection -> assemble on a day timeline with phone calls, staff chatter and background -> strip labels to make the raw transcript; write truth separately.
Card fields: clinic, business_type, arrival_time, visitor_type, persona, language_mix, receptionist_id (from a shift roster), one boolean per sub-check (greeted, concern_asked, details_captured, next_step_explained, anchor_offered, anchor_declined, anchor_wrong_type, record_looked_up, plan_stage_acknowledged, questions_answered, curt_line, sarcasm, apology_after_wait), wait_seconds, interruptions (phone / staff), hard_case tags.
Volumes: 3 clinics x 3 days = 9 clinic-days; about 45 visitors, 10 phone calls, 4 staff-chatter stretches and a few background lines per day.
Splits: DEV = Bengaluru skin_hair and Pune dental days 1-2; VALIDATION = those two clinics, day 3; HOLDOUT = Hyderabad physio days 1-3 (unseen business type).
Planted stories: Pune dental rarely offers returning patients the recall check; Bengaluru waits spike 13:00-15:00 (one receptionist on lunch cover and phones); Hyderabad intake is strong but tone slips after 18:00; one Bengaluru receptionist never acknowledges returning visitors' plan stage.
Hard cases (each >= 6 times overall): paraphrase_anchor, self_request, offered_declined, wrong_anchor, back_to_back (next visitor within 20 s, no greeting), nested_phone, companion, staff_interrupt, sarcasm, no_apology, merged_line, asr_keyword, regional, walk_out, inaudible.
Noise rates (config): ASR confusions 8% of domain words, truncations 4% of lines, merged-speaker lines 2%, [inaudible] 2%, background lines 3%, timestamp jitter +/-2 s.
Raw output: data/raw/<clinic>_<date>.txt with lines "[HH:MM:SS] text"; plus a vendor-JSON variant of one day to exercise the second adapter.
Truth: data/truth/lines.parquet (line_id, t, raw_text, segment_id, segment_type, role, parent_segment), segments.parquet (segment_id, type, visitor_type, receptionist_id, hard_cases), verdicts.parquet (segment_id, standard, verdict, sub_checks, evidence_line_ids).

## Pipeline stages
0 Ingest: adapters for plain text and vendor JSON (vendor speaker clusters are hints only); stable line_id <clinic>-<date>-<n>; norm_text (lowercase, ASR confusion dictionary, number words); language tag per line; redaction into display_text.
1 Rule priors: per-line features (gap, greeting, closing, visitor opener, phone open/close, staff address, question form, spoken digits) -> candidate boundaries, segment types and speaker priors. Also runs alone as ablation variant A with a keyword audit.
2 LLM segmenter + speaker tagger: sliding windows of 60 lines with 15 overlap; prompt = definitions, rule priors as hints, 4 hand-written few-shots (nested phone, back-to-back, staff chatter, companion). Strict JSON per line: line_id, segment, segment_type, parent_segment, role, role_confidence. Stitch windows (central window wins; merge segment ids sharing lines). Flag lines where LLM and high-confidence rules disagree.
3 Consistency pass: visitor segments need >= 1 receptionist and >= 1 visitor line; suspicious long single-role runs and flagged lines trigger one Sonnet re-tag with 10 lines of context each side.
4 Visitor type: NEW / RETURNING / UNKNOWN with evidence line_ids. UNKNOWN makes S2-S4 CANNOT_TELL unless clearly settled.
5 Measures (code only): first visitor line, first in-person receptionist reply, wait seconds, overlapping phone call, duration, visitor question count.
6 Audit judge: one call per visitor segment; input = rubric, segment lines with ids and roles, measures, visitor type. Output per standard: verdict, sub_checks, evidence_line_ids, rationale (one sentence), confidence. Validate: cited lines exist in the segment and have the role the standard requires; else CANNOT_TELL to review.
7 Escalation: Haiku first; escalate to Sonnet when confidence < 0.7, rules disagree, or S3 with a flagged line; for escalated S3, 3 samples majority vote, disagreement to review.
8 Review queue: CANNOT_TELL, confidence < 0.6, critical judge-vs-rules disagreement, random 5% QC. Overrides with reason win in all reports.
9 Aggregation: per clinic-day pass rate per standard; problems ranked by miss rate x severity with 2-3 redacted verbatims; pass rate by hour; median and p90 wait; per receptionist (15+ interactions, 90% CI); weekly clinic x standard heatmap.

## Evaluation (eval/)
Metrics: boundary F1 (+/-1 line), exact-segment rate, per-type precision/recall, nested-call recall, speaker line accuracy and macro F1, visitor-type accuracy, wait MAE, verdict agreement and Cohen's kappa per standard (vs adjudicated human and vs synthetic truth), evidence validity, calibration by confidence bucket with ECE, stability (flip rate with cache off, target <= 3%), accuracy per hard-case tag, cost and runtime per clinic-day.
Ablations: A rules only; B LLM only (no priors); C hybrid Haiku; D hybrid with escalation and voting. Report every metric for every variant.
Holdout targets for D: boundary F1 >= 0.90; phone P/R >= 0.95/0.90; speaker accuracy >= 92%; visitor type >= 90%; verdict agreement >= 88%; kappa >= 0.70 per standard; evidence validity >= 95%; <= Rs 40 API cost and <= 3 min per clinic-day with warm cache. If a target is missed, report it honestly with the cause.
Error analysis: for each holdout disagreement record the origin stage and hard-case tag; write reports/where_it_breaks.md with the top 10 failures and excerpts; include an origin-stage x standard table.
Manual audit: build a Streamlit labelling page (blind to machine output and truth). Sample 120 visitor segments stratified by clinic, hour and hard case (60 validation, 60 holdout). Two annotators (me and a peer, or me twice 5+ days apart). Write annotation_guide.md from the rubric. Store labels in data/manual_audit/. Report annotator-vs-annotator kappa, human-vs-synthetic-truth agreement, and machine-vs-adjudicated-human agreement.

## App (Streamlit, app/)
1 Day scorecard (rates, ranked problems with verbatims, worst hours, fix-first actions). 2 Day timeline ribbon (visitor blocks coloured by misses, phone hatched, staff dotted; click to open). 3 Interaction explorer (filters; roles; highlighted evidence; verdict cards with rationale and confidence). 4 Transcript raw vs structured. 5 Coaching cards (2 strengths, 1 habit, own quotes; 15+ interactions). 6 Weekly clinic x standard heatmap. 7 Review queue. 8 Labelling tool. 9 Accuracy (stage metrics, ablations, kappa, per-hard-case, cost, top failures). Every number drills down. Only display_text is shown.

## Repo
frontdesk-qa/ with CLAUDE.md (the non-negotiable rules), SPEC.md, Makefile (data, ingest, nightly, eval, app, demo, test), pyproject.toml, config/ (rubric.skin_hair.yaml, rubric.dental.yaml, rubric.physio.yaml, pipeline.yaml, generator.yaml, asr_confusions.yaml), generator/, ingest/, rules/, llm/ (client, cache, prompts/, fewshots/, schemas), segment/, audit/, review/, aggregate/, eval/, app/, data/{raw,truth,cache,manual_audit}/, reports/, tests/.

## Phases and gates
P0 Scaffold. Gate: make test green.
P1 Rubrics + schema validator. Gate: every standard complete with 2+ examples each way.
P2 Generator. Gate: card-vs-render validation >= 98%; each hard case >= 6 times; identical output for the same seed; print planted-story summary.
P3 Ingest + redaction. Gate: no 6+ digit runs in display_text.
P4 Rules baseline (A) + eval harness. Gate: all metrics compute on dev.
P5 Stages 2-3. Gate: dev boundary F1 >= 0.90, phone recall >= 0.90.
P6 Stages 4-7. Gate: dev evidence validity >= 95%; S1 computed only in code.
P7 Labelling page; STOP while I and a peer label 120 segments. Gate: inter-annotator kappa reported.
P8 Tag eval-freeze; run A-D on validation and holdout. Gate: reports/eval.md complete.
P9 Aggregation, review queue, coaching, app pages. Gate: drill-down everywhere; overrides change reports.
P10 Story: README (problem, three headline numbers, accuracy table, how to run, data generation, privacy, assumptions, a marked placeholder for my personal healthcare front-desk story), reports/findings_memo.md (one page per clinic: top problems, verbatims, three actions), reports/where_it_breaks.md, reports/demo_script.md. Gate: make demo runs from cache in under 10 minutes for a stranger.

Start with your clarifying questions, then P0.
````

## 11. Demo, storytelling and where it breaks

Lead with the raw stream turning into a structured day, then the scorecard, then the holdout numbers. The single most persuasive moment is the engine working on a clinic type it never saw.

### README opening (fill the brackets)

> At [hospital / clinic], I [your role]. Front-desk quality was judged by a manager listening to a handful of calls a month, so the real patterns, like waits during lunch cover and returning patients never offered a follow-up check, stayed invisible. This engine reads every conversation from one unlabelled desk recording, audits it against a rubric anyone can edit, and tells the manager what to fix first. It was tuned on skin and dental clinics, then tested on a physiotherapy clinic it had never seen.

### 4-minute demo script

1. **0:00–0:30 The raw problem**: show the Transcript page in raw mode: one stream, no speakers, phone calls inside.
2. **0:30–1:00 Structure**: toggle to structured; the day ribbon appears; point out a phone call taken while a visitor waited.
3. **1:00–1:45 Scorecard**: the top problem with severity, real quotes, worst hours, the fix-first action.
4. **1:45–2:30 One interaction**: open a paraphrased anchor offer; show the rules baseline missing it and the judge catching it, with cited lines.
5. **2:30–3:15 Trust**: the Accuracy page: holdout physio numbers, the A–D ablation with cost, and inter-annotator vs machine kappa.
6. **3:15–3:45 Swap the business**: change the rubric file and show that the same engine audits a dental desk.
7. **3:45–4:00 Close**: "A new desk is a new YAML file, not a new model."

### Where it is expected to break

- **Companions**: a parent speaking for a teenager confuses visitor-type and intake checks.
- **Very short back-to-back visits** with no greeting and no closing can merge.
- **Sarcasm** in polite words remains the hardest tone case; human annotators also disagree here.
- **Regional-language stretches** reduce speaker confidence; expect more `CANNOT_TELL` on those segments.
- **Merged lines** during overlap can attribute a receptionist's offer to the visitor.
- **Synthetic-data limits**: real ceiling-mic audio is noisier, and a real deployment needs a real-audio pilot and the client's own manual audit before any number is quoted.

Publish these honestly in `where_it_breaks.md`, with the measured accuracy per hard case beside each one.

### How to frame it

- **For a hair-loss, skin or wellness brand's store desk**: show the skin_hair rubric run; their scalp or skin test is simply the anchor action in the YAML.
- **For healthcare roles**: lead with OPD and clinic front desks, intake completeness and privacy-by-design.
- **In interviews**: talk about the three agreements (human vs human, human vs synthetic, machine vs human). It shows you know accuracy is only meaningful against how much people agree.
