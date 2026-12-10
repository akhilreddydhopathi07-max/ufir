# u-FIR — live demo script on the Department's test data (11 Dec 2026)

Planned for a 15-minute slot: 2 minutes of slides, 9:45 of live demo, 2 minutes of slides, 1:15 for questions. P16 added a 45-second forms step to segment 3 and removed the 30-second synthetic charge-sheet draft from segment 4. The older `demo-video-script.md` (synthetic data, 3 minutes) is unchanged and is still the source for segment 4.

Footer on every test-data screen and slide: **Department test data: accused pseudonymised, personal details masked.** Synthetic screens keep "prototype on synthetic data — no real case records used".

## Before you start

1. Stop any running dashboard. Reset the demo store:
   `python -m src.register.demo_store reset`
   It prints "audit log starts at entry 148,578". The first thing logged in the demo is entry **148,579**.
2. Open `data/testdata/DEMO_CARD.md` (not committed). It holds the demo case id and every link below, ready to click.
3. Terminal A (test data, port 8501) — PowerShell:
   `$env:UFIR_STORE = "demo"; streamlit run src/ui/app.py --server.port 8501`
4. Terminal B (synthetic, port 8502), a **new** PowerShell window so the variable is not set:
   `streamlit run src/ui/app.py --server.port 8502`
5. Open the tabs in this order: HQ overview · SI overview (Korukonda) · synthetic case · HQ audit log. Keep the HQ tab open throughout: the legal block in segment 3 switches back to it.
6. The hotspot map is the **offline map** by default: it needs no internet. The interactive map needs internet (its scripts and background tiles are fetched online); with internet in the room you can switch **Offline map** off on the hotspot tab to show it.
7. **Warm-up, after the reset and before the jury arrives.** The first page after start-up can take several seconds, so open every demo page once: as HQ — Overview (click its four tabs), Hotspot map, Audit log; as SI Korukonda — Overview, Hotspot map, Ask u-FIR (open the page only), the demo case (click each tab). **Page views only: no question, no form, no decision, and do not press an example-question button.** Then confirm nothing was logged: `python -m src.register.demo_store status` must show `head_seq` 148578 and "0 audit entries ahead of the frozen copy". If it shows more, reset and warm up again.
8. Projector: set the browser zoom to **125%** (Ctrl and +) on a 1920 × 1080 screen, full screen (F11). On a 1366 × 768 screen stay at 100%.
9. In v1, never reload a page whose address contains `ask=`: each load asks the question again and adds an audit entry. Type the questions.

## Presenting path for a 15-minute slot

Six slides from `u-FIR_CittaAI_Presentation_11Dec.pptx`, around the live demo. The same order is in the deck's speaker notes. Every other slide is backup for Q&A.

| Clock | What | Slide or screen | Minutes |
|---|---|---|---|
| 0:00 | Open | Slide 1 — title | 0:20 |
| 0:20 | The problem, in the brief's words | Slide 3 | 0:40 |
| 1:00 | What we ran on your data, and the measured numbers | Slide 19 | 1:00 |
| 2:00 | **Live demo**: HQ view → SI view and legal block → beyond the register (synthetic) → trust | Segments 2–5 below | 9:45 |
| 11:45 | What works on the register, what stays synthetic | Slide 20 | 0:45 |
| 12:30 | What the register showed us; what we ask for the pilot | Slide 21 | 0:45 |
| 13:15 | The 60-day pilot | Slide 16 | 0:30 |
| 13:45 | Questions | Q&A sheet; backup slides | 1:15 |

Backup slides for questions: 6 (every promise and its synthetic result) · 9 (legal sections) · 11 (roles, hotspots) · 12 (risk) · 14 (privacy) · 15 (how we measured) · 18 (assumptions) · 22–23 (architecture, source of every number).

If the slot is shorter than 15 minutes, drop slide 16 first, then the FIR half of the forms step (keep the destruction proposal), then the "Cases and seizures" tab.

## Timing

| # | Segment | Store | Minutes |
|---|---|---|---|
| 1 | The problem, and what the Department gave us (slides 1, 3, 19) | slides | 2:00 |
| 2 | HQ view | test data | 2:30 |
| 3 | SI view: questions, the Department's forms, then the legal block | test data | 4:15 |
| 4 | Beyond the register | synthetic, labelled | 1:30 |
| 5 | Trust | test data | 1:30 |
| 6 | What works, data requests, the pilot (slides 20, 21, 16) | slides | 2:00 |
| | **Total before questions** | | **13:45** |

Segments 2–5 are the live demo: 9:45.

## 1. The problem and what the Department gave us (2:00) — slides 1, 3 and 19

**Say:** "You gave us 5,098 cases of test data from 14 stations, and we ran everything on them. Some things worked, some did not, and we will show you both with the numbers. Everything u-FIR produces is a suggestion with its source; the officer decides. The brief said case knowledge is locked in free text. The test data is a register: two districts, January 2025 to October 2026, one row per case, English only, accused pseudonymised, no FIR narrative. We changed what the register showed us was wrong."

Say "test data", never "real cases": the sheet is labelled test data and the accused are pseudonymised. Say "synthetic data" for our own generated cases.

**Notice:** slide 19 — every number on it was measured on this data on 9 December.

## 2. HQ view on the test data (2:30)

Link: HQ overview (`?user=hq&page=overview`).

| Click | Say | Notice |
|---|---|---|
| The five tiles | "HQ sees the whole test register — two districts, 14 stations: 5,098 cases, 761,170 litres, 33,304 kg, 230 vehicles; 4,181 arrested and 1,438 still to be arrested." | The litres, kg and vehicle totals equal the register's own total row. |
| Tab **Ranked hotspots** | "The rule from our proposal is five or more cases of one offence type within one kilometre. 222 clusters, ranked; the top 20 shown here each span many distinct locations, and the lower ones are areas for review. Number 1 is Illicitly Distilled Liquor in Rajamahendravaram: 195 cases, 27 in the last 90 days." | The numbers on the map match the table rows. The offline map is showing; switch to the interactive map if online. |
| *(say, do not click)* | "One honest caveat: we checked whether this ranking predicts where next year's cases fall. It does no better than a plain count — 12.9% against 12.1%. So it is an ordering for review, not a forecast." | |
| Tab **Cases and seizures** | "The same register by station and by offence type." | Rajamahendravaram (South), Chintalapudi and Korukonda lead on cases. |
| Tab **Section consistency** | "The same section is written 91 different ways in this register. After normalising them there are 35 patterns, so stations can be compared. Four station–offence pairs differ from the common practice. We come back to this table in a minute, from a station's side." | Leave this tab open: segment 3 returns to it. |

## 3. SI view on the test data (4:15)

Link: SI overview (`?user=si_krk&page=overview`). Why Korukonda: it has illicit-liquor cases, 29 hotspots wholly inside the station and 64 repeat accused, so every part of the SI view has something to show.

| Click | Say | Notice |
|---|---|---|
| The five tiles | "Now the Sub-Inspector of Korukonda. Same screen, own station only: 710 cases, not 5,098." | Sidebar: "Stations in scope: 1". |
| Tab **Ranked hotspots** | "29 hotspots lie wholly inside this station. Its first is number 5 across the 14 stations in the test data." | Clusters that cross into another station are not shown to an SI. |
| Page **Ask u-FIR**, type: `how many cases by offence type in 2026` | "Questions are answered from the register, inside the SI's scope." | Illicitly Distilled Liquor 132, Fermented Jaggery Wash 114. Bottom line: "logged as audit entry 148,579". |
| Type: `repeat offenders in my jurisdiction` | "Repeat accused in this station, linked by the register's own pseudonymised IDs, with placeholder IDs excluded. Your data replaces names with 'Test Accused' numbers, so a person here means the same ID in the same village. Across the whole test data that is 286 people; only 2 cross stations and none cross districts." | Entry 148,580. |
| Type in Ask: `sections suggested for <a case of another station>` *(the exact question is on the demo card)* | "Another station's case: the SI learns only that a record exists." | The "restricted" box; no case content. Entry 148,581. |
| **Your own forms (0:45).** SI overview, tab **I.D. liquor destruction proposal**; the period shown is October 2026. Click **Generate the form (.docx)**, then **Download .docx** and open it in Word | "These are your Department's own forms, pre-filled from your own register. Korukonda, October 2026: 19 illicit-liquor cases, 245 litres. This is your form, your wording, your table. The total is the sum of the rows. Samples drawn and remaining quantity are yellow: the register does not hold them, so the officer fills them. Nothing is invented." | Line above the table: "19 I.D. liquor cases · 245.000 litres in total". Green line: "recorded as audit entry 148,582 … the Department's own form, filled in place". In Word: the statement table with 19 rows. Close Word before the next step. |
| Open the demo case (link on the demo card) and click the tab **Draft**; under "Department forms" choose **FIR (s.173 BNSS)**. Stay on the on-screen preview; click **Generate the form (.docx)** but do **not** open it in Word | "The same for the FIR, shown here field by field: 62 fields, 15 filled from the register, each with its source on the right. Date of birth, religion, caste, passport and identification marks are never filled. The sections are the ones the officer charged, not u-FIR's suggestions." | Caption: "62 fields · 15 pre-filled · 40 for the officer · 7 never pre-filled (sensitive)". Scroll the preview table once. Green line: entry 148,583. (The Word FIR prints its blanks in small type; it is not for the projector.) |
| **Legal block, step 1 — how Korukonda charges.** SI overview, tab **Section consistency**, the table "How KRK charged each offence type" | "Start with practice, not with the machine. This is how Korukonda charged each offence type. Illicitly Distilled Liquor: 7B read with 8B in 97% of its 322 cases." | Four rows, one per offence type. Korukonda's Public Consumption row is the one that differs from other stations. |
| **Step 2 — across stations.** Switch to the HQ tab left open on **Section consistency** | "Now the same question across the 14 stations in the test data. Illicitly Distilled Liquor is charged 7B with 8B in 66% of 2025 cases. Chintalapudi charges 7A with 8(e) in 79% of its 365 cases. We show this for the legal cell to review. We do not call it an error." | The table of four differing station–offence pairs. |
| **Step 3 — u-FIR's suggestion.** Back to the SI tab; open the demo case, **Legal** tab (link on the demo card) | "One case, chosen by rule, not by hand: the commonest offence type, charged the commonest way, with the median seizure of 5 litres. On the right, what the officer charged: 7B with 8B. On the left, what u-FIR suggests, each with the statute text it rests on: 7A with 8(e), and Excise 34(a)." | Three charging suggestions; 15 procedural and confiscation sections behind the switch. Each card shows the statute passage and its source. |
| **Step 4 — say, do not click** | "So u-FIR and the officer differ here, and this case is typical. Across 2026, 32% of the charging sections u-FIR suggests are ones officers cited, and it finds 57% of what they cited. The officer decides; the offence-to-section map awaits the legal cell's validation." | End the block on that sentence. |

**Why this case** (say it if asked): it is picked by `pick_demo_case` in `src/register/demo_store.py` — Illicitly Distilled Liquor (the largest offence type), charged PA 7B r/w 8B (66% of 2025 cases), 2026, one named and arrested accused who is not a placeholder ID and has other cases in the station, seizure equal to the median, inside the station's top hotspot, nothing masked in the row. It shows the typical disagreement between the engine and practice, not a flattering exception.

## 4. Beyond the register — synthetic data, clearly labelled (1:30)

**Say first:** "A register row has no narrative. To show what u-FIR does with the FIR itself, the next ninety seconds are on synthetic data. The footer says so."

Port 8502. Links are in `demo-video-script.md`; the three to use (the synthetic charge-sheet draft is no longer shown: drafting is now shown on the Department's own forms in segment 3):

| Click | Say | Notice |
|---|---|---|
| `?user=si_mtm&page=case&case=MTM_2021_002&lang=te` | "A Telugu FIR, read as written. Every highlight is an extracted fact with its source text." | Footer: synthetic data. |
| Summary, toggle English / తెలుగు | "The summary in both languages; every sentence lists the facts behind it." | |
| `…&tab=legal` | "Section suggestions with the statute text and where it was fetched from." | |

**Say last:** "On the synthetic data these score well — person F1 0.994. On your register we could not test them, because the register has no FIR text. We did test our extractor on the register's free-text cells and it was weak; we do not use it there."

## 5. Trust (1:30) — back to port 8501

| Click | Say | Notice |
|---|---|---|
| HQ, page **Audit log** | "Every output and every question is on a hash-chained log: 148,578 entries before this demo, and the five we just added: three questions and two forms. A form's entry holds counts only, never its content." | Top rows: entries 148,579–148,583, actor `si_krk`; 148,582 and 148,583 are `department_form`. |
| **Verify chain** | "Any change to any row breaks the chain." | "ok", rows checked. |
| Any case, **Document** view | "Personal details are masked before anything is stored: 878 name parts in the Place of Offence column, and 24 phone numbers and 66 vehicle numbers in the seizure description column. In place cells we also withhold street-level detail, because a pattern cannot tell a person's name from a street name." | "[name masked]", "[detail withheld]". |
| HQ overview, tab **Repeat accused and risk** | "On risk we show one number and no score. 9.9% of people reappear within twelve months. So a system that flags nobody is 90.1% accurate — the 'above 90%' target can be met by doing nothing. Risk must be reported with recall and ROC-AUC, and only cases up to October 2025 have a full year of follow-up." | The yellow guardrail box. |

## 6. What works, our data requests and the pilot (2:00) — slides 20, 21 and 16

**Say:** "Slide 20: what works on the register today, and what a register cannot show — nothing on it is estimated. Slide 21: for the pilot we ask for five things: FIR texts and case diaries, Telugu and scanned included; how the accused IDs were assigned; a station-to-circle list; your legal cell's validation of the section map; and the rule texts the register cites. We also found a few things in the data you may want to look at — they are on slide 21 and in a one-page list."

## If something goes wrong

| Problem | Do this |
|---|---|
| Map is blank or does not load | The interactive map needs internet. Switch **Offline map** back on (it is the default). Or show slide 19, which carries the saved map. |
| A form says "Layout: rebuilt" | The Department's blank forms were not found on this laptop. Say "the same values, in a plain layout" and move on; fix the folder before the real run (see the rehearsal checklist). |
| Entry numbers do not match | Someone asked a question or generated a form since the reset. Say "the next entry", not the number. Reset before the real run. |
| Dashboard will not start on test data | Check `$env:UFIR_STORE`; run `python -m src.register.demo_store status`. |
| Laptop fails | Backup laptop with the same reset store, or the backup video (see `rehearsal-checklist.md`). |
