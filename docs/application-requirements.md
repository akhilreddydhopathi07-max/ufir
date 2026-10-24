# u-FIR Hackathon — Application Requirements Checklist

**Source:** https://ailivinglabs.ap.gov.in/hackathon-arena/ai-enabled-unified-first-information-report-u-fir-a8eb
**Captured:** 24 Oct 2026 (form read directly from the live page + its `app.js`; no login wall — "account-free registration")
**Deadline:** 30 Oct 2026, 04:53 PM IST

---

## 0. The headline finding

The application form is **short and administrative**. There are **no** fields for team members, pitch deck, demo video, GitHub/repo link, prototype URL, abstract, or written answers to the scoring criteria.

**The only substantive input is ONE proposal — either an uploaded file (PDF / Word / PowerPoint, ≤ 4 MB) or a single URL.** Everything the screeners score (Innovation 25 / Accuracy 20 / Usability 15 / Scalability 15 / Impact 15 / Privacy & Security 10, threshold 70/100) must be inside that one document or behind that one link.

---

## 1. Key dates (all IST)

| Milestone | Date / time |
|---|---|
| Applications opened | 06 Oct 2026, 04:53 PM |
| **Application deadline** | **30 Oct 2026, 04:53 PM** |
| Shortlist announcement | 03 Nov 2026, 04:53 PM |
| Presentation / demo | 13 Nov 2026, 04:53 PM |
| Winner announcement | 16 Nov 2026, 04:53 PM |

Prizes: Rank 1 ₹5,00,000 · Rank 2 ₹3,00,000 · Rank 3 ₹2,00,000.

---

## 2. Form fields — exactly as the page defines them

Form: `POST …/u-fir-a8eb/apply`, `multipart/form-data`, CSRF-protected, `novalidate` (server does the real validation).

### Section A — Organisation or applicant

| # | Field | Required | Type / constraints (from HTML) | Notes |
|---|---|---|---|---|
| A1 | **Entity name** | Yes | Text, **max 40 chars**, pattern `[A-Za-z0-9][A-Za-z0-9 .&()'/-]{0,39}` — must start with a letter/digit; only letters, digits, space, `. & ( ) ' / -` allowed | Decide the exact legal/brand string for CittaAI now (no commas, no "Pvt. Ltd," comma issues). |
| A2 | **Entity type** | Yes | Select: `Startup` / `Technology Expert` / `MSME` | Choosing **Startup** reveals A3–A4. |
| A3 | DPIIT registration | Only if A2 = Startup | Radio: Yes / No | Hidden for Technology Expert and MSME. |
| A4 | DPIIT registration number | Required if A3 = Yes | Text, max 80 chars | Have the DPIIT number ready if claiming Startup + Yes. |
| A5 | **Date of incorporation** | Yes | Date picker, max = today (24 Oct 2026) | Needs the actual incorporation date of the applying entity. |
| A6 | **Website URL** | Yes | URL, max 500 chars, placeholder `https://example.org` | Must be a valid `https://…` URL. |

### Section B — Registered location

| # | Field | Required | Type / constraints | Notes |
|---|---|---|---|---|
| B1 | **State / Union Territory** | Yes | Select (all Indian states/UTs) + "Not in list? Add" free text (max 100) | |
| B2 | **District** | Yes | Select (populated after state) + "Not in list? Add" free text (max 120) | |
| B3 | **City / town** | Yes | Select (populated after district) + "Not in list? Add" free text (max 120) | |

### Section C — Primary contact

| # | Field | Required | Type / constraints | Notes |
|---|---|---|---|---|
| C1 | **Contact-person name** | Yes | Text, max 160 | |
| C2 | **Email address** | Yes | Email, max 320 | **Unique per hackathon** — the same email cannot be used for two applications. |
| C3 | **Mobile number** | Yes | Tel, max 15, pattern `(?:\+91[- ]?)?[6-9][0-9]{9}` — Indian 10-digit starting 6–9, optional `+91` | **Unique per hackathon.** |

### Section D — Proposal (the only substantive input)

| # | Field | Required | Type / constraints | Notes |
|---|---|---|---|---|
| D1 | **Upload proposal** | One of D1/D2 | File. Accepted: `.pdf .doc .docx .ppt .pptx` (MIME: application/pdf, msword, wordprocessingml.document, ms-powerpoint, presentationml.presentation). **Maximum 4 MB.** | Single file only. No ZIP, no images, no video. |
| D2 | **Proposal URL** | One of D1/D2 | URL, max 1000 chars | Page text: "Provide either an uploaded file **or** a valid proposal link." |

### Section E — Anti-spam & consent

| # | Field | Required | Notes |
|---|---|---|---|
| E1 | "Leave this field empty" (`company_fax`) | Must stay **empty** | Honeypot. Do **not** let browser autofill touch it — filling it will likely get the submission silently rejected. |
| E2 | **Consent checkbox** | Yes | "I confirm that the information is accurate and consent to its use for this hackathon. I understand that shortlisted applicant and entity names may be published, as described in the Privacy Policy." |
| E3 | Submit application | — | |

### What happens after submit (from `app.js`)

- Success screen shows **"Application submitted successfully — Your reference is `<code>`. Keep it safe for future communication."** Record this reference.
- An **"Edit and resubmit"** link is offered. Warning text: *"Any edit is treated as a fresh submission and must be verified by the administrator again. … Your earlier verification and scores will not carry forward."* → **Submit once, submit final.** Do not plan on iterating after submission.
- "Uploads are stored securely. Administrators review every new or revised submission."

---

## 3. What is NOT asked for (so it must go inside the proposal, if at all)

| Item | On the form? | Where it must live |
|---|---|---|
| Team members / roles / sizes | **No** | Proposal |
| Pitch deck | **No separate field** | The proposal itself can be a PPT/PPTX ≤ 4 MB |
| Demo video | **No** | Link inside proposal (YouTube/Drive unlisted) — not scored at screening unless the reviewer clicks |
| GitHub / repo link | **No** | Link inside proposal |
| Prototype / live demo URL | **No** | Link inside proposal (or use it as the Proposal URL — see §5) |
| Abstract / problem statement / approach text | **No** | Proposal |
| Answers to the six screening criteria | **No** | Proposal — structure it around them explicitly |
| Word / character limits on content | **None** (only the 4 MB file cap) | — |
| Budget / pricing | No | Optional in proposal |
| Multiple files / appendices | **No** | Merge into the one file or link them from it |

---

## 4. Pre-submission checklist

**Entity details (collect now — these block submission if missing)**
- [ ] Final entity name string ≤ 40 chars, matching the allowed character set (test: no commas, no `,` `#` `@` `_`)
- [ ] Entity type decision: Startup / Technology Expert / MSME
- [ ] If Startup → DPIIT registered? → DPIIT number (if Yes)
- [ ] Date of incorporation (exact date)
- [ ] Website URL (live, https)
- [ ] Registered state / district / city as per registration (not office location, if different)

**Primary contact**
- [ ] Contact-person name
- [ ] Email (one that has **not** been used for another u-FIR application)
- [ ] Indian mobile, 10 digits, starts 6–9 (one that has **not** been used for another u-FIR application)

**Proposal**
- [ ] Decide format: PDF (safest, renders identically for reviewers) vs PPTX vs DOCX
- [ ] File **≤ 4 MB** — compress images; avoid embedded video/fonts
- [ ] Structured around the **screening rubric** (Innovation & AI Advancement 25 · Accuracy & Reliability 20 · Usability & Accessibility 15 · Scalability & Deployment 15 · Impact 15 · Data Privacy & Security 10) — the admin screener scores each "up to 5 points", 70/100 to shortlist
- [ ] Also seeds the **jury rubric** (Relevance 15 · Innovation 10 · Feasibility & Scalability 15 · Data & Integration 10 · UX & Accessibility incl. language support 20 · Impact 20 · Demo 10)
- [ ] States our locked assumptions openly (risk definition, data mix, legal scope, roles, on-prem deployment, synthetic data, API for CCTNS)
- [ ] Contains: team, architecture, demo-video link, repo link, prototype screenshots, pilot plan (3 districts / 5–10 users / 60 days / >90% risk-prediction accuracy)
- [ ] All embedded links tested from an incognito window (unlisted video, public repo or access-granted)
- [ ] Optional: Proposal URL as a fallback copy of the same document (see §5)

**Submission mechanics**
- [ ] Submit from a normal browser with autofill **disabled** on the page (honeypot risk)
- [ ] Tick consent checkbox
- [ ] Submit well before **30 Oct, 4:53 PM IST** (not a midnight deadline — note the odd time)
- [ ] Screenshot the success screen and **save the reference code**
- [ ] Do **not** use "Edit and resubmit" unless something is wrong — it resets verification and scores

---

## 5. Decisions the team needs to make

1. **Upload vs URL.** The form says "either/or". A PDF upload is the safe primary. A URL (e.g. a hosted PDF or a one-page site linking deck + video + repo) is useful only if the reviewer clicks through; it cannot be relied on for scoring. Recommendation: upload the PDF; put the live links inside it.
2. **PDF vs PPTX.** A PPTX counts as the "proposal", so a well-designed deck exported to PDF satisfies both "deck" and "proposal" in one file. Keep under 4 MB.
3. **Entity type.** Startup (with/without DPIIT) vs MSME vs Technology Expert — affects what IDs are needed and how the entity is published if shortlisted.
4. **Who is the primary contact.** Their email + mobile become the unique key for this application and the channel for shortlist/demo communications.

---

## 6. Organiser contacts (from the page)

- Kolla Sri Harsha (Manager, EY): sri.kolla@in.ey.com · +91-7013787711
- Surabhi Sahu (Consultant, EY): surabhi.sahu@in.ey.com · +91-9711493204
- Niharika Joshi (Assistant, EY): Niharika.Joshi1@in.ey.com · +91-9953159122
- Swagata Biswas (Assistant, EY): swagata.Biswas@in.ey.com · +91-9748461275

Help & grievance page: https://ailivinglabs.ap.gov.in/grievance · Privacy Policy: https://ailivinglabs.ap.gov.in/privacy-policy · Terms of Use (generic platform terms; nothing hackathon-specific about IP or submissions): https://ailivinglabs.ap.gov.in/terms-of-use
