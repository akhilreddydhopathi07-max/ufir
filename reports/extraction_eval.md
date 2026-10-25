# Extraction evaluation — rules provider (no LLM)

Dev set: cases dated 2021–2023 (153 cases, 512 documents) — rules were written on these.
Test set: cases dated 2024–2026 (147 cases, 505 documents) — never inspected while writing rules.
Confidence threshold: 0.8. Language-mode detection accuracy: dev 0.998, test 0.998.

## Overall (document-level, micro-averaged)

| Field | Dev P | Dev R | Dev F1 | **Test P** | **Test R** | **Test F1** | Test TP/FP/FN |
|---|---|---|---|---|---|---|---|
| persons | 1.000 | 1.000 | 1.000 | **1.000** | **0.988** | **0.994** | 1191/0/15 |
| roles | 1.000 | 1.000 | 1.000 | **0.999** | **0.988** | **0.993** | 1190/1/15 |
| vehicles | 1.000 | 1.000 | 1.000 | **1.000** | **1.000** | **1.000** | 208/0/0 |
| phones | 1.000 | 1.000 | 1.000 | **1.000** | **1.000** | **1.000** | 79/0/0 |
| places | 1.000 | 0.984 | 0.992 | **1.000** | **0.992** | **0.996** | 245/0/2 |
| seizure_quantities | 1.000 | 1.000 | 1.000 | **1.000** | **1.000** | **1.000** | 202/0/0 |
| sections | 1.000 | 1.000 | 1.000 | **1.000** | **1.000** | **1.000** | 609/0/0 |
| dates | 1.000 | 1.000 | 1.000 | **1.000** | **1.000** | **1.000** | 560/0/0 |

## Test set by language mode (F1, with P/R)

| Field | English | Mixed (transliterated) | Telugu script |
|---|---|---|---|
| persons | 0.996 (1.00/0.99, n=647) | 0.995 (1.00/0.99, n=405) | 0.980 (1.00/0.96, n=154) |
| roles | 0.995 (1.00/0.99, n=646) | 0.995 (1.00/0.99, n=405) | 0.980 (1.00/0.96, n=154) |
| vehicles | 1.000 (1.00/1.00, n=118) | 1.000 (1.00/1.00, n=66) | 1.000 (1.00/1.00, n=24) |
| phones | 1.000 (1.00/1.00, n=43) | 1.000 (1.00/1.00, n=24) | 1.000 (1.00/1.00, n=12) |
| places | 0.996 (1.00/0.99, n=114) | 0.995 (1.00/0.99, n=100) | 1.000 (1.00/1.00, n=33) |
| seizure_quantities | 1.000 (1.00/1.00, n=110) | 1.000 (1.00/1.00, n=72) | 1.000 (1.00/1.00, n=20) |
| sections | 1.000 (1.00/1.00, n=323) | 1.000 (1.00/1.00, n=227) | 1.000 (1.00/1.00, n=59) |
| dates | 1.000 (1.00/1.00, n=315) | 1.000 (1.00/1.00, n=184) | 1.000 (1.00/1.00, n=61) |

## Dev set by language mode (F1)

| Field | English | Mixed | Telugu |
|---|---|---|---|
| persons | 1.000 | 1.000 | 1.000 |
| roles | 1.000 | 1.000 | 1.000 |
| vehicles | 1.000 | 1.000 | 1.000 |
| phones | 1.000 | 1.000 | 1.000 |
| places | 0.992 | 0.989 | 1.000 |
| seizure_quantities | 1.000 | 1.000 | 1.000 |
| sections | 1.000 | 1.000 | 1.000 |
| dates | 1.000 | 1.000 | 1.000 |

## Review load and auto-acceptance (test set)

- Scored facts: 3149; auto-accepted (confidence ≥ 0.8): 2909; below threshold: 240
- **Officer review load: 7.6 % of facts** go to the review queue
- **Precision of auto-accepted facts: 1.0**; precision of facts sent to review: 1.0

| Field | Auto-accepted | Auto precision | Needs review | Review precision |
|---|---|---|---|---|
| person | 952 | 1.0 | 239 | 1.0 |
| vehicles | 208 | 1.0 | 0 | None |
| seizure_quantities | 202 | 1.0 | 0 | None |
| sections | 609 | 1.0 | 0 | None |
| dates | 560 | 1.0 | 0 | None |
| phones | 79 | 1.0 | 0 | None |
| places | 244 | 1.0 | 1 | 1.0 |
| seizure_items | 55 | 1.0 | 0 | None |

## P5 → P5b hardening: before / after (test set, 2024–2026)

P5 anchored names and places on capitalisation and sections on punctuation; P5b anchors on cue words, structure and terminator words, tolerates missing punctuation in section references, and lowers confidence on degraded evidence (no capitalisation, typo'd cue word, cue-only name without relation/village/age, fragment or repeated-letter tokens). P6 then removed the near-duplicate-spelling penalties from extraction (identity is resolved in src/resolve, not penalised at extraction) and fixed two misapplied penalties (officer names never carry attributes; 'madhyavarthulu' is a legitimate cue, not a typo of 'mediators'). Tuned only on corrupted copies of the 2021–2023 dev set with a different typo seed; the test set is run once per task, after tuning — the P6 re-run is a re-measurement, not a re-tune.

| Field | Clean P5 → P5b | lowercase P5 → P5b | no punctuation P5 → P5b | 3 % typos P5 → P5b |
|---|---|---|---|---|
| persons F1 | 0.994 → 0.994 | 0.211 → 0.994 | 0.863 → 0.951 | 0.810 → 0.864 |
| roles F1 | 0.994 → 0.993 | 0.211 → 0.993 | 0.889 → 0.959 | 0.829 → 0.916 |
| vehicles F1 | 1.000 → 1.000 | 1.000 → 1.000 | 1.000 → 1.000 | 0.949 → 0.949 |
| phones F1 | 1.000 → 1.000 | 1.000 → 1.000 | 1.000 → 1.000 | 1.000 → 1.000 |
| places F1 | 0.996 → 0.996 | 0.000 → 0.996 | 0.803 → 0.996 | 0.688 → 0.698 |
| seizure_quantities F1 | 1.000 → 1.000 | 1.000 → 1.000 | 0.904 → 1.000 | 0.925 → 0.925 |
| sections F1 | 1.000 → 1.000 | 0.949 → 1.000 | 0.379 → 1.000 | 0.790 → 0.835 |
| dates F1 | 1.000 → 1.000 | 1.000 → 1.000 | 0.905 → 0.978 | 0.906 → 0.909 |

| Corruption | auto-accept precision P5 → P5b | review load (% facts below threshold) P5 → P5b |
|---|---|---|
| clean | 1.0 → 1.0 | 0.5 → 7.6 |
| lowercase | 0.983 → 1.0 | 0.9 → 41.7 |
| no_punctuation | 0.912 → 0.998 | 0.7 → 8.1 |
| typos_3pct | 0.926 → 0.931 | 1.0 → 13.9 |

Reading the table: the hardening goal was auto-accept precision ≥ 0.98 under every corruption, with the cost paid as a larger, honestly reported review queue rather than as silently wrong facts. The review load on clean text rose too, because the penalties cannot tell a legitimate spelling variant from a typo without officer feedback — that calibration is pilot work.

## Robustness probe (test set, synthetic perturbations)

The synthetic records are generated from a finite set of station templates, so clean-text scores measure template coverage more than real-world robustness. The same documents were re-run after three deliberate corruptions. These numbers are the honest ceiling-breakers.

| Field | Clean F1 | lowercase | no punctuation | 3 % typos |
|---|---|---|---|---|
| persons | 0.994 | 0.994 | 0.951 | 0.864 |
| roles | 0.993 | 0.993 | 0.959 | 0.916 |
| vehicles | 1.000 | 1.000 | 1.000 | 0.949 |
| phones | 1.000 | 1.000 | 1.000 | 1.000 |
| places | 0.996 | 0.996 | 0.996 | 0.698 |
| seizure_quantities | 1.000 | 1.000 | 1.000 | 0.925 |
| sections | 1.000 | 1.000 | 1.000 | 0.835 |
| dates | 1.000 | 1.000 | 0.978 | 0.909 |

| Perturbation | % facts below threshold | precision of auto-accepted |
|---|---|---|
| clean | 7.6 | 1.0 |
| lowercase | 41.7 | 1.0 |
| no_punctuation | 8.1 | 0.998 |
| typos_3pct | 13.9 | 0.931 |

## Seizures by offence type — P5c narrative decoy rule, before → after

Narrative decoy FIRs say that the decoy bought liquor with marked notes but never how much; the P5 seizure rule is quantity-anchored, so those cases had no seizure fact at all. P5c records such seizures with quantity *not stated* (never a guessed number), corroborated by the diaries' "sample of X sold to the decoy". Rules written on the 2021–2023 decoy documents only; the 2024–2026 test set below was run once, after the rules were frozen. `seizure items` is case-level (seized item classes vs ground truth) — the only way to score a seizure whose quantity is not written; `quantities` is the document-level quantity metric (unchanged by P5c: the quantities are simply not in these documents).

### Test 2024–2026

| Offence type | cases | cases with a seizure fact | item precision | item recall | quantity F1 | auto-accepted item precision |
|---|---|---|---|---|---|---|
| ALL | 147 | 137 → 147 | 1.000 → 1.000 | 0.884 → 1.000 | 1.000 → 1.000 | 1.0 → 1.0 |
| decoy | 15 | 5 → 15 | 1.000 → 1.000 | 0.333 → 1.000 | 1.000 → 1.000 | 1.0 → 1.0 |
| ganja | 24 | 24 → 24 | 1.000 → 1.000 | 1.000 → 1.000 | 1.000 → 1.000 | 1.0 → 1.0 |
| id_arrack | 29 | 29 → 29 | 1.000 → 1.000 | 1.000 → 1.000 | 1.000 → 1.000 | 1.0 → 1.0 |
| ndpl_transport | 38 | 38 → 38 | 1.000 → 1.000 | 1.000 → 1.000 | 1.000 → 1.000 | 1.0 → 1.0 |
| sale_without_licence | 23 | 23 → 23 | 1.000 → 1.000 | 1.000 → 1.000 | 1.000 → 1.000 | 1.0 → 1.0 |
| wash_destruction | 18 | 18 → 18 | 1.000 → 1.000 | 1.000 → 1.000 | 1.000 → 1.000 | 1.0 → 1.0 |

### Dev 2021–2023

| Offence type | cases | cases with a seizure fact | item precision | item recall | quantity F1 | auto-accepted item precision |
|---|---|---|---|---|---|---|
| ALL | 153 | 143 → 153 | 1.000 → 1.000 | 0.890 → 1.000 | 1.000 → 1.000 | 1.0 → 1.0 |
| decoy | 14 | 4 → 14 | 1.000 → 1.000 | 0.286 → 1.000 | 1.000 → 1.000 | 1.0 → 1.0 |
| ganja | 27 | 27 → 27 | 1.000 → 1.000 | 1.000 → 1.000 | 1.000 → 1.000 | 1.0 → 1.0 |
| id_arrack | 32 | 32 → 32 | 1.000 → 1.000 | 1.000 → 1.000 | 1.000 → 1.000 | 1.0 → 1.0 |
| ndpl_transport | 34 | 34 → 34 | 1.000 → 1.000 | 1.000 → 1.000 | 1.000 → 1.000 | 1.0 → 1.0 |
| sale_without_licence | 18 | 18 → 18 | 1.000 → 1.000 | 1.000 → 1.000 | 1.000 → 1.000 | 1.0 → 1.0 |
| wash_destruction | 28 | 28 → 28 | 1.000 → 1.000 | 1.000 → 1.000 | 1.000 → 1.000 | 1.0 → 1.0 |

### Test set under corruption (decoy / all cases, item recall and auto-accepted item precision)

| Corruption | decoy item recall | decoy auto precision | all-case item recall | all-case auto precision |
|---|---|---|---|---|
| lowercase | 0.333 → 1.0 | 1.0 → 1.0 | 0.884 → 1.0 | 1.0 → 1.0 |
| no_punctuation | 0.333 → 1.0 | 1.0 → 1.0 | 0.884 → 1.0 | 1.0 → 1.0 |
| typos_3pct | 0.267 → 0.867 | 0.889 → 0.977 | 0.779 → 0.884 | 0.983 → 0.986 |
