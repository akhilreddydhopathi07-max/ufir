# UI v3 — stage 5: AI components, audit log, Telugu pass, finishing, start script and documents

Branch `ui-v3`. Not merged, not tagged.

## Fixes to stage 4
1. **Five tiles on one row at 1366 px** wherever five (or six) are used; below 1100 px they still wrap.
2. **"Showing 1 to N of N"** is hidden when every row fits on one page and nothing narrows the table. It shows when the table is paged or a filter is on.
3. **Station scorecard**: "Cases by year" beside "By offence type"; the counts table beside charging; the belts block beside the where-next block (two columns down to 1100 px).

## New pages
- **AI components** `/app/trust/ai-components` — the statement word for word at the top; six tiles (components, shown, plain count shown, did not pass, switched off, study only) that filter the list; the chip "Only those that did not pass or are off"; one card per component with a status chip (a mark and words) and Method, Inputs, 2025, 2026, Limits, Never uses. All text is the endpoint's, unchanged. Hidden when the feature switch is off.
- **Audit log** `/app/trust/audit` — v2's append-only note; event chips (All, Officer actions, u-FIR outputs, Questions); object select; "Verify chain" with its result line; the table (entry, time in UTC, actor, role, event, object, action, recorded detail) in plain words with the stored value on hover; newest first, pages of 50.

## Choices to know about
- **Six tiles, not five, on AI components**: one per status plus the total, so each not-shown reason has its own count.
- **"Verify chain" writes nothing.** I read `verify_audit` and `verify_chain` first: they only read and recompute. A test checks the audit head is unchanged after verifying. It was still pressed in a browser only on the invented register; on the presentation store it was compared through the API, read-only.
- **`GET /audit` accepts `event_type=query`.** It refused that value before, so v2's "Questions" filter had no API equivalent. No other endpoint changed and none was added.
- **The audit page lists every visible entry in pages of 50**; v2 lists the newest 300.
- **Words for stored codes** (new strings, both languages): for example "Question", "Department form", "Review lists", "u-FIR output", and names for the six system actors such as "Section rules" and "Review-list build". Anything without a word shows the stored value with underscores removed.
- **Address**: `/app/trust/audit` as you wrote it; the earlier `/app/trust/audit-log` redirects to it.
- **axe-core** was added as a development dependency of `web/` for the accessibility check. It is not part of the built app.

## Finishing
- Every page has loading, empty, refused, switched-off and failed states; an unknown address gets its own page; "review lists not built" and "built from a different register" show v2's messages.
- Keyboard: every control is reachable by Tab with a visible ring; scrollable tables can be focused; dialogs keep focus inside and close on Escape.
- No sidebar item shows a "built in stage N" notice.
- Accessibility fixes after the axe run: the profile button's name, one heading level, a label for the sidebar landmark, drawings that held buttons inside an image role, keyboard access to scrollable tables, the names of plot markers.

## Start script and documents
- `tools/run_v3.ps1` — **not run on Windows** (its header says so). Resets nothing.
- `README.md` — a "UI v3" section.
- `reports/ui/v3/SUMMARY.md` — all five stages on one page.
- `proposal/demo-script-v4-proposed.md` — marked PROPOSED, not rehearsed.
- `reports/ui/v3/WINDOWS_CHECKLIST.md` — the ten-minute click-through.
- `reports/ui/v3/new_telugu_strings.csv` — 253 strings: key, English, Telugu (not proofread), screen, empty "corrected" column.

## Checks
- **Tests:** 372 passed, 4 skipped. One new test: the two Trust endpoints equal the service for an SI and HQ under each filter and page; an SI's list holds nothing scoped outside the station; viewing, filtering, paging and verifying write nothing.
- **Against v2 on the presentation store** (read-only, `tools/ui_v3_compare5.py`): ALL MATCH.
  - AI components: every text; 21 components; 16 shown, 1 plain count, 2 did not pass, 1 off, 1 study only; 5 not shown.
  - Audit log, entries visible and newest ten rows: HQ 148,594; East Godavari officer 87,249; SI Korukonda 20,709; and each filter.
  - Verify chain: intact, 148,594 entries, same hash start.
- **Browser, invented register** (`tools/ui_v3_screenshots5.py`): 45 of 45 checks pass.
  - AI components: every card equals the endpoint in English and Telugu; tiles, chip and the switched-off case.
  - Audit log: count and newest rows per role, plain words, time format, filters, page 2, the verify line.
  - The three fixes at 1366 px; unknown address; lists not built / stale; a failed read; keyboard and dialog.
  - Final pass: 316 page views (every page, three roles, two languages, two themes); 0 external requests of 3,479; 0 console errors; no audit entry written.
  - axe-core on all 316 page views: 0 violations (`stage5/axe_results.json`).
- The stage-4 browser script was run again after these changes: 38 of 38.
- **Screenshots:** 36 in `stage5/` (1920 and 1366 px, English and Telugu, one dark set) and 27 Telugu pages at 1366 px in `stage5/telugu/`.
- **Presentation store:** 424,386,560 bytes, 2026-12-11 02:58:59, audit head 148,594 — unchanged. The fallback store is untouched.

## Not verified
See the consolidated list in `SUMMARY.md`.
