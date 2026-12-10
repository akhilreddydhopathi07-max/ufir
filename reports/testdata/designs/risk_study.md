# Design — re-appearance risk: a study, with the bar for showing any score (P21)

Written and committed on 10 Dec 2026, before any result of this study was computed. Persons are as in P13 (pseudonymised ID + village
+ mandal; placeholder IDs 4, 7 and 23 excluded) and labelled "pseudonymised records". Counts and rates only in reports. No LLM is used.

## What is already known (seen in P13, before this design)

Of 1,621 persons first seen with 12 months of follow-up, 161 (9.9%) were accused in another case within 12 months. Flagging no one is
therefore 90.1% "accurate". The proposal's ">90% accuracy" target is met by a rule that does nothing, so accuracy is not the measure
here. Nothing else about this model has been computed.

## Question

At the time a person is accused in a case, can the register tell which persons are more likely to be accused in another case soon,
well enough to be worth showing to an officer?

## Why six months, not twelve

The register runs for 22 months. A model that could really have been used must be trained only on outcomes already known on the day
it is used. With a 12-month outcome that leaves nothing to test on. So:

- **Primary study (prospective, 6 months).** Outcome: the person is accused in another case within 182 days after the index case.
  Training rows: accused entries with index cases from 1 January to 30 June 2025 (their outcomes are complete by 31 December 2025).
  Test rows: index cases from 1 January to 30 April 2026 (outcomes complete by 31 October 2026). Inputs for a test row use all cases
  before its index date. The model is fixed on 2025 and run on 2026 once.
- **Secondary (12 months, not prospective).** Index cases January–April 2025 for training and May–October 2025 for testing. The
  outcome windows of the training rows run into the test period, so this could not have been used in practice. It is reported for
  information, labelled as such, and does not count towards the bar.

## Unit, inputs, models

- **Unit:** one row per accused entry of a linked person (a person can have several index cases). Uncertainty is computed by
  resampling persons, not rows.
- **Inputs, all known on the index date:** number of earlier cases of the person (any; in the last 90 and 365 days); days since the
  previous case; offence type of the index case; whether the person was listed as arrested or to be arrested; number of co-accused;
  litres seized (log); vehicle or not; whether an earlier case was of the same offence type; whether an earlier case was at another
  station.
- **Not inputs, deliberately:** the station, village, mandal or district (a score must not rank people by where they live or by how
  much a station raids), anything about caste, religion, age or family (not in the data and never to be used), the date.
- **Models, chosen on 2025 only** by 5-fold cross-validation grouped by person, on average precision: logistic regression with
  C ∈ {0.03, 0.1, 0.3, 1}; ties to the smaller C. One simple score beside it: the **earlier-case count** (number of earlier cases, ties
  by days since the last one).

## What is reported (2026, once)

Rows, persons and positives; the base rate; AUC with a 95% interval; average precision; precision and recall among the highest 5%
and 10% of scores; the same for the earlier-case count and for random order; a calibration table in five bands; AUC within each
district. Also how many of the positives are persons with no earlier case (whom only the case characteristics can rank).

## The bar for showing a score in the interface — fixed now

A score is shown only if **all** of these hold on the 2026 test rows:

1. **Enough events to judge:** at least 30 positives in the test rows. Fewer, and the bar is not met whatever else is true.
2. **Ranking:** AUC at least 0.70, with the lower end of its 95% interval at least 0.65.
3. **Useful at the top:** among the highest 5% of scores, the share who re-appear is at least 3 times the base rate.
4. **Better than counting:** AUC at least 0.03 above the earlier-case count, and precision in the top 5% not below it.
5. **Calibrated enough:** in the highest of the five bands, the predicted and observed rates are within a factor of 1.5 of each other.
6. **Not one district only:** AUC at least 0.60 in each district that has 15 or more positives.

If any one fails: **no score is shown anywhere**, the deck and the Q&A keep "no risk score on the test data", and the report says
which condition failed and by how much. No re-tuning, no second attempt on 2026.

If all hold: still nothing is switched on in P21. The report recommends how a score could be shown (as bands "for review", with the
reasons, never a percentage about a person, never on a form), and the decision is the Department lead's.

## Limits to state with any result

- It measures being **accused again in this register**: two districts, 14 stations, detection-driven. A person who offends elsewhere,
  or is not caught, counts as "did not re-appear".
- Identity is a proxy: 183 IDs appear with more than one village, and placeholder IDs (1,920 cases) cannot be followed at all.
- The register changed how it is filled in in June 2025; the inputs above do not use section text or descriptions.
- A score about a person can harm. Even a passing score would be a prompt to review the record, not a finding about the person.
