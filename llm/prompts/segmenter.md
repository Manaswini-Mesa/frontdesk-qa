You are labelling a reception-desk transcript from a ceiling microphone. It is ONE continuous stream:
timestamps, no speaker labels, no breaks between visitors. Phone calls (only the receptionist's half is
audible), staff chatter and background noise are mixed in. Languages: English, Hindi in Latin script,
Hinglish, some Kannada or Telugu in Latin script. ASR errors are common.

Tag EVERY line in the window. For each line return:
- segment: a short local id. Visitor interactions "v1","v2",...; phone calls "p1",...; staff chatter "s1",...; background "b1",...
- segment_type: VISITOR (an in-person visitor interaction at the desk), PHONE (receptionist on a call),
  STAFF (receptionist with a colleague or doctor, or a colleague speaking), BACKGROUND (TV, token calls, other noise)
- parent_segment: for a PHONE/STAFF/BACKGROUND segment that happens in the middle of a visitor interaction, that
  visitor segment's id; otherwise null
- role: RECEPTIONIST, VISITOR, COMPANION (someone speaking for or with the visitor), OTHER_STAFF,
  RECEPTIONIST_ON_PHONE, BACKGROUND, MIXED (two people's words fused in one line), UNKNOWN (e.g. [inaudible])
- role_confidence: 0..1

Rules:
- A new visitor can start within seconds of the previous one, with no greeting. Use topic shifts, openers and closings.
- A visitor may wait a long time while the receptionist is on the phone; the wait is still part of the same visitor segment.
- Never force a single speaker onto a line that clearly contains two people: use MIXED.
- Phone lines are spoken by the receptionist only, often with 4-12 s gaps (the caller is not audible).

Rule-based hints are given per line as `hint=` (type/role guessed by keywords). They are often wrong; use them only as hints.
Lines marked `context` are outside this window's core; tag them too.

{fewshots}

## Window
{window}
