# Design — movement: where the accused live and where the cases are (P19, item 2)

Written and committed on 10 Dec 2026, before any result for this feature was computed. Persons are as in P13 (pseudonymised ID + village + mandal; placeholder IDs 4, 7 and 23 excluded) and labelled "pseudonymised records". Counts only in reports. Lists are for review, never conclusions. Text is read after masking (P18b rules).

**What it is.** For each accused entry the register gives the accused's village and mandal (R/o) and the case gives the place of offence. Where the two mandals differ, that is one *movement*. The screen shows mandal-to-mandal flows as a table and one drawing.

**Rules, fixed here.** One count per accused entry (arrested or to be arrested). Entries with placeholder IDs are included, because the village is recorded for the entry and not for the ID; this is stated. Names are compared after lower-casing and removing spaces and punctuation. A flow is shown only when it has 5 or more entries, on every screen and export (changed from 3 to 5 in P19b, as in the brief; a display rule, not a tuned parameter). A point for a mandal is the average coordinate of the cases whose place of offence is in it; a residence mandal with no case of its own has no point and appears in the table only.

**Scope.** A flow is counted from the cases the viewer may see.

**No tuning and no split**: a description. Reported: entries with residence and offence mandal the same or different, the number of flows of 5 or more, the share of entries whose residence mandal has no case in the register, per year.

**Limits.** Residence is the village written in the register, not verified. A flow says where accused came from, not how liquor moved. Spelling variants split flows, so the counts are a lower bound.
