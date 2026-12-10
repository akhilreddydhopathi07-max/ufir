# Design — pending-arrest list (P18, item 1)

Written and committed on 10 Dec 2026, before any result for this feature was computed. Persons are as in P13: pseudonymised ID + village + mandal, placeholder IDs 4, 7 and 23 excluded; every result is labelled "pseudonymised records". Counts only in reports. Lists are for review, never conclusions.

**What it is.** Cases whose "to be arrested" cell names at least one accused, by station, district and HQ, with the age of the case in days as of the register's last date.

**Rules, fixed here.**
- *Named* means an accused entry with a pseudonymised name and ID. "Un-Known", "UDC" and the third short non-name value (data-issues item 11) are not named. A case whose only to-be-arrested entries carry placeholder IDs 4, 7 or 23 is counted, and shown, separately ("placeholder ID").
- Age = register's last date − case date. Bands: 0–90, 91–180, 181–365, over 365 days.
- Scope: the signed-in user's stations, as everywhere else.
- Every screen and export carries: "as recorded in the register; later arrests may not be recorded".

**No tuning and no 2025 / 2026 split**: this is a count of what the register says. Reported: cases and accused entries per band, per station and in total, with and without placeholder IDs.

**Limits.** The register has no arrest date and no status field, so the list cannot say an arrest is still pending, only that the register row says so.
