# UI v3, stage 1: scaffold, login, shell and Home

Date: 2026-12-11. Branch `ui-v3`, created from `main` (two document-only commits after tag `demo-safe-p24`). v1, v2, `tools/run_demo.ps1`, `tools/check_demo.ps1` and the demo scripts are unchanged.

## Start it (PowerShell, in the repository folder)

    $env:UFIR_STORE = "demo2"; python -m uvicorn src.api.main:app --port 8000

Then open `http://localhost:8000/app/`. Node is not needed: the build in `web/dist` is committed. Deep links: `http://localhost:8000/app/?user=hq`, `?user=si_krk`, `&lang=te`.

On the invented register of the unit tests (no Department data): `python tools/ui_v3_test_server.py`, then `http://127.0.0.1:8010/app/`.

## What was built

| Part | Where |
|---|---|
| Single-page app (React, Vite, TypeScript), all dependencies bundled, system fonts only | `web/` (source in `web/src`, build in `web/dist`) |
| The build served under `/app`, deep links included | end of `src/api/main.py` |
| `GET /session/demo-users`: user id, title, role, jurisdiction, and the store's kind and label | `src/api/main.py` |
| `GET /overview` and `GET /register/summary`: same three headers, same service functions, read-only | `src/api/main.py` |
| Tests for the three endpoints and the served build (5) | `tests/test_ui_v3_api.py` |
| String export: 738 existing strings to JSON; 63 new strings, both languages | `tools/export_i18n.py`, `web/src/strings/`, `reports/ui/v3/new_telugu_strings.csv` |
| Login: brand panel with the store badge; quick login as Commissioner (HQ); demo accounts for the district officer and the Sub-Inspector with a station picker; language and theme | `web/src/Login.tsx` |
| Shell: header (search, store badge, language, theme, profile with sign out), pinned sidebar with five groups (hidden by role and by feature switch), footer line | `web/src/Shell.tsx`, `web/src/nav.ts` |
| Home: five tiles, district chips and station select (HQ), station select (district officer), none (SI); by month and by offence type; four "needs review" cards; the long caveats under "How to read this" | `web/src/pages/Home.tsx` |
| Checks: figures against v2's service calls; screenshots and the request log | `tools/ui_v3_compare.py`, `tools/ui_v3_screenshots.py` |

Sidebar items for stages 2 to 5 open a one-line notice naming the stage. Clicking a tile switches both charts to that measure (Home has no list for a tile to filter).

## Checks

| Check | Result |
|---|---|
| Existing suite (363 tests) | 359 passed, 4 skipped (the in-place form tests: the Department's blank forms are not in the test shell, as in P17) |
| New tests | 5 passed |
| Figures, v3 (API) against v2 (service), presentation store, counts only | 72 of 72 match: HQ (all, one district, one station), district officer (all, one station), SI Korukonda |
| SI asking for another station | HTTP 403 with the stub keys only |
| Store after the checks | file size and modified time unchanged; audit head unchanged |
| External requests, 28 page loads and the click-through | 0 of 348 |
| Page or console errors | 0 |
| Screenshots at 1920 and 1366 px, English and Telugu, invented register | 28 in `reports/ui/v3/stage1/` |

Figures on the presentation store (v3 = v2): HQ 5,098 cases; East Godavari 2,983; Korukonda 710 cases, 207 pending arrests (a person named in 23), 3 quantity differences.

## Not verified

- Nothing was run on Windows or in Edge. The screenshots are from headless Chrome on Linux with Noto Sans Telugu and the container's default Latin font, not Segoe UI or Nirmala UI.
- The screenshots show the invented register. The presentation store was checked through the API only (figures), not in a browser.
- The 63 new Telugu strings are not proofread.
- Keyboard use and contrast were not audited with a tool.
- The search box sends the text to the Cases page, which is built in stage 2.
