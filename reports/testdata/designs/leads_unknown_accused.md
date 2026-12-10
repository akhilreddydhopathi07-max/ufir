# Design — leads for cases with no named accused (P18, item 2)

Written and committed on 10 Dec 2026, before any result for this feature was computed. Persons are as in P13: pseudonymised ID + village + mandal, placeholder IDs 4, 7 and 23 excluded; every result is labelled "pseudonymised records". Counts only in reports. Lists are for review, never conclusions.

**What it is.** For a case with no named accused, the accused of earlier detected cases of the same offence type nearby and recently, shown as "lead for review, not evidence".

**Method.** For a target case, candidates are persons accused in cases that are (a) the same offence type, (b) dated strictly before the target, within T days, (c) within D km. Candidates are ranked by number of qualifying earlier cases, then by the most recent date, then by distance. The top 10 are shown.

**Parameters, chosen on 2025 only.** D ∈ {0.5, 1, 2, 5} km and T ∈ {30, 90, 180, 365} days. Start from the brief's 1 km and 30 days. Choose the pair with the highest recall in the top 10 on 2025 whose median list length is 10 or fewer; ties go to the smaller window.

**How it is scored.** Take cases whose accused is known. Hide the accused. Build leads from earlier cases only. A hit is the hidden person appearing in the top 3 or top 10.
- Reported over all such cases, and over the *reachable* ones (the person has at least one earlier case anywhere), because a first-time accused can never be a lead.
- 2025 targets use 2025 history. 2026 targets use all earlier cases (2025 and 2026). 2026 is run once.

**Baselines.** (1) *Station regulars*: the persons with the most earlier cases of that offence type in the same station, top 3 and top 10. (2) Random persons from the station's earlier cases.

**Bar for showing it.** It must beat the station-regulars baseline on recall in the top 10 on 2026. If it does not, the report says so and recommends dropping or reframing; no re-tuning.

**Limits to state with the result.** Coordinates are often shared points and not premises (see the coordinate check), so "within D km" is coarser than it sounds. Identity is a proxy. A lead is never shown outside the viewer's scope.
