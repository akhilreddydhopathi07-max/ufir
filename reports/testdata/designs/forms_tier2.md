# Design — the six remaining Department forms (P20, item 3)

Written and committed on 10 Dec 2026, before any result for this feature was computed. Counts only in reports. Lists are for review, never conclusions. Sections on forms are what the officer charged. No LLM is used.

**What it is.** The Department's own blank forms, filled in place exactly as the four P16 forms are: notice for appearance (s.35(3) BNSS), information of grounds of arrest (s.47(1) BNSS), intimation of arrest (s.48(1) BNSS), remand report, letter of advice forwarding a material object to an expert, and case diary part I.

**Rules, as in P16.** Only values the register holds are filled, each with its source column; everything else is a yellow "[to be filled by officer]". Never filled, whatever the source: caste, religion, date of birth or age, Aadhaar, identification marks, phone numbers, the relative's name, and the narrative of how the detection was made. The Department's legal wording is kept; a form that cites the CrPC carries the note already used in P16. Leftovers from earlier case drafts in the blank forms (sample sections, a weekday, sample narrative) are removed, and a test fails if one survives. The blank forms are read in place and never copied into the repository; forms made from test data stay under data/testdata/.

**Per accused.** The three arrest forms and the remand report are made for one accused entry at a time (the officer chooses which). u-FIR does not decide who is arrested or who gets a notice: the notice form is offered for any named accused, the grounds, intimation and remand forms for an accused the register lists as arrested.

**Sections on the forms.** What the officer charged, from the register. The grounds-of-arrest form keeps the Department's own heading (s.23 Prohibition Act / s.59 Excise Act r/w s.47(1) BNSS).

**Measured.** For every 2025 and 2026 case each form applies to: fields in the form, share filled, left for the officer, never filled. No tuning, so both years are reported together and apart. Also on 100 forms of each kind: no leftover, no phone or vehicle number, no relation marker, no sensitive field filled, no value without a source.

**Showing a form that fills poorly.** Each form has its own switch. A form whose filled share is under 15% is reported as such with a recommendation; it is switched off by default only if it is under 10%.

**Audit.** One entry per generated form, as in P16: form type, case, counts. No content.

**Changed in P20b (10 Dec 2026), on the Department lead's instruction.** (1) The s.35(3) notice is offered only for an accused in the register's "to be arrested" column (it was: any accused). (2) The offence in the grounds of arrest and the intimation is worded from the register's offence type and the charged sections; the blank form's blanket list ("illegal possession, manufacture, transportation and sale") is not printed. (3) Every sentence that carries register values in the grounds of arrest, the intimation and the remand report ends with "[draft, officer to complete]". In the remand report the Department's own account of the detection is left with its gaps: only the date, the crime number and the sections are put into it; the sentences about grounds explained, relatives informed and medical examination are not touched.
