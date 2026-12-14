# u-FIR jury round - change summary (14 Dec 2026, branch `ui-v3-landing`, not committed)

What was asked, what was built, and how to run and test it. Nothing that existed was removed: every earlier URL, API endpoint,
store and data schema is unchanged. New screens and endpoints are added beside them.

## Run it on this laptop (macOS)

First time only (Python 3.12):

```bash
python3.12 -m venv .venv && .venv/bin/pip install -r requirements.txt
```

Start (store `demo2`, New FIR upload switched on):

```bash
tools/run_v3_mac.sh
```

or by hand:

```bash
UFIR_STORE=demo2 UFIR_FEATURES_ON=new_fir .venv/bin/python -m uvicorn src.api.main:app --host 127.0.0.1 --port 8000
```

Open <http://localhost:8000/app/> and choose **Quick login as Commissioner (HQ)**; <http://localhost:8000/> is the landing page.
On Windows use `tools\run_v3.ps1 -NewFir` as before. Without `UFIR_FEATURES_ON=new_fir` everything works except the upload
flow, which stays off by default (the earlier test that checks this still passes).

Rebuild the web app only after changing `web/src` (Node 18+): `cd web && npm ci && npm run build` (writes `web/dist`, committed).

## What changed, by request

| Request | What was built | Where |
|---|---|---|
| Home: clickable metrics with detail views | Five coloured tiles (cases, litres, kg, vehicles, arrested / to be arrested). Each opens a **metric page**: cases open *by month*, litres and kg *by offence type*, vehicles *by month*, arrests *by station*. The metric page switches measure and grouping (month, offence, station, year, district for HQ), shows bars, a total / highest line and a table of every measure; every bar and row opens the cases behind it. | `/app/metrics/:measure?by=` - `web/src/pages/Metric.tsx`, `Home.tsx` |
| More home metrics | Four insight cards (arrest rate, litres per case, latest month vs the month before, hotspots), a quick-action row, a measure switch for both charts, clickable month bars and offence rows (top 8, *show all*). | `Home.tsx` |
| Revise "Needs review" | Now **Today's review queue**: eight coloured cards (pending arrests, no named accused, repeat accused, spike alerts, quantity, substance, shared coordinates, charging) with a one-line reason each, and *See every item in one list*. | `Home.tsx` |
| Ask u-FIR widget | A 🤖 button bottom right on every screen; pop-up with ready questions, answers from the same rules-based reader (6-90 ms on the server, no language model), *Continue with* follow-ups that fit each answer, *See it in full* links, and a Department-forms card. Shares the conversation with the full Ask page. | `web/src/AskWidget.tsx`, `Shell.tsx`, `pages/Ask.tsx` (exports only) |
| Case work: register or upload a case and compare | The existing New FIR flow (read the file, facts with their source text, compare each accused with earlier cases, officer decides, register) is reachable from Home and from a new card on *Cases*. *Cases* also takes a `month` filter, so every chart click lands on the right cases. | `pages/Cases.tsx`; flow unchanged in `pages/NewFir.tsx` |
| Department forms: create, customise, upload per station | New tab **Station's own forms**: build a form field by field (each field from an FIR field or written by the officer), choose its stations, or upload the station's own Word form with `{{placeholders}}` (paragraphs, tables, headers and footers are read). Fill for any case in scope (values with their source, editable), generate a Word file, change or remove (HQ or the making station only). Offered in the Ask widget and the Home quick actions. | `/app/forms?tab=custom` - `pages/CustomForms.tsx`, `pages/Forms.tsx`; API `src/custom/forms.py` |
| Review list in one view linked to case numbers | **All review items**: the seven review lists in one table (Cr. No. linked to the case, date, station, check, what to check), type chips, *cases with more than one check*, search, and a side panel with every check on the selected case. The seven lists are unchanged. | `/app/review` - `pages/ReviewAll.tsx` |
| Patterns on one page with decision pathways | **All patterns**: a four-step pathway (Where -> Where next -> Who -> Act) over cards for hotspots (with a small map), where next, belts, movement, co-accused groups, brand and hazard words, spikes and units (HQ). Each card has its top five (linked to the item on its own page) and *Open in full*. | `/app/patterns` - `pages/PatternsAll.tsx` |
| Reports: download, edit, layout, add sections, Generate, clickable counts | **Report builder**: pick, order (↑ ↓), rename and remove sections, add notes, add missing sections or write your own, layout (standard / compact / landscape), English or Telugu, live preview with clickable counts that open the screen behind each, **Generate** a Word file, print / save as PDF, save and load the layout as a file. Monthly report rows open that month's cases; a link opens the builder. | `/app/reports/builder` - `pages/ReportBuilder.tsx`, `pages/Reports.tsx`; API `src/custom/report.py` |
| Weekly digest, audit log and colours | Digest: coloured cards with meters, a ring of the week's changes and a legend that filters. Audit log: ring by event type, top object types, entries per day, coloured event and object chips, the new object types named. Eight new colour pairs (light and dark) all pass WCAG AA. | `pages/Reports.tsx`, `pages/Trust.tsx`, `theme.css`, `tools/ui_v3_contrast.py` |
| Responsive, accessible | Under 760 px the sidebar shows as icons and the header shrinks; every new page fits a 375 px phone (checked). All new controls are real buttons or links with labels, keyboard focus is visible, text sizes stay at 1rem or more. | `theme.css`, `Shell.tsx` |

## New API endpoints (all take the usual `X-Role` / `X-Jurisdiction` / `X-User` headers)

| Endpoint | Does | Audit |
|---|---|---|
| `GET /forms/custom` | custom forms the caller's stations may use | none |
| `GET /forms/custom/catalog` | FIR fields a custom field may take its value from, and the placeholder names | none |
| `POST /forms/custom` | create a custom form | one entry |
| `POST /forms/custom/upload` | upload a Word form (raw body, `X-File-Name`, optional `X-Stations`) | one entry |
| `PUT /forms/custom/{id}` / `DELETE /forms/custom/{id}` | change / remove (kept on disk and in the log) | one entry |
| `GET /forms/custom/{id}/preview?case_id=` | every field for one case with value and source (403 stub outside scope) | none |
| `POST /forms/custom/{id}/generate?case_id=` | the filled form as .docx | one entry, counts only |
| `GET /reports/builder` | every report section's count and table for the scope | none |
| `POST /reports/builder` | the built report as .docx | one entry, counts only |

Custom form designs are stored in `data/custom_forms/` (ignored by git; `UFIR_CUSTOM_FORMS_DIR` moves it). No new database table.

## Files

New: `src/custom/__init__.py`, `src/custom/forms.py`, `src/custom/report.py`, `web/src/AskWidget.tsx`,
`web/src/pages/{Metric,ReviewAll,PatternsAll,ReportBuilder,CustomForms}.tsx`, `web/src/strings/jury.json` (226 strings, English + Telugu),
`tests/test_jury_round.py`, `demo/jury_tests/` (test pack), `tools/run_v3_mac.sh`, `reports/ui/v3/jury_telugu_strings.csv`, this file.

Changed: `src/api/main.py` (routes added after the intake routes; none changed), `web/src/{App,Shell,api,i18n,nav,theme.css}`,
`web/src/pages/{Home,Ask,Cases,Forms,Reports,Trust}.tsx`, `tools/ui_v3_contrast.py`, `.gitignore`, `web/dist/` (rebuilt), `README.md`, `PROGRESS.md`.
`src/audit/log.py`: `ensure()` skips its schema script when the audit table, indexes and triggers already exist, so the read-only
store checks work on newer SQLite (3.55 refuses `CREATE TRIGGER IF NOT EXISTS` on a read-only connection; this made two existing
tests fail with the Python 3.12 `.venv`). Behaviour on writable stores is unchanged.

Not touched by this round (already changed in the working copy before it): `requirements.txt`, `src/register/build.py`,
`src/testdata/p12_run.py`, `src/peak_rss.py`.

No new dependency: the web app still depends only on react, react-dom and react-router-dom; the Python side uses python-docx, already required.

## Tests

- `tests/test_jury_round.py` - 10 tests on an invented register in a temporary folder (never the demo data): custom forms (catalogue,
  per-station visibility, fill with sources, out-of-scope stub, one audit entry with counts only, Word upload filled in its own layout
  including the footer, bad input, change and remove rights), report builder (counts per role equal the service, SI stub, reads write
  nothing, one entry that never holds the officer's text), endpoints the new screens read, Ask speed, every new string in English and
  Telugu, new routes and sidebar entries, no new dependency.
- `demo/jury_tests/` - a walkthrough per feature with the expected result of each step, invented sample files (an FIR as .txt and
  .docx, a station Word form with placeholders, a custom form body, a report layout).

```bash
.venv/bin/python -m pytest -q tests/test_jury_round.py
.venv/bin/python -m pytest -q tests
.venv/bin/python tools/ui_v3_contrast.py
```

## Checked, and not checked

Checked: full test suite (404 passed, 4 skipped) and contrast check (all pairs meet WCAG AA), `npm run build` (TypeScript strict), and in a browser
on this Mac with the demo register: Home, metric pages, the widget, all review items, all patterns, report builder (generate),
station forms (make, fill, generate, remove), digest, audit log, the cases month filter, desktop and 375 px phone widths, no console errors.

Not checked: Windows / Edge, a real phone, the generated Word files opened in Word, the Telugu wording by a native speaker
(`reports/ui/v3/jury_telugu_strings.csv` lists all 226 strings for proofreading), screen-reader use.

Found while testing (unchanged, existing behaviour): the rule extractor labels the I.D. liquor in `sample_fir_3_en` as jaggery wash and
reads the word "along" as a person; the walkthrough shows the officer correcting both.

## Hotspots map: Andhra Pradesh map, zoom, details on click (14 Dec 2026)

What was wrong: the hotspot pages drew markers on a blank panel (no state, district or mandal outlines), had no zoom, and
selecting a marker only highlighted a table row; details were in a hover tooltip.

What changed (only the two hotspot views; the Where next, Movement and Groups drawings are unchanged):

- **Map of Andhra Pradesh** (`web/src/APMap.tsx`): the state's 28 current districts, and when zoomed in the mandals around the
  14 test-data stations, with district and mandal names, station squares, a km scale bar and a small locator inset showing
  where the view sits in the state (select a spot on it to move there). The districts the hotspots fall in are tinted. Still
  plain SVG, offline: no map tiles, no map library, no network call, no new dependency.
- **Zoom**: + / − buttons, "fit the hotspots" and "whole state" buttons; Ctrl (⌘) + scroll, double-click, two-finger pinch;
  drag to move. Keyboard: Tab to the map, then + / − zoom, arrow keys move, 0 fits, Escape closes a pop-up. Markers and
  labels keep their size on screen; boundaries stay thin at every zoom.
- **Details on click**: selecting a marker (mouse, touch, or Enter on a focused marker), or a table row, opens a pop-up:
  rank, offence type, cases, last 90 days, priority, station, district, localities, period of the cases, spread in km, a
  "See its N cases" button (scrolls to the case list) and "Zoom in here". It docks on the side away from its marker (a
  bottom sheet on a phone). On All patterns the pop-up links to the hotspot on the Hotspots page.
- **Placeholder coordinates**: 4 Chintalapudi hotspots (H102, H134, H175, H187) carry round coordinates (17.1 N, 80.0 E and
  similar) that lie outside their own district. The map tests each hotspot against its districts' outlines; one outside them
  is drawn at its station, dashed, fanned out so each can be selected, and its pop-up says so. The data are not changed.
- The hotspot table no longer widens the page on screens up to 1,400 px (`.grid-2.eq` single column is now `minmax(0, 1fr)`;
  this class is used only on the Hotspots page).

Map data: `web/src/maps/ap.json` (176 KB; 69 KB compressed; loaded only when a hotspot map opens) is built by
`tools/build_ap_map.py` from github.com/datta07/INDIAN-SHAPEFILES (MIT licence), files `ANDHRA PRADESH_NEW_DISTRICTS.geojson`
and `ANDHRA PRADESH_SUBDISTRICTS.geojson`, simplified to about 350 m (districts) and 180 m (mandals). The raw files are not
in git; to rebuild: download those two files, then `python tools/build_ap_map.py <districts.geojson> <subdistricts.geojson>`.
Boundaries are for orientation, not survey use.

New strings: 22 (`j_map_*`, `j_hs_*`) in `web/src/strings/jury.json`, English and Telugu.

Redeploy to Railway (after committing): `tools/railway_redeploy.sh` (stages git HEAD with the compressed store and runs
`railway up` against the existing `ufir` project; needs `railway login`).

Checked: `npm run build`, contrast check, full test suite (404 passed, 4 skipped), and in a browser (HQ, demo2): the map draws the state, districts and
mandals; + / − / fit / whole-state buttons, Ctrl + scroll, keyboard zoom; marker click and table row open the pop-up;
"See its cases" scrolls to the list; the 4 placeholder hotspots drawn at Chintalapudi; All patterns card; dark theme; 1,024 px
and 375 px widths without sideways scrolling; no console errors. Not checked: pinch zoom on a real phone, Safari, Windows / Edge.
