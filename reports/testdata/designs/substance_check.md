# Design — substance check (P18, item 5)

Written and committed on 10 Dec 2026, before any result for this feature was computed. Persons are as in P13: pseudonymised ID + village + mandal, placeholder IDs 4, 7 and 23 excluded; every result is labelled "pseudonymised records". Counts only in reports. Lists are for review, never conclusions.

**What it is.** Cases where the description names two or more substances but the itemised cell lists one. Wording: "for the station to review".

**Input.** The masked description and the itemised seizure cell as stored.

**Rule.** A fixed word list per substance class (illicit liquor / arrack, jaggery wash, duty-paid liquor and beer, non-duty-paid liquor and beer, toddy, spirit, black jaggery, ganja and other narcotics), built from 2025 descriptions only. A class is *named* when one of its words appears outside a negation ("no", "not", "without") and outside a container or source phrase for another class. A case is flagged when the description names 2 or more classes and the itemised cell has items of exactly one class.

**No threshold to tune.** The word list is frozen after 2025. 2026 is counted once with the frozen list.

**Hand check.** Not asked for in the brief. Until a sample is read, the flag's precision is unknown and the report says so.
