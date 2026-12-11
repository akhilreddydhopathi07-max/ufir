# UI v3 — summary of the five stages

Branch `ui-v3` (not merged, not tagged). A React + Vite + TypeScript single-page app in `web/`, served by the existing FastAPI app under `/app`. v1 and v2 are unchanged. Start: `tools\run_v3.ps1` (not yet run on Windows).

## Screens built

| Stage | Screens |
|---|---|
| 1 | Sign-in (demo users), the shell (header, collapsible sidebar, scope chip, language and theme switches), Home |
| 2 | Cases list; the case page with five tabs (facts, summary, sections, persons, Department forms) and the form preview / generate dialog |
| 3 | Eight review lists (pending arrests, no named accused, repeat accused, quantity, substance, shared coordinates, charging practice, register health); eight pattern pages (hotspots, where next, manufacturing belts, movement, co-accused groups, brand and hazard words, detecting units, spike alerts); the export panel |
| 4 | Department forms (I.D. liquor destruction proposal), station scorecard, monthly report, weekly digest, Ask u-FIR |
| 5 | AI components, audit log with "Verify chain"; the page for an unknown address; the Telugu pass; keyboard and accessibility fixes |

28 screens in all (27 plus the unknown-address page), in English and Telugu, light and dark.

## Endpoints added (all read-only, each over an existing scoped function, each tested)

| Stage | Endpoint |
|---|---|
| 1 | `GET /session/demo-users`, `GET /overview`, `GET /register/summary`; the app at `/app` |
| 2 | `GET /case-list` |
| 3 | `GET /stations`, `GET /hotspots/ranked`, `GET /case-refs`, `GET /cases/{id}/description`, `GET /review/notes`, `GET /export-lists` |
| 4 | `GET /ask/examples` |
| 5 | none; `GET /audit` now also accepts `event_type=query` (v2's "Questions" filter) |

## Tests

| Stage | Full suite | UI v3 tests (`tests/test_ui_v3_api.py`) |
|---|---|---|
| 1 | 364 passed, 4 skipped | 5 |
| 2 | 367 passed, 4 skipped | 8 |
| 3 | 369 passed, 4 skipped | 10 |
| 4 | 371 passed, 4 skipped | 12 |
| 5 | **372 passed, 4 skipped** | **13** |

The 4 skipped tests need the Department's blank forms, which are not in the test shell. The UI v3 tests cover: each endpoint equals the service for each role; an SI gets only the refusal for another station's case, scorecard, monthly report, digest, destruction proposal, export and description; viewing, filtering, previewing and verifying write nothing; a form, a report, an export and a question write exactly one audit entry each; an SI's audit list holds nothing scoped outside the station.

## Figures compared with v2 on the presentation store (read-only, counts only)

| Stage | What | Result |
|---|---|---|
| 1 | Home figures: HQ, district officer, SI Korukonda | 72 of 72 match |
| 2 | Cases list and case page | 220 of 220 match |
| 3 | Every tile and default table count on the 16 review and pattern pages | 198 of 198 match; 0 of 600 other-station case refs returned to an SI |
| 4 | Every scorecard figure (14 stations), monthly preview for Oct 2026, digest, destruction summary | all match (HQ, East Godavari officer, SI Korukonda) |
| 4 | Demo figures: digest 25–31 Oct 2026 = 1, 4, 1, 31; Korukonda Oct 2026 proposal = 19 cases, 245 litres, 83 of 126 fields | match |
| 4 | Ask, on a copy of the store: 132 and 114; the section 8 passage; the red box | same as v2 |
| 5 | AI components: every text, 21 components, 16 shown / 1 plain count / 2 did not pass / 1 off / 1 study only, 5 not shown | match |
| 5 | Audit log: entries visible and the newest ten rows — HQ 148,594, East Godavari officer 87,249, SI Korukonda 20,709 — and per filter | match |
| 5 | Verify chain: intact, 148,594 entries, hash start `2ecd5bee21ebd94a` | match |

## Browser checks (invented register only)

- Stage 5 final pass: 316 page views (every page × HQ, district officer, SI × English, Telugu × light, dark, at 1366 px). Every page renders; 0 external requests of 3,479; 0 page or console errors; no audit entry written.
- axe-core on all 316 page views: 0 violations (the first runs found six kinds, among them a scrollable table the keyboard could not reach; all fixed). No colour-contrast failure in light or dark.
- Telugu at 1366 px: no clipped label in tiles, chips, table headers, buttons or the sidebar, and no sideways page scroll (automatic check); 27 Telugu screenshots in `stage5/telugu/`.
- Keyboard: Tab reaches the controls with a visible focus ring; dialogs keep focus inside and close on Escape.
- Screenshots: `stage1/` … `stage5/`, at 1920 and 1366 px, English and Telugu, one dark set per stage.

## Presentation store

After all five stages: `data/testdata/ufir_demo2.db` is 424,386,560 bytes, file time 2026-12-11 02:58:59, audit head 148,594 — unchanged since the reset before stage 3. No question, form, report or export was ever made on it or on the fallback store.

## Not verified (consolidated)

1. **Windows.** Nothing was run on Windows, in Edge or in Chrome on the presenting laptop. `tools\run_v3.ps1` has not been run. All browser checks used headless Chrome on Linux with Noto Sans Telugu, not Segoe UI or Nirmala UI.
2. **The presentation store in a browser.** Its figures were compared through the API only. Every screenshot and every screen-against-API check is on the invented register.
3. **Generated files.** No .docx, .zip, .csv or .xlsx was opened in Word or Excel; the tests check they are valid files with the right audit entry. "Filled in place" was not seen in v3: the invented register has no Department blank forms, so forms there come out as "rebuilt".
4. **Telugu.** 253 new strings are not proofread (`new_telugu_strings.csv`, with a "corrected" column). Text that comes from the register, the server's answers and the Ask suggestion questions stays in the language it is stored in.
5. **Accessibility.** Checked with axe-core and keyboard scripts only. No screen reader was used. axe cannot judge everything (for example text over drawings), so "0 violations" is not a full audit.
6. **The proposed demo script** (`proposal/demo-script-v4-proposed.md`) has not been rehearsed; its click paths were not walked on the presentation store.
7. **Not in the screenshots:** the movement drawing (the invented register has nothing to draw), the vehicle form card, a person's other-case links, a second passage from the Department-supplied rules file (confidential, not copied to the screenshot machine).
8. **Loading states** were read in the code and seen in passing, not captured or timed; a slow laptop was not simulated. The audit log endpoint reads the whole log for each page of 50; on the presentation store (148,594 entries) this was not timed in a browser.
9. **Known small things:** the leads table inside the detail panel scrolls sideways at 1366 px; date pickers show the browser's own date format (the period is written out beside them); "8 belt mandals from 2025" is not on the v2 or v3 screen.
