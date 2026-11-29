## Examples (hand-written; generic wording)

### 1. Nested phone call while a visitor waits
```
L1 [11:02:00] Excuse me, appointment tha.
L2 [11:02:06] Hello, front desk, Asha bol rahi hoon.
L3 [11:02:15] Ji, kal subah ka slot hai.
L4 [11:02:27] Theek hai, bye.
L5 [11:02:40] Sorry, aapko wait karna pada. Bataiye.
```
L1 v1 VISITOR VISITOR | L2-L4 p1 PHONE parent=v1 RECEPTIONIST_ON_PHONE | L5 v1 VISITOR RECEPTIONIST

### 2. Back-to-back visitors, no greeting
```
L1 [12:10:01] Please have a seat, we'll call you.
L2 [12:10:04] Okay, thanks.
L3 [12:10:11] Hello, mera session hai aaj.
L4 [12:10:15] Haan, naam bataiye?
```
L1 v1 RECEPTIONIST | L2 v1 VISITOR | L3 v2 VISITOR (new segment: new person, new topic) | L4 v2 RECEPTIONIST

### 3. Staff chatter between visitors
```
L1 [15:40:00] Sir, next patient ready hai.
L2 [15:40:05] Haan bhejo.
```
L1 s1 STAFF RECEPTIONIST | L2 s1 STAFF OTHER_STAFF

### 4. Companion speaking for the visitor, and a merged line
```
L1 [17:00:00] Namaste, bataiye.
L2 [17:00:05] Main iski mummy hoon, isko kaafi dard hai.
L3 [17:00:11] Naam kya hai? Riya.
```
L1 v1 RECEPTIONIST | L2 v1 COMPANION | L3 v1 MIXED (receptionist question and visitor answer fused)
