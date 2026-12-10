# P20 — charging practice, rules assistant, six more forms, case file, checklist (Department test data)

10 Dec 2026. Counts and rates only. Designs were committed first (6f0511b). The charging model's choices were fixed on 2025 and
committed (55d4350) before 2026 was run, once. The rules question set was committed (7347150) before the look-up was run.
Metrics: `reports/testdata/p20_metrics/`. No LLM is used anywhere.

## What was built

| # | Feature | Where in v2 | Switch |
|---|---|---|---|
| 1 | Charging practice: what cases like this were charged as | a case → Sections; Review lists → Charging practice | `charging` |
| 2 | Rules assistant: the text of a section, rule or order, word for word | Ask u-FIR | `rules` |
| 3 | Six more Department forms, filled in place | a case → Department forms → More Department forms | `form_notice35`, `form_grounds47`, `form_intimation48`, `form_remand`, `form_advice`, `form_casediary` |
| 4 | Case file: every form for the case in one zip | same place | `case_file` |
| 5 | Document checklist | same place | `checklist` |

Code: `src/insights/charging.py`, `src/rules/{build,search}.py`, `src/forms/more.py`, `data/forms/maps/` (six maps), `src/ui/v2/forms20.py`
(all new); new functions at the end of `src/service.py` (the P16 functions are unchanged); a new question type in `src/chat/assistant.py`.

## 1. Charging practice

Chosen on 2025 (January–September against October–December): a decision tree of depth 8 without the station (51.2% against 40.7% for
the commonest pattern of the offence type), and logistic regression with station and district (58.2% against 52.7%).

2026, run once (models fitted on all 3,112 cases of 2025; 1,986 test cases; 17 patterns):

| | Top 1 | Top 3 |
|---|---|---|
| Model, without station | **81.4%** | 97.1% |
| Commonest pattern for the offence type | 57.8% | 94.7% |
| Model, with station and district | **80.8%** | 97.1% |
| Commonest pattern for the offence type at that station | 69.8% | 97.1% |

Both bars (2 points above the baseline) are met. **Read the gap with care.** Most of it is duty-paid liquor: its commonest 2025 pattern
("34(a)" alone) was not used once in 2026, so the plain baseline scores 0.0% there and the model 62.4%. Charging of duty-paid liquor
changed in mid-2025 (data-issues item 24). Outside duty-paid liquor the model is about 7 points above the baseline (89.5% against
82.6%). Knowing the station did not help in 2026 (80.8% against 81.4%).

On screen: a case shows "cases like this were charged as …" with shares, across stations and at its station, labelled "charging
practice, for legal-cell review; not a legal opinion". The list "charged differently from most cases like them" has 272 of 5,098 cases
(218 in 2025, scored out of fold; 54 in 2026); 147 of the 351 cases flagged in P13 are among them. It learns what was charged, habits
included; it does not say what is correct.

## 2. Rules assistant

- **Index.** `python -m src.rules.build` reads the Department's PDFs in place and writes `data\testdata\dept_rules.json` (not
  committed): 282 entries. Excise Act: 81 of 81 sections in its arrangement. Prohibition Act: 45 of 48 (s.7B's heading is not readable
  as text in the file; s.27 is omitted in the Act; one more missed). NDPS Act (a scan) and the five G.O.s are indexed by page.
  Excise s.31, s.41, s.59 and Prohibition s.9, s.23 are present; the build fails if one is missing. s.23 and s.59 carry the note
  "refers to CrPC; BNSS in force from 1 July 2024 — for legal-cell review". `data/statutes/index.json` was not touched.
- **Test.** Number look-ups: **20 of 20**. Topic questions: right section first in 15 of 20, in the top 3 in **19 of 20**. Both bars met.
- **Said plainly:** the first run scored 7 of 20 on number look-ups because of a bug in my code (in "section 29 of the …" the word
  "of" was read as a letter suffix). I fixed the number rule and re-ran; the questions, the index and the topic search were not changed.
  Both runs are in the metrics file.
- **In the app.** Ask u-FIR recognises "what does section 59 of the Excise Act say" or "rule on …" and shows the passage itself with
  its label ("verified index" or "Department-supplied text: … not checked against the official gazette"). One audit entry per
  question, holding the reference only, not the passage. The existing question types are read exactly as before (tested), and the
  scripted demo entries are still 148,579 to 148,583.
- The index is Department-supplied files' text, so it is built on the laptop and not committed. Say if you want the two Acts' text
  committed instead (they are public law).

## 3. Six more forms

Filled in place on the Department's own files, as in P16. Share of fields filled, all 5,098 cases (2025 and 2026 are within 0.3 points
of each other for every form):

| Form | Made for | Forms | Fields | Filled | For the officer | Never filled |
|---|---|---|---|---|---|---|
| Grounds of arrest, s.47(1) | each accused listed as arrested | 4,181 | 12 | **58.3%** | 16.7% | 25.0% |
| Case diary, part I | the case | 5,098 | 15 | **52.8%** | 40.5% | 6.7% |
| Remand report | each accused listed as arrested | 4,181 | 19 | **42.1%** | 36.8% | 21.1% |
| Notice for appearance, s.35(3) | any accused entry | 5,619 | 15 | **40.0%** | 33.3% | 26.7% |
| Intimation of arrest, s.48(1) | each accused listed as arrested | 4,181 | 23 | **26.1%** | 39.1% | 34.8% |
| Letter of advice | the case | 5,098 | 13 | **23.1%** | 69.2% | 7.7% |

- None is under the 15% line, so all six are on. **Recommendation:** show grounds of arrest, case diary, remand and notice. The
  intimation and the letter of advice put in little beyond station, crime number, sections and the accused's name and village; they
  save typing but are mostly the officer's to write. I would keep them out of a demo.
- "Fields" are the fields as I listed them for each form; a different list would move the percentages.
- 100 forms of each kind rendered on the test data: 600 of 600 on the Department's layout, 0 with a leftover from an earlier draft,
  0 with a phone or vehicle number. In every form built, each filled value has a source and no caste, age, phone, relative or
  identification field is filled.
- Leftovers removed from the blank forms: sample sections in the notice; a weekday, a vehicle make and the sample narrative in the
  grounds of arrest; the sample narrative in the intimation; a stray digit and bracket in the case diary.
- Per-accused forms use the accused entry as the register writes it, placeholder IDs included ("Test Accused-4"). u-FIR does not decide
  who is arrested or who gets a notice.
- Remand report: "Previous history of accused" is always left for the officer; u-FIR's repeat-accused lists are never put on a form.
- I looked at one rendering of each of the six forms made from invented rows on the Department's layout (two preview images are in
  the git-ignored `.p17_tmp` folder).

## 4. Case file and 5. checklist

- **Case file:** one zip with every form that applies (for the demo case: 8 forms, 175 fields, 60 filled, 87 for the officer, 28
  never), a contents list, and file names without any person's name. One audit entry for the batch, counts only.
- **Checklist:** for each of the ten documents, whether it applies, the filled / officer / never counts, and the audit entry of an
  earlier generation. It is headed "documents u-FIR can prepare" and does not say what the law requires. Opening it writes nothing.

## What missed, what was skipped, what to know

- Nothing missed its bar. The charging model's margin is mostly one offence type whose practice changed in 2025.
- Generating a form or a case file writes an audit entry in the store it is done on. I did this only on scratch copies and invented
  stores; `ufir_demo.db` and `ufir_demo_frozen.db` were not touched. **In a rehearsal on the demo store these would add entries after
  148,583**, so keep them out of the demo script until P24, or reset afterwards.
- Not done: API endpoints for the new forms and the rules look-up (I left `src/api` alone; say if you want them now or with P22);
  Telugu for the form field labels (as in P16, field labels are English because the forms are).
- Two small wording leftovers from reused P16 strings: a "never pre-filled" field that is narrative (not sensitive) still shows the
  "not pre-filled: sensitive" pill, and a rules answer still carries the line "Answered from the register, inside your scope".
  Changing either means editing an existing string; tell me if you want it.

## P20b addendum (10 Dec 2026) — read this before the sections above

**1. Charging practice.** The register changed how it writes sections in June 2025 (data-issues item 24). The numbers above (81.4% against
57.8%) compare exact wording and should not be used as the headline. They stay on record. **Analysis done after the 2026 run:**

| 2026, 1,986 cases | Exact pattern, top 1 | Section level, top 1 | Outside duty-paid liquor (pattern / section level) |
|---|---|---|---|
| Model, without station | 81.4% | **92.3%** | 89.5% / 89.8% |
| Model, with station | 80.8% | 89.7% | 86.2% / 86.0% |
| Commonest pattern of the offence type in 2025 | 57.8% | 87.8% | 82.6% / 83.3% |
| … at that station, 2025 | 69.8% | 83.0% | 75.8% / 76.5% |
| Recency: commonest in July–December 2025 | 82.6% | 87.6% | 83.5% / 83.0% |
| Recency, at that station | 84.2% | 89.0% | 85.6% / 85.0% |

- At section level the model is 4.5 points above the 2025 baseline and 3.3 above the best recent count (89.0%). At the level of exact
  wording a plain recent count does as well as the model or better (82.6% and 84.2% against 81.4%). Had the recency baseline been in
  the design, the model would not have cleared a 2-point bar at pattern level; at section level it clears it.
- **Inputs:** the model has no date, month or year input (list in the metrics file).
- **One practice shown as two:** it was. Fixed: the case screen and the "charged differently" list now work at section level, so
  "34(a)" and "34(a) r/w 34(1)(i)" are one line ("EA 34"). The list goes from 272 to 234 cases. One artefact may remain: in old-style
  rows the first section is blank, so "PA 8" (old) and "PA 7 r/w 8" (new) for public consumption may be one practice.
- **Not fixed, because it is P13 code and the stored P13 table:** the older line "In 2025 this offence type was charged as …" on the
  Sections screen and in the Ask answer lists exact patterns, so for duty-paid liquor it still shows one practice as three lines. The
  demo case (I.D. liquor) is not affected. I suggest moving that line to section level in the P24 store.
- On screen and in Q&A 28 the section-level numbers and "89.5% against 82.6% outside duty-paid liquor" lead.

**2. Register checks by month** (`p18_metrics/flags_by_month.json`):

| | Jan–May 2025 | June 2025 | July 2025 – Oct 2026 |
|---|---|---|---|
| Quantity: flagged / readable | 34 / 350 (9.7%) | 2 / 39 | 24 / 826 (2.9%) |
| … of which litres = bottle count | 19 | 1 | 4 |
| Substance: flagged / judged | 106 / 1,580 (6.7%) | 5 / 261 | 25 / 2,896 (0.9%) |

Both checks mostly find rows entered before the change. No flags at all in several 2026 months.

**3. Rules assistant.**
- G.O.Ms.No.210 (shop licence rules, 2024): 60 rules. G.O.Ms.No.276 (bar licence rules, 2025): 68 rules. They are now cut rule by rule.
  The appended forms are not indexed.
- Amendments: G.O.Ms.No.387 and 580 (shop rules) and 388 (bar rules) are separate page-by-page entries with the note that they are to
  be read with the rules as first issued; every rule of the parent carries "text as first issued, not consolidated: amended later by
  …". u-FIR does not merge them.
- Register citations: 21 of 152 resolve to a text (13.8%): shop rules 18, bar rules 3.
- Not supplied: IMFL import, export and transport permit rules 2005 (108 citations), toddy licence rules 2007 (12), Gur (Regulation
  of Use) Order 1968 (5), in-house licence rules 2005 (2); 4 citations name no rules.
- Prohibition Act: the three sections missing in P20 were s.7B (its heading starts with a footnote mark and a quotation mark), s.25
  (a footnote mark between the number and the heading) and s.27 (omitted in the Act: the file shows "27. [xxxx]"). The reader now
  handles the first two: 47 of 48, and s.27 has no text. The look-up test is unchanged (20 of 20; 19 of 20 in the top 3).

**4. Labels.** New strings only: "Answered from the Department's Act and rule texts" on a rules answer, and "not pre-filled: officer to
write" on narrative fields of the new forms. No existing string was changed.

**5. Arrest forms — what I found and changed.**
- *Narrative sentences:* not as you required in P20. The grounds of arrest and the intimation printed the form's blanket wording
  ("illegal possession, manufacture, transportation and sale of …") around register values, and nothing was marked as a draft. Now:
  the offence is "the offence recorded as <register's offence type> (<itemised seizure>) which is an offence u/s <charged sections>",
  and each sentence carrying register values ends with "[draft, officer to complete]". How the detection was made stays unfilled.
- *Remand report:* the Department's account of the detection keeps its gaps; only the date, crime number and sections go into it,
  with the mark. The seized property is no longer put into "found the accused in possession and transportation of …"; it is listed
  on the continuation sheet. The sentences about grounds explained, relatives informed and medical examination are not touched.
- *Who a form is offered for:* arrest forms were already limited to the "arrested" column. The s.35(3) notice was offered for any
  accused; it is now offered only for the "to be arrested" column (1,438 entries, of which 1,292 carry placeholder IDs).
- Fill rates after these changes: grounds of arrest 61.5% (13 fields), case diary 52.8%, remand 42.1%, notice 40.0%, intimation 29.2%
  (24 fields), letter of advice 23.1%. 600 of 600 sample forms on the Department's layout: 0 leftovers, 0 with the blanket list; the
  draft mark is on all 300 grounds, intimation and remand forms.

**6–9.** The Act and rule texts are not committed; the local build step stays. API endpoints wait for P22. The deck PDF was
regenerated from the 24-slide deck (24 pages). The arrest intimation and the letter of advice are named as "not in the demo" in the
checklist and in `demo-script-v2-p19.md`.
