# Design — yield by detecting unit (P19, item 6; HQ only)

Written and committed on 10 Dec 2026, before any result for this feature was computed. Persons are as in P13 (pseudonymised ID + village + mandal; placeholder IDs 4, 7 and 23 excluded) and labelled "pseudonymised records". Counts only in reports. Lists are for review, never conclusions. Text is read after masking (P18b rules).

**What it is.** The "Detected by" column names the unit that made the detection (station SHO, ESTF, ENF, STF, DPEO, AC and their variants; 13 spellings in 2025). The screen gives, per kind of unit and per offence type: cases, litres per case (median), share of cases with an arrest, share with a vehicle, share with no named accused.

**Rules.** Unit kind = the text before the first comma, upper-cased, with the spellings in the 2025 data mapped to: SHO, ESTF, ENF, AC ENF, STF, DPEO, AC, other. Shown to HQ only. Every screen and export carries: "descriptive, not a performance appraisal". No ranking, no score, no comparison of named stations.

**No tuning and no split.** Reported per year for information.

**Limits.** Units take different kinds of case; a difference between units is not a difference in performance.
