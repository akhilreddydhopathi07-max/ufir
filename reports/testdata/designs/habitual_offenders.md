# Design — habitual-offender list (P18, item 3)

Written and committed on 10 Dec 2026, before any result for this feature was computed. Persons are as in P13: pseudonymised ID + village + mandal, placeholder IDs 4, 7 and 23 excluded; every result is labelled "pseudonymised records". Counts only in reports. Lists are for review, never conclusions.

**What it is.** Persons accused in 3 or more cases whose dates fall inside some 365-day span, with their cases and offence types. Station-scoped: only cases the viewer may see are counted and shown.

**Rules, fixed here.** Window: any span of 365 days (first to third case ≤ 365 days). Also reported: persons with 2 or more cases in such a span. Arrested and to-be-arrested entries both count as accused.

**Legal note shown with the list.** The repeat-offence provisions already in the verified index — A.P. Excise Act s.44 and A.P. Prohibition Act s.25A — with their text, and the line "for legal-cell review; the register does not record convictions". u-FIR does not say either provision applies.

**No tuning and no split**: a count. Reported: persons at 3+ and at 2+, overall and per station.

**Limits.** "Same person" is the P13 proxy. 183 IDs appear with more than one village, so some people are split and the counts are a lower bound; the three placeholder IDs are excluded, so some repeat accused are missed entirely.
