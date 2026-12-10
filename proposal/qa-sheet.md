# u-FIR — likely jury questions and honest answers (11 Dec 2026)

Every number is from the reports in `reports/testdata/` (P12, P13 and P18 to P22) and was checked against the final figures on 10 Dec. If a question goes beyond what was measured, say so.
Short list of the answers most likely to be needed: 5 (risk), 10 (is AI used), 13 and 26 (masking), 23 (leads), 24 (pending arrests), 28 (charging), 29 (June 2025), 30 (rules), 31 (incremental import).

## The numbers most likely to be challenged

**1. Your legal suggestions agree with officers only 32% of the time. Why should we trust them?**
You should not trust them yet, and the screen does not ask you to. On 2026 cases, 32% of the charging sections u-FIR suggests are ones the officer cited (precision 0.32), and it finds 57% of the sections officers cited (recall 0.57). The cause is known: the offence → section map was written for synthetic data before we saw the register, and it proposes sections from both Acts where officers charge under one. What does hold: 0 suggestions fall outside the verified statute index, every card shows the statute text, and the screen now shows what officers charged for the same offence type. The map needs the legal cell's validation; that is a pilot task.

**2. Is "what officers charged" the correct answer?**
No. It is practice, not ground truth. Stations differ: Illicitly Distilled Liquor is charged as 7B r/w 8B in 66% of 2025 cases, but as 7A r/w 8(e) in 79% of one station's cases. We show the difference for legal-cell review and never label it an error.

**3. Do your hotspots predict where crime will happen?**
Not better than counting. Hotspots built from 2025 and ranked by our priority score capture 12.9% of 2026 cases in the top 20; ranking by case count alone captures 12.1%, and at the top 10 the plain count is ahead (10.7% vs 7.9%). We present the ranking as an ordering for review — recent and serious first — not as a forecast. The detection rule itself (5+ cases of one type within 1 km) was fixed in the proposal and not changed.

**3a. How precise are the hotspot locations?**
As precise as the coordinates in the register. 55% of cases have their own coordinate; the rest share a point with other cases, usually a village point and rarely one premises. The top 20 hotspots we show each span many distinct locations. Further down the list, more than half rest mainly on shared points, so we treat those as areas for review, and we have noted coordinate precision for the Department.

**4. How do you know two cases involve the same person?**
On this data we do not know; we use a proxy. The register replaces names with "Test Accused-N". We count one person as the same ID in the same village and mandal: 286 such people appear in two or more cases, linked by the register's own pseudonymised IDs, placeholder IDs excluded; only 2 cross stations, none cross districts. Three IDs (4, 7 and 23) appear in 1,920 cases across hundreds of villages; we treat them as placeholders and never link them. How IDs were assigned is one of our questions to the Department. Matching names across spellings and scripts — resolution F1 0.991 in the proposal — was measured on synthetic data only.

**5. The proposal targets more than 90% accuracy for risk. Where is the risk score?**
There is none on the test data, and we can say exactly why. We wrote the rules before looking: what to predict (accused again within 182 days), how to test it (train on January to June 2025, test once on January to April 2026) and a bar of six conditions for showing any score. It failed five of the six. On 2026, 29 of 373 accused entries (366 people) were followed by another case within 182 days; AUC 0.632 with a range of 0.530 to 0.719; in the top 5% the model found 1 of 19 where a plain count of earlier cases found 4. On 2025 itself the model was no better than chance. The reason is the data, not the method: 24 of the 29 who came back had no earlier case in 22 months of register, so there was nothing to read. It needs the five-year history named in the brief, real person IDs in place of the placeholders, and outcomes beyond new cases. The 0.82 we reported in the proposal was on synthetic data, where we planted the repeat pattern ourselves; it does not carry over, and we never said it did. Also note that 9.9% of people reappear within 12 months, so flagging no one is already 90.1% "accurate": accuracy alone would mislead.

**6. Which sections can u-FIR not handle?**
Three Act sections cited in the register are not yet in our verified index: Excise Act s.41 (12 cases), s.31 (9) and Prohibition Act s.9 (2). They are recognised and marked "not in the verified index"; we did not add them in time. Rules and orders are cited 152 times: 21 resolve to a text we were given (the shop licence rules 2024 and the bar licence rules 2025, now in the rules look-up); the IMFL permit rules, the toddy and in-house licence rules and the Gur Order were not supplied (answer 30).

## The data and the method

**7. Does the demo run on our data?**
Yes for segments 2, 3 and 5: all 5,098 register cases. That now includes drafting: your own forms are pre-filled from your register. Segment 4 (a Telugu FIR, the summary of a narrative, section suggestions with statute text) is on synthetic data and labelled so, because the register has no FIR text.

**8. What did not work on our data?**
As first run, with no changes: the free-text extractor captured 0 of 5,619 accused and found 32% of sections on 2026 cases; no user could see a test case; no hotspot formed. We report this in full. The fix was to read the register's own columns rather than re-extract them; the extractor stays in use for FIR text.

**9. Did you tune on the data you report?**
Tuning used 2025 cases only; 2026 cases were scored once. The one tuned parameter, the hotspot recency half-life, made no measurable difference. One exception we disclose: we read the list of distinct section spellings for the whole register before writing the normaliser, so its 2026 result is not a blind test of unseen spellings — although the 9 spellings that occur only in 2026 all parsed.

**10. Is AI actually used? Is a language model used?**
Yes to the first, no to the second. Running on your test data today: text reading of the descriptions by rules (bottle sizes and counts, substances, brand and hazard words); a charging-practice model trained on 2025 cases; lead ranking for cases with no named accused; spike alerts (a statistical test per station and offence type); hotspots (spatial clustering) and manufacturing belts; and retrieval over the verified statute text. Each was tuned on 2025 and tested once on 2026, and the AI components page shows the result of each, including the ones that failed. There is no language model today. An on-premise model is pilot work, behind the same interface and the same audit log; so are scanned FIRs and voice intake.

**11. Can it read scanned or handwritten FIRs?**
Not today. OCR for scanned Telugu and English FIRs is pilot work. The test data contains no scans.

**12. Why is Telugu missing from the test-data screens' content?**
Labels and summaries are in Telugu and English on every screen. The data itself — station names, offence types, sections — is shown as the register records it, in English.

## Privacy and security

**13. What happens to personal details in the register?**
They are masked before anything is stored. In the "Place of Offence" column: 878 parts with a person cue ("house of", "S/o") in 700 cells. In the "Contraband seized - Description" column: 24 phone numbers in 19 cells, 66 vehicle numbers in 63 cells, and names in 139 descriptions (360 maskings). In "Place of Offence" we also withhold door and street detail by default (3,918 cells), because a pattern cannot tell a person's name from a street name. A test confirms no 10-digit number, vehicle-number pattern or "S/o" marker remains in documents, facts or the audit log.

**13a. Has the masking ever missed anything?**
Yes, once, and our own check found it. While hand-checking 30 descriptions we saw an officer's name inside a long narrative description, where no cue such as "S/o" or "owner" precedes it. We added three rules (initials before a name, the words next to an officer's or witness's title, and capitalised words inside a narrative) and rebuilt the store you see today with them. Village names are recognised from the register's own village and mandal columns so that they stay readable; a word next to a title or initials is masked even if it is also a village name. In today's store names are masked in 139 descriptions, and a scan for titles, initials, "Sri/Smt", "S/o", "house of", phone and vehicle patterns finds none left. Masking by rule can still miss a new way of writing a name; that is why the check is part of every build.

**14. Can a Sub-Inspector see another station's cases?**
No. In 654 out-of-scope checks across 17 sign-ins, and in 4,245 more on the newer screens, questions, exports and API (all 14 station officers and both district officers), every answer was the "restricted" stub. The filter is applied before retrieval, in one service layer shared by the API and the dashboard.

**15. Where is the Circle Inspector view?**
Pending a station → circle list. The register does not say which circle a station belongs to, and we did not invent one.

**16. Did our data leave the laptop?**
The application runs entirely on this laptop and sends nothing anywhere. The data is not in the code repository, and reports hold counts only. During development, our AI development assistant was shown some rows and cell values to understand the format; the full dataset was never uploaded or copied off the laptop.

## Scale and pilot

**16a. Does the demo need internet?**
No. Every screen in the demo runs with no connection, and the hotspot map shown by default is drawn offline. One optional view, the interactive map, needs internet for its scripts and background tiles; it is behind a switch.

**16b. Why do so many fields on the pre-filled forms stay blank?**
Because the register does not hold them, and we do not invent. Measured on every 2025 and 2026 case: the FIR is 23% pre-filled, the charge sheet 43%, the vehicle confiscation proposal 52%, the I.D. liquor destruction proposal 65%. Each filled value shows the register column it came from. Caste, religion, date of birth, passport, Aadhaar and identification marks are never pre-filled, even if a value were available: those are for the officer to record. The sections on a form are the ones the officer charged, never u-FIR's suggestions.

**16c. Your forms still cite the CrPC. Did you change them?**
No. We do not rewrite the Department's legal wording. Two of your blank forms cite the old Code: the charge sheet's memo of evidence ("41(A) Cr P C") and the remand report ("50(A) of Cr.PC"); the arrest forms already cite the BNSS. On the charge sheet, for a case after 1 July 2024 we keep the wording and print a visible note: "template cites CrPC; BNSS in force from 1 July 2024 — for legal-cell review". We removed only leftovers from earlier drafts, such as another station's name.

**16d. The grounds-of-arrest form cites s.23 and s.59, but your index has s.21 and s.53. Which is right?**
Both, read from the Acts you supplied. Prohibition Act s.21 and Excise Act s.53 are the power to arrest. Prohibition Act s.23 and Excise Act s.59 say how an arrest is to be made, including that the person be told the grounds, so the form cites the right sections. Our verified index holds the first pair; the second pair can be read word for word in the rules look-up, from the Act texts you supplied. Both s.23 and s.59 still refer to the Code of Criminal Procedure, 1973.

**17. How fast is it?**
The store for 5,098 cases builds in about two minutes on a 4-core laptop-class machine (124 seconds when we built today's store; 104 of those are legal suggestions), and the review lists in a few seconds more. In our self-check the slowest first render of a demo page is 1.1 seconds on the 424 MB store; time it on the presenting laptop. Statewide volumes need PostgreSQL and more workers, as slide 16 says; we have not measured beyond this register.

**18. Why 18 suggestions per case?**
Eleven of them are procedure sections that apply to almost every case, plus confiscation. The screen now shows the charging sections by default — about three — with the rest behind a switch.

**19. What do you need from us?**
Eight things, most important first: the meaning of accused IDs 4, 7 and 23, which fill 1,920 cases; the five-year history named in the brief (the test data covers 22 months); FIR texts and case diaries, Telugu and scanned included; the four missing rule texts (IMFL permit rules 2005, toddy licence rules 2007, in-house licence rules 2005, Gur Order 1968); GPS captured at the scene; confirmation of the June 2025 change in how sections are written; a station → circle list; and the "No." column total (rows sum to 2,369.07, the total row says 2,366). The legal cell's validation of the offence → section map is the first pilot task on our side of the table.

**20. What would you do first in the pilot?**
Measure baselines in weeks 1–2 on real FIRs — extraction accuracy first, because everything else depends on it — before claiming any time saved.

## New since the proposal (review lists and patterns)

**21. You say eight mandals are "manufacturing belts". How do you know that holds?**
We found them from 2025 cases alone, with a fixed rule: a mandal where three or more villages each have three or more wash or black-jaggery cases in 12 months. Then we counted 2026 once: those eight mandals held 81.0% of 2026's 401 manufacturing cases and 87.0% of the wash litres (77.0% and 83.5% in 2025). It shows where detection keeps happening; it follows where raids were made, and it says nothing about any person.

**22. Can you tell us where the next cases will be?**
Only roughly, and we say how roughly. On 2026, tested once: the top 20 villages hold 14.2% of next month's cases, about 8 times chance; a plain count does nearly as well (13.7%); the monthly spread is 4.9 points. For 5 km map cells the plain count of the last three months is what we show (34.5%), because cells are large and 45% of coordinates are shared points. "Recently risen" areas were no more likely than other busy areas to have a case the next month (43.1% against 47.0%), so we show that as a description, not a prediction. All of it follows where raids were made.

**23. Your "leads" for cases with no named accused: how often are they right?**
Only a person with an earlier case in the register can appear as a lead, and 83% of 2026 accused had none. Tested once on 2026 by hiding known accused: the person was in the top 10 leads for 6.3% of accused, against 2.2% for a list of the station's most frequent accused; among those who could be found at all, 37.0% against 13.0%. It is a lead for review, not evidence, and the screen says so. Of the 390 cases with no named accused, 111 have at least one lead.

**24. How many arrests are pending?**
1,321 cases have an entry under "to be arrested". 1,186 of them carry placeholder IDs only (Test Accused-4, -7, -23), so a person is named in 135. This is as recorded in the register; it has no arrest date or status, so later arrests may not be recorded. 705 of the 1,321 are older than a year.

**25. What is the "litres equal the bottle count" pattern?**
In bottled-liquor cases we read the bottle size and count from the description and compare with the litres recorded. Where the description could be read in full (1,215 of 1,540 cases), 60 differ; in 24 of them the litres value is the number of bottles ("180 ml – 12 bottles" recorded as 12 litres), which overstates the seizure. We hand-checked 30 flagged cases: 24 were real differences and 6 were our rule misreading the text, which was the limit we had set for showing the check at all. Each flag is a question for the station, not an error.

**26. You found your own masking miss. What exactly happened?**
While hand-checking 30 descriptions we saw an officer's name inside a long narrative, where no cue such as "S/o" or "owner" precedes it. In the earlier store 13 of 5,098 descriptions held initials followed by a name, none at Korukonda and none on a demo screen. The rule is fixed and tested, and the store you see today was rebuilt with it: names are masked in 139 descriptions and the scan finds none left. See answer 13a.

**27. Why is there no "source" flag for liquor from other States?**
We built one and switched it off. In our hand check 4 of 17 flags were misread (the brand word "Kerala" read as a State, for example), which is above the 20% limit we had set. The register's own offence type already marks non-duty-paid liquor, so nothing is lost.

**28. You show "how cases like this were charged". How good is that?**
Compared at section level, on 2026 cases, tested once: the sections most often charged for cases like it were the ones actually charged in 92.3% of cases, against 87.8% for simply taking the commonest sections of the offence type in 2025, and 89.0% for a plain count of recent cases at the station; outside duty-paid liquor it is 89.5% against 82.6%. So it is a few points better than a plain count, not more. We compare at section level because the register changed how it writes sections in June 2025 (the same charge is written two ways), and a comparison of the exact wording would flatter the model. The model has no date or month among its inputs. It describes what officers charged, for legal-cell review; it is not a legal opinion. The section-level comparison and the recent-count baseline were worked out after the 2026 run and are marked so in the report.

**29. Did something change in the register in June 2025?**
The way sections are written did: the old style leaves the first section blank ("u/s - r/w 34 (a)") in every case to May 2025 and in none from July; the new style writes both. The differences our register checks flag fall at the same point: bottle count against litres from 9.7% of readable cases to 2.9%, and substances not itemised from 6.7% to 0.9%. That looks like a change in how the register is filled in, not necessarily in what was charged or seized. We have put it to the Department to confirm (data-issues item 24).

**30. Which rules can the rules look-up actually show?**
The two Acts (Excise Act in full, Prohibition Act 47 of 48 sections; s.27 is omitted in the Act), the shop licence rules 2024 (60 rules) and the bar licence rules 2025 (68 rules), each as first issued, with the three amending orders shown beside them and not merged in. Of the 152 rule citations in the register, 21 resolve to a text; 131 cite rules we were not given (the IMFL permit rules 2005 alone are 108). The text is shown word for word and labelled "Department-supplied, not checked against the official gazette".

**31. Can u-FIR take next month's register without rebuilding everything?**
There is an incremental import: it reads a newer register file, adds only new or changed cases, keeps cases that are missing from the newer file and reports them, writes a counts-only import report and one audit entry, and refuses to write to a demo store. We tested it on an invented file only (1 new, 1 changed, 1 missing and 9 unchanged cases, all classified correctly; a second run added nothing), because you gave us one register file. One real check: a dry run of your file against the store built from it found 0 new and 0 missing cases.

**32. What did you add since the proposal that we can use tomorrow?**
Counts and lists, for review: pending arrests, cases with no named accused and their leads, repeat accused, two register checks, manufacturing belts, where next, a station scorecard, a monthly report in Word and a weekly digest. Six more of your own forms pre-filled, a case file and a document checklist. A rules look-up that shows the text word for word. Every list exports as masked Excel or CSV, and each export is one audit entry.

## If asked about something we did not measure

Say: "We have not measured that on your data." Do not quote a synthetic number as if it applied to the register.
