# P17 — v1 speed fixes (P17a) and UI v2 for the demo's test-data screens

Date: 2026-12-10. Fallback: v1 (`streamlit run src/ui/app.py`) is unchanged apart from the three P17a speed fixes; tag `demo-safe-p16` is the state before P17.

## P17a — what changed in v1

| Fix | Where | Effect |
|---|---|---|
| The store is selected once per process | `select_store` in `src/service.py` (+ `tests/test_p17a.py`) | The cached name index is no longer cleared on every click |
| The offline map image is cached | `src/ui/register_pages.py` | The map is drawn once per set of hotspots, then served as the same PNG |
| The audit-log read is cached | `src/ui/app.py` | Keyed on user, store file time and the two filters; any new entry changes the file time |

On a fresh demo store the scripted actions are still entries 148,579 to 148,583.

## UI v2 — what was built

New files only: `src/ui/app_v2.py`, `src/ui/v2/{core,pages}.py`; new strings in `src/ui/i18n.py` (`V2`, 153 strings, all with Telugu); new rules in `src/ui/style.py` (`CSS_V2`, used only by v2). The service layer is used as it is.

- **Navigation:** six links along the top — Overview, Hotspots, Cases, Ask u-FIR, Forms, Audit log — as a flat list, because named groups fold into drop-down menus in the top bar. Falls back to the sidebar where top navigation is missing; on a phone Streamlit moves the links into its slide-out menu.
- **Top bar:** product, store badge, officer and jurisdiction, current language; sign-in and language switch under it. The v1 deep links (`?user=`, `?lang=`, `?page=`, `?case=`, `?tab=`, `?ask=`) open the same screens.
- **Overview (HQ, district, SI):** KPI cards with monthly trend lines (5 → 3 → 2 columns), district and station filters for HQ, sections for ranked hotspots, cases and seizures, section consistency, repeat accused, and the destruction proposal for an SI. Only the chosen section is built.
- **Map:** Altair, drawn in the browser from the data: no tiles, no CDN. Point size = cases; colour and shape = offence type; rank numbers; station labels; hover; click. There is no district outline (no boundary file is in the repository).
- **Drill-down:** all stations → district → station → hotspot → its cases → case, with a breadcrumb trail and a back button. For HQ and district officers the levels are filters on what that user may already see.
- **Cases:** a searchable list; a click opens the case. Facts with their sources and the stored register row, summary, charged sections beside u-FIR's charging suggestions (with the procedural switch and the statute text in a dialog), persons with their other cases, Department forms.
- **Forms:** preview in a dialog with every field, its value or blank, and its source (also on hover); generate; download; a toast with the audit entry.
- **Ask u-FIR:** chat screen with suggestion chips, answers as tables, the red restricted box, the audit entry under each answer, the role scope beside the title. No typing or streaming effect.
- **Audit log:** filters and the chain check in a fragment, with a toast.
- **Motion and accessibility:** one 150 ms fade on cards and results, hover and visible focus states, spinners on reads, all motion off under `prefers-reduced-motion`; meaning is never carried by colour alone.

## Not in v2

- Person, Networks, Review queue, Search and the synthetic store: v1 only (as agreed).
- Recording an officer's decision on a suggestion or a flag: v1 only.
- Chart click-to-filter other than the map; a district outline on the map.
- Text inside the clickable grids (hotspots, cases, stations) follows Streamlit's grid font, which is smaller than 16 px. Every other text is 16 px or more.
- After a question or a form is logged, the next screen that needs the name index still takes about 1 s more, in v1 and v2 alike: the service keys that index on the store file's time. Fixing it needs a service change.

## Timings

Server time for one full page run in a fresh session (Streamlit AppTest, demo store, the laptop's Linux VM, Streamlit 1.65). Seconds; first visit / later visits. A fresh session is the worst case; it is not what a click inside an open page costs.

| Screen | v1 before | v1 after P17a | v2 |
|---|---|---|---|
| HQ overview | 2.52 / 0.73 | 6.32 / 0.49–0.60 | 2.88 / 0.55–0.58 |
| SI overview | 1.06 / 0.63 | 0.67 / 0.44–0.50 | 0.58 / 0.56–0.62 |
| HQ hotspots | 0.70 / 0.70 | 0.80 / 0.48–0.55 | 0.58 / 0.64–0.69 |
| SI hotspots | 0.59 / 0.58 | 0.63 / 0.38–0.44 | 0.58 / 0.56–0.62 |
| SI case | 0.93 / 0.86 | 0.50 / 0.42–0.43 | 0.62 / 0.46–0.53 |
| SI case, sections | 0.85 / 0.86 | 0.49 / 0.42–0.45 | 0.50 / 0.43–0.45 |
| SI case, forms | 0.85 / 0.90 | 0.50 / 0.41–0.46 | 0.52 / 0.49–0.51 |
| HQ audit log | 1.23 / 1.15 | 1.35 / 0.38–0.41 | 1.78 / 0.47–0.51 |
| Ask page | 0.40 / 0.34 | 0.40 / 0.37–0.43 | 0.59 / 0.42–0.50 |
| Person (v1 only) | 1.04 / 1.09 | 0.68 / 0.62–0.71 | — |
| Networks (v1 only) | 0.92 / 0.90 | 0.55 / 0.49 | — |
| HQ case list (v2 only) | — | — | 1.79 / 0.51–0.54 |
| Ask: first / second / third scripted question | 0.44 / 0.84 / — | 0.40 / 0.93 / 0.92 | 0.49 / 1.24 / 1.35 |

Reading it honestly: P17a roughly halves v1's case, person, networks and audit pages. A full v2 page run costs about the same as v1 after P17a, not less. The very first page after start-up varied between 2.5 and 6.3 s from run to run (the 424 MB store is read cold).

What v2 changes is what a click costs once a page is open: sections, filters, the procedural switch, forms and the audit filters re-run only their own part. Measured in a real browser (Chromium, Streamlit 1.68, the cloud container, a small synthetic register, one run each — indicative only):

| Interaction | v1 after P17a | v2 |
|---|---|---|
| Move to the case screen | 0.45 s | 0.16 s |
| Move to Ask u-FIR | 0.19 s | 0.26 s |
| Show procedural sections | 0.54 s | 0.23 s |
| Switch to Telugu | 0.84 s | 0.12 s |
| Change section on the overview | (tab, instant) | 0.29 s |
| Change section on a case | (tab, instant) | 0.15 s |

## Checks

| Check | Result |
|---|---|
| Full suite, Streamlit 1.65 (laptop VM) | 265 passed (259 + 1 for P17a + 5 for v2) |
| v2 and UI tests, Streamlit 1.68 (cloud container, Python 3.13) | 74 passed, 4 skipped (the in-place form tests: the Department's forms are not there); no Streamlit deprecation warning |
| Streamlit 1.68 in the laptop VM | Could not be installed: the VM has Python 3.10 and 1.68 needs 3.11 or later |
| v2 on a fresh copy of the frozen demo store | head 148,578; page views and previews write nothing; questions 148,579–148,581; destruction proposal 148,582; FIR 148,583; both forms "filled in place"; chain verifies |
| v2 in a real browser (Chromium, 1.68, synthetic register) | overview → hotspot → its cases → case → forms dialog → generate → toast; statute dialog; Ask chip; audit verify; Telugu switch: no error |
| External requests from v2 | 0 over 36 page loads and the click-through |
| Screens at 1920, 1024 and 390 px, English and Telugu | 36 screenshots in `reports/ui/p17/` (rows are synthetic, made for the unit tests; none is Department data) |

## Not checked

- v2 on the presenting laptop (Windows, Streamlit 1.68, Edge or Chrome) and on the real demo store in a browser: only page runs without a browser were possible there.
- `tools/p17_screenshots_v2.ps1` has not been run (no Edge in either test environment).
- Telugu at the new sizes was seen with Noto Sans Telugu, not Nirmala UI. The new Telugu strings are not proofread.
- Keyboard-only use and contrast were not audited with a tool.
