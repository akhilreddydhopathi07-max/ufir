# UI v3, stage 3: review lists and patterns (with five fixes to stage 2)

Date: 2026-12-11. Branch `ui-v3`. v1, v2, `tools/run_demo.ps1`, `tools/check_demo.ps1` and the demo scripts are unchanged.
Start command unchanged: `$env:UFIR_STORE = "demo2"; python -m uvicorn src.api.main:app --port 8000`, then `http://localhost:8000/app/`.

## Fixes to stage 2

| Fix | What changed |
|---|---|
| Sidebar | The five groups fold. Arriving on a page opens its group and closes the others; your own toggles inside a group are kept per browser. Home and "Unpin sidebar" stay put; rows are 40 px. The fading edge is gone. |
| Facts tab | Dates in fact values read "1 Sep 2026". The source is a plain column name ("Station and district column"), with the stored rule name on hover. The stored register text on the left is unchanged. |
| More Department forms | The first sentence of v2's note stays visible; the rest is under that section's "How to read this", word for word (split from v2's string, not retyped). |
| Checklist | "No" with the reason on a second muted line. |

## Pages

Sixteen pages, each with its own address: `/app/review/{pending-arrests, no-named-accused, repeat-accused, quantity, substance, shared-coordinates, charging, register-health}`
and `/app/patterns/{hotspots, where-next, belts, movement, groups, words, units, spikes}`. v2 links `?page=checks&sec=…`, `?page=patterns&sec=…` and `?page=hotspots` redirect.

Shared layout: breadcrumb, title, one sentence, scope chip, one visible review line, "Register up to …", role filters, tiles, chips with v2's defaults,
the table with a detail panel beside it, "How to read this" (every v2 caveat, word for word), and the export panel (v2's lists for that page group).
Filters and the selected row live in the address; "Open case" sets the back link to "Back to <page>" with the filters and selection kept.

## New read-only endpoints (each over an existing scoped function, each tested)

| Endpoint | Over |
|---|---|
| `GET /stations` | the stations in scope, as v2 draws them (`c_stations`) |
| `GET /hotspots/ranked` | `S.ranked_hotspots`, as v2's hotspot screen |
| `GET /case-refs?ids=` (max 200) | `views.case_refs`; cases outside scope are left out |
| `GET /cases/{id}/description` | `views.description`; 403 stub outside scope |
| `GET /review/notes` | `views.leads_scores`, `views.substance_check` (committed counts-only test figures) |
| `GET /export-lists` | `reports.lists` names, titles and HQ-only flags, filtered as v2's export panel |

Exports also return an `X-Rows` header, so the screen can print v2's "N rows exported … audit entry N" line.

## Checks

| Check | Result |
|---|---|
| Existing suite (363) | 359 passed, 4 skipped (in-place form tests: the Department's blank forms are not in the test shell) |
| UI v3 tests | 10 passed (2 new: every stage-3 read writes nothing and an SI gets no other station's rows from any of them, by scope or by name; one export writes exactly one entry, a refused one none) |
| Figures against v2, presentation store | 198 of 198 match (HQ 98, district officer 66, SI Korukonda 34): every tile and default table count, no filter, one station and (HQ) one district |
| SI and the new endpoints, presentation store | 0 of 600 other-station case refs returned; descriptions 403; no hotspot outside the station; one station listed |
| Browser, invented register | 89 of 89 checks: tiles and table counts equal the API for HQ, a district officer and an SI (and with a station picked); where-next test lines, belts persistence line, leads line and charging note equal v2's sentences; back link keeps filters; no audit entry from viewing; one export = one entry |
| External requests | 0 of 1,854 |
| Screenshots | 96 in `reports/ui/v3/stage3/`: 19 screens at 1920 and 1366 px, English and Telugu, one dark set, plus the export |

Demo-script figures (presentation store, v3 = v2): Korukonda pending arrests 207, placeholder-only 184, named 23; Korukonda quantity check 3, pattern 1;
where next villages: "the top 20 villages hold 14.2% … a plain count does nearly as well (13.7%)", word for word; belts persistence 81.0% of 2026 cases, 87.0% of the wash litres.

## Choices to know about

- Where next tables show rank, area, score, last 90 days and all cases; "90 days before", latest case, main offence type and (cells) villages are in the detail card. Recently risen shows as a tag on the area.
- Tables page through every row (50 a page). v2 shows the first 2,000 (pending), 1,000 (coordinates, charging) or 300 (alert history); the counts are the same.
- Village and area names are title-cased exactly as v2 does (Python's `str.title()`); nothing else is changed in any name or description.
- The co-accused drawing is numbered circles with a numbered member list under it; a name that would run off the drawing appears only in the list.
- A hotspot plot label that would overlap another is not drawn; the station's name is on its square's hover.
- Detecting units is hidden in the sidebar for non-HQ users; by address they see v2's "shown to HQ only" message and no table.
- Screenshots use the unit tests' invented register plus about 70 more invented rows (`tools/ui_v3_test_server.py --rich`), so that groups, spikes, belts and flows have something to show. Every name and place in them is invented.

## Not verified

- Nothing was run on Windows or in Edge. Screenshots are headless Chrome on Linux with Noto Sans Telugu.
- No page was opened in a browser on the presentation store; its figures were compared through the API and the views (counts only).
- No export was made on the presentation or fallback store. Exports were checked on the invented register only; the files were not opened in Excel.
- The movement drawing is not in the screenshots: in the invented register the residence mandals have no case coordinates, so v3 (like v2) has nothing to draw and says so.
- "8 belt mandals from 2025" (demo script) is not on the v2 screen and is not on the v3 screen either; it is in `reports/testdata/p19_metrics/belts_2025.json`.
- The leads table inside the detail panel scrolls sideways at 1366 px.
- 201 new Telugu strings in total are not proofread (`new_telugu_strings.csv`).
- Keyboard use and contrast were not audited with a tool.

## Store state

The presentation store was reset (file time 11 Dec 02:58:59, audit head 148,594) before any stage-3 work began. It was the same at the end of stage 3.
The fallback store was not opened (10 Dec 12:22:14).
