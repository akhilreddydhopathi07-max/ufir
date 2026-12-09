# u-FIR — live demo script on the Department's test data (11 Dec 2026)

About 12 minutes of demo plus Q&A, planned for a 15-minute slot. The older `demo-video-script.md` (synthetic data, 3 minutes) is unchanged and is still the source for segment 4.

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
5. Open the tabs in this order: HQ overview · SI overview (Korukonda) · synthetic case · HQ audit log.
6. No internet in the room? Switch on **Offline map** on the hotspot tab (or start terminal A with `$env:UFIR_OFFLINE_MAP = "1"`).

## Timing

| # | Segment | Store | Minutes |
|---|---|---|---|
| 1 | The problem, and what the Department gave us | slides | 1:00 |
| 2 | HQ view | test data | 3:00 |
| 3 | SI view | test data | 3:00 |
| 4 | Beyond the register | synthetic, labelled | 2:30 |
| 5 | Trust | test data | 1:30 |
| 6 | The 60-day pilot and our data requests | slides | 1:00 |
| | **Total** | | **12:00** |

## 1. The problem and what the Department gave us (1:00) — slides 3 and 19

**Say:** "The brief said case knowledge is locked in free text. For this round you gave us a register: 5,098 cases from two districts and 14 stations, January 2025 to October 2026. One row per case, English only, accused pseudonymised, no FIR narrative. We ran every module on all of it, changed what the register showed us was wrong, and we will show both what works on it and what it cannot show."

**Notice:** slide 19 — every number on it was measured on this data on 9 December.

## 2. HQ view on the test data (3:00)

Link: HQ overview (`?user=hq&page=overview`).

| Click | Say | Notice |
|---|---|---|
| The five tiles | "HQ sees the whole register: 5,098 cases, 761,170 litres, 33,304 kg, 230 vehicles; 4,181 arrested and 1,438 still to be arrested." | The litres, kg and vehicle totals equal the register's own total row. |
| Tab **Ranked hotspots** | "The rule from our proposal — five or more cases of one offence type within one kilometre — gives 222 hotspots on your coordinates. That is too many to act on, so they are ranked: recent and serious first. Number 1 is Illicitly Distilled Liquor in Rajamahendravaram: 195 cases, 27 in the last 90 days." | Circle numbers match the table rows. |
| *(say, do not click)* | "One honest caveat: we checked whether this ranking predicts where next year's cases fall. It does no better than a plain count — 12.9% against 12.1%. So it is an ordering for review, not a forecast." | |
| Tab **Cases and seizures** | "The same register by station and by offence type." | Rajamahendravaram (South), Chintalapudi and Korukonda lead on cases. |
| Tab **Section consistency** | "The same section is written 91 different ways in this register. After normalising them there are 35 patterns. Illicitly Distilled Liquor is charged as 7B read with 8B in 66% of 2025 cases — but one station, Chintalapudi, charges 7A read with 8(e) in 79% of its 365 cases. We show this for the legal cell to review. We do not call it an error." | Four station–offence pairs differ; the table names them. |

## 3. SI view on the test data (3:00)

Link: SI overview (`?user=si_krk&page=overview`). Why Korukonda: it has illicit-liquor cases, 29 hotspots wholly inside the station and 64 repeat accused, so every part of the SI view has something to show.

| Click | Say | Notice |
|---|---|---|
| The five tiles | "Now the Sub-Inspector of Korukonda. Same screen, own station only: 710 cases, not 5,098." | Sidebar: "Stations in scope: 1". |
| Tab **Ranked hotspots** | "29 hotspots lie wholly inside this station. Its first is number 5 in the state." | Clusters that cross into another station are not shown to an SI. |
| Page **Ask u-FIR**, type: `how many cases by offence type in 2026` | "Questions are answered from the register, inside the SI's scope." | Illicitly Distilled Liquor 132, Fermented Jaggery Wash 114. Bottom line: "logged as audit entry 148,579". |
| Type: `repeat offenders in my jurisdiction` | "Repeat accused in this station. These are pseudonymised records: your data replaces names with 'Test Accused' numbers, so a person here means the same ID in the same village." | Entry 148,580. |
| Open the demo case, **Legal** tab (link on the demo card) | "One case, chosen by rule, not by hand: the commonest offence type, charged the commonest way, with the median seizure of 5 litres. On the right: what the officer charged — 7B read with 8B — and how this offence type was charged in 2025. On the left: what u-FIR suggests from verified statute text." | Three charging suggestions shown; 15 procedural and confiscation sections sit behind the switch. |
| *(say)* | "Look closely: u-FIR suggests 7A with 8(e) and Excise 34(a); the officer charged 7B with 8B. Our section map was written before we saw your data and has not been validated by your legal cell. Across 2026 it agrees with officers on 57% of the sections they cite, and only 32% of what it suggests is cited. That is exactly what a pilot should fix, and why every suggestion is for the officer to accept or reject." | Each card shows the statute passage and its source. |
| Type in Ask: `sections suggested for <a case of another station>` *(the exact question is on the demo card)* | "Another station's case: the SI learns only that a record exists." | The "restricted" box; no case content. Entry 148,581. |

**Why this case** (say it if asked): it is picked by `pick_demo_case` in `src/register/demo_store.py` — Illicitly Distilled Liquor (the largest offence type), charged PA 7B r/w 8B (66% of 2025 cases), 2026, one named and arrested accused who is not a placeholder ID and has other cases in the station, seizure equal to the median, inside the station's top hotspot, nothing masked in the row. It shows the typical disagreement between the engine and practice, not a flattering exception.

## 4. Beyond the register — synthetic data, clearly labelled (2:30)

**Say first:** "A register row has no narrative. To show what u-FIR does with the FIR itself, the next two minutes are on synthetic data. The footer says so."

Port 8502. Links are in `demo-video-script.md`; the four to use:

| Click | Say | Notice |
|---|---|---|
| `?user=si_mtm&page=case&case=MTM_2021_002&lang=te` | "A Telugu FIR, read as written. Every highlight is an extracted fact with its source text." | Footer: synthetic data. |
| Summary, toggle English / తెలుగు | "The summary in both languages; every sentence lists the facts behind it." | |
| `…&tab=legal` | "Section suggestions with the statute text and where it was fetched from." | |
| `…&tab=draft` | "A charge-sheet draft that leaves blanks instead of guessing." | Yellow blanks: "to be filled by officer". |

**Say last:** "On the synthetic data these score well — person F1 0.994, 95% of knowable charge-sheet facts pre-filled. On your register we could not test them, because the register has no FIR text. We did test our extractor on the register's free-text cells and it was weak; we do not use it there."

## 5. Trust (1:30) — back to port 8501

| Click | Say | Notice |
|---|---|---|
| HQ, page **Audit log** | "Every output and every question is on a hash-chained log: 148,578 entries before this demo, and the three we just added." | Top rows: entries 148,579–148,581, actor `si_krk`. |
| **Verify chain** | "Any change to any row breaks the chain." | "ok", rows checked. |
| Any case, **Document** view | "Personal details are masked before anything is stored: third-party names in place cells, phone numbers, vehicle numbers. In place cells we also withhold street-level detail, because a pattern cannot tell a person's name from a street name." | "[name masked]", "[detail withheld]". |
| HQ overview, tab **Repeat accused and risk** | "On risk we show one number and no score. 9.9% of people reappear within twelve months. So a system that flags nobody is 90.1% accurate — the 'above 90%' target can be met by doing nothing. Risk must be reported with recall and ROC-AUC, and only cases up to October 2025 have a full year of follow-up." | The yellow guardrail box. |

## 6. The 60-day pilot and our data requests (1:00) — slides 16 and 21

**Say:** "What works on the register today is on slide 20. For the pilot we ask for five things: FIR texts and case diaries, Telugu and scanned included; how the accused IDs were assigned; a station-to-circle list; your legal cell's validation of the section map; and the rule texts the register cites. We also found a few things in the data you may want to look at — they are on slide 21 and in a one-page list."

## If something goes wrong

| Problem | Do this |
|---|---|
| Map background is blank | Switch on **Offline map**. Or show slide 19, which carries the saved map. |
| Entry numbers do not match | Someone asked a question since the reset. Say "the next entry", not the number. Reset before the real run. |
| Dashboard will not start on test data | Check `$env:UFIR_STORE`; run `python -m src.register.demo_store status`. |
| Laptop fails | Backup laptop with the same reset store, or the backup video (see `rehearsal-checklist.md`). |
