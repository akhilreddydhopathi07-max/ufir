# Design — quantity check on bottled-liquor cases (P18, item 4)

Written and committed on 10 Dec 2026, before any result for this feature was computed. Persons are as in P13: pseudonymised ID + village + mandal, placeholder IDs 4, 7 and 23 excluded; every result is labelled "pseudonymised records". Counts only in reports. Lists are for review, never conclusions.

**What it is.** For bottled-liquor cases, read bottle size and number of bottles from the description and compare the implied litres with the litres recorded. Both values are shown, with the words that were read highlighted. Wording on screen: "for the station to review".

**Input.** The description **after the P13 masking step** (the stored text), never the raw cell.

**Reading rule.** Offence types: Duty Paid and Non-Duty Paid liquor and beer. Patterns: a count followed by a bottle word (bottles, btls, nos, tins, cans as used in the register) and a size in ml or litres, in either order; sizes limited to the sizes that occur at least 5 times in 2025. Implied litres = sum of count × size. A description is *readable* when every quantity phrase in it is parsed; otherwise it is left out, not guessed.

**Tolerance, chosen on 2025 only.** Relative tolerance from {1%, 2%, 5%, 10%} with an absolute floor from {0.05, 0.1, 0.2} L. Choose the smallest pair after which the next step raises the agreement rate by less than one percentage point.

**Hand check.** A random 30 of the flagged 2025 cases (seed 20261210) are read locally from the masked descriptions and classed as *reading error* (the rule misread the text) or *entry difference* (the text and the recorded litres really differ). Counts only are reported.

**2026, once.** Readable share, agree, differ.

**Bar for showing it.** If more than 6 of the 30 hand-checked flags are reading errors, the check is not shown as a flag; the report recommends fixing the rule after the presentation or dropping it.
