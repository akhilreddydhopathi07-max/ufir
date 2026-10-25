# P8 — Reoffending risk model: evaluation

**Read this first.** The synthetic generator planted the reoffending process, so these numbers show that the method works end to end on our own pipeline's output — extraction → resolution → graph → features → model — **not** real-world accuracy. Real accuracy is measured in the pilot, against the Department's >90 % target, on officers' records. The test set is small (see n below); the confidence intervals are wide and should be read as such.

## Usage guardrails

* The score helps officers **prioritise review and follow-up** (which files to re-read, whom to check on, which leads to corroborate). It is **never a basis for arrest, detention, bail opposition or any adverse action on its own**.
* Officers see **every factor** behind a score, in English and Telugu, and can **contest** any of them (a wrong merge, a stale lead, a case later closed); a contested factor is removed and the score recomputed.
* Every score is **logged in the audit trail** (data/ufir.db `risk_scores`: person, cutoff, score, band, factors, model version, time) together with every officer action taken on it.
* The model does **not** use village or residence, father's / husband's name, age, gender, caste, religion, community or any proxy for them (including name tokens), phone numbers, or the identity of the home district.

## Design

* **Unit:** a resolved person who is accused in at least one case before the cutoff. **Cutoffs:** 1 Jan / 1 Jul. Train 2022-01-01, 2022-07-01, 2023-01-01, 2023-07-01; test 2024-01-01, 2024-07-01, 2025-01-01 (each with a complete 12-month follow-up; data end 2026-09-28).
* **As-of snapshots:** for every cutoff the store is cut to cases with an FIR date before the cutoff and, within them, documents dated before the cutoff; identity resolution, P6b triage merges and the network graph are re-run on that snapshot with the deployed P6 code. A later case can therefore not merge spellings, link groups or add facts to an earlier score (tested). A snapshot that includes every document reproduces the deployed resolution and networks exactly (checked).
* **Features (from our pipeline only):** prior case count, days since last case, stations and districts spanned, counts by offence type (from seizure facts), litres of liquor / wash and kg of ganja seized, highest NDPS quantity band (thresholds from the verified notification in the P7 index), distinct co-accused, membership and size of a detected network, uncorroborated leads naming the person, cases with a vehicle. Never from ground_truth.json or the generator's precomputed features.
* **Not used — fairness design choice:** village/residence, father's or husband's name, age, gender, caste, religion, community or proxies (incl. name tokens), phone numbers, home-district identity. District is used only to slice the evaluation below. Identity resolution (P6) does use village, relation name and age to decide whether two spellings are one person — that is identification, not scoring; the scorer never reads them (tested: scrambling them after resolution leaves every feature unchanged).
* **Labels:** 1 if the deployed resolved person is accused in a case with FIR date in [cutoff, cutoff + 12 months) — from our resolved records, as a deployed system would learn it.
* **Model choice and threshold — training data only.** Person-grouped 5-fold CV on the training cutoffs chose the configuration (logistic regression: compact features, L2 C = 0.03; forest: 500 trees, min leaf 3, full features) and the operating threshold that maximises F1 on out-of-fold scores (logistic regression: 0.218). The test cutoffs were then scored once.

## Test-set results (held out: 2024-01-01, 2024-07-01, 2025-01-01)

n = 287 person-cutoffs from 108 people; 65 reoffended within 12 months (prevalence 0.23). Brackets: 95 % CI from 2000 person-clustered bootstrap resamples.

| System | Accuracy | Precision | Recall | F1 | ROC-AUC |
|---|---|---|---|---|---|
| **Logistic regression (model)** | 0.767 [0.70–0.83] | 0.491 [0.37–0.60] | 0.800 [0.68–0.93] | 0.608 [0.50–0.70] | 0.821 [0.75–0.89] |
| Rule baseline: ≥ 2 prior cases | 0.770 [0.70–0.83] | 0.493 [0.35–0.63] | 0.554 [0.39–0.72] | 0.522 [0.39–0.64] | 0.694 [0.61–0.78] |
| Baseline: predict no reoffence | 0.773 [0.69–0.84] | n/a | 0.000 [0.00–0.00] | 0.000 [0.00–0.00] | 0.500 [0.50–0.50] |
| Random forest (comparison) | 0.373 [0.29–0.46] | 0.265 [0.19–0.35] | 1.000 [1.00–1.00] | 0.419 [0.32–0.52] | 0.796 [0.73–0.86] |

Precision is undefined for the no-reoffence baseline (it flags nobody); its ROC-AUC is 0.5 by construction.

**Confusion matrix — logistic regression on the test cutoffs**

| | predicted: reoffend | predicted: no |
|---|---|---|
| **actually reoffended** | 52 | 13 |
| **did not** | 54 | 168 |

### Review budget fixed at 20 % (P9a)

The budget was fixed at 20 % **before** this figure was computed, on the same stored test predictions (no re-tuning): at each test cutoff officers review the 20 % of scored persons with the highest scores (rounded up; ties at the boundary shared in expectation). Recall @ top 20 % = share of all reoffenders inside the reviewed lists; precision = share of reviewed persons who reoffended.

| System | Reviewed | Reoffenders caught | Recall @ top 20 % | Precision within the 20 % |
|---|---|---|---|---|
| **Logistic regression (model)** | 58 | 29.5 of 65 | 0.454 [0.35–0.67] | 0.509 [0.39–0.69] |
| Rule baseline: prior-case count | 58 | 29.0 of 65 | 0.446 [0.34–0.59] | 0.500 [0.35–0.63] |
| Baseline: no score (random order) | 58 | 13.2 of 65 | 0.202 [0.20–0.21] | 0.227 [0.15–0.30] |
| Random forest (comparison) | 58 | 30.0 of 65 | 0.462 [0.35–0.59] | 0.517 [0.34–0.67] |

At the same review effort the model finds 45% of reoffenders and the prior-case count 45%. Note that the headline recall (0.80 vs 0.55) compares different review loads: at its threshold the model flags 37% of persons, the ≥ 2-priors rule 25%; the 20 % budget is the like-for-like comparison.

Model minus rule baseline (paired person-clustered bootstrap): ROC-AUC +0.127 [+0.07, +0.19], F1 +0.086 [-0.01, +0.18].

### Reading the numbers

1. **Accuracy cannot separate the systems.** 77% of test person-cutoffs did not reoffend, so flagging nobody already scores 0.77; the model scores 0.77. Its gain shows in recall (0.80 vs 0.55 for the rule) and in ranking (ROC-AUC +0.13 over the rule; the CI excludes 0). The F1 gain over the rule (+0.09) is not statistically clear on this test set (CI crosses 0).
2. **Against the brief's >90 % target:** accuracy here is 0.77, below 90 % and no better than flagging nobody. At a 23% base rate accuracy is the wrong yardstick for a prioritisation tool; we propose the pilot states the target as recall of reoffenders within a fixed review budget and precision of the high band, reported with accuracy — and measures it on real records.
3. **Precision 0.49:** about 5 in 10 high-band people were accused again within a year. Useful for deciding whose file to re-read first; not a determination about anyone.
4. **Training CV ROC-AUC (0.65) is below test (0.82).** By 2024 the record holds more history per person — more repeat cases and detected networks — so the same features carry more signal than at the 2022–23 training cutoffs. The strict check below (training only on cutoffs whose follow-up had closed by 2024-01-01) reaches ROC-AUC 0.76.
5. **The random forest** ranks reasonably (ROC-AUC 0.80) but its training-CV threshold (0.032) flags 85% of test person-cutoffs (precision 0.27): its out-of-fold training scores carried too little signal to place an operating point. It is reported, not used.

## Per-district check (fairness)

District = district of the person's most recent case before the cutoff. Small groups — read the direction, not the decimals.

| District | n | reoffended | Accuracy | Precision | Recall (TPR) | False-positive rate | F1 | ROC-AUC | rule-baseline F1 |
|---|---|---|---|---|---|---|---|---|---|
| East Godavari | 90 | 20 | 0.800 | 0.533 | 0.800 | 0.200 | 0.640 | 0.839 | 0.486 |
| Guntur | 117 | 28 | 0.735 | 0.471 | 0.857 | 0.303 | 0.608 | 0.819 | 0.523 |
| Krishna | 80 | 17 | 0.775 | 0.480 | 0.706 | 0.206 | 0.571 | 0.807 | 0.556 |

False-positive rate ranges 0.20–0.30 and recall 0.71–0.86 across districts (gaps of 0.10 and 0.15). With only 17–28 reoffenders per district, differences of this size cannot be separated from sampling noise on this test set; the pilot should monitor the same two rates per district and station, with a pre-agreed tolerance, before any wider use.

## Training cross-validation (the only data used to choose)

| Model | Feature set | Setting | CV ROC-AUC | CV F1 at its threshold | threshold |
|---|---|---|---|---|---|
| logistic_regression | full | C = 0.03 | 0.575 | 0.392 | 0.176 |
| logistic_regression | full | C = 0.1 | 0.564 | 0.396 | 0.110 |
| logistic_regression | full | C = 0.3 | 0.547 | 0.371 | 0.086 |
| logistic_regression | full | C = 1.0 | 0.538 | 0.360 | 0.067 |
| logistic_regression | compact | C = 0.03 | 0.649 | 0.421 | 0.218 |
| logistic_regression | compact | C = 0.1 | 0.635 | 0.419 | 0.160 |
| logistic_regression | compact | C = 0.3 | 0.630 | 0.438 | 0.223 |
| logistic_regression | compact | C = 1.0 | 0.630 | 0.435 | 0.236 |
| random_forest | full | min leaf = 3 | 0.590 | 0.398 | 0.032 |
| random_forest | full | min leaf = 5 | 0.579 | 0.408 | 0.201 |
| random_forest | full | min leaf = 10 | 0.562 | 0.402 | 0.085 |
| random_forest | full | min leaf = 20 | 0.555 | 0.384 | 0.196 |

The compact feature set was defined after a look at training-set signal (never test), so its CV figure is mildly optimistic; the test cutoffs are the unbiased check.

**Logistic-regression coefficients** (standardised features; positive = raises risk): in_network +0.24, n_leads +0.19, max_ndps_band +0.17, liquor_litres +0.14, n_vehicle_cases +0.08, n_districts +0.08, days_since_last_case -0.06, n_prior_cases +0.00

## Strict deployment check

Labels of the late-2023 training cutoffs look 12 months ahead into 2024, which overlaps the test period. A system deployed on 2024-01-01 could only have trained on cutoffs up to 2023-01-01 (126 rows). Re-running the same training-only selection on those rows (compact features, C = 1.0, threshold 0.153) gives on the same test cutoffs: ROC-AUC 0.763, F1 0.483, precision 0.349, recall 0.785 — compare with the headline model above.

## Pipeline labels vs data/reoffence_labels.csv (evaluation only)

Resolved persons were mapped to the generator's canonical person ids by the majority of their mentions (ground truth read only here).

| Cutoffs | reference rows | matched | agreement | Cohen's κ | ref 1 / pipeline 0 | ref 0 / pipeline 1 | extra rows from persons still split at the cutoff |
|---|---|---|---|---|---|---|---|
| train | 181 | 180 | 0.917 | 0.743 | 4 | 11 | 14 |
| test | 263 | 259 | 0.954 | 0.867 | 0 | 12 | 26 |
| all | 444 | 439 | 0.939 | 0.819 | 4 | 23 | 40 |

Agreement 0.939 (κ 0.82) over 439 matched person-cutoffs. The disagreements are inherited from identity resolution, not from the label rule: a resolved person that wrongly absorbs a namesake picks up that person's later case (reference 0, pipeline 1: 23), and a later case resolved to a different person is missed (reference 1, pipeline 0: 4). The model was trained and tested on pipeline labels — the labels a deployed system would actually have.

## Explanations

Each score lists its top three risk-raising factors, computed from the model itself: coefficient × standardised value, relative to the average training person, with related features merged into one sentence (prior cases + districts + stations; network membership + size). See reports/sample_risk_cards.md.

## Risk bands (P9a: rank-based)

Bands are ranks, not probabilities: within the district of the person's most recent case, **High = top 10 % of scored persons, Medium = next 20 %, Low = the rest**. A card reads e.g. "High — top 4 % in Krishna" next to the score. Ranking within the district keeps each district's review list proportionate to its own caseload. On the test cutoffs (banded per cutoff and district): High 21 of 33 reoffended (64%); Medium 25 of 57 reoffended (44%); Low 19 of 197 reoffended (10%).

## Current scores

As of 2026-10-25: 153 accused persons scored with model risk-lr-27f2bdab27 — 17 high, 31 medium, 105 low (rank-based, per district). Stored with their factors, district rank and band in data/ufir.db `risk_scores` (purpose = 'current'); the 287 test-cutoff scores are stored with purpose = 'test_evaluation'.
