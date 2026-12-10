# P19 — patterns in the register (Department test data)

10 Dec 2026. Counts and rates only. Designs were committed first (3fd0180); parameters were chosen on 2025 and committed (9cdc0b1)
before 2026 was run, once. Metrics: `reports/testdata/p19_metrics/`. Persons are pseudonymised records; text is read after masking.

## What was built

A second v2 page, **Patterns**, with seven sections, each with a switch in `src/insights/registry.py`:

| # | Section | Switch | Shown by default |
|---|---|---|---|
| 1 | Where next: villages beside map cells, and recently risen areas | `forecast` | yes |
| 2 | Movement: residence mandal → offence mandal | `movement` | yes |
| 3 | Manufacturing belts | `belts` | yes |
| 4 | Co-accused groups: a table and one drawing | `groups` | yes |
| 5 | Brand and hazard words (source words built, switched off) | `brand`, `hazard`, `source` | brand, hazard yes; **source no** |
| 6 | Yield by detecting unit (HQ only) | `units` | yes |
| 7 | Spike alerts | `spikes` | yes |

Code: `src/insights/{forecast,movement,belts,flags,units,spikes,views19}.py`, `src/ui/v2/patterns.py` (all new). The derived file gains
six tables; the store is still only read. Every section renders in about 0.3 s warm. Page views write nothing.

## 1. Where next — villages and map cells, scored the same way

Chosen on 2025 (forecast months Apr–Dec): villages half-life 2 months; map cells 5 km with half-life 6 months.
2026, run once (forecast months Jan–Oct, each from all earlier cases), top 20 areas:

| | Villages (1,372 areas) | Map cells, 5 km (430 areas) |
|---|---|---|
| Weighted score: share of next month's cases | **14.2%** | 34.1% |
| Last 3 months count | 12.2% | **34.5%** |
| All-history count | 13.7% | 32.4% |
| 20 areas at random | 1.7% | 4.9% |
| Index (hit rate ÷ share of areas listed), weighted score | 8.6 | 7.0 |
| Month-to-month spread of the hit rate (s.d.) | 4.9 points | 7.6 points |
| Top 5% of areas: share of cases / index | 26.5% (69 villages) / 5.3 | 34.8% (22 cells) / 6.8 |

- **Read it this way (P19b wording).** The top 20 villages hold 14.2% of next month's cases, about 8 times chance; a plain count does
  nearly as well (13.7%); monthly spread 4.9 points. For map cells the plain last-3-months count is what the screen shows (34.5%; the
  weighted ranking gave 34.1%). Nothing here says a weighted score is better than a count. No re-tuning.
- **Which is more reliable.** On the three numbers named in the design: cells have the higher top-20 hit rate, villages the higher
  index and the smaller month-to-month spread. A 5 km cell is about 25 km² and holds several villages, which is why 20 of them catch
  more cases; per area listed, villages do better. Villages do not depend on the
  coordinates (45% shared points). We lead with villages and show cells beside them.
- The 2025 rule picked the largest cell because a top-20 hit rate favours large cells. That is how the rule was written; the index is
  the size-neutral figure and is shown with it.
- By offence type (weighted score, top 20): I.D. liquor 16.8% villages / 42.6% cells; duty-paid liquor 5.9% / 21.5%; jaggery wash 32.6% / 58.2%.
- **Recently risen** (3+ cases in 90 days and at least twice the 90 days before) does **not** predict: 43.1% of such villages had a case
  the next month against 47.0% of all villages with 3+ recent cases (cells: 53.0% against 64.8%). It is shown as a description of the
  recent past, and the screen says so. 27 villages are marked at the end of the register.
- All of it follows where raids were made. It is not a forecast of offending.

## 2. Movement

5,619 accused entries have both mandals. 763 (13.6%) are from a different mandal (13.5% in 2025, 13.7% in 2026). Routes with fewer
than 5 entries are hidden on every screen and export (P19b): 33 routes with 5 or more entries are shown, holding 470 entries. For 104 entries the residence mandal has no case of its own in the register. Placeholder-ID entries are included because
the village is recorded for the entry. It says where accused came from, not how liquor moved.

## 3. Manufacturing belts

Fixed rule (3+ villages with 3+ wash or black-jaggery cases in 12 months). From 2025 alone: 8 belt mandals of 29 with any manufacturing
case; they held 77.0% of 2025 manufacturing cases and 83.5% of wash litres. Checked once on 2026: the same 8 mandals held **81.0%** of
401 manufacturing cases and **87.0%** of 222,020 wash litres. In the 12 months to the end of the register there are 6 belts, 5 of them
also 2025 belts.

## 4. Co-accused groups

158 groups as stored in P13: 132 pairs, 26 of three or more, largest 7; 1 spans two stations. The v2 screen lists groups of 3+ and
draws the chosen one, through the service's existing scoped functions. Label: "accused in the same case; not evidence of an organisation".

## 5. Brand, source and hazard words

| Kind | 2025 cases | 2026 cases (once) | Hand check (50 rows from 2025) |
|---|---|---|---|
| Brand (17 names) | 1,000 | 715 | 28 of 28 right |
| Hazard | 5 (ammonia 4, urea 1) | 0 | 5 of 5 right |
| Source | 12 | 12 | 13 of 17 right, **4 misread** |

4 of 50 were misread overall, all in the source flag: the brand word "Kerala" read as a State (3) and "for sale in Andhra Pradesh
only" read as another State (1). 4 of 17 is above the 20% line for that kind, so **the source flag is off by default**; nothing was
changed after the check. **Decision (P19b): it stays off.** The register's offence type already marks non-duty-paid liquor, so the flag adds little.

## 6. Yield by detecting unit (HQ only)

Seven kinds of unit from 13 spellings. 2025, all offence types: SHO 1,928 cases, median 4 L, 80.0% with an arrest; ENF 616, 10 L, 71.3%;
ESTF 450, 10 L, 69.1%; STF 49; DPEO 38; AC ENF 16; AC 15. Shown to HQ only with "descriptive, not a performance appraisal"; an SI or
district officer sees a notice, not the table. No ranking.

## 7. Spike alerts

α = 0.01 chosen on 2025 (17 alert starts from July to December, 0.61 per station per quarter; α 0.005 gave 12, 0.001 gave 9).
2026, once: **48 alert starts** in 43 weeks, 1.04 per station per quarter — just above the one-per-quarter level it was tuned to.
39 of the 46 with four weeks of follow-up stayed above the expected level in the next 28 days. There is no record of which rises were
real, so there is no accuracy figure. 2 alerts stand at the end of the register.

## What missed, what was skipped, what to know

- **Missed its bar:** the weighted score for map cells (the plain count is shown instead); the source flag (off, and staying off).
- **Did not hold up:** "recently risen" areas are no more likely than other busy areas to have a case next month.
- **Slightly over its tuning level:** spike alerts in 2026 (1.04 against 1.0 per station per quarter).
- **Defined by me from the plan summary, so please check the definitions:** movement (residence mandal → offence mandal), belts (the
  3 × 3 rule), hazard list. The designs state each rule.
- **Not done:** exports of these lists (P22); a map drawing for "where next" (tables only); brand words inside long narrative
  descriptions are partly lost to the P18b masking.
- The derived file's build log has one line per output type (counts only); it joins the main audit trail in the P24 demo store, as agreed.
