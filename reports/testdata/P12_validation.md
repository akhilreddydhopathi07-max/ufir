# P12 — the prototype on the Department's test register, run as-is

Run date: 9 Dec 2026 · Status: **checkpoint, waiting for approval of the fix list** · No module source was changed and nothing was tuned.

This report holds counts and aggregates only. It contains no names, addresses, phone numbers or vehicle numbers.

## 1. Verdict for every row of the slide-6 table

| Slide-6 requirement | Verdict | What was measured on the test register |
|---|---|---|
| C1 · O1 Messy files → structured, searchable data | **Works with changes** | Structured columns load completely: 46,222 register facts, each with its cell as evidence. The existing extractor on the free-text cells is weak: district 100%, but station, date and crime number 0%; 0 of 5,619 accused captured as written; sections recall 0.50 (2025) and 0.32 (2026) at precision 0.99–1.00; litres right in 36% (2025) and 26% (2026) of cases. |
| C2 Understand a case quickly | **Works with changes** | Summaries are produced for 5,098 of 5,098 cases in English and Telugu. As built they read only extractor facts, so every one says the date is "not on record" and the sections are "not parsed", although the register has both. No timeline is possible: one date per case. |
| C3 Suggest legal sections | **Works with changes** | 0 of 48,829 suggestions fall outside the verified index, so that promise holds. Agreement with the sections stations actually cite is poor: precision 0.34, recall 0.55 at section-number level, and no case matches exactly. 98% of cases get a consistency flag, which is too many to review. |
| C4 · O3 Repeat offenders and networks | **Works with changes** (repeat accused by pseudonymised ID) · **Synthetic data only** (matching across spellings, the 5 networks) | As built, the resolver loads none of the register's accused. From the register itself: 286 people in 2+ cases, 2 across stations, 0 across districts (placeholder IDs excluded). Only co-accused links exist: 158 groups, the largest 7 people. |
| C5 · O2 Diaries and charge sheets drafted | **Synthetic data only** | Drafts are produced for every case with 0 unsupported lines, but a charge sheet averages 16.6 blanks in 27.6 lines. The register has no narrative and no real charge sheet to score against. |
| O4 Crime hotspots | **Works with changes** | As built: 0 clusters, because locations are matched to a village list that covers only the synthetic stations. The same fixed rule on the register's coordinates gives 222 clusters holding 53.5% of cases, so they need ranking. |
| O5 Chatbot answering by role | **Works with changes** | As built no user can see a test case. With a station map: 17 users, all scope sizes correct, 0 leaks in 640 out-of-scope case checks and 135 answers. Only 80 of 135 questions were recognised and 21 returned content; register questions (seizures by station) are not supported. |
| Existing records, unchanged (3 language modes) | **Synthetic data only** | All 5,098 rows are English and were detected as English. No Telugu, no scans. |
| Name variations | **Synthetic data only** | Accused are pseudonymised IDs, so there are no spellings to match. |
| Every AI decision logged | **Works on test data** | 130,112 AI outputs logged; the hash chain verifies in 6 seconds; a second backfill adds nothing; each of the 135 test questions added one audit row. |
| Results via API or dashboard | **Works with changes** | Neither can select the test store as built. With store selection and the station map: API 33 of 34 calls return 200 (the other is the correct 403 for another station's case); all 8 dashboard pages load as HQ with no exception. |
| Risk prediction, > 90% pilot target | **Gap** | As built the risk run produces 0 rows: its cutoff dates are fixed to 2022–2025 and no accused are resolved. Base rate from the register: 9.9% (161 of 1,621), so flagging no one scores 90.1% accuracy. |

## 2. Test-data numbers, re-verified

| Item | 1 Dec check | P12 | Note |
|---|---|---|---|
| Cases, columns, sheet | 5,098 · 17 · "24-11-2026" | 5,098 · 17 · "24-11-2026" | Total row excluded |
| Period | Jan 2025 – Oct 2026 | 2025-01-01 to 2026-10-31 | 2025: 3,112 cases (dev) · 2026: 1,986 (test) |
| Districts | 2,983 / 2,115 | East Godavari 2,983 · Eluru 2,115 | 7 stations each |
| Offence types | 26; top four 1,781 · 1,490 · 1,051 · 657 | same | |
| Telugu script | none | 0 rows | |
| Cases naming an accused | 4,708 | 4,708 | 5,619 accused entries; every name follows the "Test Accused-N" pattern |
| Placeholder IDs 4, 7, 23 | 1,189 / 642 / 117 cases; 1,920 cases | same | Next largest ID: 8 cases |
| People in 2+ cases | 288 | **286** | Person = ID + village + mandal, placeholders excluded |
| Across stations / districts | 2 / none | 2 / 0 | |
| Largest co-accused group | 7 | 7 | 158 groups of 2+, 26 of 3+ |
| Crime numbers out of date order | yes | 2,520 of 5,070 adjacent pairs go back in date | |
| Place cells naming a third party | ~206 | **246** | Wider pattern (house / shop / field of, S/o, W/o, D/o) |
| Descriptions with a vehicle number / phone | ~60 / 19 | **63** / 19 | |
| Cases citing only Act sections in the index | ~97% | 96.9% (4,939) | |
| Act sections not in the index | Excise 31, 41; Prohibition 9 | Excise s.41 (12 cases), s.31 (9), Prohibition s.9 (2) | |
| Cases citing rules, orders or other Acts | ~150 | 153 | IMFL 108 · shop 18 · toddy 12 · Gur 5 · bar 3 · in-house 2 · Advertisements Act 1; plus 4 that cite a rule number without naming the rules |
| Illicitly Distilled Liquor: 7B r/w 8B vs 7A r/w 8(e) | 1,289 / 294 | **1,394 / 300** | Counted as "includes this charge"; 86 other, 1 both |
| Stations with such cases; mostly the second charge | 12; 2 | 12; 2 | One of the two has only 2 such cases. For legal-cell review, not an error. |
| Coordinates inside AP | all | 5,098 of 5,098 | |
| Hotspot clusters (5+ cases, one type, 1 km) | ~220 | 222 | |
| 12-month reoffence base rate | ~10% | 9.9% | Only first cases up to 31 Oct 2025 have 12 full months |
| Totals vs the "Total:-" row | — | Litres 761,169.946, kg 33,304.07, vehicles 230 all match. **"No." column: rows sum to 2,369.07, Total row says 2,366.** | A question for the Department |

## 3. Each module, run as-is

All timings are for all 5,098 cases on a 4-core, 4 GB VM.

| Module | Runs | Time | Peak memory | Outputs | Result |
|---|---|---|---|---|---|
| Register adapter (new) | Yes | 18 s incl. extraction | 82 MB | 5,098 cases, 10,196 documents, 46,222 register facts | No row rejected; no duplicate station + crime number |
| Language detection | Yes | in the above | — | 5,098 labels | All "english", which is correct |
| Extraction (free-text cells) | Yes, 0 crashes | in the above | — | 22,503 facts; 11.8% sent to review | See section 4 |
| Identity resolution, graph, networks | Yes | 0.9 s | 63 MB | 168 persons, 4 groups, 3 review cards | All built from wrong inputs: 329 person mentions, none of them a register accused |
| Hotspots | Yes | 0.8 s | 200 MB | As built 0 clusters; on register coordinates 222 | See section 5 |
| Legal suggestions and consistency | Yes, 0 errors | 103 s | 40 MB | 48,829 suggestions, 12,539 flags | See section 6 |
| Risk | Runs, produces nothing | 2 s | 91 MB | 0 rows, 0 scores | Cutoffs fixed to the synthetic period |
| Summaries (English + Telugu) | Yes, 0 errors | 66 s with drafts | 40 MB | 10,196 summaries | 4.0 sentences per case; 54% of sentences (2025) are "not on record" statements with no fact behind them |
| Charge-sheet and diary drafts | Yes, 0 errors | in the above | — | 10,196 drafts | 0 unsupported lines; charge sheet 16.6 blanks of 27.6 lines, diary 9.0 of 14.5 |
| Ask u-FIR, all roles | With a station map | 7 s for 135 questions | 66 MB | 135 answers, median 0.02 s | 0 leaks; see section 7 |
| Audit log | Yes | 14 s backfill, 6 s verify | 327 MB | 130,390 rows | Chain verified before and after the questions |
| API | With store selection | slowest call 1.3 s | — | 34 calls | 33 × 200, 1 × 403 (correct) |
| Dashboard | With store selection | slowest page 3.3 s | — | 8 pages as HQ | 0 exceptions. The sign-in list has only the four synthetic demo users. |

The test store is `data/testdata/ufir_testdata.db` (322 MB, mostly the audit log; git-ignored). `data/ufir.db` was never opened: its checksum is unchanged.

## 4. C1 in detail: the existing extractor against the register's own columns

The extractor read only the free-text cells (station/district, crime number/date, place, section, detected by, accused, description). The offence type, itemised seizures, volumes, vehicle count and coordinates were kept away from it and used as the answer.

| Field | 2025 (dev, 3,112 cases) | 2026 (test, 1,986 cases) |
|---|---|---|
| District | 100% | 100% |
| Station | 0% | 0% |
| Date | 0% | 0% |
| Crime number | 0% | 0% |
| Offence type, within the prototype's 4 classes | 53.8% (88.6% of cases fall in those classes) | 58.5% (81.6%) |
| Litres, case-level match | 36.0% | 26.0% |
| Litres, total extracted vs register | 698,140 vs 527,853 | 313,393 vs 233,317 |
| Kg, when the register has kg | 73.3% of 15 cases | 100% of 4 cases |
| Vehicle count, when the register has a vehicle | 21.8% of 133 cases | 25.6% of 86 cases |
| Number of accused, when the register names one | 1.7% of 2,821 cases | 1.7% of 1,887 cases |
| Accused captured as written | 0 of 3,420 | 0 of 2,199 |
| Sections, number level: precision / recall | 0.99 / 0.50 | 1.00 / 0.32 |
| Cases with no section fact | 17.4% | 46.7% |
| Facts sent to review | 11.0% | 13.1% |

Why it fails, from 2025 cases only:

- **Layout.** The rules expect FIR wording ("Cr. No.", "Date:", "… Excise Station"). The register writes a bare station name, "32/2025" and "03-01-2025".
- **Accused.** "A-1 - Test Accused-N, R/o village (V), mandal (M)" matches no person rule. The 180 person facts found in 2025 are other strings, mostly staff in "Detected by".
- **False arrest events.** The word "Arrested" in the column heading produced an arrest event in all 3,112 cases; only 2,381 have an arrested person.
- **Sections.** "7B r/w 8B" is stored as one section "8(b)": 7B is lost and 8B is read as clause (b) of section 8. A section "200(7)" appears in 12 cases; it appears to come from a rules title ending "Rules, 2007".
- **Bottles.** "180 ml × 12 bottles" is kept as 12 bottles and not converted to litres, so 823 of 894 Duty Paid Liquor cases show 0 litres. Brand names are not recognised as liquor (offence type right in 1.9% of those cases).
- **Double counting.** Descriptions that restate a total ("9 × 5 = 45 ltrs") are counted more than once: 448 of 1,173 Illicitly Distilled Liquor cases show more litres than the register, 408 of them at least 1.5 times as much.

## 5. Hotspots

- As built: 3 offence-place facts in 5,098 cases and no village list for these stations, so no case is located and no cluster forms.
- Same rule (5+ cases of one offence type within 1 km) and same clustering code on the register's coordinates: **222 clusters, 2,728 cases (53.5%)**.
- 2025 only: 124 clusters; 92 have 5–9 cases, 24 have 10–24, 6 have 25–49, 2 have 50+; 8 span two stations; the widest has a 3.4 km radius, so chained clusters need a size cap or a split.
- 2026 only: 84 clusters holding 38.0% of cases.

## 6. Legal suggestions and consistency

| | 2025 | 2026 |
|---|---|---|
| Suggestions | 30,243 | 18,586 |
| Outside the verified index | 0 | 0 |
| Cases with a core (charging) suggestion | 57.1% | 55.0% |
| Core suggestions vs sections cited: precision / recall | 0.34 / 0.55 | 0.35 / 0.54 |
| Cases where the two sets are equal | 0% | 0% |
| Cases with a consistency flag | 98.3% | 97.9% |

From 2025 cases: Duty Paid Liquor gets a core suggestion in 31 of 894 cases and Public Consumption in 69 of 302, because the seizure is not recognised. Where the engine does suggest, it proposes Excise s.34 and s.45 with Prohibition s.7, while stations cite Prohibition 7B r/w 8B or Excise 34(a) alone. The offence → section map was written for the synthetic data and was never checked by the legal cell; the register now shows how stations actually charge. Flags in 2025: 5,630 "supported but not cited", 2,209 "cited but unsupported", 157 "cited, not in the verified index".

## 7. Roles and Ask u-FIR

- As built: HQ sees 0 of 5,098 cases and an SI for a test station cannot be created, because the jurisdiction file lists only the synthetic stations.
- With a station map for the 14 stations (HQ, 2 district users, 14 SIs): every scope size equals the register count; 640 requests for cases outside scope returned only the "restricted" stub; no answer cited a case outside scope.
- Of 135 questions, 80 were recognised and 21 returned content. Not supported: any register question such as seizures by station. "Sections suggested for <case>" fails for 7 of 14 SIs because case ids with a 4-digit crime number are not recognised. "Cases against Test Accused-N" finds nothing because accused are not in the store as persons.
- The Circle Inspector role was not tested: there is no station → circle list.

## 8. Risk

- 1,621 people (ID + village + mandal, placeholders excluded) have a first case on or before 31 Oct 2025. 161 appear in another case within 12 months: **9.9%**. Flagging no one is 90.1% accurate, so the "> 90%" target must be reported with recall and ROC-AUC.
- With the three placeholder IDs left in, the rate would read 18.5%. They must be excluded.
- 2026 cases cannot be a risk test set: none has 12 months of follow-up.

## 9. Ranked fix list for P13

Ranked by value for the demo. Items 1–6 are needed for the HQ and SI segments; the 2 PM freeze on 10 Dec applies.

| # | Fix | Why (P12 evidence) | P13 item | Estimate |
|---|---|---|---|---|
| 1 | Register importer as a module with a command; store selection by environment variable; station map for the 14 stations with test demo users | Nothing is visible as built: HQ sees 0 cases, API and dashboard cannot open the test store | 1, 2 | 1.5 h |
| 2 | Make register facts the facts every module reads: accused (keyed by pseudonymised ID), seizures, offence type, date, coordinates | One change removes the false "not on record" in all summaries, the 0-of-5,619 accused, and the 0 hotspots | 1, 4, 7 | 1 h |
| 3 | Section normaliser (Act + section + clause) with tests; add Excise s.31, s.41 and Prohibition s.9 from the Department's PDFs | 7B lost in every "7B r/w 8B"; "8(a)" vs "8A" in 592 vs 1,126 cases | 3 | 1.5 h |
| 4 | Hotspot ranking by count, recency and offence type, parameters fixed on 2025 | 222 clusters, 53.5% of cases | 5 | 0.75 h |
| 5 | Cross-station section consistency view on register facts; consistency flags limited to that view | 98% of cases flagged as built; the 7B/8B vs 7A/8(e) split is the useful signal | 4 | 1 h |
| 6 | Ask u-FIR register questions (cases and seizures by station, type, period; repeat accused in my station); accept 4-digit crime numbers | 21 of 135 answers had content | 6 | 1 h |
| 7 | Masking in UI and logs for the test store | 246 place cells, 63 vehicle numbers, 19 phone numbers remain in free text | 8 | 0.5 h |
| 8 | HQ overview page: cases, seizures, ranked map, consistency | Demo segment 2 | 9 | 0.75 h |
| 9 | Repeat accused within a station and the base-rate panel, labelled "pseudonymised records" | 286 people in 2+ cases; base rate 9.9% | 7 (cut 2 applies) | 0.5 h |

Recommended **not** to do before the demo:

- **Free-text extractor fixes** (bottles × ml, double-counted totals, false arrest events). The register's structured columns already hold these answers. Show the extractor only in the labelled synthetic segment, and state the weakness if asked.
- **Licence rules from the G.O.s** (cut 1) and a **risk model on the test data** (cut 2).
- **Charge-sheet drafts and summaries on register rows.** Keep them in the synthetic segment.

## 10. How the run was kept honest

- No answer key exists for this data; the register's structured columns were the only reference, and the extractor never saw them.
- Failure breakdowns in sections 4–7 come from 2025 cases only. 2026 appears only as headline aggregates.
- One exception to disclose: the list of distinct section strings (91, law citations only) was read for the whole register, as in the 1 Dec check. The P13 normaliser will be written against it, so its 2026 score is not a blind test of unseen spellings.
- The section answer key in P12 is coarse (Act + section number). Clause-level scoring needs the P13 normaliser.
- "With a station map" and "with store selection" results used harness-level settings in `src/testdata/p12_run.py`; no module file was edited.
- The risk base rate uses a proxy identity (ID + village + mandal). How IDs were assigned is still an open question, so it is not a verified person count.

## 11. Reproduce

```
python3 -m src.testdata.profile          --xlsx "<folder>/TESTDATA.xlsx" --json reports/testdata/P12_profile.json
python3 -m src.testdata.profile_sections --xlsx "<folder>/TESTDATA.xlsx" --json reports/testdata/P12_profile_sections.json
python3 -m src.testdata.p12_run ingest   --xlsx "<folder>/TESTDATA.xlsx"
for s in c1 resolve hotspots legal text audit service apiui; do python3 -m src.testdata.p12_run $s; done
python3 -m src.testdata.p12_run risk     --xlsx "<folder>/TESTDATA.xlsx"
```

Per-stage numbers: `reports/testdata/p12_metrics/*.json`. Where the folder does not allow file deletes (the device VM), set `UFIR_P12_WORKDB` to a local path and finish with the `publish` stage.
