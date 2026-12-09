# Test register — data issues and questions for the Department

From `TESTDATA.xlsx` (sheet "24-11-2026", 5,098 cases). Counts only; no personal details. Each item is a question, not a criticism: the answer changes how u-FIR should read the register.

| # | What we found | Count | What we need to know |
|---|---|---|---|
| 1 | The "No." column does not add up to its total: the rows sum to 2,369.07, the "Total:-" row says 2,366. 30 of the 44 non-zero values are fractions. | 30 rows | Is "No." a count? If so, what do the fractional values mean? (Litres, kg and vehicles match their totals exactly.) |
| 2 | Three accused IDs (Test Accused-4, -7, -23) appear in 1,189, 642 and 117 cases across hundreds of villages. | 1,920 cases | Are these placeholders for "name not disclosed"? We treat them as not a person and never link them. |
| 3 | 183 other accused IDs appear with more than one village. | 183 of 2,761 IDs | Does the same ID always mean the same person? We count a person as ID + village + mandal until this is confirmed. |
| 4 | The same charge is written in many ways: 91 different strings reduce to 35 section-level patterns. "7-B r/w 8-B", "7B r/w 8B", "7 (B) r/w 8(B)" and "7(B) r/w 8(B)" are one charge. | 91 strings | Is there a standard way to write sections that stations should follow? |
| 5 | "8(a)" and "8-A" are different provisions of the Prohibition Act (a clause of section 8, and section 8A). Both are in use; where the spelling is ambiguous we decide from the paired section. | 862 cases | Please confirm the reading: 7B pairs with 8A / 8B; 7 and 7A pair with clauses of section 8. |
| 6 | Four cells cite a rule number without naming the rules ("41 r/w Rule 29"). | 4 cases | Which rules are meant? |
| 7 | Rules and orders cited whose text we were not given: IMFL import/export/transport permit rules 2005, toddy licence rules 2007, in-house licence rules 2005, Gur (Regulation of Use) Order 1968. | 108 · 12 · 2 · 5 cases | Please supply the texts. (Shop and bar licence rules were supplied; they are not yet indexed.) |
| 8 | Act sections cited that are not yet in our verified index: Excise Act s.41 and s.31, Prohibition Act s.9, Advertisements Act 1978 s.8. | 12 · 9 · 2 · 1 cases | None needed; we add the first three from the Acts supplied. |
| 9 | Crime numbers do not follow date order within a station and year. | 2,520 of 5,070 adjacent pairs | Is the crime number assigned at registration or later? We order cases by date. |
| 10 | The "Crime No, Date & Time" column holds a date and no time. | all rows | Is the time of offence recorded elsewhere? |
| 11 | Accused cells hold three values other than names: "Un-Known", "UDC", and one other short value. | 294 · 84 · 12 cells | What do "UDC" and the third value mean? |
| 12 | Personal details of third parties remain in free text: names in place cells ("house of …"), phone numbers and vehicle numbers in descriptions. | 700 place cells · 19 descriptions with phones · 63 with vehicle numbers | For awareness. u-FIR masks all of these before anything is stored or shown. |
| 13 | The register does not say which circle a station belongs to. | 14 stations | A station → circle list, so the Circle Inspector view can be switched on. |
| 14 | The same offence type is charged differently by some stations: Illicitly Distilled Liquor is charged as 7B r/w 8B by most stations and as 7A r/w 8(e) in 79% of one station's cases. Three smaller differences exist. | 4 station–offence pairs | For legal-cell review. This is not reported as an error. |
