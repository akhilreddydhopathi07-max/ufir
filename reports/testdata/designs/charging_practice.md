# Design — charging-practice model (P20, item 1)

Written and committed on 10 Dec 2026, before any result for this feature was computed. Counts only in reports. Lists are for review, never conclusions. Sections on forms are what the officer charged. No LLM is used.

**What it is.** For a case, the charge patterns officers most often used for cases like it, with shares, learned from the register. It describes practice. It is not legal advice and does not say what the correct charge is; the verified-statute suggestions (P7, P13) stay as they are, beside it.

**Target.** The register's normalised charge pattern (P13). Patterns with fewer than 10 cases in 2025 are one class, "other".

**Inputs, all known when the case is registered.** Offence type; which item classes are itemised; litres and kilograms (log scale); vehicle or not; number of accused entries and whether any is named; detecting-unit kind; the substance classes named in the masked description (P18 list). Two versions: *without* the station (practice across stations) and *with* station and district.

**Candidates, chosen on 2025 only.** (a) a decision tree, depth ∈ {3, 5, 8}; (b) multinomial logistic regression, C ∈ {0.1, 1, 10}. Trained on January to September 2025, compared on October to December 2025 by top-1 accuracy; ties go to the simpler model (tree before regression, smaller depth, smaller C). The chosen model is refitted on all of 2025.

**Baselines.** (1) The commonest pattern for the offence type. (2) The commonest pattern for the offence type at that station.

**2026, once.** Top-1 and top-3 accuracy for both versions and both baselines; accuracy by offence type for the five commonest types.

**Bar.** The model is shown only if its top-1 accuracy on 2026 is at least 2 points above baseline (1) for the without-station version (and above baseline (2) for the with-station version, if that one is shown). If not, the screen shows the plain practice table and the report says so. No re-tuning.

**What is shown.** On a case: "cases like this were charged as …" (top 3 with shares), labelled "charging practice, for legal-cell review; not a legal opinion". A list of cases whose charged pattern the without-station model gives under 5%: "charged differently from most cases like it — for legal-cell review, not an error". Shares for 2025 cases come from out-of-fold predictions (5 folds), so no case is scored by a model that saw it.

**Limits.** It learns what was charged, including any habit that the legal cell may want to change. 862 cases have a section spelling read two ways (data-issues item 5); the P13 reading is used.

**Added in P20b (10 Dec 2026), after the 2026 run.** The register changed how it writes sections in June 2025, so the exact pattern can differ where the charge does not. What is shown, and the list of cases charged differently, now use the section-level form (the P13 normalisation with clauses, penalty sub-clauses and rules dropped); shares of patterns with the same form are added. The comparison at section level and a recency baseline (commonest pattern in July to December 2025) were computed after the run and are reported as such in `p20_metrics/charging_2026_core.json`. The model and its settings were not changed. It has no date, month or year input.
