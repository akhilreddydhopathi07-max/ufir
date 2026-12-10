# Design — spike alerts (P19, item 7)

Written and committed on 10 Dec 2026, before any result for this feature was computed. Persons are as in P13 (pseudonymised ID + village + mandal; placeholder IDs 4, 7 and 23 excluded) and labelled "pseudonymised records". Counts only in reports. Lists are for review, never conclusions. Text is read after masking (P18b rules).

**What it is.** A notice when a station's cases of one offence type over the last 4 weeks are well above its own recent level.

**Method.** For a station and offence type, as of a date: observed = cases in the last 28 days; expected = cases in the 182 days before that, scaled to 28 days. Alert when the Poisson probability of seeing at least the observed count, given the expected, is below α and the observed count is at least 5. Evaluated every Monday.

**Parameter, chosen on 2025 only.** α ∈ {0.01, 0.005, 0.001}. Choose the largest α that gives, on 2025 Mondays from July (so that six months of history exist), no more than one alert *start* per station per quarter on average. An alert start is an alert on a Monday with none the Monday before.

**2026, once.** Alert starts per station and offence type, with the 2025 α.

**What cannot be measured.** There is no record of which rises were real, so there is no precision figure. Reported instead: how many alert starts there were, and for how many the following 28 days stayed above the expected level. The screen says "more cases were recorded than usual; this may be a drive, a backlog entered late, or a real rise".
