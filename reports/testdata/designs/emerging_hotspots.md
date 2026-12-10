# Design — where next: area ranking and emerging areas (P19, item 1)

Written and committed on 10 Dec 2026, before any result for this feature was computed. Persons are as in P13 (pseudonymised ID + village + mandal; placeholder IDs 4, 7 and 23 excluded) and labelled "pseudonymised records". Counts only in reports. Lists are for review, never conclusions. Text is read after masking (P18b rules).

**What it is.** For the coming month, a ranked list of areas where cases are most likely, and a short list of areas where cases have recently risen. Two kinds of area are ranked side by side and scored the same way:
- **map cells**: a square grid over the recorded coordinates;
- **villages**: the village and mandal named in the place cell (the P13 locality), which does not depend on the coordinates.

**Why both.** 45% of cases share a coordinate with another case and 293 shared points carry more than one village, so a map cell may be a recording habit and not a place. The village name is typed by the officer for each case.

**Score.** For a forecast month M and an area, score = sum over earlier cases in the area of 0.5^(age in months / h), using only cases dated before the first day of M. All offence types together, and separately for the three commonest types.

**Parameters, chosen on 2025 only.** Half-life h ∈ {1, 2, 3, 6, 12} months; cell size ∈ {1, 2, 5} km. Forecast months April to December 2025, history from January 2025. Choose the pair with the highest mean hit rate in the top 20 areas; ties go to the shorter half-life and the smaller cell.

**How it is scored.** For each forecast month: *hit rate* = share of that month's cases that fall in the top-k areas (k = 20, and k = 5% of the areas seen so far). *Index* (PAI-style) = hit rate ÷ (k ÷ number of areas with at least one earlier case). For map cells this is the usual Predictive Accuracy Index with "area" taken as the cells ever used, not the whole district, and this is stated wherever the number is shown. A case in an area never seen before counts as a miss.

**Baselines.** (1) *Last 3 months*: count of cases in the area in the 3 months before M. (2) *All history*: count of all earlier cases. (3) Random areas (expected hit rate = k ÷ areas, index 1).

**2026, once.** Forecast months January to October 2026, each using all earlier cases, with the 2025 parameters.

**Bar.** The score is shown as the ranking only if, on 2026, its mean top-20 hit rate is at least that of both baselines for that kind of area. If not, the screen shows the better baseline, named as such, and the report says so. No re-tuning.

**Which is more reliable.** Stated in the report from three 2026 numbers for each kind of area: top-20 hit rate, index, and month-to-month spread (standard deviation of the hit rate). The answer is whatever those numbers say.

**Emerging areas (fixed rule, no tuning).** As of a date: an area with 3 or more cases in the last 90 days and at least twice as many as in the 90 days before. Checked on 2026 month starts: the share of flagged areas with at least one case in the following month, beside the same share for all areas with 3 or more cases in the last 90 days.

**Limits.** A ranking of where cases were *detected*: it follows where raids were made. It is not a forecast of where offences occur. Shown as "areas for review".

**Note on what has been seen.** The P13 hotspot clusters were built from all cases and their 2026 ranking test was seen in P13. This design uses a different unit and method and takes nothing from that result.
