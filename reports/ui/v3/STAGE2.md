# UI v3, stage 2: case list and case page (with four fixes to stage 1)

Date: 2026-12-11. Branch `ui-v3`. v1, v2, `tools/run_demo.ps1`, `tools/check_demo.ps1` and the demo scripts are unchanged.

## Start it (PowerShell, in the repository folder)

    $env:UFIR_STORE = "demo2"; python -m uvicorn src.api.main:app --port 8000

Open `http://localhost:8000/app/`. A case: `http://localhost:8000/app/cases/<case id>`; the v2 style `http://localhost:8000/app/?user=si_krk&case=<case id>&tab=legal` opens the same page.
**Do not press Generate on the presentation store unless you mean to add an audit entry.** To try generation, use the invented register: `python tools/ui_v3_test_server.py`, then `http://127.0.0.1:8010/app/`.

## Fixes to stage 1

| Fix | What changed |
|---|---|
| Sidebar | The panel fills the window height, the list scrolls inside it with a thin scrollbar and fades where it scrolls under the edge, "Unpin sidebar" stays at the bottom, and the open page's item is scrolled into view. With 25 items at 44 px the list cannot all fit in 1080 px, so it scrolls. |
| Profile button | Short role on the first line, jurisdiction on the second; the full title on hover and in the menu. |
| Cases by month | The month and the count show above a bar on hover or keyboard focus; the axis labels as many months as fit (about one per 96 px). |
| Git | `apiic_dpr_evaluation/` is in `.git/info/exclude`. Files are staged by path only. |

## What was built

| Part | Where |
|---|---|
| `GET /case-list`: every case in scope, newest first (the call v2's list makes), with the register's offence type from the review lists' case reference | `src/api/main.py` |
| `X-Layout` and `X-Forms` response headers on generated documents, so the screen can say what v2 says after generating | `_file` in `src/api/main.py` |
| Case list: role filters, search, year, offence type; count line; pages of 100; filters kept in the address | `web/src/pages/Cases.tsx` |
| Case page: back link, summary card, five tabs | `web/src/pages/Case.tsx` |
| Department forms tab: a card per form, preview dialog, generate and download, case file, document checklist | `web/src/pages/CaseForms.tsx` |
| Shared parts: scoped read, restricted box, offence chip, role filters, dialog, pager, one table style | `web/src/ui.tsx`, `web/src/theme.css` |
| Tests (3 new, 8 in the file) | `tests/test_ui_v3_api.py` |
| Figures against v2 | `tools/ui_v3_compare2.py` |
| Screenshots and browser checks | `tools/ui_v3_screenshots.py` |

Choices to know about:

- The summary card's accused count, seizure and vehicles come from the case's stored facts (the same facts the Facts tab lists); "Charged in the register" is the register's text.
- The facts table shows v2's values. A true or false value is written "Yes" or "No" (v2 printed "True" or "False").
- Section labels: "Main section", "Conditional", "Procedure"; "Penalty", "Prohibition", "Confiscation". The same suggestions, order and switch as v2.
- The "cases like this one" block appears under the same four conditions as v2: the feature is on, the lists are built, the model passed its bar, and there is a line.
- Persons: every other case in scope is a link (v2 showed the first 12).
- Further forms are cards with an accused picker, instead of v2's two select boxes. The same forms and the same accused entries are offered.
- The case ID under the Cr. No. is muted but 16 px, to keep the 16 px rule.
- Wording is v2's, word for word: "to be filled by officer", "not pre-filled: sensitive", "not pre-filled: officer to write", the forms note and the officer-decides line.

## Checks

| Check | Result |
|---|---|
| Existing suite (363 tests) | 359 passed, 4 skipped (the in-place form tests need the Department's blank forms, which are not in the test shell) |
| UI v3 tests | 8 passed |
| Test: viewing writes nothing | the list, the case, every tab's read and every preview: audit head unchanged |
| Test: generating | one form: head + 1; one case file: head + 1 for the batch |
| Test: an SI and another station's case | 403 with the stub keys only on 11 addresses, generate included; no case content in any response |
| Figures against v2, presentation store, read-only | 220 of 220 match (HQ 76, district officer 74, SI Korukonda 70) |
| Presentation store after the checks | file size and modified time unchanged (10 Dec 18:25:46); audit head still 148,600. The fallback store was not opened |
| Browser, invented register | 21 of 21 checks pass |
| External requests | 0 of 724 |
| Page or console errors | 0 |
| Screenshots, invented register | 62 in `reports/ui/v3/stage2/`: 1920 and 1366 px, English and Telugu, and one dark set |

List counts on the presentation store (v3 = v2): HQ 5,098 (2025: 3,112; 2026: 1,986); East Godavari 2,983; Korukonda 710 (2025: 437; 2026: 273).
Case pages compared: the newest, a middle and the oldest case for each user, and the demo case from the demo card for each user (all three may see it). Its number is not written here.

## Not verified

- Nothing was run on Windows or in Edge. Screenshots are from headless Chrome on Linux with Noto Sans Telugu and the container's default Latin font.
- No case page of the presentation store was opened in a browser; its figures were compared through the API. Screen against API was checked on the invented register.
- Generate was pressed only on the invented register, where forms come out as "rebuilt" (the Department's blank forms are not there). "Filled in place" was not seen in v3.
- The downloaded .docx and .zip were not opened in Word; the tests check that they are valid zip containers.
- The vehicle form card, a person's other-case links and the restricted box inside the Persons tab are not in the screenshots: the case used for them has no seized vehicle and one accused with no other case.
- 118 new Telugu strings in total are not proofread (`new_telugu_strings.csv`).
- Keyboard use and contrast were not audited with a tool.
