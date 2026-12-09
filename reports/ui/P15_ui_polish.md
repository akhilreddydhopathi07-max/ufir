# P15 — UI visual polish

Date: 2026-12-09. Scope: the visual layer only. The service layer, data, queries, masking, role scoping, audit writes, page names, deep-link parameters (`?user=`, `?page=`, `?case=`, `?tab=`, `?lang=`, `?ask=`) and widget keys (`lang`, `nav`, `user_id`) are unchanged.

Safe point: tag **`demo-safe`** (commit 3ae0a23) is the dashboard before P15. To go back: `git checkout demo-safe` and restart both dashboards. To return: `git checkout main`.

## What changed

| Area | Before | After |
|---|---|---|
| Style | CSS block inside `app.py` | One module, `src/ui/style.py`: colours, fonts, CSS, banner, footer, tables, chips, offline map |
| Text size | Streamlit default, small captions | 17 px base (`html` size set in CSS, so it does not depend on the Streamlit version); smallest text on a demo page 16 px, checked at 1920×1080 and at 125 % zoom |
| Fonts | Streamlit default | System fonts only: Segoe UI, Nirmala UI, Noto Sans Telugu. No web fonts |
| Banner | Title, department line, officer | Title, department, **store badge**, officer and jurisdiction, current language. The badge differs in words, icon shape and border (solid amber ▲ "DEPARTMENT TEST DATA" / dashed ■ "SYNTHETIC DATA"), not in colour alone. Wraps to two rows on narrow or zoomed screens |
| Footer | Test-data store only | Both stores, same place: the test-data sentence, or "Prototype on synthetic data — no real case records used" |
| Navigation | Radio buttons | Same radio (key `nav`) drawn as a list; the current page is a navy bar with a ▸ mark |
| Language | Small radio | Same radio (key `lang`) drawn as two larger buttons, in the place the script expects; the banner shows the current language |
| KPI tiles | Plain metrics | Cards with 40 px figures |
| Tables | Canvas grids (`st.dataframe`), small text | HTML tables: navy header, zebra rows, right-aligned numbers, 17 px text. Cell text is escaped |
| Offence types | Different colours on different pages | One colour **and** one shape per offence type on every chip, legend and map |
| Hotspot maps | Interactive map by default (needs internet) | **Offline map by default on both stores**; the interactive map is behind the switch. Map and table sit side by side |
| Ask u-FIR | Answer lines ran together; one English label in Telugu mode | One line per answer row; HQ jurisdiction label has Telugu |
| Empty and restricted states | Plain text | Framed boxes with an icon and words |

Seven new labels, all with Telugu, in `src/ui/i18n.py`: `badge_register`, `badge_register_sub`, `badge_synthetic`, `badge_synthetic_sub`, `synthetic_footer`, `offline_map`, `jur_all_test_stations`.

## Visible labels that moved

No label quoted in the demo script changed its wording. Three things moved, and the script and checklist are updated in the same commit:

1. The store statement left the banner's department line. It is now in the banner badge and in the footer. The footer sentence is word for word as before.
2. On the test-data store the HQ jurisdiction reads "the 14 stations in the test data" in the banner as well as the sidebar.
3. The **Offline map** switch starts on. `UFIR_OFFLINE_MAP=0` starts on the interactive map; the old `=1` is no longer needed.

## Correction: the interactive map needs internet

P13 and P14 said that, offline, the interactive map still draws its circles on a blank background. That was wrong. The interactive map loads its scripts (Leaflet, jQuery, Bootstrap) from public CDNs as well as its tiles, so with no connection it does not draw. The offline map is now the default. Corrected in `PROGRESS.md`, `reports/testdata/P13_improvements.md`, `README.md`, `proposal/demo-script-testdata.md`, `proposal/rehearsal-checklist.md` and `proposal/qa-sheet.md` (new answer 16a).

## Checks

| Check | Result |
|---|---|
| Test suite on the laptop's Linux VM (Streamlit 1.65) | 245 passed (237 + 8 new in `tests/test_ui_style.py`) |
| Page runs, test-data demo store (scratch copy of the frozen store), HQ and SI Korukonda, English and Telugu | 8 pages + audit log, 0 exceptions; banner, badge and footer present on each |
| Page runs, synthetic store | 12 pages, 0 exceptions |
| Scripted actions on a freshly copied frozen store | Head 148,578; page views write nothing; the three questions are entries 148,579, 148,580, 148,581 |
| External requests, 17 pages in a real browser (Chromium, Streamlit 1.68) | 0 |
| 125 % zoom (1536×864 viewport) | Banner wraps cleanly; smallest text 16 px |
| `data/ufir.db` | Unchanged (sha256 51804472…) |

## Not checked, and what was skipped

- **The laptop itself.** All browser screenshots were taken in a cloud container on Streamlit 1.68 with the synthetic store and an invented register (rows made up by the tests), never the Department's data. The laptop's Windows Python, its Streamlit version and Edge have not been tried. Styling falls back to plain Streamlit widgets if a selector does not match, but only a look on the laptop proves it.
- **`tools/p15_screenshots.ps1`** (Edge headless, saves to `data/testdata/screenshots/`) is written but has not been run: there is no Edge in either test environment.
- **Telugu rendering** was checked with Noto Sans Telugu. Nirmala UI, the Windows font, was not available to test.
- **Language toggle in the banner**: not moved. The banner shows the current language; the toggle stays in the sidebar under key `lang`.
- **Network graph, bar charts and the interactive map's popups**: colours aligned only; layout untouched.
- **Deck**: no screenshot in `u-FIR_CittaAI_Presentation_11Dec` was refreshed. Slide 19's map image keeps the earlier colours.
- **Proofreading** of the new Telugu labels by a Telugu speaker.

## Screenshots

`reports/ui/p15/` holds before/after pairs of the **synthetic** pages. Test-data screenshots are made on the laptop by `tools/p15_screenshots.ps1` and stay in `data/testdata/screenshots/` (git-ignored).
