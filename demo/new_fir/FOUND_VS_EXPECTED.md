# Sample FIR: found against expected

The answer key (`answer_key.json`) was written first. The extractor (`src/extract/rules.py`) was then run unchanged. It was **not** tuned to this file, and the village was **not** added to it (it has no list of places or names).

## Does the extractor recognise a Korukonda-area station and place?

Yes, for both. It reads the station from the header line by its shape ("… Excise Station") and the place of offence from the cue words ("proceeded to … and conducted a raid"), not from a list, so a station and a village it has never seen are read. What it does **not** do is know that the village belongs to Korukonda: the station suggestion in step 4 comes from the selected store's own counts (in the presentation store, 32 cases at this village, all registered at Korukonda), not from the extractor.

## First draft of the sample: four misses

The first draft was written the way the test register most often writes things. The extractor missed four of the expected facts:

| Expected | First draft wording | Result |
|---|---|---|
| Sections 7-B and 8-B | `Sec. 7-B r/w 8-B of A.P. Prohibition Act, 1995` | **Not found.** The extractor does not read the hyphen form `7-B`, which is the register's most common form, nor one Act shared by two sections joined with "r/w". |
| Place of offence | `proceeded to Gadarada village and conducted a raid` | **Not found.** The word "village" after the name breaks the cue. |
| Seizure item | `20 litres of illicitly distilled liquor` | Quantity found; the item was read as "liquor bottles", **wrong**. The item cue knows "I.D. liquor", "illicit liquor" and "arrack", not "illicitly distilled liquor". |
| Telugu: seizure | `20 లీటర్ల నాటుసారా` | **Not found.** It reads `20L నాటుసారా`. |

The sample was then reworded into forms the extractor reads (the bracketed `7(B)`, which the register also uses; "proceeded to Gadarada and"; "I.D. liquor"; `20L`). The extractor itself was not changed. These four are real limits on register-style wording and are pilot work.

## First draft again, after fix round b (the flow also uses the register's section reader)

In the New FIR flow only, when the extractor reads no section on the "Sections" line, that line is now read by the register's own section reader (`src/register/sections.py`). The extractor is unchanged. The first draft, run again:

| Expected | First draft wording | Result now |
|---|---|---|
| Sections 7-B and 8-B | `Sec. 7-B r/w 8-B of A.P. Prohibition Act, 1995` | **Found**: 7B and 8B, A.P. Prohibition Act, 1995, marked "read by the register's section reader". The Telugu line `7-B r/w 8-B AP Prohibition Act` too. |
| Place of offence | `proceeded to Gadarada village and conducted a raid` | Still **not found**. The officer adds it with "Add a fact". |
| Seizure item | `20 litres of illicitly distilled liquor` | Still **wrong** ("liquor bottles"). The officer corrects it. |
| Telugu: seizure | `20 లీటర్ల నాటుసారా` | Still **not found**. |

So three of the four first-draft misses remain. Note the two readers name the same sections differently: the extractor writes "7(b)", the register's reader "7B".

## Final sample: English (typed .txt; a .docx and a text PDF of it were also read, checked for both accused)

| Expected fact | Found | Note |
|---|---|---|
| Station: Korukonda | yes | 0.90 |
| District: East Godavari | yes | 0.85 |
| Cr. No. 512/2026 | yes | 0.95 |
| Date of report 11 Dec 2026 | yes | also the raid time, 06:30 |
| Section 7(B) A.P. Prohibition Act, 1995 | yes | normalised to 7(b) |
| Section 8(B) A.P. Prohibition Act, 1995 | yes | normalised to 8(b) |
| Place of offence: Gadarada | yes | 0.90 |
| A-1 name, father, age 36, village | yes | all four |
| A-2 name, father, age 29, village | yes | all four |
| Complainant | yes | |
| Two mediators | yes | names, ages, village; father's name for the first |
| Seizure: 20 L, illicitly distilled liquor | yes | item labelled "ID arrack" (the extractor's own label) |
| Vehicle number | yes | |
| Phone number | yes | |

14 of 14 expected facts found. Also found, not in the key: the two staff names, the residences as places, an "arrest" event.

**One wrong fact:** the word "along" (from "the complainant along with …") is read as a second complainant, at confidence 0.80 and marked "check this one". The officer removes it in step 2. The same phrase is in the synthetic FIRs the extractor was built on.

## Final sample: Telugu

| Expected fact | Found | Note |
|---|---|---|
| Station, district, Cr. No., date | yes | station and district in Telugu script, as written |
| Sections 7(B), 8(B) | yes | |
| Place of offence | yes | |
| A-1 name, father, age, village | yes | no "A-1" index: the Telugu layout does not number the accused |
| A-2 name, father, age, village | yes | |
| Complainant, two mediators | yes | the second mediator has a name only |
| Seizure 20 L | yes | |
| Vehicle, phone | not in the Telugu text | the synthetic Telugu FIR layout has no such lines |

12 of 12 facts that are in the Telugu text were found. No wrong fact.

## Step 3 on the sample (resolver unchanged)

- A-1, English or Telugu spelling: one strong candidate in the synthetic case set (score 1.80 on the resolver's scale; strong from 0.95) — name alike 100%, same father's name, same village, age fits. A second candidate with the same name and nothing else to compare scores 1.00.
- A-2: no candidate.
- Vehicle and phone: not seen in the synthetic case set.

## Scan (OCR preview) — Linux only

Measured on Linux with Tesseract 4.1.1 (English). **This says nothing about a Windows laptop.**

- Character accuracy on `sample_fir_scan.png`: 99.96% (difflib ratio of the recognised text against the typed text, white space normalised).
- Facts from the recognised text: 13 of 14 right, after joining the page's wrapped lines back into sentences (a general step for any page image, in `src/intake/service.py`). **The Cr. No. is wrong:** OCR read "512/2026" as "5512/2026". Nothing on the screen can tell the officer that; it has to be checked against the page and corrected in step 2.
- Fragile: the same page set in two other typefaces (a serif and a monospace) read at 99.9% and 99.8%, but "(A1)" came out as "(Al)", and that one character lost accused A-1 entirely. The committed scan uses the typeface that read cleanly. Printed English only; Telugu and handwriting were not tried.
