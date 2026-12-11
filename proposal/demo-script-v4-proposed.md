# PROPOSED — u-FIR live demo script v4, for the UI v3 screens

**Status: PROPOSED. Not rehearsed.** This is `demo-script-v3.md` with the click paths rewritten for UI v3 (`http://localhost:8000/app/`). Segments, timings, wording rules and entry numbers are the same. UI v3 has not been run on Windows and the presentation store has not been opened in it in a browser; the figures below were compared with v2 through the API (read-only), and the entry numbers come from v3's dry run on a copy of the store. Until it has been rehearsed on the presenting laptop, `demo-script-v3.md` stays the script.

For the presentation store (`UFIR_STORE=demo2`). 15 minutes including questions.
Say "test data", never "real cases"; "synthetic data" for our own generated cases; "across the 14 stations in the test data", never "statewide".
No language model is used today. Scanned FIRs are not processed today. Say so if asked; do not imply otherwise.

## Start

    powershell -ExecutionPolicy Bypass -File tools\run_demo.ps1       # unchanged: resets the store, starts v2 on 8501 and v1 (synthetic) on 8502
    powershell -ExecutionPolicy Bypass -File tools\run_v3.ps1 -FeaturesOff "form_intimation48,form_advice"     # UI v3 on 8000; resets nothing
    powershell -ExecutionPolicy Bypass -File tools\check_demo.ps1     # PASS or FAIL per line; does not change the store

- `run_demo.ps1` does the reset; `run_v3.ps1` never resets. Run them in this order. v2 on 8501 stays open as the fallback.
- `-FeaturesOff` switches the arrest intimation and the letter of advice off for v3, as `run_demo.ps1` does for v2.
- After the reset the audit log is at entry **148,594**. The first logged action is **148,595**.
- `data\testdata\DEMO2_CARD.md` (not committed) holds the demo case number and the restricted question.
- Tabs, in order: HQ (`http://localhost:8000/app/?user=hq`) · SI Korukonda (`http://localhost:8000/app/?user=si_krk`) · synthetic case (`http://localhost:8502/?user=si_mtm&page=case&case=MTM_2021_002&lang=te`). Each tab keeps its own signed-in user.
- Zoom 125%, full screen (F11). Open every page once before the jury arrives.
- Page views write nothing. Only four actions in this script are logged; do them once, in this order. Never open a link that contains `ask=`.

## Proposed timings (unchanged)

| # | Segment | Where | Clock | Minutes |
|---|---|---|---|---|
| 1 | Opening slides: 1 (title), 3 (the problem), 19 (what we ran on the test data) | slides | 0:00–1:30 | 1:30 |
| 2 | HQ view | v3, port 8000 | 1:30–4:00 | 2:30 |
| 3 | SI Korukonda view | v3, port 8000 | 4:00–8:30 | 4:30 |
| 4 | Beyond the register, labelled synthetic | v1, port 8502 | 8:30–9:30 | 1:00 |
| 5 | Trust | v3, port 8000 | 9:30–11:00 | 1:30 |
| 6 | Closing slides: 20, 21, 22, 16 | slides | 11:00–12:30 | 1:30 |
| | Questions | | 12:30–15:00 | 2:30 |

If a segment runs over: drop "where next" in segment 2 first, then the weekly digest; in segment 3 drop the document checklist. Never drop segment 5.

## 1. Opening slides (1:30)

Slide 1 (0:15), slide 3 (0:30), slide 19 (0:45). End on: "No language model is used today. Everything you will see is a rule, a count or a small tested model."

## 2. HQ view (2:30) — `/app/?user=hq`

| Click | Notice and say |
|---|---|
| **Home** (0:25) | Five tiles: 5,098 cases · 761,170 litres · 33,304 kg · 230 vehicles · 4,181 / 1,438. "All 14 stations in the test data." |
| Sidebar **Patterns** → **Manufacturing belts** (0:35) | "Six mandals are manufacturing belts today. The eight we found from 2025 cases alone held 81% of 2026's manufacturing cases and 87% of the wash." Do not click a village. |
| Sidebar **Where next** (0:30) | The switch is on villages. Read the line under it exactly: "The top 20 villages hold 14.2% of next month's cases, about 8 times chance; a plain count does nearly as well, 13.7%. It follows where raids were made." Do not say the score beats a count. The drawing under the table is the same list on a plot. |
| Sidebar **Review lists** → **Charging practice** (0:30) | "How each offence type was charged in 2025, and four station–offence pairs that differ. For legal-cell review, not an error." |
| Sidebar **Reports** → **Weekly digest** (0:30) | "The latest week in the register, 25 to 31 October 2026": four tiles, 1 · 4 · 1 · 31 — 1 new spike alert · 4 villages entered the where-next list · 1 new case for a person already on the repeat-accused list · 31 pending arrests passed 90, 180 or 365 days. "A description, not a forecast." |

## 3. SI Korukonda view (4:30) — `/app/?user=si_krk`

| Click | Notice and say |
|---|---|
| **Home** (0:20) | 710 cases, not 5,098. The chip under the title says "Sub-Inspector · Korukonda". There is no station filter: an SI is always at the own station. |
| Sidebar **Review lists** → **Pending arrests** (0:30) | Korukonda: 207 cases with an arrest pending; 184 carry placeholder IDs only, so a person is named in 23. "As recorded in the register; later arrests may not be recorded." |
| Sidebar **Quantity check** → the chip for the named pattern → click the row (0:30) | 3 cases differ at Korukonda; 1 is the named pattern "litres equal the bottle count". The detail panel beside the table shows the masked description with the bottle size and count highlighted beside the litres recorded. "For the station to review; of 30 flags we hand-checked, 6 were our misreadings." |
| Sidebar **Case work** → **Cases** → the demo case (Cr. No. on the demo card) → tab **Sections** (1:00) | Right: "Charged in the register — PA 7B r/w 8B", and under it the 2025 line at section level: 66% · 18% · 7%. Below: "cases like this one were charged that way 77% of the time". Left: u-FIR's suggestions; click **Statute text (verified)** on one to show the passage and its source. Say: "The officer decides. Our suggestions agree with practice only in part, precision 0.32; the map awaits the legal cell." |
| Sidebar **Department forms** → October 2026 (the dates open on the latest month in the register; check they read 1 Oct 2026 to 31 Oct 2026) → **Open the proposal** → **Generate the form (.docx)** → **Download .docx**, open it in Word (0:40) | "19 I.D. liquor cases · 245 litres." Your own form, filled in place: 83 of 126 fields. **Logged: entry 148,595**, shown in the dialog. |
| Sidebar **Cases** → the demo case → tab **Department forms** → **Preview** under "FIR (s.173 BNSS)" (0:25) | "62 fields · 15 pre-filled · 40 for the officer · 7 never pre-filled." Hover a value to see its register column. Do **not** press Generate here. Close with Escape. |
| Same tab, scroll to the checklist of documents u-FIR can prepare (0:15) | Which documents apply, and how much the register pre-fills. "It does not say which documents the law requires." |
| Sidebar **Ask u-FIR** → type `how many cases by offence type in 2026` (0:20) | Illicitly Distilled Liquor 132, Fermented Jaggery Wash 114. The line under the answer names **entry 148,596**. |
| Type `what does section 8 of the Prohibition Act say` (0:15) | The text itself, word for word, from the verified index and from the Act you supplied. Nothing is generated. **Entry 148,597.** |
| Type the restricted question from the demo card (0:15) | The red "Outside your jurisdiction" box and no case content. **Entry 148,598.** |

## 4. Beyond the register, labelled synthetic (1:00) — port 8502 (v1, unchanged)

**Say first:** "A register row has no narrative. The next minute is on synthetic data; the footer says so."

| Click | Say |
|---|---|
| The synthetic case tab | "A Telugu FIR, read as written. Every highlight is an extracted fact with its source text." |
| **Summary**, toggle English / తెలుగు | "The summary in both languages; every sentence lists the facts behind it." |

**Say last:** "On your register we could not test this, because the register has no FIR text. That is our third request."

## 5. Trust (1:30) — back to port 8000, HQ tab

| Click | Notice and say |
|---|---|
| Sidebar **Trust** → **Audit log** (0:25) | If the page was already open, reload it (F5). Top rows: entries 148,598 down to 148,595, the actor shown by the SI's title: three questions and one Department form with counts only. Below them, 16 "Review lists" entries: the review lists' own build log, joined to the same chain. Hover a word to see the stored value. |
| **Verify chain** (0:15) | "Chain intact · 148,598 entries checked." |
| Sidebar **AI components** → chip **Only those that did not pass or are off** → scroll to the card **Re-appearance risk score** (0:50) | "We fixed the bar before looking. 29 people came back; AUC 0.632, range 0.530 to 0.719; five of six conditions failed. So no risk score is shown. 24 of the 29 had no earlier case in the data: 22 months is too short." Then scroll up through the other four cards: hotspot weighting, map-cell weighting, "recently risen", the source words. "Each with its reason." |

## 6. Closing slides (1:30)

Slide 20 (0:35), slide 21 (0:25), slide 22 roadmap (0:15), slide 16 (0:15). Then questions.

## Not in this script

- The arrest intimation and the letter of advice (they pre-fill little); `-FeaturesOff` keeps them out of the forms list and the checklist.
- Anything switched off: the source-word flag. Anything that failed is shown only on the AI components page.
- The interactive map, Person, Networks, Review queue and Search (v1 only).
- Generating the FIR, a case file, a monthly report or an export: each would add an audit entry after 148,598. If asked to show one, do it after segment 5 and say "the next entry".

## If something goes wrong

| Problem | Do this |
|---|---|
| A v3 page shows an error or stays blank | Switch to the v2 tab on port 8501 and continue with `demo-script-v3.md` from the same segment. The store and the entry numbers are the same. |
| v3 will not start | Use v2 (port 8501) and `demo-script-v3.md` for the whole demo. |
| "The review lists have not been built" | `$env:UFIR_STORE = "demo2"; python -m src.insights.build`, reload. |
| A form says "Layout: rebuilt" | The Department's blank forms were not found on this laptop: `check_demo.ps1` names the folder it looks for. |
| Entry numbers do not match | Something was logged since the reset. Say "the next entry", not the number. |
| Still failing | The fallbacks in `demo-script-v3.md` (the old store and `demo-script-v2-p19.md`). |

## What differs from v3 of the script, and what to check in rehearsal

- "Top link" becomes the sidebar; "Overview" becomes **Home**; "Section consistency" is the page **Review lists → Charging practice**; the destruction proposal is the page **Case work → Department forms**.
- The quantity-pattern tick box is a chip; AI components are cards, not a table with a row to click.
- The audit log shows plain words ("Question", "Department form", "Review lists", the officer's title) with the stored value on hover.
- To confirm on the presenting laptop before adopting this script: every figure above on screen; that the generated proposal says "filled in place"; the four entry numbers; that the HQ tab's audit log lists the SI's entries after a reload; the timings.
