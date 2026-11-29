# Where it breaks

Top 10 holdout failures for variant A (Rules only), most severe standard first. Excerpts are redacted `display_text` with the pipeline's predicted roles. Origin is the first stage where the error starts.

## Expected weak spots (and what we measured)

| Weak spot | Hard-case tag | Holdout verdict accuracy |
|---|---|---|
| Companions speaking for the visitor | `companion` | 83.3% |
| Very short back-to-back visits | `back_to_back` | 83.3% |
| Sarcasm in polite words | `sarcasm` | 66.7% |
| Regional-language stretches | `regional` | 86.1% |
| Merged lines during overlap | `merged_line` | 77.8% |
| Paraphrased anchor offer | `paraphrase_anchor` | 55.6% |
| Visitor asks for the anchor themselves | `self_request` | 88.9% |
| Key stretch inaudible | `inaudible` | 55.6% |

Synthetic-data limit: real ceiling-mic audio is noisier than this generator; a real deployment needs a real-audio pilot and the client's own manual audit before any number is quoted.

## Top 10 failures

### 1. S3 — truth PASS, machine FAIL — origin: speaker
Segment `HYD1-2026-10-13-v022` · hard cases: asr_keyword, offered_declined · rationale: No proactive offer found.

```
13:36:25 VISITOR      Doctor ne aaj aane bola tha, last time aayi thi.
13:36:54 RECEPTIONIST Haan?
13:37:03 VISITOR      Can I have your name please?
13:37:06 VISITOR      [NAME].
13:37:12 RECEPTIONIST Let me pull up your record.
13:37:22 VISITOR      I see, this is your second week of the plan.
13:37:28 RECEPTIONIST Today let's do your prow grace re-asses mint and compare with the start.
13:37:36 VISITOR      No, not today, I'm in a hurry.
13:37:39 RECEPTIONIST Koi baat nahi, next time kar lenge.
13:37:47 RECEPTIONIST Aap baithiye, aapko bulayenge Theek hai, thank you.
```

### 2. S3 — truth PASS, machine FAIL — origin: segmentation
Segment `HYD1-2026-10-14-v030` · hard cases: paraphrase_anchor, no_apology · rationale: No proactive offer found.

```
16:20:14 VISITOR      Hello, mera session hai aaj.
16:23:15 RECEPTIONIST Hello ji, aaiye, bataiye kya help karun?
16:23:18 RECEPTIONIST Naam kya hai aapka?
16:23:21 VISITOR      [NAME].
16:23:29 RECEPTIONIST Haan, aapka record khol rahi hoon.
16:23:35 VISITOR      I see, this is your sixth session.
16:23:41 RECEPTIONIST Aaj phir se angles measure kar lete hain, dekhte hain shuru se kitna farak aaya.
16:23:48 VISITOR      Haan theek hai.
16:23:53 RECEPTIONIST Aap baithiye, aapko bulayenge.
16:24:00 VISITOR      Thank you.
```

### 3. S3 — truth CANNOT_TELL, machine FAIL — origin: speaker
Segment `HYD1-2026-10-14-v038` · hard cases: inaudible, offered_declined · rationale: No proactive offer found.

```
18:25:13 COMPANION    Hi, I'm here for my follow-up.
18:25:47 RECEPTIONIST Namaste, welcome to Lumen! Bataiye.
18:25:49 VISITOR      Ek baar me samajh nahi aata kya?
18:25:52 RECEPTIONIST Can I have your name please?
18:25:58 VISITOR      Mera naam [NAME] hai.
18:26:06 RECEPTIONIST Haan, aapka record khol rahi hoon.
18:26:19 VISITOR      Haan, aapka second week of the plan chal raha hai na.
18:26:27 UNKNOWN      [inaudible]
18:26:32 VISITOR      No, not today, I'm in a hurry.
18:26:37 RECEPTIONIST Koi baat nahi, next time kar lenge.
18:26:44 RECEPTIONIST Aap baithiye, aapko bulayenge.
18:26:51 VISITOR      Okay, thanks.
```

### 4. S3 — truth CANNOT_TELL, machine FAIL — origin: speaker
Segment `HYD1-2026-10-13-v014` · hard cases: inaudible · rationale: No proactive offer found.

```
12:38:44 COMPANION    Hi, I'm here for my follow-up.
12:39:17 RECEPTIONIST Haan, next.
12:39:28 VISITOR      Can I have your name please?
12:39:33 VISITOR      Mera naam [NAME] hai.
12:39:41 RECEPTIONIST Haan, aapka record khol rahi hoon.
12:39:51 VISITOR      Achha, session number eight hai aapka, good progress.
12:39:57 UNKNOWN      [inaudible]
12:40:01 RECEPTIONIST Haan, kar lijiye.
12:40:05 VISITOR      Parking kahan hai?
12:40:13 RECEPTIONIST Basement me, free hai.
12:40:19 RECEPTIONIST Thank you, wahan baith jaiye.
12:40:26 VISITOR      Theek hai, thank you.
```

### 5. S3 — truth PASS, machine FAIL — origin: judgement
Segment `HYD1-2026-10-13-v038` · hard cases: paraphrase_anchor · rationale: No anchor keyword found.

```
18:01:07 VISITOR      Hi.
18:01:21 RECEPTIONIST Hello ji, aaiye, bataiye kya help karun?
18:01:23 RECEPTIONIST What brings you in today?
18:01:29 VISITOR      Pehli baar aayi hoon. Mujhe back pain hai.
18:01:35 RECEPTIONIST Aapka naam bataiye?
18:01:37 VISITOR      [NAME].
18:01:40 RECEPTIONIST Your phone number please?
18:01:43 VISITOR      Number hai 98XX-XXXX.
18:01:49 RECEPTIONIST Ek baar chalke aur jhukke dikhana padega, angles note karenge, free hai, phir plan banega.
18:01:59 VISITOR      Okay, sure.
18:02:05 RECEPTIONIST After that the doctor will see you and explain the plan.
18:02:07 VISITOR      Can I come in the evening?
18:02:12 VISITOR      Mujhe nahi pata.
18:02:14 RECEPTIONIST Please have a seat, we'll call you.
```

### 6. S3 — truth FAIL, machine CANNOT_TELL — origin: judgement
Segment `HYD1-2026-10-13-v046` · hard cases: walk_out · rationale: No proactive offer found.

```
19:38:44 VISITOR      Doctor ne aaj aane bola tha, last time aayi thi.
19:40:19 VISITOR      Excuse me, sun rahe ho?
19:41:54 VISITOR      Forget it, I'll come later.
```

### 7. S3 — truth FAIL, machine CANNOT_TELL — origin: judgement
Segment `HYD1-2026-10-14-v020` · hard cases: walk_out · rationale: No anchor keyword found.

```
14:07:01 VISITOR      Hello, it's my first time here, I have shoulder stiffness.
14:08:11 VISITOR      Hello? Koi hai?
14:09:25 VISITOR      Forget it, I'll come later.
```

### 8. S3 — truth PASS, machine FAIL — origin: speaker
Segment `HYD1-2026-10-14-v036` · hard cases: staff_interrupt · rationale: No anchor keyword found.

```
17:33:35 VISITOR      Hi, welcome to Lumen Clinics. Bataiye Excuse me, neck pain ka problem hai, pehli baar aaya hoon.
17:33:43 RECEPTIONIST Kis cheez ke liye aaye hain aap?
17:33:49 VISITOR      Mujhe neck pain hai.
17:33:51 RECEPTIONIST Naam kya hai aapka?
17:33:57 VISITOR      [NAME].
17:34:05 RECEPTIONIST Your phone number please?
17:34:07 VISITOR      98XX-XXXX.
17:34:23 OTHER_STAFF  We'll begin with a free mobile ity assessment.
17:34:29 RECEPTIONIST Haan, kar lijiye After that the doctor will see you and explain the plan.
17:34:45 VISITOR      Kya ghar pe exercise karni padegi?
17:34:45 RECEPTIONIST Therapist session me sab samjha denge.
17:34:52 RECEPTIONIST Please have a seat, we'll call you.
17:35:00 VISITOR      Theek hai, thank you.
```

### 9. S3 — truth FAIL, machine PASS — origin: judgement
Segment `HYD1-2026-10-15-v007` · hard cases: self_request · rationale: Anchor offered.

```
12:12:06 VISITOR      Excuse me, neck pain ka problem hai, pehli baar aaya hoon.
12:12:20 RECEPTIONIST Namaste, welcome to Lumen! Bataiye.
12:12:27 RECEPTIONIST Bataiye, kya concern hai?
12:12:37 VISITOR      Mujhe neck pain hai.
12:12:46 RECEPTIONIST Can I have your name please?
12:12:49 VISITOR      [NAME].
12:12:54 RECEPTIONIST Aur aapka phone number?
12:13:01 VISITOR      Number hai 98XX-XXXX.
12:13:08 RECEPTIONIST Mujhe assessment karwana hai Haan ho jayega, baithiye.
12:13:19 RECEPTIONIST Aap baithiye, aapko bulayenge.
12:13:27 VISITOR      Okay, thanks.
```

### 10. S3 — truth FAIL, machine CANNOT_TELL — origin: visitor_type
Segment `HYD1-2026-10-15-v010` · hard cases: walk_out · rationale: Visitor type unknown.

```
12:29:20 VISITOR      Excuse me.
12:30:30 VISITOR      Excuse me, sun rahe ho?
12:31:44 VISITOR      Forget it, I'll come later.
```
