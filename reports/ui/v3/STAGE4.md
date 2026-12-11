# UI v3 — stage 4: Department forms, Reports, Ask u-FIR

Branch `ui-v3`. Everything below runs on this laptop with no network except our own API.

## Fixes to stage 3
1. **Where next** — one switch, villages first, then map cells (`?kind=cell`). One table with its detail panel beside it. Each kind keeps its own test line word for word. The drawing is shown for villages only.
2. **"Recently risen"** — a neutral grey chip with no triangle.
3. **Drawings** — a where-next number or label that would collide with another one is hidden; it is still shown on hover. The hotspot drawing is capped at 420 px.
4. **Narrow tables beside a detail panel** (Pending arrests, leads) — the offence chip sits on a second line under the Cr. No.

## New pages
- **Department forms** `/app/forms` — I.D. liquor destruction proposal for one station and period:
  - station picker by role (an SI gets the own station only);
  - dates default to the latest month in the register, with the period written out beside the pickers;
  - summary card: cases, litres, fill bar, "A of N pre-filled";
  - Preview / Generate / Download in the same dialog as the case forms, with the audit entry number after generating;
  - a note pointing to a case's Department forms tab.
- **Station scorecard** `/app/reports/scorecard`:
  - five tiles, by year, by offence type;
  - pending / no-accused / checks counts as one table;
  - charging by offence type;
  - the belts and where-next blocks only when v2 shows them; v2's notes.
- **Monthly report** `/app/reports/monthly`:
  - month, scope by role, station or district, report language;
  - preview table: this month, previous month, a year ago, total;
  - Generate / Download with the audit entry number.
- **Weekly digest** `/app/reports/digest`:
  - the week line;
  - four tiles that filter the four blocks; case rows open the case;
  - v2's line "A description of what changed in that week. Nothing here is a forecast." stays visible;
  - export panel with the digest lists.
- **Ask u-FIR** `/app/ask`:
  - chat layout; v2's intro lines; "No language model is used" on the page;
  - suggestion chips; answers by type, with the audit line under each;
  - the red box for a restricted result;
  - case links open the case, and Back returns with the conversation kept;
  - `?ask=` asks once and is removed from the address.

One thin endpoint was added: `GET /ask/examples`. It lists v2's suggestion questions and writes nothing; it is covered by a test.

## Checks
- **Tests:** 371 passed, 4 skipped (stage 3: 369 + 4). The two new tests are in `tests/test_ui_v3_api.py`:
  - viewing writes nothing, and an SI gets only the stub for another station's scorecard, monthly report, digest, destruction proposal and export;
  - each logged action (form, report, export, question, restricted question) writes exactly one entry.
- **Figures against v2 on the presentation store** (read-only, `tools/ui_v3_compare4.py`): ALL MATCH for HQ, a district officer (East Godavari) and an SI (Korukonda). This covers:
  - every scorecard figure (14 stations for HQ);
  - the monthly preview for October 2026 at each scope;
  - digest counts and rows;
  - the destruction summary.
- **Demo-script figures:**
  - digest for 25–31 Oct 2026: 1, 4, 1, 31;
  - Korukonda October 2026 destruction proposal: 19 cases, 245 litres, 83 of 126 fields.
- **Ask on a copy of the store** (outside the repository, deleted afterwards): the three demo questions give v2's answers:
  - counts 132 and 114;
  - the section 8 passage with reference;
  - the red box with no content for the restricted question.
- **Browser** (synthetic register, `tools/ui_v3_screenshots4.py`): 38 of 38 checks pass. These cover:
  - screen figures equal the API for scorecard, monthly, digest and destruction;
  - viewing the pages and previews writes nothing; one entry each for a generated form, a report, an export and a question;
  - `?ask=` asks once, and reload, back and forward ask nothing;
  - the restricted red box; the case link and Back keep the conversation;
  - 0 external requests of 836; 0 page or console errors.
- **Screenshots:** 56 in `stage4/`, at 1920 and 1366 px, English and Telugu, one dark set, synthetic register only.
- **Presentation store after all work:** 424,386,560 bytes, 2026-12-11 02:58:59, audit head 148,594 — unchanged. The fallback store is untouched.

## Not verified
- Windows Edge or Chrome on this laptop; the presentation store was not opened in a browser.
- Generated .docx/.xlsx files were not opened in Word or Excel, and the "filled in place" layout was not seen.
- Telugu not proofread: 213 strings are in `new_telugu_strings.csv`.
- Accessibility has not been audited.
- The cloud screenshots show only the verified-index passage for the rules answer, because the Department rules file is confidential and was not copied.
- The date pickers show the browser's own date format, so the chosen period is also written out beside them.
