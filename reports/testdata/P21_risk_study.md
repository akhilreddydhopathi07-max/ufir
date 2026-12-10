# P21: re-appearance risk study (test data)

Department test data: accused pseudonymised, personal details masked. Counts and rates only.
Design and the bar for showing any score: `designs/risk_study.md`, committed (034621d) before any result.
Code and the 2025 choice were committed (4d33beb) before the 2026 rows were run. The 2026 rows were run once. Nothing was re-tuned.

## Result

**The bar is not met. Five of the six conditions fail. No score is shown anywhere, and the deck and the Q&A keep "no risk score on the test data".**

Question studied: when a linked person is accused in a case, is the same person accused in another case within 182 days?

| | Rows | Persons | Came back within 182 days |
|---|---|---|---|
| Training (index cases Jan to Jun 2025) | 1,113 | 1,070 | 74 (6.6%) |
| Test (index cases Jan to Apr 2026) | 373 | 366 | 29 (7.8%) |

| Condition (all must hold on 2026) | Measured | Met |
|---|---|---|
| 1. At least 30 persons came back | 29 | No |
| 2. AUC at least 0.70, lower 95% bound at least 0.65 | 0.632 (0.530 to 0.719) | No |
| 3. Top 5% precision at least 3 times the base rate (23.3%) | 5.3% (1 of 19) | No |
| 4. AUC 0.03 above the earlier-case count, and top 5% precision not below it | AUC 0.632 against 0.513; top 5% 5.3% against 21.1% (4 of 19) | No |
| 5. Top band: predicted within a factor 1.5 of observed | 11.4% predicted, 10.7% observed | Yes |
| 6. AUC at least 0.60 in each district with 15 or more positives | East Godavari 0.55 (26 positives); Eluru 0.44 (3 positives, too few to count) | No |

Other measures on the 2026 rows: average precision 0.107 (model) and 0.133 (earlier-case count); top 10%: 4 of 38 for both.

## Why it fails, in plain terms

- **Most people who came back had no earlier case in the data.** 24 of the 29 had none; 311 of the 373 test rows had none. A score built on history
  has nothing to read for them. The data starts in January 2025, so history is short.
- **Few events.** 29 positives give a wide interval (0.53 to 0.72). One district (East Godavari) holds 26 of them.
- **The model was no better than chance on 2025 itself.** Cross-validated AUC on the training rows was 0.45 to 0.52 for every setting tried
  (`p21_metrics/risk_2025.json`). The 2026 figure of 0.632 is within what chance allows at this size and must not be quoted as skill.
- **Where there is history, a plain count does as well.** The four persons the earlier-case count puts on top are found by counting; that is what the
  "three or more cases in 365 days" list on the Review lists page already shows, as a list for review.
- The overall AUC (0.632) is above both district figures because the two districts have different base rates (26 of 191 against 3 of 182), and the
  model's inputs partly follow offence type, which differs by district. Within a district it does not rank people.

## Secondary study (12 months, not prospective, information only, not part of the bar)

Index cases Jan to Apr 2025 for training (759 rows, 80 positives), May to Oct 2025 for testing (957 rows, 930 persons, 104 positives, 10.9%).
Model AUC 0.634 (0.573 to 0.690), earlier-case count 0.564. Top 5%: model 12 of 48 (25.0%), count 15 of 48 (31.2%). By district: East Godavari 0.631,
Eluru 0.587. 84 of the 104 positives had no earlier case. Same picture: weak, and not better than a count at the top of the list.

## What this means

- No person-level risk score on this data. The honest statement stays: "no risk score on the test data".
- What would be needed to try again: several years of register history (so that earlier cases exist for most persons), stable person IDs in place of the
  placeholder IDs, and outcome data beyond new cases (for example convictions). Any new attempt needs its own design and bar first.
- The decision on any future score is the Department lead's. This study recommends against showing one.

Files: `src/insights/risk_study.py` (not read by any screen, no switch in the registry), `tests/test_p21.py` (invented rows),
`p21_metrics/risk_2025.json`, `risk_2026.json`, `risk_12month.json`.
