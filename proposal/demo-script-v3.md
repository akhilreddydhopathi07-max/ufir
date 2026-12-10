# u-FIR — live demo script v3 for the presentation store (11 Dec 2026)

For the presentation store (`UFIR_STORE=demo2`). 15 minutes including questions. Entry numbers below were confirmed by a dry run on a copy of the store.
Say "test data", never "real cases"; "synthetic data" for our own generated cases; "across the 14 stations in the test data", never "statewide".
No language model is used today. Scanned FIRs are not processed today. Say so if asked; do not imply otherwise.

## Start (nothing to type or edit)

    powershell -ExecutionPolicy Bypass -File tools\run_demo.ps1       # resets the store, starts v2 on 8501 and v1 (synthetic) on 8502, opens the HQ overview
    powershell -ExecutionPolicy Bypass -File tools\check_demo.ps1     # PASS or FAIL per line; does not change the store

- After the reset the audit log is at entry **148,594** (148,578 outputs and the 16 derived-output entries). The first logged action is **148,595**.
- `data\testdata\DEMO2_CARD.md` (not committed) holds the demo case number and the restricted question. Both are chosen by rule, not by hand.
- Tabs, in order: HQ (`http://localhost:8501/?user=hq`) · SI Korukonda (`http://localhost:8501/?user=si_krk`) · synthetic case (`http://localhost:8502/?user=si_mtm&page=case&case=MTM_2021_002&lang=te`).
- Zoom 125%, full screen (F11). Open every page once before the jury arrives (rehearsal checklist).
- Page views write nothing. Only four actions in this script are logged; do them once, in this order.

## Proposed timings

| # | Segment | Where | Clock | Minutes |
|---|---|---|---|---|
| 1 | Opening slides: 1 (title), 3 (the problem), 19 (what we ran on the test data) | slides | 0:00–1:30 | 1:30 |
| 2 | HQ view | v2, port 8501 | 1:30–4:00 | 2:30 |
| 3 | SI Korukonda view | v2, port 8501 | 4:00–8:30 | 4:30 |
| 4 | Beyond the register, labelled synthetic | v1, port 8502 | 8:30–9:30 | 1:00 |
| 5 | Trust | v2, port 8501 | 9:30–11:00 | 1:30 |
| 6 | Closing slides: 20 (what works, what needs more data), 21 (our requests), 22 (roadmap), 16 (60-day pilot) | slides | 11:00–12:30 | 1:30 |
| | Questions | | 12:30–15:00 | 2:30 |

If a segment runs over: drop "where next" in segment 2 first, then the weekly digest; in segment 3 drop the document checklist. Never drop segment 5.

## 1. Opening slides (1:30)

Slide 1 (0:15), slide 3 (0:30), slide 19 (0:45). The speaker notes carry the words. End on: "No language model is used today. Everything you will see is a rule, a count or a small tested model."

## 2. HQ view (2:30) — `?user=hq`

| Click | Notice and say |
|---|---|
| **Overview** (0:25) | Five tiles: 5,098 cases · 761,170 litres · 33,304 kg · 230 vehicles · 4,181 / 1,438. "All 14 stations in the test data." |
| Top link **Patterns** → **Manufacturing belts** (0:35) | "Six mandals are manufacturing belts today. The eight we found from 2025 cases alone held 81% of 2026's manufacturing cases and 87% of the wash." Do not click a village. |
| **Where next** (0:30) | Left table, villages. Say exactly: "The top 20 villages hold 14.2% of next month's cases, about 8 times chance; a plain count does nearly as well, 13.7%. It follows where raids were made." Do not say the score beats a count. The drawing under the tables is the same list on a plot. |
| Top link **Overview** → section **Section consistency** (0:30) | "How each offence type was charged in 2025, and four station–offence pairs that differ. For legal-cell review, not an error." |
| Top link **Reports** → **Weekly digest** (0:30) | "The latest week in the register, 25 to 31 October 2026": 1 new spike alert · 4 villages entered the where-next list · 1 new case for a person already on the repeat-accused list · 31 pending arrests passed 90, 180 or 365 days. "A description, not a forecast." |

## 3. SI Korukonda view (4:30) — `?user=si_krk`

| Click | Notice and say |
|---|---|
| **Overview** (0:20) | 710 cases, not 5,098. The bar says "Sub-Inspector · Korukonda". There is no station filter: an SI is always at the own station. |
| Top link **Review lists** → **Pending arrests** (0:30) | Korukonda: 207 cases with an arrest pending; 184 carry placeholder IDs only, so a person is named in 23. "As recorded in the register; later arrests may not be recorded." |
| **Quantity check** → tick **Only this pattern** → click the row (0:30) | 3 cases differ at Korukonda; 1 is the named pattern "litres equal the bottle count". The masked description shows the bottle size and count highlighted beside the litres recorded. "For the station to review; of 30 flags we hand-checked, 6 were our misreadings." |
| Top link **Cases** → the demo case (Cr. No. on the demo card) → **Sections** (1:00) | Right: "Charged in the register — PA 7B r/w 8B", and under it the 2025 line at section level: 66% · 18% · 7%. Below: "cases like this one were charged that way 77% of the time". Left: u-FIR's suggestions; click **Statute text** on one to show the verified passage and its source. Say: "The officer decides. Our suggestions agree with practice only in part, precision 0.32; the map awaits the legal cell." |
| Top link **Overview** → section **I.D. liquor destruction proposal**, October 2026 → **Open the proposal** → **Generate the form (.docx)** → **Download .docx**, open it in Word (0:40) | "19 I.D. liquor cases · 245 litres." Your own form, filled in place: 83 of 126 fields. **Logged: entry 148,595.** |
| Top link **Cases** (the demo case is still open) → **Department forms** → **Preview** under "FIR (s.173 BNSS)" (0:25) | "62 fields · 15 pre-filled · 40 for the officer · 7 never pre-filled." Hover a value to see its register column. Do **not** press Generate here. |
| Same section, scroll to **Documents u-FIR can prepare** (0:15) | The checklist: which documents apply, and how much the register pre-fills. "It does not say which documents the law requires." |
| Top link **Ask u-FIR** → type `how many cases by offence type in 2026` (0:20) | Illicitly Distilled Liquor 132, Fermented Jaggery Wash 114. **Entry 148,596.** |
| Type `what does section 8 of the Prohibition Act say` (0:15) | The text itself, word for word, from the verified index and from the Act you supplied. Nothing is generated. **Entry 148,597.** |
| Type the restricted question from the demo card (`sections suggested for <another station's case>`) (0:15) | The red "Outside your jurisdiction" box and no case content. **Entry 148,598.** |

## 4. Beyond the register, labelled synthetic (1:00) — port 8502

**Say first:** "A register row has no narrative. The next minute is on synthetic data; the footer says so."

| Click | Say |
|---|---|
| The synthetic case tab (`?user=si_mtm&page=case&case=MTM_2021_002&lang=te`) | "A Telugu FIR, read as written. Every highlight is an extracted fact with its source text." |
| **Summary**, toggle English / తెలుగు | "The summary in both languages; every sentence lists the facts behind it." |

**Say last:** "On your register we could not test this, because the register has no FIR text. That is our third request."

## 5. Trust (1:30) — back to port 8501, HQ tab

| Click | Notice and say |
|---|---|
| Top link **Audit log** (0:25) | Top rows: entries 148,595 to 148,598, actor `si_krk`: one `department_form` with counts only, three questions. Below them, 16 `derived_output` entries: the review lists' own build log, joined to the same chain. |
| **Verify chain** (0:15) | "Chain intact · 148,598 entries checked." |
| Top link **AI components** → tick **Only those that did not pass or are off** → click **Re-appearance risk score** (0:50) | "We fixed the bar before looking. 29 people came back; AUC 0.632, range 0.530 to 0.719; five of six conditions failed. So no risk score is shown. 24 of the 29 had no earlier case in the data: 22 months is too short." Then point at the list: hotspot weighting, map-cell weighting, "recently risen", the source flag. "Each with its reason." |

## 6. Closing slides (1:30)

Slide 20 (0:35), slide 21 (0:25), slide 22 roadmap (0:15), slide 16 (0:15). Then questions.

## Not in this script

- The arrest intimation and the letter of advice (they pre-fill little). `run_demo.ps1` switches both off for the run, so neither appears in the forms list or the checklist.
- Anything switched off: the source-word flag. Anything that failed is shown only on the AI components page.
- The interactive map, Person, Networks, Review queue and Search (v1 only).
- Generating the FIR, a case file, a monthly report or an export: each would add an audit entry after 148,598. If asked to show one, do it after segment 5 and say "the next entry".

## If something goes wrong

| Problem | Do this |
|---|---|
| A page shows an error, or v2 will not start | Close both dashboard windows. Run `tools\run_demo.ps1` again (it resets the store). |
| Still failing | **Fallback: the old store and `demo-script-v2-p19.md`.** `python -m src.register.demo_store reset`, then `$env:UFIR_STORE = "demo"; python -m src.insights.build; python -m streamlit run src/ui/app_v2.py --server.port 8501`. Its entries are 148,579 to 148,583. Stay on Korukonda there. |
| "The review lists have not been built" | `$env:UFIR_STORE = "demo2"; python -m src.insights.build`, reload. |
| A form says "Layout: rebuilt" | The Department's blank forms were not found on this laptop: `check_demo.ps1` names the folder it looks for. |
| Entry numbers do not match | Something was logged since the reset. Say "the next entry", not the number. |
| Clicking a table row does nothing | Click the small box at the left end of the row. |
| Last resort | `git checkout demo-safe-p19b`, reset the old store, follow `demo-script-v2-p19.md`. |
