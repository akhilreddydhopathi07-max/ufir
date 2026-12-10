# Design — register health page per station (P18, item 7)

Written and committed on 10 Dec 2026, before any result for this feature was computed. Persons are as in P13: pseudonymised ID + village + mandal, placeholder IDs 4, 7 and 23 excluded; every result is labelled "pseudonymised records". Counts only in reports. Lists are for review, never conclusions.

**What it is.** One page per station (district and HQ see their stations) with the count of each check, worded "for the station to review":
1. pending arrests by age band;
2. cases with no named accused, and how many have at least one lead;
3. quantity differences (only if the quantity check passes its bar);
4. substance differences;
5. cases on a coordinate shared with a differently described place, and heavy shared points;
6. from P13, as already reported to the Department: accused cells holding non-name values, section spellings outside the common patterns, rule citations with no text supplied.

**Rules.** Counts only on the page; a click opens the list, masked and scoped. Nothing here is called an error. No ranking of stations against each other and no score.

**No tuning.** The page only adds up the checks above; each check's own design governs how it is computed.
