# u-FIR — handover note (10 Dec 2026)

For the lead taking over the u-FIR presentation to the AP Prohibition & Excise Department on **11 Dec 2026**.
Read this first; it points to everything else. Numbers here are counts only. Say "test data", never "real cases".

## 1. Where things stand

- The work is finished through phase **P24 (presentation build)**. The repository is tagged `demo-safe-p24`. 363 automated tests pass.
- The demo runs on the Department's test data: 5,098 cases, 14 stations, 2 districts, January 2025 to October 2026.
- **No language model is used today. Scanned FIRs are not processed today.** Both are pilot work (roadmap slide 22). Do not claim otherwise.
- The repository has **no remote**. It exists only in the folder `ap-hackathon` on the presenting laptop. Hand over the whole folder, including the hidden `.git` folder.

## 2. What is not verified — do these tonight

| # | Not verified | What to do |
|---|---|---|
| 1 | The two PowerShell scripts have never been run on Windows. Their Python core passed 31 of 31 checks on Linux. | Run both (section 4) and read every line. |
| 2 | The deck and the handout were rendered with LibreOffice, not PowerPoint or Word. | Open slides 19 to 23 and the handout; check nothing overruns (slide 20's table is the tightest). |
| 3 | Page timings were measured in a virtual machine (slowest first render 1.1 s). | Time the script twice with a stopwatch on the presenting laptop. |
| 4 | No Telugu string has been read by a Telugu speaker. | Give `reports/telugu_proofreading_sheet.csv` (646 strings) to one; corrections can be applied after the presentation. |
| 5 | Nobody has clicked through the new store in a real browser. Testing was headless. | The warm-up in the rehearsal checklist does this. |

## 3. What to hand over

**In the repository folder (git):** code, tests, reports, the deck, the scripts and every document in section 8.

**Not in git — must be handed over separately, and kept confidential:**

| Item | Where on the laptop | Note |
|---|---|---|
| The Department's test data and Act / order PDFs | `Downloads\Datasets for u-FIR\` | Confidential. Never commit, never upload. Read in place. |
| The Department's blank forms | `Desktop\Datasets for u-FIR\formats\` | Needed for forms to be filled in place. Never commit. |
| The built stores | `ap-hackathon\data\testdata\` (about 2.3 GB) | Ignored by git. Includes the presentation store and the fallback store. Can be rebuilt (section 6), but copying is faster. |
| The demo cards | `data\testdata\DEMO2_CARD.md`, `DEMO_CARD.md` | Name the demo case. Do not hand out. |
| The rules index | `data\testdata\dept_rules.json` | Built from the Department's PDFs; not committed. |

**The lead presents from a different laptop.** The exact steps are in `SETUP_NEW_LAPTOP.md` (Word copy: `proposal/u-FIR_setup_new_laptop.docx`): copy three folders, install Python 3.12 and the packages, run the two scripts. Those steps have not been run on a Windows laptop yet.

## 4. Running the demo

In PowerShell, in the repository folder. Nothing to type or edit after these:

    powershell -ExecutionPolicy Bypass -File tools\run_demo.ps1
    powershell -ExecutionPolicy Bypass -File tools\check_demo.ps1

- `run_demo.ps1` resets the presentation store, starts the test-data dashboard (v2) on port 8501 and the synthetic dashboard (v1) on port 8502, and opens the first page.
- `check_demo.ps1` prints PASS or FAIL per line and does not change the store.
- After a reset the audit log is at entry **148,594**. The script's four logged actions are entries **148,595 to 148,598**.
- Follow `proposal/demo-script-v3.md`: 12:30 of presenting and 2:30 of questions.
- **Fallback** if the new store or the scripts fail: the old store with `proposal/demo-script-v2-p19.md` (commands are in the rehearsal checklist). Its entries are 148,579 to 148,583.

## 5. What the demo shows, and the numbers behind it

| Area | Measured on the test data |
|---|---|
| Reading the register | All 5,098 cases; 91 ways of writing a charge reduced to 35 section-level patterns; none unread. |
| Role scope | 0 leaks in 4,245 out-of-scope checks (plus 654 earlier). |
| Audit | Hash chain verified; 148,594 entries. |
| Masking | 878 place parts, 24 phone numbers, 66 vehicle numbers, names in 139 descriptions. A scan of the store finds none left. |
| Charging practice | 92.3% against 87.8% at section level on 2026 cases. Never lead with the older 81.4% vs 57.8%. |
| Manufacturing belts | The 8 mandals found from 2025 held 81.0% of 2026 manufacturing cases (87.0% of the wash). |
| Where next | Top 20 villages hold 14.2% of next month's cases; a plain count 13.7%. Never say the score beats a count. |
| Leads (no named accused) | 37.0% against 13.0% among people who could be found; 6.3% against 2.2% overall. |
| Pending arrests | 1,321 cases; 1,186 carry placeholder IDs only, so a person is named in 135. |
| Register checks | 60 quantity differences (24 "litres equal the bottle count"); 136 substance cases. Most fall before June 2025. |
| Department forms | FIR 23%, charge sheet 43%, vehicle confiscation 52%, destruction proposal 65% pre-filled; six more forms 23% to 62%. |
| Rules look-up | 21 of 152 rule citations resolve to a text supplied. |
| Ask u-FIR | 147 of 147 new questions recognised, 143 with content. Our own question set, not an independent test. |

**What failed, shown openly on the AI components page:**

- **Risk score:** the bar was fixed in advance and not met (AUC 0.632, range 0.530 to 0.719; 5 of 6 conditions failed). No score is shown. 22 months of data is too short.
- **Hotspot weighting:** no better than a plain count (12.9% against 12.1%).
- **Section suggestions:** precision 0.32, recall 0.57 against what officers charged. The offence-to-section map has not been checked by the legal cell.
- **Switched off:** the source-word flag (4 of 17 misread). Map-cell weighting and "recently risen" are shown only as plain counts or descriptions.

## 6. How the system is put together

- **Stack:** Python, SQLite, FastAPI, Streamlit. No internet is needed at run time.
- **Stores** (chosen with the `UFIR_STORE` variable): `demo2` is the presentation store; `demo` is the fallback; unset is the synthetic store.
- **Dashboards:** `src/ui/app_v2.py` (v2, test data) and `src/ui/app.py` (v1, used only for the synthetic segment).
- **One service layer** (`src/service.py`) applies role scope before any read; the API, the dashboards and Ask u-FIR all go through it.
- **Review lists and patterns** come from a derived file beside the store, built by `python -m src.insights.build`.
- **Feature switches:** `src/insights/registry.py`. `run_demo.ps1` switches off the arrest intimation and the letter of advice for the run.
- **Rebuilding the presentation store** (about 3 minutes): `python -m src.register.demo2 build --xlsx "<folder>\TESTDATA.xlsx"`. Other commands: `status`, `reset`, `scan`.

## 7. Rules that were followed throughout — keep them

- Test data is confidential: read in place, never committed, never uploaded. Reports hold counts only: no names, addresses, phone or vehicle numbers.
- Never touch `ufir_demo.db`, `ufir_demo_frozen.db`, `data/ufir.db`, `data/statutes/index.json`, `SUBMIT/` or the original proposal deck.
- Lists and flags are "for review", never conclusions. Differences between stations are "for legal-cell review", never errors. Sections on forms are what the officer charged.
- Settings are fixed on 2025 cases and tested once on 2026 cases. Designs are committed before results. Misses are reported plainly.
- Wording: "test data", "synthetic data", "across the 14 stations in the test data" (never "statewide").

## 8. What to read, in this order

| Document | Why |
|---|---|
| `proposal/demo-script-v3.md` | What to click and say, with timings and entry numbers. |
| `proposal/rehearsal-checklist.md` (top section) | Tonight's checklist and the fallback. |
| `proposal/qa-sheet.md` | Honest answers to 32 likely questions. Most needed: 5, 10, 13, 23, 24, 28 to 31. |
| `proposal/u-FIR_CittaAI_Presentation_11Dec.pptx` | 25 slides. Show 1, 3, 19, then the demo, then 20, 21, 22, 16. Speaker notes carry the order and clock times. |
| `proposal/u-FIR_results_at_a_glance.pdf` | One-page handout for the jury. |
| `reports/testdata/DATA_ISSUES_for_Department.md` | Our 8 requests to the Department, most important first, and the 26 findings behind them. |
| `PROGRESS.md` | One row per phase, P1 to P24. |
| `reports/testdata/P18_…` to `P22_…` and `P21_risk_study.md` | The detailed results. Designs are in `reports/testdata/designs/`. |
| `README.md` | Commands for every part of the system. |

## 9. Our eight requests to the Department

1. The meaning of accused IDs 4, 7 and 23 (they fill 1,920 cases).
2. The five-year history named in the brief (the test data covers 22 months).
3. FIR texts and case diaries, Telugu and scanned included.
4. The four missing rule texts: IMFL permit rules 2005, toddy licence rules 2007, in-house licence rules 2005, Gur Order 1968.
5. GPS captured at the scene (45% of cases share a coordinate).
6. Confirmation of the June 2025 change in how sections are written.
7. A station-to-circle list.
8. The "No." column total (rows sum to 2,369.07; the total row says 2,366).

## 10. Open after the presentation

- Apply the Telugu corrections when the marked sheet comes back.
- The on-laptop language model (P23) was skipped; it stays on the roadmap as pilot work.
- A screen redesign specification (P17 phase 2) was deferred until after the presentation.
- The repository has no remote: decide where it should live.
