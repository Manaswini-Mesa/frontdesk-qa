# Annotation guide (manual audit)

You will label **120 visitor interactions** (60 validation, 60 holdout) in the app's **Labelling tool**. You see redacted text only:
no speaker labels, no machine verdicts, no synthetic truth. Work alone; do not discuss items with the other annotator until adjudication.

## For every interaction, give one verdict per standard

`PASS` · `FAIL` · `NA` (does not apply to this visitor) · `CAN'T TELL` (the transcript is too broken to judge — use it instead of guessing).

First decide who is speaking and whether the visitor is **new** or **returning** (follow-up, session number, record lookup → returning).
The anchor action for each clinic is shown under the radio buttons and on the *Rubric* page.

| Std | Question | Applies to | PASS when | FAIL when |
|---|---|---|---|---|
| S1 | Acknowledged promptly? | all | First in-person reply ≤ 60 s after the visitor's first words, or a greeting before they speak. Phone talk does not count. | Later than 60 s, or the visitor leaves unattended. |
| S2 | New-visitor intake? | new | Greeting + asks the concern + takes name + takes phone. (Explaining the next step is a bonus, not required.) | Any of the four missing. |
| S3 | Anchor action offered? | new + returning | Reception proactively offers it, in any wording. New → baseline; returning → progress check. Offered then declined still passes. | Never offered; only the visitor asks and reception agrees; returning visitor offered a fresh baseline. |
| S4 | Returning visitor recognised? | returning | Record looked up **and** plan stage acknowledged ("third month", "session 8"). | Either missing. |
| S5 | Questions handled? | visitors who ask | Every question answered or routed to a person. | Ignored, or "pata nahi / I don't know" with no routing. |
| S6 | Tone OK? | all | Courteous; after a wait over 60 s, an apology or acknowledgement. | Curt, dismissive or sarcastic (even in polite words); long wait with no apology. |

## Examples

- S3 PASS: "Pehle ek free assessment kar lete hain, das minute lagenge." · "Teen mahine ho gaye, progress check kar lete hain, compare ho jayega."
- S3 FAIL: Visitor: "Mujhe assessment karwana hai." Receptionist: "Haan theek hai, baithiye."
- S6 FAIL (sarcasm): "Wah, aap toh bilkul time pe aaye hain, sirf ek ghanta late."
- S1 needs times: compare the visitor's first line with the receptionist's first in-person line; phone lines in between ("Hello, Lumen Clinics…") do not count.

## Process

1. Annotator 1 and annotator 2 each label all 120 (if no peer is available: the same person twice, ≥ 5 days apart — say so in the report).
2. Export from the Labelling tool → save as `data/manual_audit/annotator_1.json` / `annotator_2.json`.
3. Adjudicate disagreements together; record the final label and reason → `data/manual_audit/adjudicated.json`.
4. `make eval` reports annotator-vs-annotator kappa, human-vs-synthetic agreement and machine-vs-adjudicated-human agreement.
