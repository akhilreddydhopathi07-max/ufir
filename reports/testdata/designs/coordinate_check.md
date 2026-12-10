# Design — coordinate precision and repeat locations (P18, item 6)

Written and committed on 10 Dec 2026, before the count was run. This is a description of the register, not a prediction: there is nothing to tune and no 2025 / 2026 split. All 5,098 cases are used.

## Question

The register gives a latitude and longitude for every case. Do identical coordinates mean the same premises, or are they one point standing for a whole village? The answer decides whether "repeat location" lists are meaningful, and how much the P13 hotspots (5 or more cases of one offence type within 1 km) rest on such points.

## Method

1. **Point.** The coordinate pair exactly as recorded, rounded to 6 decimal places. A *repeated point* has 2 or more cases; a *heavy point* has 5 or more.
2. **Place text.** The register's "Place of Offence" cell, read in place from the workbook (the raw cell, by a local script that prints counts only; no cell text is shown or saved). The cell is split on commas. The last two parts are the village and the mandal; everything before them is the *detail* (door, street, locality). Text is lower-cased, punctuation and spaces are removed, and parts that are empty or only a dash are dropped.
3. **Class of a repeated point**, fixed here:
   - **same premises** — one non-empty detail accounts for at least 80% of the point's cases;
   - **village point** — not "same premises", and every case at the point names the same village and mandal;
   - **mixed** — cases from more than one village and mandal share the coordinate.
4. **Sensitivity.** The same count with the threshold at 60% instead of 80%, reported beside the main figure. Spelling differences in the detail make "same premises" harder to reach, so the main figure is a lower bound for same premises and an upper bound for village points; this is stated with the result.
5. **Precision of the coordinates.** Number of distinct points; number of decimal places recorded; cases per point (1, 2–4, 5–9, 10+); share of cases that sit on a point shared with a case whose place text differs.
6. **Hotspots.** For each of the 222 hotspots in the store (`hotspot_clusters`, P13 parameters, built from all cases): the share of its cases that sit on village points, on same-premises points, on mixed points and on unrepeated points. A hotspot **rests mainly on village points** when at least 50% of its cases sit on village points. Also reported: hotspots where at least 50% of the cases sit on a single coordinate, and the same two counts for the top 20 hotspots.

## Output

Counts only, to `reports/testdata/p18_metrics/coordinate_precision.json`. Repeat-location lists (the feature) will be built in P18 for "same premises" points only, masked and role-scoped like every other screen.

## What this cannot show

It cannot say whether a coordinate is correct, only whether it is shared. A village point may still be the best location the officer had. If many hotspots rest on village points, that is reported plainly, added to the data-issues list for the Department, and no existing slide or script is changed without asking.

## Note on what has been seen

The 222 hotspots were built in P13 from all cases, and their 2026 behaviour was already looked at then (the ranking test). This count adds no new tuning.
