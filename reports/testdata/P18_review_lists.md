# P18 — review lists and register checks (Department test data)

10 Dec 2026. Counts and aggregates only. Persons are pseudonymised records (ID + village + mandal; placeholder IDs 4, 7, 23 excluded).
Designs were committed before any result (`reports/testdata/designs/`); parameters were chosen on 2025 and committed (05d8725) before
2026 was run, once. Metrics: `reports/testdata/p18_metrics/`.

## What was built

| # | Feature | Where | Switch |
|---|---|---|---|
| 1 | Pending-arrest list by age band | v2 → Review lists → Pending arrests | `pending` |
| 2 | Leads for cases with no named accused ("lead for review, not evidence") | … → Leads | `leads` |
| 3 | Accused in 3+ cases within 12 months, with Excise s.44 and Prohibition s.25A text | … → Repeat accused | `habitual` |
| 4 | Quantity check: bottle count × size against litres recorded | … → Quantity check | `quantity` |
| 5 | Substance check: description names more than the itemised cell | … → Substance check | `substance` |
| 6 | Shared coordinates for the station to review | … → Shared coordinates | `coords` |
| 7 | Register health per station (counts only, no ranking, no score) | … → Register health | `health` |

Code: `src/insights/` (new), `src/ui/v2/insights.py` (new), switches in `src/insights/registry.py` (or `UFIR_FEATURES_OFF=leads,quantity`).
Derived tables: `python -m src.insights.build` writes `<store name>.insights.db` beside the store (1.8 s on 5,098 cases). The store is
opened read-only and is byte-for-byte unchanged; `ufir_demo.db` and `ufir_demo_frozen.db` were not touched.

## Results

**1. Pending arrests** (all cases, age to 31 Oct 2026; "as recorded in the register; later arrests may not be recorded").
1,321 cases have a "to be arrested" entry. In 1,186 every such entry is a placeholder ID; 135 cases name a pseudonymised accused.

| Age (days) | Cases with a named accused | Placeholder ID only |
|---|---|---|
| 0–90 | 17 | 132 |
| 91–180 | 18 | 153 |
| 181–365 | 25 | 271 |
| over 365 | 75 | 630 |

**2. Leads.** Chosen on 2025: 2 km and 365 days (grid of 16 pairs; the brief's 1 km / 30 days found 0.3%).

| | 2025 (tuning) | 2026 (run once) |
|---|---|---|
| Trials (case × accused) | 1,970 | 1,356 |
| Reachable (person has an earlier case) | 119 | 230 |
| Found in top 10: leads | 2.5% (41.2% of reachable) | 6.3%, 85 trials (37.0% of reachable) |
| Found in top 10: station regulars | 0.9% (14.3%) | 2.2%, 30 trials (13.0%) |
| Found in top 3: leads / regulars | 1.9% / — | 4.4% / 1.3% |
| Random from the station's earlier accused, top 10 | 1.1% | 1.4% |

The bar (beat station regulars on top-10 recall on 2026) is **met**: 85 against 30. Read it plainly: 83% of 2026 accused have no earlier
case and can never be a lead, so the list finds about 1 accused in 16 overall, and about 1 in 3 of those who could be found.
Built for the 390 cases with no accused entry: 111 have at least one lead (283 lead rows). 330 of the 390 are jaggery-wash cases.

**3. Repeat accused.** 35 persons with 3+ cases inside 365 days, 240 with 2+ (of 2,972 linked persons). A lower bound: placeholder IDs
are excluded and 183 IDs appear with more than one village.

**4. Quantity check.** Tolerance chosen on 2025: 1% with a 0.05 L floor.

| | 2025 | 2026 (once) |
|---|---|---|
| Bottled-liquor and beer cases | 926 | 614 |
| Description read in full | 745 (80.5%) | 470 (76.5%) |
| Agree | 691 (92.8%) | 464 (98.7%) |
| Differ (flagged) | 54 | 6 |

Hand check of 30 flagged 2025 cases (seed 20261210, masked descriptions only): **24 real differences, 6 misreadings**. The bar was
"more than 6 misreadings → not shown", so it passes at the limit; the screen says so. Misreadings: a bracketed summary line counted
twice (3), a per-box count not multiplied (1), loose liquor in the same case (1), a description cut off in the cell (1, counted against
the rule). Real differences: the bottle count is in the litres column (12), rounding under 0.1 L (3), other (9).
Across both years 24 of the 60 flags have litres equal to the bottle count.

**5. Substance check.** 126 flagged in 2025, 11 in 2026 (frozen word list). 110 of the 2025 flags are "I.D. liquor itemised, wash also
named". Not hand-checked: precision unknown, and the screen says so. One change from the design: duty-paid and non-duty-paid are one
class, because the words cannot tell them apart.

**6. Shared coordinates.** 490 shared points hold 2,294 cases (45%); 293 points (1,708 cases) carry more than one village; 147 points
have 5+ cases; 10 points span two stations. The app uses village and mandal as stored, so it does not attempt "same premises".

**7. Register health.** Adds the above per station, plus three P13 findings (862 cases with a section spelling read two ways, 17 with a
section outside the verified index, 131 citing a rule whose text was not supplied).

## What missed, what was skipped, what to know

- Nothing missed its bar. The quantity check passed at the limit (6 of 30), not comfortably.
- The drop in quantity flags from 54 (2025) to 6 (2026) is in the register, not tuned for.
- Not done in P18: CSV export of the lists (planned with exports in P22), so no new audit entries are written by these screens.
- Audit: page views write nothing (checked: head unchanged). The build writes one line per output type to the derived file's own
  hash-chained build log (counts only). It does **not** add to the store's audit trail, because the demo stores must not be touched;
  the new demo store in P24 is where these would join the main trail. Say if you want that differently.
- Masking: one of the 30 descriptions read in the hand check is a narrative that still contains an officer's name. The P13 masking
  step did not catch it. Fixing that means changing `src/register/mask.py` and rebuilding the stores, which needs your approval.
- Speed: every section renders in about 0.3 s warm on the test store (first page of a session about 1 s).

## P18b addendum (10 Dec 2026)

- **Masking.** Scan of the cells as stored, by column — descriptions: 0 with Sri/Smt, 0 with S/o, D/o or W/o, 0 with "house of"; 136 with an officer or witness title; 13 with initials followed by a name. Place cells: 0, 0, and 7 "house of" followed by a capitalised word, all 7 a generic word. Demo screens (demo case, Korukonda's lists, top-20 hotspot table, October 2026 destruction proposal, the FIR): no name found. `mask.py` now also masks initials followed by a name, the words beside an officer's or witness's title, and capitalised words inside narrative descriptions that are not office, trade, calendar or place words. It changes 88 of 5,098 descriptions (78 at one station) and no place cell. The stores are not rebuilt; the review lists apply the rule when they are built.
- **Substance check hand check** (30 of the 125 flagged 2025 cases, seed 20261210, masked text): 27 real, 3 misread. Bar passed; the check stays on. Flags after the masking fix: 125 in 2025, 11 in 2026.
- **Pending arrests** lead with cases: 1,321 with an arrest pending, 1,186 with placeholder IDs only, a person named in 135.
- **Quantity check** names the pattern "litres equal the bottle count": 24 cases.
- **Leads** screen states that only people with an earlier case can appear, with both pairs of numbers.
- **Audit**: agreed — the derived build log joins the main trail in the P24 demo store.

## P20b note (10 Dec 2026): flags by month

The register changed how it is filled in in June 2025 (data-issues item 24). Quantity flags: 34 of 350 readable cases (9.7%) from January to May 2025, 24 of 826 (2.9%) from July 2025; 19 of the 24 "litres equal the bottle count" cases are before June 2025. Substance flags: 106 of 1,580 (6.7%) before, 25 of 2,896 (0.9%) after. Counts by month: `p18_metrics/flags_by_month.json`.
