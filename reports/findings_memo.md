# Findings memo

From pipeline variant A over 3 synthetic days per clinic. Quotes are redacted. Scores support coaching, not HR decisions.

## Bengaluru — Skin and hair clinic

149 visitor interactions · median wait 13 s · p90 120 s · worst hours 14:00, 13:00

| Standard | Pass rate | n |
|---|---|---|
| S1 Acknowledge promptly | 81% | 149 |
| S2 New-visitor intake | 43% | 79 |
| S3 Anchor action pushed | 59% | 133 |
| S4 Returning-visitor recognition | 31% | 54 |
| S5 Query handling | 99% | 84 |
| S6 Tone | 88% | 139 |

**Top problems**

1. **S3 Anchor action pushed** (critical) — missed 55 of 133 (41%).
   - “Haan, aapka record khol rahi hoon.” (`BLR1-20261013-0033`)
   - “Can I have your name please?” (`BLR1-20261013-0137`)
2. **S2 New-visitor intake** (high) — missed 45 of 79 (57%).
   - “What brings you in today?” (`BLR1-20261013-0071`)
   - “Hi, welcome to Lumen Clinics. Bataiye.” (`BLR1-20261013-0086`)
3. **S4 Returning-visitor recognition** (medium) — missed 37 of 54 (69%).
   - “Haan, aapka record khol rahi hoon.” (`BLR1-20261013-0033`)
   - “Can I have your name please?” (`BLR1-20261013-0137`)

**Three actions**

1. S3 Anchor action pushed: Offer the anchor every time: 'free skin and hair analysis' for new, 'progress photo review' for returning visitors.
2. S2 New-visitor intake: Use a four-step intake for every new visitor: greet, ask the concern, take name, take phone.
3. S4 Returning-visitor recognition: Open the visitor's record and say where they are in the plan before anything else.

**By receptionist** (roster-based, 90% CI)

- Priya (94 interactions): habit to change — S3 Anchor action pushed at 62% (CI 53–70%).
- Kavya (55 interactions): habit to change — S3 Anchor action pushed at 54% (CI 43–65%).

---

## Pune — Dental clinic

148 visitor interactions · median wait 13.0 s · p90 41 s · worst hours 15:00, 12:00

| Standard | Pass rate | n |
|---|---|---|
| S1 Acknowledge promptly | 91% | 148 |
| S2 New-visitor intake | 62% | 71 |
| S3 Anchor action pushed | 40% | 135 |
| S4 Returning-visitor recognition | 11% | 64 |
| S5 Query handling | 97% | 87 |
| S6 Tone | 94% | 143 |

**Top problems**

1. **S3 Anchor action pushed** (critical) — missed 81 of 135 (60%).
   - “Mobile number bata dijiye.” (`PUN1-20261013-0007`)
   - “Wah, aap toh bilkul time pe aaye hain, sirf ek ghanta late.” (`PUN1-20261013-0015`)
2. **S4 Returning-visitor recognition** (medium) — missed 57 of 64 (89%).
   - “Wah, aap toh bilkul time pe aaye hain, sirf ek ghanta late.” (`PUN1-20261013-0015`)
   - “Let me pull up your record.” (`PUN1-20261013-0024`)
3. **S2 New-visitor intake** (high) — missed 27 of 71 (38%).
   - “Namaste, welcome to Lumen! Bataiye.” (`PUN1-20261013-0035`)
   - “Namaste, welcome to Lumen! Bataiye.” (`PUN1-20261013-0221`)

**Three actions**

1. S3 Anchor action pushed: Offer the anchor every time: 'free dental check-up and X-ray' for new, 'six-monthly recall check' for returning visitors.
2. S4 Returning-visitor recognition: Open the visitor's record and say where they are in the plan before anything else.
3. S2 New-visitor intake: Use a four-step intake for every new visitor: greet, ask the concern, take name, take phone.

**By receptionist** (roster-based, 90% CI)

- Sneha (74 interactions): habit to change — S3 Anchor action pushed at 40% (CI 31–50%).
- Rutuja (74 interactions): habit to change — S3 Anchor action pushed at 40% (CI 31–50%).

---

## Hyderabad — Physiotherapy centre

146 visitor interactions · median wait 15.0 s · p90 127 s · worst hours 11:00, 13:00

| Standard | Pass rate | n |
|---|---|---|
| S1 Acknowledge promptly | 84% | 146 |
| S2 New-visitor intake | 64% | 76 |
| S3 Anchor action pushed | 70% | 135 |
| S4 Returning-visitor recognition | 39% | 59 |
| S5 Query handling | 100% | 67 |
| S6 Tone | 87% | 141 |

**Top problems**

1. **S3 Anchor action pushed** (critical) — missed 40 of 135 (30%).
   - “Uske baad phir doctor consultation, phir plan batayenge.” (`HYD1-20261013-0015`)
   - “Security guard bata denge.” (`HYD1-20261013-0069`)
2. **S2 New-visitor intake** (high) — missed 27 of 76 (36%).
   - “Good morning, welcome. How can I help you?” (`HYD1-20261013-0048`)
   - “Bataiye, kya concern hai?” (`HYD1-20261013-0078`)
3. **S4 Returning-visitor recognition** (medium) — missed 36 of 59 (61%).
   - “Security guard bata denge.” (`HYD1-20261013-0069`)
   - “Parking kahan hai?” (`HYD1-20261013-0115`)

**Three actions**

1. S3 Anchor action pushed: Offer the anchor every time: 'free mobility assessment' for new, 'progress re-assessment' for returning visitors.
2. S2 New-visitor intake: Use a four-step intake for every new visitor: greet, ask the concern, take name, take phone.
3. S4 Returning-visitor recognition: Open the visitor's record and say where they are in the plan before anything else.

**By receptionist** (roster-based, 90% CI)

- Lakshmi (76 interactions): habit to change — S3 Anchor action pushed at 66% (CI 56–74%).
- Swathi (70 interactions): habit to change — S3 Anchor action pushed at 75% (CI 66–83%).

---

## Bengaluru — Radiology front desk

150 visitor interactions · median wait 13.0 s · p90 41 s · worst hours 19:00, 17:00

| Standard | Pass rate | n |
|---|---|---|
| S1 Acknowledge promptly | 88% | 150 |
| S2 New-visitor intake | 59% | 76 |
| S3 Safety screening / prior-study check | 35% | 133 |
| S4 Returning-patient recognition | 0% | 57 |
| S5 Query handling | 99% | 75 |
| S6 Tone | 93% | 143 |

**Top problems**

1. **S3 Safety screening / prior-study check** (critical) — missed 87 of 133 (65%).
   - “Let me pull up your record.” (`BLR2-20261013-0022`)
   - “How long will the MRI take?” (`BLR2-20261013-0042`)
2. **S4 Returning-patient recognition** (medium) — missed 57 of 57 (100%).
   - “Let me pull up your record.” (`BLR2-20261013-0022`)
   - “Haan, CT abdomen ke liye chaar ghante khaali pet.” (`BLR2-20261013-0067`)
3. **S2 New-visitor intake** (high) — missed 31 of 76 (41%).
   - “Hi, welcome to Lumen Clinics. Bataiye.” (`BLR2-20261013-0131`)
   - “Hello ji, aaiye, bataiye kya help karun?” (`BLR2-20261013-0163`)

**Three actions**

1. S3 Safety screening / prior-study check: Offer the anchor every time: 'safety screening checklist' for new, 'prior-study comparison check' for returning visitors.
2. S4 Returning-patient recognition: Open the visitor's record and say where they are in the plan before anything else.
3. S2 New-visitor intake: Use a four-step intake for every new visitor: greet, ask the concern, take name, take phone.

**By receptionist** (roster-based, 90% CI)

- Divya (80 interactions): habit to change — S3 Safety screening / prior-study check at 35% (CI 27–45%).
- Shalini (70 interactions): habit to change — S3 Safety screening / prior-study check at 34% (CI 25–44%).

---
