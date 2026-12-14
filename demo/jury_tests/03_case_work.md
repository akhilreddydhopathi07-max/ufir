# 3. Case work - register or upload a case file

Start u-FIR **with** `UFIR_FEATURES_ON=new_fir` (the run command in `CHANGES_JURY_ROUND.md` does). Without it, the upload card on
*Cases* says how to switch it on; nothing else changes.

| Step | Do | Expect |
|---|---|---|
| 1 | Home -> **Register or upload a case** (or *Cases* -> the *Register a new case or upload a case file* card) | Opens *New FIR*. |
| 2 | Upload `case_work/sample_fir_3_en.txt` | u-FIR reads it and lists 25 facts, each with the text it came from: Cr. No. 520/2026, Korukonda, East Godavari, sections 7(B) and 8(B), dates (FIR and raid at 05:45), place Burugupudi, two seizures (25 L and 200 L), motorcycle AP-05-ZZ-0918, phone, A1 and A2 with father's name, age and village, officers, witnesses, an arrest and an absconding. |
| 3 | Correct what the reader got wrong (this sample is meant to show it) | The extractor labels **both** seizures as fermented jaggery wash (the 25 L is I.D. liquor) and reads the word "along" as a person. Edit the first, remove the second: the officer always has the last word. |
| 4 | **Compare** | A1 *Maddala Anjaneyulu s/o Adinarayana, Chintalapudi* is matched to *Madala Anjaneyalu s/o Adi Narayana, chintalapudi* in the synthetic case set (score 1.8, above the "strong" line of 0.95) - another spelling of the same person. A2 has only a weak candidate (0.87, below the 0.9 "likely" line). The vehicle and phone are not in any earlier case. Mark each candidate *same person / different people / unsure*; nothing is merged without the officer. |
| 5 | Upload `case_work/sample_fir_3_en.docx` instead | The same 25 facts from the Word file. |
| 6 | Pick the station and officer, then register | It appears under *Registered through u-FIR* and opens as a full case page with its life cycle. |
| 7 | For more samples | `demo/new_fir/` has two more English FIRs, a Telugu one and a scanned picture (OCR). |

The comparison runs on this laptop against the cases registered through u-FIR and the synthetic case set (the resolver's own scoring); no file is sent anywhere. The original file is not kept; the text read from it stays in the New FIR store until reset.
