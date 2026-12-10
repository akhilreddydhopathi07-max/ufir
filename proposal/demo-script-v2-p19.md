# u-FIR — live demo script for UI v2 with the P18–P19 insert (11 Dec 2026)

This is `demo-script-v2.md` with one change: in the HQ view, the "Cases and seizures" step is replaced by 60 seconds on **Patterns** and **Review lists**. Same story, same total time, same audit entry numbers (the new pages are page views and write nothing, so entries 148,579 to 148,583 stay). `demo-script-v2.md` and `demo-script-testdata.md` are unchanged; use them if the new pages are not rehearsed.
Read the v1 script for what to **say**; this page lists what to **click** in v2 and what to notice.

**Decision rule (from the rehearsal checklist):** present v2 only if it works on the presenting laptop and this full script has been run twice tonight. Otherwise present v1 (with the P17a speed fixes) and do not show v2.

v2 covers the test-data screens: Overview, Hotspots, Cases, Ask u-FIR, Forms, Review lists, Patterns, Audit log. Segment 4 (synthetic data) stays on v1, in its own window on port 8502. Person, Networks, Review queue and Search exist only in v1 and are not in this demo.

## Before you start

1. Stop any running dashboard. Reset the demo store: `python -m src.register.demo_store reset` → "audit log starts at entry 148,578".
   Then build the review lists (about 2 seconds; it only reads the store): `$env:UFIR_STORE = "demo"; python -m src.insights.build`. Without it the two new pages show "The review lists have not been built".
2. Open `data/testdata/DEMO_CARD.md` (not committed): the demo case id and the exact third question are on it. Its links work in v2 as they are (`?user=`, `?page=`, `?case=`, `?tab=`).
3. Terminal A (test data, **v2**, port 8501):
   `$env:UFIR_STORE = "demo"; streamlit run src/ui/app_v2.py --server.port 8501`
4. Terminal B (synthetic, **v1**, port 8502), a new PowerShell window:
   `streamlit run src/ui/app.py --server.port 8502`
5. Tabs, in order: HQ overview (`http://localhost:8501/?user=hq`) · SI Korukonda (`http://localhost:8501/?user=si_krk`) · synthetic case on 8502 · HQ audit log (`http://localhost:8501/?user=hq&page=audit`).
6. A question in the address (`ask=`) is asked once: after the answer is shown v2 removes it from the address, so a reload or the back button does not log it again. Typing the questions is still the plan.
7. Everything in v2 works with no internet: the map is drawn in the browser from the data, with no tiles and no outside scripts.
8. **Warm-up, after the reset and before the jury arrives.** The first page after start-up can take several seconds, so open every demo page once: as HQ — Overview (click its four sections), Hotspots, Cases, Audit log, **Patterns** (Manufacturing belts, Where next), **Review lists** (Pending arrests, Quantity check); as SI Korukonda — Overview (each section, including the destruction proposal — **Open the proposal** is a preview and logs nothing), Ask u-FIR (open the page only), Cases, the demo case (each section; a form **Preview** logs nothing). **Page views only: no question, no Generate, no suggestion chip on Ask u-FIR** (a chip asks its question). Also open the three synthetic links in the v1 window on port 8502. Then confirm nothing was logged: `python -m src.register.demo_store status` must show `head_seq` 148578 and "0 audit entries ahead of the frozen copy". If it shows more, reset and warm up again.
   **Stay on Korukonda.** Until the P24 store, do not open Nuzvid case pages: 13 stored descriptions (7 at Nuzvid) still hold a name that the fixed masking would remove. The Review lists and Patterns pages already use the fixed masking.
9. Projector: set the browser zoom to **125%** (Ctrl and +) on a 1920 × 1080 screen, full screen (F11). The text inside the clickable tables is Streamlit's grid font, which is under 16 px at 100%; at 125% it is readable and the layout still holds (five KPI cards in a row, map beside the table). After clicking a hotspot row, scroll down a little to its cases. On a 1366 × 768 screen stay at 100%.

Fallback at any moment: stop terminal A and start v1 on the same store: `$env:UFIR_STORE = "demo"; streamlit run src/ui/app.py --server.port 8501` (reset the store first if any question or form was already logged).

**Not in this script:** the P20 forms. In particular do not show the arrest intimation (s.48(1)) or the letter of advice (they pre-fill little), and do not generate a P20 form or a case file on the demo store (each adds an audit entry after 148,583).

## Timing (unchanged in total; segment 2 is re-split)

| # | Segment | Where | Minutes |
|---|---|---|---|
| 1 | Slides 1, 3, 19 | slides | 2:00 |
| 2 | HQ view | v2, port 8501 | 2:30 |
| 3 | SI view: questions, the Department's forms, the legal block | v2, port 8501 | 4:15 |
| 4 | Beyond the register | v1, port 8502, synthetic | 1:30 |
| 5 | Trust | v2, port 8501 | 1:30 |
| 6 | Slides 20, 21, 16 | slides | 2:00 |
| | Total before questions | | 13:45 |

## 2. HQ view (2:30) — `?user=hq`

Suggested split: tiles 0:15 · ranked hotspots 0:55 · Patterns and Review lists 1:00 · section consistency 0:20. Time it in rehearsal; if it runs over, drop "Where next" first, then the quantity pattern.

| Click | Notice |
|---|---|
| The five tiles | 5,098 cases · 761,170 litres · 33,304 kg · 230 vehicles · 4,181 / 1,438. Each tile has a small monthly trend line. |
| Section **Ranked hotspots** (already open) | Say: "222 clusters, ranked; the top 20 shown here each span many distinct locations, and the lower ones are areas for review." On screen: "Top 20 of 222 hotspots". The map is offline: point size = cases, colour **and** shape = offence type, numbers = ranks. Hover a point for its details. |
| Click **row 1** of the hotspot table (or its point on the map) | Its cases appear under the table: "Hotspot 1 — Illicitly Distilled - Liquor: its 195 cases". Say the caveat line about ranking vs a plain count here. Do not open a case yet. |
| **Patterns (0:30).** Top link **Patterns** → **Manufacturing belts** | Say: "Six mandals are manufacturing belts today. The eight we found from 2025 alone held 81% of 2026's manufacturing cases and 87% of the wash." The line under the title carries both numbers. Do not click a village. |
| **Where next** (same page) | Left table, villages. Say exactly: "The top 20 villages hold 14.2% of next month's cases, about 8 times chance; a plain count does nearly as well, 13.7%. It follows where raids were made." Do not say the score beats a count. Do not click a row. |
| **Review lists (0:30).** Top link **Review lists** → **Pending arrests** | The bold line: "1,321 cases with an arrest pending. 1,186 of them carry placeholder IDs only, so a person is named in 135." Say: "as recorded in the register; later arrests may not be recorded". |
| **Quantity check** (same page) | The line "Named pattern — litres equal the bottle count: 24 cases". Tick **Only this pattern** and click one row: the masked description with "180 ml – 12 bottles" highlighted beside 12 litres recorded. Say: "for the station to review; we hand-checked 30 flags and 6 were our misreadings". Do not open the case. Then top link **Overview**. |
| Section **Section consistency** | The 2025 practice table and the stations that differ. Leave this tab open on this section: segment 3 returns to it. |

Optional, if asked "can HQ look at one station?": pick **East Godavari**, then station **Korukonda**; the tiles, map and tables follow, and the trail at the top reads "All 14 stations › East Godavari › Korukonda". Set both back to "All" afterwards.

## 3. SI view (4:15) — `?user=si_krk`

| Click | Notice |
|---|---|
| The five tiles | 710 cases, not 5,098. The top bar says "Sub-Inspector · Korukonda". There is no district or station filter: an SI is always at the own station. |
| Section **Ranked hotspots** | 29 hotspots wholly inside the station. |
| Top link **Ask u-FIR** | The scope pill beside the title says "Korukonda". |
| Type: `how many cases by offence type in 2026` | A table: Illicitly Distilled Liquor 132, Fermented Jaggery Wash 114. Under it: "audit entry 148,579", and a toast at the top right. |
| Type: `repeat offenders in my jurisdiction` | A table of pseudonymised accused. Entry **148,580**. |
| Type the third question from the demo card (`sections suggested for <another station's case>`) | The red "Outside your jurisdiction" box, no case content. Entry **148,581**. |
| **Your own forms (0:45).** Top link **Overview**, section **I.D. liquor destruction proposal** (period: October 2026) → **Open the proposal** → in the dialog, **Generate the form (.docx)** → **Download .docx**, open it in Word | Card: "19 I.D. liquor cases · 245.000 litres in total". Toast: "… generated · audit entry **148,582**". Green line: "the Department's own form, filled in place". In Word: the statement table with 19 rows. Close Word and the dialog. |
| Top link **Cases**, type the demo case's Cr. No. in the search box and click its row (or use the demo-card link) → **Department forms** → **Preview** under "FIR (s.173 BNSS)" → **Generate the form (.docx)**; stay on the on-screen preview | "62 fields · 15 pre-filled · 40 for the officer · 7 never pre-filled (sensitive)". Hover a value to see its source. Toast and green line: entry **148,583**. Do not open the FIR in Word. Close the dialog. |
| **Legal block, step 1.** Top link **Overview**, section **Section consistency** | The first table is how Korukonda charged each offence type. |
| **Step 2.** Switch to the HQ tab left on **Section consistency** | Practice across the 14 stations; the stations that differ. |
| **Step 3.** Back to the SI tab → **Cases** (the demo case is still open) → **Sections** | Left: u-FIR's charging suggestions, each with **Statute text** (opens the verified passage and its source). Right: "Charged in the register — PA 7B r/w 8B". |
| **Step 4 — say, do not click** | End on: "The officer decides; the offence-to-section map awaits the legal cell's validation." |

## 4. Beyond the register (1:30) — v1 on port 8502

Exactly as in the v1 script: the three synthetic links, with the synthetic footer.

## 5. Trust (1:30) — back to v2, port 8501

| Click | Notice |
|---|---|
| HQ tab, top link **Audit log** | Top rows: entries 148,579–148,583, actor `si_krk`; 148,582 and 148,583 are `department_form` with counts only. |
| **Verify chain** | Toast and green line: "Chain intact · 148,583 entries checked". |
| **SI Korukonda tab**, top link **Cases** → click any row (a Korukonda case) → **Facts and document** | The register row as stored: "[name masked]", "[detail withheld]"; highlighted facts, each with its source column. |
| Top link **Overview**, section **Repeat accused and risk** | The count of repeat accused and the blue line: no risk score; 9.9% reappear, so flagging no one would be 90.1% accurate. |

## If something goes wrong

| Problem | Do this |
|---|---|
| v2 shows an error box or will not start | Stop terminal A. Reset the store. Start v1 (`streamlit run src/ui/app.py --server.port 8501` with `$env:UFIR_STORE = "demo"`) and follow `demo-script-testdata.md`. |
| The page links are not along the top | The Streamlit on this laptop has no top navigation; the same eight links are in the left sidebar. |
| Patterns or Review lists says "have not been built" or "built from a different register" | Run `$env:UFIR_STORE = "demo"; python -m src.insights.build` and reload the page. If it still fails, skip the insert and show **Cases and seizures** as in `demo-script-v2.md`. |
| Clicking a table row does nothing | Click the small box at the left end of the row. |
| A form says "Layout: rebuilt" | The Department's blank forms were not found on this laptop (see the rehearsal checklist). |
| Entry numbers do not match | A question or a form was logged since the reset. Say "the next entry", not the number. |
| Last resort | `git checkout demo-safe-p16`, reset the store, start v1. (`demo-safe-p17` is v2 without the new pages.) |
