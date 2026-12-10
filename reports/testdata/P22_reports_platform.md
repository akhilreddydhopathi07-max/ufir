# P22: reports, questions and platform (test data)

Department test data: accused pseudonymised, personal details masked. Counts only.
Design and question set were committed (ad4994f) before any P22 code. P22 adds no new model and tunes nothing: every figure is a count from the
register or a result already measured in P13 to P21. The demo stores were not touched.

## What was built

| # | Item | Where | Result on the test data |
|---|---|---|---|
| 1 | Station scorecard | Reports page; `/reports/scorecard/{station}` | One station at a time, counts only, stations listed by name. No score, grade or rank. |
| 2 | Monthly review report (.docx) | Reports page; `POST /reports/monthly` | Own layout, every page marked "u-FIR report, not a Department form". English or Telugu. One audit entry per report (scope, month, counts). |
| 3 | Weekly digest | Reports page; `/reports/digest` | Latest week 25 to 31 Oct 2026, all 14 stations: 1 new spike alert, 4 villages entered the where-next list, 1 new case for a person already on the repeat-accused list (0 joined), 31 pending arrests passed 90, 180 or 365 days. |
| 4 | Ask u-FIR | 20 new question types | See below. |
| 5 | API | 36 new endpoints (63 paths in all), with OpenAPI docs | Every P18 to P20 feature, forms, case file, rules look-up, reports, exports. |
| 6 | Exports | 24 lists, CSV and Excel | One audit entry per export. Routes under 5 entries are never written. HQ-only stays HQ-only. |
| 7 | Scope and masking checks | `tools/p22_scope_check.py` | See below. |
| 8 | Incremental import | `python -m src.register.incremental` | Tested on an invented file only. See below. |
| 9 | AI components page | new page | 21 components; 5 did not pass, are off or are a study only, each with the reason. |
| 10 | Drawing for "where next" | Patterns page | A drawing of the village table, with the coordinate caution. |
| 11 | Telugu proofreading sheet | `reports/telugu_proofreading_sheet.csv` | 645 strings added since P15 (key, English, Telugu, two columns for the reviewer). |

## 4. Ask u-FIR question set (run once)

147 questions: 7 for each of the 20 new types and 7 for the rules look-up (3 English, 2 Telugu, 2 Telugu in English letters each). Asked as HQ.

| | Asked | Recognised | Answered with content |
|---|---|---|---|
| English | 63 | 63 | 61 |
| Telugu | 42 | 42 | 41 |
| Telugu in English letters | 42 | 42 | 41 |
| **All** | **147** | **147** | **143** |

- The 4 without content are "my station" scorecard questions asked as HQ, which has no single station; the reply asks for a station name. Not changed.
- Controls: 34 of 34 existing questions get the same type as before P22.
- Role probes (asked as a station officer): 5 of 5 recognised and restricted (unit yield, another station's scorecard, and three questions about another station's case).
- Answer lines with an accused name: 0 (names appear only in the table on screen, never in the logged lines).
- Median answer time 0.03 s, slowest 0.69 s.
- **Limit**: the questions and the phrase rules were written by the same team. This is a regression set, not a test of how officers will ask. The parser was not changed after the run.

## 7. Scope and masking checks

Run on a scratch copy of the test-data store, as each of the 14 station officers and the 2 district officers, through the service layer, Ask u-FIR and the API:

- **4,245 checks, 0 leaks.** Each check asks for another station, another district, another station's case, or an HQ-only view, and passes only on
  the restricted reply; or asks within scope and passes only if every case and station in the reply is in scope.
- **820 files scanned** (800 exports, 20 monthly reports): 0 with a phone number, 0 with a vehicle number, 0 reports with any of the 2,764 accused names in the store.
- The unit tests also give the checker a planted leak, to show it can find one.

## 8. Incremental import

- **Tested on an invented file only**: 1 new, 1 changed, 1 missing and 9 unchanged cases were classified correctly; the missing case was kept; a second
  run added nothing; the import report holds counts only; the audit chain stayed intact. It has not been run on a second Department file, because there is one.
- It refuses `data/ufir.db` and any `ufir_demo*.db`. On this computer it refused `ufir_demo.db` when pointed at it.
- One dry run (nothing written) compared the Department file with a scratch copy of the store built from it: 0 new, 0 missing, 4,959 unchanged,
  139 changed. All 139 are descriptions that the P18b masking rules now mask further; none is less masked. The store was built before P18b.
  The importer has no village list, so it also masks village names inside narratives (with the list, 88 change).

## Other checks

- New pages (3 users, both languages, 34 runs): 0 exceptions; warm render at most 0.35 s in this VM; page views wrote nothing.
- Tests: 21 new (17 for P22, 4 locking the arrest-form rules). All on invented rows.

## What is not done, or needs a decision

- The digest describes the last week in the register (25 to 31 October 2026). On the demo day that is not "this week"; the page states the dates.
- The P24 store: decide whether the importer should use the village list when masking (88 descriptions masked) or not (139, village names in narratives also masked).
- Telugu: every new string has Telugu, but none has been read by a Telugu speaker yet. The sheet is for that.
- The monthly report compares a month with the month before and the same month a year earlier; it makes no judgement on the change.
