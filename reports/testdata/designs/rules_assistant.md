# Design — rules assistant on a Department-supplied index (P20, item 2)

Written and committed on 10 Dec 2026, before any result for this feature was computed. Counts only in reports. Lists are for review, never conclusions. Sections on forms are what the officer charged. No LLM is used.

**What it is.** Look-up of the text of the Acts and Government Orders the Department supplied with the test data: a question returns the passages themselves, word for word, each with its document, section or page. Nothing is generated or summarised.

**A separate index.** The verified index (data/statutes/index.json, 82 entries) is not touched. A second index, labelled **"Department-supplied"**, is built on the laptop from the PDFs in the Department's folder, read in place: A.P. Excise Act 1968, A.P. Prohibition Act 1995, NDPS Act 1985 and the five G.O.s. Acts are cut into sections by their numbered headings; G.O.s into pages. Each entry keeps the file name, page and a hash of the text. The index file is written beside the test stores and is not committed (the source files were supplied by the Department); the build is re-runnable.

**Must contain.** Excise Act s.31, s.41 and s.59 and Prohibition Act s.9 and s.23, each with text. The build fails if any is missing. Reported: sections found per Act against the Act's own arrangement of sections.

**Label on every passage.** "Department-supplied text: taken from the file as given, not checked against the official gazette" — or "verified index" for an entry of the 82. Sections s.23 and s.59 still refer to the Code of Criminal Procedure, 1973; the note "refers to CrPC; BNSS in force from 1 July 2024 — for legal-cell review" is shown with them.

**Retrieval.** (1) A section or rule number with an Act named → that entry. (2) Otherwise TF-IDF over heading and text (words and word pairs), top 3 passages.

**Test, fixed before retrieval is run.** 20 number look-ups (sections drawn at random with seed 20261210 across the three Acts) and 20 topic questions written from the Acts' arrangement-of-sections headings, each with the one section that answers it. Scored: right section first, and in the top 3. There is no 2025 / 2026 split because this is not register data.

**Bar.** Number look-ups: all 20 right. Topic questions: right section in the top 3 for at least 14 of 20. If the topic bar is missed, topic search is switched off and only number look-up is offered.

**Where.** A new question type in Ask u-FIR ("what does section 59 of the Excise Act say", "rule on …"), logged like every question (one audit entry, counts only, no passage text), and a link from the arrest forms to s.23 / s.59 and s.21 / s.53.

**Limits.** A passage is the text of the file as supplied; amendments after the file's date are not known. It is not advice.
