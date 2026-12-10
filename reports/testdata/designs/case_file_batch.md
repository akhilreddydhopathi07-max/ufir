# Design — case file: all forms for a case in one zip (P20, item 4)

Written and committed on 10 Dec 2026, before any result for this feature was computed. Counts only in reports. Lists are for review, never conclusions. Sections on forms are what the officer charged. No LLM is used.

**What it is.** One click makes every Department form that applies to the case, pre-filled, as .docx files in one zip: FIR, charge sheet, case diary, letter of advice, vehicle confiscation proposal if a vehicle was seized, and for each named accused the forms that apply to that accused.

**Rules.** Exactly the same builders as the single forms: no field is filled in the batch that would be blank singly. File names carry the form and the case number, never a person's name. A text file in the zip lists the forms, their filled / blank / never counts, and the line "pre-filled from the register; the officer decides; nothing here is final". Forms that are switched off are not included.

**Audit.** One entry for the batch (not one per form): case, number of forms, total filled / blank / never counts. No content.

**Limits.** The destruction proposal is per station and month, so it is not part of a case file. Generating a case file writes one audit entry in the store it is generated on.
