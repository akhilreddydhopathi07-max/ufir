# P13 — improvements on the Department's test register

Run date: 9 Dec 2026 · Tuned on 2025 cases only · 2026 scored once, after every parameter was fixed · Counts and aggregates only.

Test-data screens and slides carry the footer: **Department test data: accused pseudonymised, personal details masked.**

## 1. Before and after

"Before" is the prototype as-is (P12). "After" is the register store built by `python3 -m src.register.build`.

| Measure | Before, 2025 | Before, 2026 | After, 2025 | After, 2026 |
|---|---|---|---|---|
| Station, crime number, date in the store | 0% | 0% | 100% | 100% |
| Accused entries stored, of those in the register | 0 of 3,420 | 0 of 2,199 | 3,420 of 3,420 | 2,199 of 2,199 |
| Litres per case equal to the register | 36.0% | 26.0% | 100% | 100% |
| Section cells fully parsed (Act + section + clause) | — | — | 3,112 of 3,112 | 1,986 of 1,986 |
| Sections found, section-number level: precision / recall | 0.99 / 0.50 | 1.00 / 0.32 | 1.00 / 1.00 | 1.00 / 1.00 |
| Summaries wrongly saying the date or sections are missing | 3,112 of 3,112 | 1,986 of 1,986 | 0 | 0 |
| Core charging suggestions vs what officers charged: precision / recall | 0.24 / 0.25 | 0.24 / 0.24 | 0.28 / 0.50 | 0.32 / 0.57 |
| Cases with a consistency flag | 98.3% | 97.9% | 10.2% (317) | 1.7% (34) |

Measured on all cases, not split by year:

| Measure | Before | After |
|---|---|---|
| Users who can see test cases | none | 17 (HQ, 2 districts, 14 SIs), every scope size correct |
| Out-of-scope requests answered with anything but the "restricted" stub | 0 of 640 | 0 of 654 |
| Ask u-FIR, the P12 question set: recognised / with content | 80 / 21 of 135 | 135 / 98 of 135 (20 more are correct "restricted" answers) |
| Ask u-FIR, register questions: recognised / with content | not supported | 102 / 99 of 102 |
| Hotspots on screen | 0 | 222, ranked |
| Personal details left in the store (10-digit numbers, vehicle-number patterns, relation markers in place cells) | not masked | 0 · 0 · 0 |

Notes on reading the table:

- The 100% rows are not a prediction test. They show that the importer loads the register's own columns without loss.
- Section parsing on 2026: 20 cells use 9 spellings that never occur in 2025; all 20 parse fully. The answer key for the precision/recall row is the coarse P12 parser, so it checks section numbers, not clauses. I read the full list of section strings in P12, so this is not a blind test of unseen spellings.
- The legal row uses your definition (core prohibition and penalty sections against cited sections, after normalisation) for both columns, so the "before" figures differ from the 0.34 / 0.55 in the P12 report, which also counted confiscation sections.
- The consistency flag changed meaning: it now marks a case charged with a section-level pattern used in under 10% of 2025 cases of the same offence type.

## 2. Time table on the 5,098 cases

Build, one run on a 4-core, 4 GB VM (peak memory about 330 MB, in the audit step):

| Step | Seconds |
|---|---|
| Read the workbook and import (masking, facts, evidence) | 9.1 |
| Station map | 0.04 |
| Persons and co-accused groups | 0.8 |
| Legal suggestions (90,917) | 108.9 |
| Ranked hotspots | 0.9 |
| Section consistency | 0.5 |
| Audit log backfill (148,578 rows) and chain check | 12.0 |
| **Total** | **132** |

Dashboard pages on the 424 MB test store, headless, each in a fresh session (first load / repeat, seconds):

| Demo page | HQ | SI (one station) |
|---|---|---|
| Overview | 2.1 / 0.5 | 1.0 / 0.5 |
| Ranked hotspots | 0.4 / 0.4 | 0.4 / 0.4 |
| Search | 0.9 / 0.9 | 0.9 / 1.0 |
| Ask u-FIR (one question answered) | 0.5 / 0.5 | 0.4 / 0.4 |
| Case | 1.3 / 1.0 | 0.9 / 1.0 |
| Case, legal tab | 1.0 / 1.0 | 1.0 / 1.0 |
| Person | 1.1 / 1.2 | 0.9 / 0.9 |
| Networks | 1.0 / 1.0 | 0.9 / 0.9 |
| Review queue | 0.4 / 0.4 | 0.4 / 0.4 |
| Audit log | 1.3 / 1.3 | 1.3 / 1.2 |

No page raised an exception. API: every call under 1 second except `/audit/verify` (1.7 s, re-hashes 148,000 rows); `/ask` 0.04 s. Ask u-FIR median 0.02 s, slowest 0.9 s.

**The store size does not slow the dashboard**: the slowest page is 2.1 seconds. These are server-side render times in this VM; a browser on your laptop adds map drawing, so time the pages again in rehearsal. I changed nothing for speed.

Two things do grow with the store, if you want them changed later: legal suggestions take 109 of the 132 build seconds, and the audit log is about three-quarters of the file.

## 3. What was built, in the agreed order

1. **Importer, store selection, station map.** `python3 -m src.register.build --xlsx <file>` builds `data/testdata/ufir_register.db`. `UFIR_STORE=testdata` points the API and the dashboard at it; without it everything runs on the synthetic store as before. The sign-in list becomes HQ, two district users and 14 SIs. The Circle Inspector role reports "pending a station → circle list".
2. **Register facts feed every module.** Accused (by pseudonymised ID), seizures, offence type, date, coordinates and sections are stored as ordinary facts with the register cell as evidence. Summaries now state the register date and the sections as charged.
3. **Masking.** Applied at import, so the store itself never holds the details: 878 place parts with a person cue masked (700 cells), 24 phone numbers (19 cells), 66 vehicle numbers (63 cells). A typed phone or vehicle number is masked before a question reaches the audit log.
4. **Hotspot ranking.** Same detection rule; clusters ranked by recency (half-life 180 days) and offence type. 14 clusters wider than 2 km are labelled "wide area".
5. **Section normaliser.** 91 spellings → 64 detailed patterns → 35 section-level patterns, none unparsed. "8(a)" vs "8A" is decided from the verified statute text and the paired section; 862 such cases are marked.
6. **HQ overview with the consistency view.** Four tabs: ranked hotspots, cases and seizures, section consistency, repeat accused and risk.
7. **Ask u-FIR register questions.** Cases and seizures by station, offence type or period; ranked hotspots; how an offence type was charged; repeat accused. Crime numbers of 4 digits are accepted.
8. **Repeat accused and base rate** (the minimal version): 286 people in 2+ cases, 2 across stations, 0 across districts; base rate 9.9% (161 of 1,621); labelled "pseudonymised records".

## 4. Three things that did not come out as hoped

- **Hotspot ranking does not predict better than a simple count.** Clusters from 2025, scored on where 2026 cases fell: the top 20 by priority capture 12.9% of 2026 cases, the top 20 by count 12.1%; at top 10 count is ahead (10.7% vs 7.9%). On 2025 alone the result was the same, for every half-life tried (90, 180, 365 days). Present the ranking as an ordering for review — recent and serious first — not as a forecast.
- **The legal engine still disagrees with charging practice.** Precision 0.32 on 2026: it proposes sections from both Acts for one seizure, where officers charge under one. Illicitly Distilled Liquor is suggested as 7A + 8(e) + Excise 34; 66% of 2025 cases were charged 7B r/w 8B. The offence → section map was written for the synthetic data and has never been checked by the legal cell. I did not change it. The case screen now shows "charged in the register" and how the offence type was charged in 2025 next to the suggestions.
- **Suggestions per case went up, not down**: 90,917 (17.8 per case) against 48,829 in P12, because every case now has a recognised seizure. See section 5.

## 5. What drives the number of legal suggestions

P12 had 48,829 suggestions, 9.6 per case. Almost two-thirds were procedure, not charges:

| Kind | Suggestions | What it is |
|---|---|---|
| Procedural | 31,588 | The same 11 sections attached to nearly every case with a recognised seizure: six BNSS procedure sections (35, 105, 173, 180, 185, 193) and five from the two Acts (Excise 53, 57, 60A; Prohibition 11A, 21) |
| Core: confiscation | 4,735 | Excise s.45 and Prohibition s.12 |
| Core: prohibition and penalty (the charging sections) | 9,472 | About 1.9 per case |
| Conditional | 3,034 | Shown only "if" a further fact is established |

So the charging suggestions are the small part. Showing only core charging sections by default would cut the list on a case screen from about 18 lines to about 3. That is a display decision I have not made for you.

## 6. Charging practice (for legal-cell review, never an error)

Patterns are what officers charged, after normalising how sections are written.

- 2025 practice describes 2026: 88.1% of 2026 cases use the pattern most used in 2025 for the same offence type; 97.8% use one of the top two.
- Four station–offence pairs differ from the common pattern (of 51 compared):

| Station | Offence type | Cases | Station mostly charges | Most stations charge |
|---|---|---|---|---|
| Chintalapudi | Illicitly Distilled Liquor | 365 | PA 7A r/w 8 (79%) | PA 7B r/w 8B |
| Korukonda | Public Consumption | 29 | EA 34 (52%) | PA 7 r/w 8 |
| Kovvuru | Fermented Jaggery Wash | 26 | PA 7B r/w 8A and 7B r/w 8B together (69%) | PA 7B r/w 8A |
| Jangareddy Gudem | Fermented Jaggery Wash | 14 | PA 13 (64%) | PA 7B r/w 8A |

- Duty Paid Liquor is charged under Excise s.34 in 96% of 2025 cases; stations differ only in how precisely they cite the clause, which is not counted as a difference.

## 7. Masking: what is and is not guaranteed

- Guaranteed by test: no 10-digit number, no vehicle-number pattern and no "S/o, W/o, D/o" marker is left in documents, evidence, facts or the audit log.
- Place cells: village and mandal are kept. Where a part of the cell carries a person cue ("house of", "shop", "S/o"), every non-generic word is masked.
- **A change I made beyond your instruction:** a name can sit in a place cell with no cue word ("X wines", "near X mill"), and a pattern cannot tell it from a street name. By default the door/street/locality words of 3,918 cells are therefore replaced with "[detail withheld]". Maps and hotspots use coordinates and the village, so nothing in the demo depends on that detail. Set `UFIR_MASK_PLACE_DETAIL=0` and rebuild to keep it.
- Not masked: accused, because the Department already pseudonymised them; station and officer designations in "Detected by".

## 8. Not done

- **Excise s.31, s.41 and Prohibition s.9** are not added to the index: item 3 did not run ahead of time. They are recognised and marked "not in the verified index" (23 cases).
- **Licence rules from the G.O.s** (cut 1): listed as "supplied, not yet indexed". IMFL, toddy and in-house rules and the Gur Order are listed as "not supplied".
- **Risk model on the test data** (cut 2): only the base rate is shown.
- **Telugu on the new screens**: the overview and ranked-hotspot pages are in English only. Summaries of register rows are in English and Telugu.
- **Map offline** (corrected in P15): the interactive map needs internet. Its scripts as well as its background tiles are fetched online, so with no connection it does not draw at all — the earlier line here, that the circles still draw on a blank background, was wrong. The offline map (no network) is now the default on both stores.

## 9. How the run was kept honest

- The pipeline has no answer key. References were the register's own columns and, for charging, what officers wrote.
- The only tuned parameter is the hotspot half-life, chosen on 2025 (January–June clusters, July–December cases). It made no measurable difference; 180 days was kept.
- Offence weights, the 2 km "wide area" label, the 10% rare-charge threshold and the minimum counts for comparing stations were fixed by judgement before any 2026 figure was produced. They are assumptions for the Department to change.
- The evaluation script ran twice on 2026: once, then again after the stricter place masking. No 2026 metric other than the masking counts changed between the two runs, and nothing was re-tuned.
- Identity is a proxy (ID + village + mandal). The 286 and the 9.9% are not verified person counts.

## 10. Reproduce

```
python3 -m src.register.build    --xlsx "<folder>/TESTDATA.xlsx"
python3 -m src.register.evaluate --db data/testdata/ufir_register.db --xlsx "<folder>/TESTDATA.xlsx" --json reports/testdata/p13_metrics/eval.json
UFIR_STORE=testdata python3 -m src.register.timing --json reports/testdata/p13_metrics/timing.json
UFIR_STORE=testdata streamlit run src/ui/app.py
UFIR_STORE=testdata uvicorn src.api.main:app --port 8000
```

On Windows PowerShell set the variable first: `$env:UFIR_STORE = "testdata"`. Data questions for the Department are in `reports/testdata/DATA_ISSUES_for_Department.md`.
