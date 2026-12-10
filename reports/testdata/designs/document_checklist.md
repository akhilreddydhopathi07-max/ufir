# Design — document checklist for a case (P20, item 5)

Written and committed on 10 Dec 2026, before any result for this feature was computed. Counts only in reports. Lists are for review, never conclusions. Sections on forms are what the officer charged. No LLM is used.

**What it is.** For a case, the list of Department documents with, for each: whether it applies, how much of it the register can pre-fill (filled / for the officer / never), and whether it has been generated from u-FIR before (the audit entry number, read from the audit log).

**Rules.** "Applies" uses only register facts: a vehicle form needs a vehicle; arrest forms need a named accused (grounds, intimation and remand need one listed as arrested); the destruction proposal is shown as "per station and month" with a link to it. The checklist does not say a document is legally required: the heading is "documents u-FIR can prepare", and the remand report's own list of enclosures is quoted as the Department's form gives it.

**No tuning.** Opening the checklist writes nothing. Reported: for 2025 and 2026, how many cases each document applies to.
