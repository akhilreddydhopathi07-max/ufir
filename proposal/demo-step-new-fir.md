# Demo step: "New FIR" — 90 seconds (UI v3, switch `new_fir`)

**Not rehearsed on Windows.** Built and checked in a browser on Linux, on invented data. The station suggestion for the sample (Korukonda, 32 cases) was checked on the presentation store through the API, read-only.

## Before the demo

    python -m src.intake reset                                                         # empties the New FIR store only (its cases and its own audit log)
    powershell -ExecutionPolicy Bypass -File tools\run_v3.ps1 -NewFir -FeaturesOff "form_intimation48,form_advice"

- Open `http://localhost:8000/app/new-fir?user=si_krk`. Have File Explorer ready at `demo\new_fir\`.
- **Reset before the real run.** After a rehearsal the sample's accused are "entered in u-FIR", so both would show a match on the second run.
- This step writes to its own store, `data\intake\ufir_intake.db` (the accepted facts and the text read from the file; never the file itself). The presentation store's audit entries (148,594, then 148,595 to 148,598 in the main script) do not move. Entry numbers on these screens say "New FIR audit entry" and start at 1.
- Wording rules as always: "test data", "synthetic case set", no language model, lists "for review".

## Click path

| # | Click (seconds) | Notice and say |
|---|---|---|
| 1 | Sidebar **Case work → New FIR**. **Choose a file** → `sample_fir_en.txt` (0:10) | "A sample FIR we invented for the demo; the badge says so. It is read now, on this laptop. The original file is not kept. The text read from it is saved in the New FIR store on this laptop so the case page can show it, and is wiped by reset." |
| 2 | Step **Facts** appears (0:25) | "The same rule extractor as before, no language model. Every highlight is a fact; the table shows where it was read and how sure the rule is." Point at A-1 with the father's name, the two sections, the place, 20 litres. Then the row marked "check this one": the word "along" read as a person. Click **Remove**. "It gets things wrong, it says which ones to check, and the officer corrects. Nothing is saved yet." |
| 3 | **Check who is already known** (0:20) | "Accused A-1: a strong match in our synthetic case set — a different spelling, the same father's name, the same village, an age that fits. Five earlier cases. A-2: nobody." The screen shows the strength in words, with the reasons; the scale is under "How to read this". Click **Same person** on the first candidate. "The officer decides; that decision is logged." Read the note: "Names in the Department's test register are pseudonymised, so they cannot be matched by name." |
| 4 | **Station and officer** (0:15) | "The place of offence is Gadarada. In the test data, 32 cases at that village were registered at Korukonda, so Korukonda is suggested, with the count." Click **Assign**. "Who assigned, and when, in India time." If asked: a place outside the officer's limits is flagged "transfer on point of jurisdiction". |
| 5 | **Review and register** → **Register the case** (0:20) | "A provisional number. The life cycle: registered, assigned, sample sent to the Chemical Examiner, report received, charge sheet filed, property disposed, closed. Who and when for each; the next pending stage is marked." Click **Mark done: Sample sent to the Chemical Examiner**. "Nothing moves by itself." Read the note: "Stage list drawn from the Department's forms; to be confirmed." |
| 6 | You are on the case page, tab **Life cycle**. Click tab **Facts**, then back to **Life cycle** (0:15) | "The registered case opens like any case in the register: the same card and tabs. Facts shows the text we read, with every fact marked, and says which facts the officer corrected or added. Life cycle is where the stages are marked." If asked, **Sections** shows only what the FIR cites, each with its verified text; **Persons** shows the match decision as it was made. |

If time allows (0:10): sidebar **Registered through u-FIR** — the case in the station's list. An officer of another station does not see it.

Cut order if short: the Remove click, then the "Registered through u-FIR" page. Do not cut the two notes.

## Honest answers

**"Is this a real FIR?"** No. We invented it; the badge on every screen says so. The place is a real village name from the test register's Korukonda list; every person, vehicle and phone number is made up.

**"Is it reading only this file?"** No. Nothing is tied to the sample. A second invented FIR, as Word and as text, went through the same screens in our checks. But the extractor was built on our synthetic FIR layout. On the sample's first draft, written the way the register writes things, it missed the sections written "7-B r/w 8-B", the place when followed by the word "village", and called "illicitly distilled liquor" the wrong item. We reworded the sample; we did not touch the extractor. Since then this flow also reads the sections line with the register's own section reader, so "7-B r/w 8-B" is read; the other two are still missed, and the officer can add or correct them on the Facts step. `demo\new_fir\FOUND_VS_EXPECTED.md` lists all of it.

**"Can it read a scanned FIR?"** Not today. Typed files only: text, Word, and PDFs that have a text layer. If the screen shows "Scanned pages: pilot work", there is no OCR engine on this laptop. Where one is installed, an "OCR preview: printed English only" appears. On our own clean scan of this page, on Linux, 99.96% of characters were right, and with one Tesseract version it still read the crime number 512 as 5512, which is why every number read from a scan is marked "check this one"; in two other typefaces one misread character lost accused A-1. Telugu and handwriting were not tried. That is pilot work.

**"What are the names matched against?"** Two things only: cases entered through this screen, and our synthetic case set, opened read-only. Not the Department's test register: its names are pseudonymised, so a name match there would mean nothing. The scoring is the identity resolver we already tested; no new rule was written for this.

**"Why did it suggest Korukonda?"** Counting, not a model: the test data's own cases at that village and the station that registered them. A village the data has never seen gets no suggestion, and the officer's own station is offered.

**"Are these the Department's stages?"** The list is drawn from your forms and is to be confirmed. It is a fixed list; each stage is marked by an officer and logged, with no time limits or reminders yet.

**"Do you keep the file I upload?"** No, not the file. The original file is not kept. The text read from it is saved in the New FIR store on this laptop so the case page can show it, and is wiped by reset. The audit log holds counts only: no text, names, phone or vehicle numbers.

**"Why does 8(B) show two sections?"** As written it can mean clause (b) of section 8 or section 8B. Both are in the verified index, so both are shown and the officer decides. We do not pick one, and we do not suggest sections for these cases.

**"Where does the case go?"** Into a separate store with its own chained audit log. The Department's test register is only read. One command empties it.

**"Is the FIR form filled from these facts?"** Not in this build. The form pre-fill works from the register today; joining it to this flow is the next step.

**"Vehicles and phones?"** Looked up by exact number in the synthetic case set only. The sample's are invented, so nothing is found.
