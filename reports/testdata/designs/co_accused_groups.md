# Design — co-accused groups (P19, item 4)

Written and committed on 10 Dec 2026, before any result for this feature was computed. Persons are as in P13 (pseudonymised ID + village + mandal; placeholder IDs 4, 7 and 23 excluded) and labelled "pseudonymised records". Counts only in reports. Lists are for review, never conclusions. Text is read after masking (P18b rules).

**What it is.** The groups of pseudonymised accused linked by being accused in the same case, already computed in the store (P13: placeholder IDs removed, places not used as links). P19 adds a v2 screen: a table of groups and one drawing of the chosen group.

**Rules.** Uses the service's existing, scoped group functions unchanged: a viewer sees a group only through cases in scope. The drawing shows persons as points and a line for each shared case. Label on the screen: "accused in the same case; not evidence of an organisation".

**No tuning.** Reported: number of groups by size, groups spanning more than one station.
