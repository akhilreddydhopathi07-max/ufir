# UI v3 — "New FIR" flow (switch `new_fir`)

Tag `ui-v3-newfir`, on top of `ui-v3-pre-newfir` (7c27774). Off by default; `tools\run_v3.ps1 -NewFir` turns it on. v1, v2, the demo scripts and `tools/run_demo.ps1` are unchanged.

## What was built
- **Case work → New FIR**, five steps: Upload · Facts · Already known? · Station and officer · Register and life cycle. **Registered through u-FIR**: the list and each case's timeline. The badge "Sample FIR: invented for the demo" is on every screen of the flow.
- `src/intake/` — the service, with its own store `data/intake/ufir_intake.db` (git-ignored) and its own chained audit log. `python -m src.intake reset | status`.
- `/intake/*` endpoints (404 while the switch is off). The file arrives as the raw request body with its name in a header; no new dependency.
- `demo/new_fir/` — the invented sample in English and Telugu, the answer key, a scanned-looking image, and `FOUND_VS_EXPECTED.md`.
- `proposal/demo-step-new-fir.md` — the 90-second click path and the honest answers.

## How each step works
1. **Upload**: .txt, .docx (python-docx), text PDF (pdfplumber). Images and scanned PDFs only when pytesseract and a working Tesseract are found at run time; otherwise "Scanned pages: pilot work". The original file is not kept. The text read from it is saved in the New FIR store on this laptop so the case page can show it, and is wiped by reset. (Changed in round d; before that the text was not kept either.)
2. **Facts**: the existing rule extractor, run live, unchanged. Text with highlights; a table of fact, value, where read, confidence. Correct or remove a fact; nothing is saved.
3. **Already known?**: the resolver's own `normalise_name`, `features`, `cannot_link` and `score`, against cases entered here (within the officer's stations) and the synthetic case set (read-only). Strength, reasons in words, source label; same person / different / not sure. Vehicles and phones by exact number in the synthetic set.
4. **Station and officer**: counts of the selected store's own offence places by station (read-only); the count is shown; a station outside the officer's limits is flagged "transfer on point of jurisdiction"; the officer is one of that station's officer accounts; who assigned and when is recorded.
5. **Register and life cycle**: a provisional number; seven stages; who and when; the next pending stage marked; only the next stage can be marked, by an officer.

## Not built
- **The FIR form is not pre-filled from the accepted facts.** The form builder reads the register store; joining it to the intake store was more than a little work.
- A person the extractor missed cannot be added by hand in step 2 (values can be corrected and wrong facts removed).
- The life cycle has no dates due, reminders or undo.

## Checks
- **Tests:** 376 passed, 4 skipped (372 + 4 new in `tests/test_new_fir.py`): the switch off hides every endpoint and creates no store; viewing writes nothing; extraction, a decision, an assignment, registration and a stage change write exactly one entry each, with no file name or FIR text in the log; an officer of another station gets the refusal, an empty list, cannot change the case and gets no "entered in u-FIR" candidate from it; .docx, refused file types and the reset.
- **Browser, Linux, invented data** (`tools/ui_v3_newfir_check.py`): 38 of 38. The English sample start to finish; a second invented FIR as .docx and .txt (station suggested with its count; the transfer flag as another station's officer); a text PDF; the Telugu sample on the Telugu screen; the scan through OCR; another station's officer refused; 0 external requests; 0 console errors; the selected store's audit log did not move; the intake chain verifies.
- **Presentation store, through the API, read-only for that store** (intake store in a temporary file): the sample as SI Korukonda gives A-1 a strong candidate (1.80, 5 cases) and A-2 none; Gadarada → Korukonda, 32 cases, no transfer; assign, register (P-KRK-2026-0001) and one stage: entries 1 to 4 in the intake log.
- **Stores after all work:** presentation 424,386,560 bytes, 2026-12-11 02:58:59, head 148,594; fallback 2026-12-10 12:22:14, head 148,579; `data/ufir.db` file time unchanged. `data/intake/` does not exist in the repository folder: every run used a temporary intake store.
- Found against expected, and the OCR figures (Linux only): `demo/new_fir/FOUND_VS_EXPECTED.md`.
- Screenshots: 23 in `newfir/` (1366 and 1920 px, English and Telugu, one dark set), invented data only.

## Not verified
- Nothing was run on Windows. `run_v3.ps1 -NewFir` has not been run. The file picker, the upload and python-docx / pdfplumber on Windows were not tried.
- The flow was not opened in a browser on the presentation store; there it was driven through the API.
- OCR on Windows: not tried. Telugu OCR and handwriting: not tried anywhere.
- The 135 new Telugu strings are not proofread. axe was not run on the three new pages.
- Two users registering at the same moment could get the same provisional number (single-user demo assumption).

## Fix round b (tag `ui-v3-newfir-b`)
1. Step 3 shows "Strong / Likely / Weak match" and the reasons, no number. The scale is under "How to read this".
2. Every time on these screens is India time (IST). The audit log itself still stores UTC.
3. From a scan: "Read by OCR: check numbers against the page" above the facts, and "check this one" on every Cr. No., date, seizure, vehicle, phone, section and on a person with an age.
4. Step 2 has "Add a fact" (accused, mediator / witness, place of offence, section, seizure, vehicle, phone, Cr. No., date). An added accused is looked up in step 3. Corrections, removals and additions are counted in the registration entry (`corrected`, `removed`, `added`); like corrections, they write no entry of their own, because no case exists before registration.
5. Step 4 with no earlier case at the place: "No earlier case at this place in the selected data, so no station is suggested. Your own station is offered."
6. Sections: in this flow only, a "Sections" line on which the extractor read nothing is read by the register's section reader. Small and contained (`register_sections` in `src/intake/service.py`); neither reader was changed. First-draft result is in `demo/new_fir/FOUND_VS_EXPECTED.md`: the sections are now found; the place and the seizure item are not.
7. `run_v3.ps1 -NewFir` prints the New FIR store's case count and the reset command on start (not run on Windows).

Checks after round b: 377 tests passed, 4 skipped (one new); browser 44 of 44 on invented data, Linux; screenshots 25. The cloud machine's Tesseract read the scan's Cr. No. correctly this time; the laptop's Linux shell (4.1.1) reads it as 5512. Stores unchanged.


## Fix round c (tag `ui-v3-newfir-c`)
- **Cases page**: with the switch on and at least one case in scope, a block "Registered through u-FIR (N)" sits above the register list: provisional number, date (IST), station, offence, the badge "entered in u-FIR". A row opens the life-cycle page. It reads `/intake/cases`, so the scope is the same as the "Registered through u-FIR" page. The block follows the page's station, district and text filters; it is never part of the register list, its count line or the Home tiles.
- **Header search**: an exact provisional number (any letter case) within the officer's stations opens its life-cycle page; anything else searches the register as before.
- "Offence" in the block is the seizure item as the extractor names it (for example "ID arrack"), not a register offence type.
- `demo/new_fir/sample_fir_2_en.txt` (supplied) is committed. In the browser run both its accused were read and A-1 got a strong candidate; it has no answer key.
- Checks: 378 tests passed, 4 skipped (one new: the block's list is scoped, and registering changes no register list, total or overview figure); browser 53 of 53 on invented data, Linux (block, register count unchanged, Home tile unchanged, row opens the case, search by provisional number, another station sees nothing, switch off shows nothing and makes no intake request); 26 screenshots. Stores unchanged. Not run on Windows.

## Round d (tag `ui-v3-newfir-d`): a registered case opens as a full case page
- **Store** (`src/intake` only): two new tables, `intake_draft_docs` and `intake_case_docs`; old rows are not rewritten and a store from before round d still opens. At extraction the server saves the text it read and the reader's fact list with the draft; at registration it builds the case's facts from ITS copy plus the officer's edits (corrected: value as read kept; added; removed: left out, counted) and moves the text to the case. Drafts older than 24 hours are deleted with their text whenever a new extract runs. `reset` wipes everything including the text. The original file's bytes are never kept. A `text` key from the browser is refused.
- **API**: one read-only endpoint, `GET /intake/cases/{id}/page`. 404 while the switch is off, the 403 stub outside the caller's stations, no audit entry, never creates the store file. It does not go through `/cases`, `/documents` or `/legal`.
- **Page** `/registered/:caseId?tab=`: top card and six tabs, drawn with the parts lifted out of `Case.tsx` into `web/src/pages/CaseParts.tsx` (text with marks, facts table, summary and timeline, statute dialog, tab bar). The register case page uses the same parts and renders as before.
  - Facts: saved text with marks, table with Source (read from the FIR / corrected by officer / added by officer) and the reader's confidence or "—".
  - Summary: sentences written in `src/intake` with fixed templates (see below), each with its fact ids; timeline of the FIR's dates only.
  - Sections: only the sections the FIR cites, each with its verified-index entries; a citation with two readings in the index shows both.
  - Persons: accused first, with the match decisions as the officer saw them then (kept with each decision; the match is not run again).
  - Department forms: the note only. Life cycle: as before.
- **Summary route**: the second one. The existing summariser was not used, because without editing it it would state things that are in no fact of an uploaded FIR ("Sub-Inspector of Excise", "on credible information", "No chargesheet is on record") and takes the station from the jurisdiction file by case id.
- **Wording**: "The original file is not kept. The text read from it is saved in the New FIR store on this laptop so the case page can show it, and is wiped by reset."
- **Checks**: 383 tests passed, 4 skipped (378 + 5 new). Browser 78 of 78 on invented data, Linux. Stage-2 comparison on the presentation store, read-only: 223 of 223 lines match (220 at stage 2; one more line per user today), store unchanged. Stage-2 browser script on the register case page: 21 of 21. 22 new screenshots `d_*`.
- **Differs from the brief**: after registering, the flow lands on the Life cycle tab (as it did before); opening a case from a list lands on Facts. The header and footer of every page still carry the selected store's label; the page itself no longer shows "Register up to …". What the officer was shown is sent by the browser with each decision (only the listed display keys are kept). A case registered before round d cannot be shown in a browser test here; a unit test builds such a store and reads its page.


## Round e (tag `ui-v3-newfir-e`): wording and display fixes
- **E1** Footer on `/new-fir` ("What you upload here is entered through u-FIR on this laptop. It is not part of the Department test data.") and on `/registered` and `/registered/<id>` ("Entered through u-FIR on this laptop. Not part of the Department test data."), English and Telugu. Every other page keeps the store's footer; the header chip is unchanged.
- **E2** Persons tab: two non-accused entries with the same name as read share one card with both roles ("Complainant, Officer"). Accused are never merged. Display only: the page's person list is merged when it is built; the stored facts are still two facts.
- **E3** "1 fact removed…" / "N facts removed…"; "accused in 1 case" / "in 5 cases" on the Persons tab and on step 3 of the flow (and the vehicle / phone line there); the tag reads "1 fact". The tag is drawn by the part shared with the register case page, so it reads "1 fact" there too.
- **E4** The decision is left-aligned with its who-and-when line.
- Checks: 383 tests passed, 4 skipped; browser 82 of 82 on invented data, Linux; stage-2 comparison on the presentation store, read-only, 223 of 223; stage-2 browser script on the register case page 21 of 21. Screenshots `e_01`–`e_06` (Facts, Summary, Persons; English and Telugu).
- The 223 against 220: the comparison has one line that is printed only when v2 shows the "cases like this one" block for a case. Today it is printed for all four cases of each user; at stage 2 it was printed for three. No stage-2 log was kept, so which case lacked it then is not on record.
