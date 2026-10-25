# Draft generation (C5 / O2) — evaluation

Drafts are built by fixed templates from stored facts only (no language model). The **charge sheet draft uses only the documents before the charge sheet** (FIR and case diaries); the case's real charge sheet is never read by the generator, so it can serve as the reference here. Reference facts = what our extractor took from that real charge sheet. Templates were written looking at 2021–23 (dev) cases only; the 2024–26 (test) split was run once, after the templates were frozen.

## dev (2021–23): 45 cases with a real charge sheet

* **Fact recall: 96.1%** of the charge-sheet facts that a draft can know (696 facts); 76.9% of all 870 facts, counting the fields left to the officer by design.
* **Unsupported lines: 0 of 6,188** lines checked (charge sheet and next case diary, English and Telugu) — every line re-renders from its cited sources, all inside the draft's basis.
* Placeholders per draft ("[to be filled by officer]"): chargesheet/en mean 8.8 (median 9, 7–11); chargesheet/te mean 8.8 (median 9, 7–11); diary/en mean 5.9 (median 6, 5–6); diary/te mean 5.9 (median 6, 5–6)

| Charge-sheet fact | Recalled | Total | Recall |
|---|---|---|---|
| cr_no | 45 | 45 | 100% |
| date: fir | 45 | 45 | 100% |
| date: submission — left to the officer by design | 0 | 45 | 0% |
| district | 1 | 1 | 100% |
| event: absconding | 0 | 17 | 0% |
| event: arrest | 20 | 20 | 100% |
| event: sample_sent | 45 | 45 | 100% |
| person: accused | 57 | 57 | 100% |
| person: officer signing the charge sheet — left to the officer by design | 0 | 42 | 0% |
| person: witness / mediator / officer | 133 | 134 | 99% |
| phone | 14 | 21 | 67% |
| place: offence_location | 45 | 45 | 100% |
| place: residence | 55 | 57 | 96% |
| section: offence | 135 | 135 | 100% |
| section: s.173 CrPC / s.193 BNSS (the charge sheet's own basis) — left to the officer by design | 0 | 87 | 0% |
| seizure | 47 | 47 | 100% |
| station | 3 | 3 | 100% |
| vehicle | 24 | 24 | 100% |

Most frequent misses: event: absconding (17), phone (7), place: residence (2), person: witness / mediator / officer (1).

## test (2024–26): 55 cases with a real charge sheet

* **Fact recall: 95.4%** of the charge-sheet facts that a draft can know (857 facts); 76.2% of all 1073 facts, counting the fields left to the officer by design.
* **Unsupported lines: 0 of 7,650** lines checked (charge sheet and next case diary, English and Telugu) — every line re-renders from its cited sources, all inside the draft's basis.
* Placeholders per draft ("[to be filled by officer]"): chargesheet/en mean 8.8 (median 9, 7–12); chargesheet/te mean 8.8 (median 9, 7–12); diary/en mean 5.9 (median 6, 5–7); diary/te mean 5.9 (median 6, 5–7)

| Charge-sheet fact | Recalled | Total | Recall |
|---|---|---|---|
| cr_no | 55 | 55 | 100% |
| date: fir | 55 | 55 | 100% |
| date: submission — left to the officer by design | 0 | 55 | 0% |
| event: absconding | 0 | 24 | 0% |
| event: arrest | 20 | 20 | 100% |
| event: sample_sent | 55 | 55 | 100% |
| person: accused | 71 | 72 | 99% |
| person: officer signing the charge sheet — left to the officer by design | 0 | 53 | 0% |
| person: witness / mediator / officer | 161 | 164 | 98% |
| phone | 13 | 18 | 72% |
| place: offence_location | 55 | 55 | 100% |
| place: residence | 70 | 72 | 97% |
| section: offence | 172 | 172 | 100% |
| section: s.173 CrPC / s.193 BNSS (the charge sheet's own basis) — left to the officer by design | 0 | 108 | 0% |
| seizure | 55 | 59 | 93% |
| station | 2 | 2 | 100% |
| vehicle | 34 | 34 | 100% |

Most frequent misses: event: absconding (24), phone (5), seizure (4), person: witness / mediator / officer (3), place: residence (2), person: accused (1).

## Correction after the single test run (disclosed)

The by-design rule first named only **s.173 CrPC** as the charge sheet's own procedural basis — the dev years (2021–23) are all before 1 July 2024. On the test run, all 86 "missed offence sections" were **s.193 BNSS**, the same provision under the new code (test cases from July 2024 on). The rule now names both. Nothing in the generator changed. As run, the test numbers were: fact recall **86.7 %** (943 facts), offence-section recall **67 %** (172 of 258); with the corrected rule: below. The as-run output is kept unchanged in `reports/draft_eval_asrun.md` / `.json`.

## Reading the numbers

* A miss is a fact the real charge sheet states that was not yet in the record before it — e.g. a witness first named in the charge sheet, the accused's status, the officer who signs, the Chemical Examiner's result — or a resolution / extraction gap. The draft shows these as placeholders instead of guessing.
* Sections: the draft lists the engine's verified core suggestions (pending officer decision) and the sections the FIR cites; a charge sheet that cites a section neither of those holds is a miss.
* Synthetic data: the generator wrote the charge sheets from the same case facts, so real-world recall will be lower; the unsupported-line guarantee does not depend on the data.
