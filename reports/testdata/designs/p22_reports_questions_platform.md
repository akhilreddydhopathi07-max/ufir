# P22 design: reports, questions and platform

Written and committed before any P22 code is run on the test data. Department test data: accused pseudonymised, personal details masked.

## What P22 is, and is not

- P22 adds **no new model and tunes no parameter**. Every number it shows is a count from the register or a result already measured in P13 to P21
  (2025 to tune, 2026 once). Nothing in P22 is a prediction that was not already tested.
- The only new measurement is the question set for Ask u-FIR (section 4). It is committed in this same commit, before the parser for the new
  question types exists.
- New code goes in new modules; each feature has its own switch in `src/insights/registry.py`. Screens are in v2 only, in English and Telugu.
- Demo stores are not touched. All derived data stays in `<store>.insights.db`. No LLM is used anywhere in P22.
- Role scope: every new service function takes the signed-in user. A station or case outside the user's scope returns the standard "restricted"
  reply and nothing else. HQ-only views stay HQ-only in the screen, the API, Ask u-FIR and the exports.
- Lists and flags are "for review". Differences between stations are "for legal-cell review". No station is ranked against another.

## 1. Station scorecard (switch `scorecard`)

One page for one station, chosen from the stations in the user's scope (listed by name, never by a measure). Contents, all counts:

| Block | What | Source |
|---|---|---|
| Cases | total, by year, by offence type, latest month against the month before | register columns |
| Seizures | litres, kg, vehicles | register columns |
| Pending arrests | cases with an arrest pending: named / placeholder IDs only, by age band | P18 pending list |
| No named accused | cases with no accused entry, and how many have a lead for review | P18 leads |
| Register checks | quantity, "litres equal the bottle count", substance, shared coordinates | P18 checks |
| Charging pattern | section-level pattern per offence type at this station (top 3, with counts); cases charged differently from most cases like them | P13 `charge_base`, P20 |
| Belts | villages of this station in a manufacturing belt | P19 |
| Where next | the first 5 villages of this station's own area, ranked from this station's cases only | P19, plain rule as shown on the Patterns page |

No score, no grade, no rank among stations, no colour for "good" or "bad". The page says: "Counts for review. Stations differ in size and offence mix; this page does not compare them."
Viewing writes nothing.

## 2. Monthly review report (switch `monthly_report`)

A Word file for one station or one district and one calendar month. Our own layout. Every page header: "u-FIR report, not a Department form".
Footer: the test-data line. Counts only: no person, no address, no crime number, no description text.

Sections: scope and month; cases by offence type (month, month before, same month a year before); seizures; arrests (arrested / to be arrested, as the
row says); cases with no accused entry; register-check counts for cases dated in the month; section-level charging patterns in the month; spike alerts
that started in the month; villages with manufacturing cases in the month (counts per mandal only); a closing "what this report does not say" paragraph.
A district report adds a table per station, in name order, with the same counts and no ranking.

One audit entry per report: object type `ufir_report`, id `monthly:<scope>:<YYYY-MM>`, counts only (sections, tables, cases in scope). A preview on the
screen shows the same counts and writes nothing.

## 3. Weekly "what changed" digest (switch `digest`)

The latest week = the last 7 days up to and including the last date in the register (the week is stated on the page). Four lists, each scoped:

1. **New spike alerts**: alert starts (P19 rule, alpha as fixed in P19) dated in the week.
2. **Villages that entered the "where next" list**: in the first 20 villages as of the day after the register ends, and not in the first 20 as of the
   first day of the week (same rule and parameter as P19; both lists built from the cases in the user's scope).
3. **New cases for people on the repeat-accused list**: persons who already met "3 or more cases in 365 days" before the week began and have a case
   dated in the week. Shown as pseudonymised records, as on the Review lists page. People who joined the list in the week are counted on a separate line.
4. **Pending arrests crossing 90, 180 or 365 days**: cases with an arrest pending whose age passed the mark during the week.

Descriptive only. Nothing here is a forecast. An empty list is shown as "none this week". Viewing writes nothing.

## 4. Ask u-FIR: new question types (switch `ask_insights`)

- 20 new question types, one per P18 to P20 feature plus scorecard and digest. Each answers through the same scoped service functions as the screens.
- Parsing is by keyword and phrase lists in English, Telugu and Telugu typed in English letters. No language model. A question that names a case,
  a station or a district is scoped to it; one outside the user's scope gets the "restricted" reply.
- Existing question types keep their behaviour: the new parser runs first only when one of its own phrases matches.
- Logged as every question is: type, slots, counts and case references. Person names are not written to answer lines.
- **Question set**: `data/ask/questions_p22.json`, committed with this design. 147 questions: 7 for each of the 20 new types and 7 for the P20 rules look-up, whose Telugu forms are new
  (3 English, 2 Telugu, 2 Telugu in English letters each); 5 role probes; and 34 controls (the existing example questions and five more) with the
  type the parser returned **before** P22, recorded by `tools/p22_ask_baseline.py` at this commit.
  Case numbers are placeholders filled at run time, so no test-data identifier is committed.
- **Measures, run once on the test data as HQ** (probes as a station officer): recognised = the parser returned the expected type; answered with
  content = the answer has at least one row or count line and is not "not found" or "restricted". Controls: unchanged or not. Probes: restricted or not.
- **Honest limit, stated in the report**: the questions and the phrase lists are written by the same team, so this is a regression set, not an
  independent test of how officers will ask. First-run numbers are reported as they come. Any fix after the first run is listed with both numbers.

## 5. API (switch per feature, as in the screens)

Endpoints for every P18 to P20 feature and the P22 reports, thin wrappers over the service layer, in the existing FastAPI app with OpenAPI docs:
review lists (pending, leads, habitual, quantity, substance, shared coordinates, register health), patterns (where next, belts, movement, groups,
word flags, unit yield, spikes), charging (for a case; charged differently), rules look-up, forms (list, preview, generate), case file, checklist,
scorecard, monthly report, digest, exports, AI components. Anything that creates a document uses POST and writes one audit entry, as on the screen.
Out-of-scope station, district or case: HTTP 403 with the standard stub. HQ-only: 403 for other roles.

## 6. Exports (switch `exports`)

- One function for every list on the Review lists and Patterns pages, the scorecard and the digest: CSV and Excel, the same rows and columns the screen shows.
- Scope is applied by the same service call as the screen; the export never reads the store itself.
- Masking: values come from the masked store; every text cell is passed through the P13/P18b masking again before writing; a cell that begins with
  `=`, `+`, `-` or `@` is written as text. First rows: list name, scope, date, the test-data line, "for review".
- Movement: routes with fewer than 5 entries are not written. Unit yield: HQ only. Charged differently: "for legal-cell review" in the header.
- Excel is written with the Python standard library (no new dependency). One audit entry per export: list, format, row count. No content.

## 7. Scope and masking checks

A script (`tools/p22_scope_check.py`) and unit tests call every new service function, endpoint and export as a station officer asking for another
station, another district and another station's case, and as non-HQ for HQ-only views. A check passes when the reply is the restricted stub (or an
empty list for a list filter) and contains no row from outside the scope. Every export and report is also scanned for phone numbers, vehicle
numbers and, in reports, any accused name present in the store. The report gives the number of checks and every leak found.

## 8. Incremental import (switch `incremental_import`)

`python -m src.register.incremental --xlsx <newer file> --db <store>`:
- reads the newer register file in place; builds each row exactly as the full import does (same masking);
- compares a hash of each built row with the hash stored at the last import; adds new cases, replaces changed cases, leaves the rest; cases missing
  from the newer file are reported and kept;
- writes an import report (counts by station: new, changed, unchanged, missing; no content) and one audit entry;
- says which build steps must be re-run (persons, legal, hotspots, consistency, insights), and runs them with `--rebuild`;
- **refuses** `data/ufir.db` and any store named `ufir_demo*.db`.

Tested on an invented register file only. It has not been run on a second Department file, because we have one. The report says so.

## 9. AI components page (switch `ai_components`)

One page listing every analytic component: method, inputs, 2025 result, 2026 result, limits, what it never uses, and its status
(shown / shown as a plain count / off / study only). Results are read from the committed metrics files. Included with their reasons: the risk study
(bar not met), hotspot weighting (no better than a count), "recently risen" (no predictive value), the source flag (4 of 17 misread), map-cell
weighting (bar missed; plain count shown). The page states: no language model is used today; scanned FIRs are not processed today.

## 10. Drawing for "where next" (switch `next_drawing`)

Beside the village table: a plot of the listed villages at the mean coordinates of their cases, dot size by cases in the last 90 days, with the
stations in scope as reference marks. It is a drawing of the table, not a new ranking. It carries the coordinate caution from P18 ("coordinates are
often not the scene; areas, not points").

## 11. Telugu proofreading sheet

`reports/telugu_proofreading_sheet.csv`: every Telugu string added since P15 (key, English, Telugu, two empty columns for the reviewer), produced by
`tools/telugu_sheet.py` from the string tables. No test data in it.
