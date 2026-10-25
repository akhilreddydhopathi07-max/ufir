# System Architecture

**u-FIR: AI-Enabled Unified First Information Report — CittaAI submission**
*Proposal section 04 · also the build blueprint for tasks P5–P8*

This design follows the assumptions and fixed principles in `02-assumptions-and-scope.md` and is measured against the synthetic dataset described in the README (300 cases, 1,017 documents, ground truth for every person, vehicle, place, seizure and section). Three ideas run through every component: the system reads records exactly as officers already write them; every AI output carries the evidence it was derived from; and nothing an AI produces enters a case record until an officer accepts it — at the point where it is used, not as a separate review of every fact. The detailed diagram shows the three officer-in-the-loop points (red hexagons) explicitly.

## 1. End-to-end architecture

### 1a. Overview (proposal slide)

![u-FIR architecture — overview](assets/architecture-simple.svg)

*(PNG for slides: `assets/architecture-simple.png`, 16:9.)*

### 1b. Detailed flow (technical appendix)

![u-FIR architecture — detailed](assets/architecture-detailed.svg)

*(Source: `proposal/assets/architecture-detailed.mmd`; PNG at `assets/architecture-detailed.png`.)*

```mermaid
flowchart TD
    classDef store fill:#eef3f8,stroke:#4a6a8a,stroke-width:1px,color:#111
    classDef ai fill:#fff4e0,stroke:#c77d00,stroke-width:1px,color:#111
    classDef rule fill:#eaf6ea,stroke:#2e7d32,stroke-width:1px,color:#111
    classDef officer fill:#fde8e8,stroke:#b71c1c,stroke-width:2px,color:#111
    classDef out fill:#ede7f6,stroke:#4527a0,stroke-width:1px,color:#111

    subgraph ING["1 · Ingestion  (src/ingest)"]
        A1["Existing case files<br/>FIR · case diaries · progress reports<br/>chargesheets · court documents"]
        A2["Typed text<br/>(.txt / .docx / CCTNS export)"]
        A3["Scanned PDFs → Indic OCR<br/>(Telugu + English)"]
        A4["Script & language detection<br/>en / te / mixed-transliterated"]
        A5["Transliteration normalisation<br/>Telugu script ↔ Latin, phonetic keys"]
        A1 --> A2 --> A4
        A1 --> A3 --> A4 --> A5
    end

    subgraph EXT["2 · Extraction  (src/extract)"]
        B1["LLM extraction → fixed JSON schema<br/>persons · roles · aliases · father/husband name<br/>places · vehicles · phones · seizures · sections · dates"]:::ai
        B2["Every field carries<br/>evidence span (doc id + char offsets)<br/>+ confidence"]:::ai
        B3["Rule-based validation & normalisation<br/>AP vehicle regex · qty → litres/kg<br/>date parsing · phone format · section syntax"]:::rule
        B1 --> B2 --> B3
    end

    subgraph STORE["3 · Structured store  (SQLite → PostgreSQL)"]
        C1[("cases · documents · mentions<br/>evidence_spans · normalised_facts")]:::store
    end

    subgraph RES["4 · Entity resolution  (src/resolve)"]
        D1["Blocking on phonetic key<br/>of normalised name"]:::rule
        D2["Pairwise scoring<br/>name similarity + father/husband name<br/>+ village + age + phone + vehicle"]:::rule
        D3{"Role-aware gate<br/>witness / mediator never<br/>merged into accused"}:::rule
        D4["Auto-merge<br/>(score ≥ high threshold)"]:::rule
        R1{{"OFFICER REVIEW QUEUE<br/>uncertain matches<br/>accept · reject · split"}}:::officer
        D1 --> D2 --> D3 --> D4
        D3 --> R1
    end

    subgraph KG["5 · Knowledge graph  (src/graph)"]
        E1[("Persons · Vehicles · Places<br/>Phones · Cases · Officers")]:::store
        E2["Network detection<br/>connected components · shared assets<br/>co-accused · supplier disclosures"]:::rule
        E3["Repeat-offender view<br/>cross-station / cross-district"]:::rule
        E4["Stock-witness flag<br/>same mediator across many<br/>unrelated cases"]:::rule
        E1 --> E2
        E1 --> E3
        E1 --> E4
    end

    subgraph MOD["6 · Officer-facing modules"]
        F1["C2 · Case summary & timeline<br/>(src/summarise)"]:::ai
        F2["C3 · Legal section suggestion<br/>retrieval over VERIFIED statute index<br/>with citations (src/legal)"]:::ai
        F3["C5/O2 · Draft case diary & chargesheet<br/>from structured facts only (src/draft)"]:::ai
        F4["O4 · Hotspot detection<br/>spatial clustering (src/hotspots)"]:::rule
        F5["Reoffending risk model<br/>+ per-person explanation (src/risk)<br/>pilot target > 90 %"]:::ai
        F6["O5 · Role-based chatbot (src/chat)<br/>access filter BEFORE retrieval"]:::ai
    end

    R2{{"REVIEW QUEUE — backlog digitisation<br/>only facts below confidence threshold<br/>prioritised by how often the record is used"}}:::officer
    R3{{"OFFICER CONFIRMS AT POINT OF DECISION<br/>a fact is confirmed when used in a section<br/>suggestion · draft · merge · risk flag"}}:::officer

    subgraph AUD["7 · Audit  (src/audit)"]
        G1[("Immutable audit log<br/>every AI output + evidence + model version<br/>every officer accept / edit / reject")]:::store
    end

    subgraph API["8 · Delivery"]
        H1["FastAPI REST API<br/>(src/api) — CCTNS-ready"]:::out
        H2["Streamlit dashboard<br/>Telugu + English (src/ui)"]:::out
    end

    RBAC["Role-based access control<br/>station → circle → district → state<br/>from jurisdictions.json"]:::rule

    A5 --> B1
    B3 -->|high confidence: auto-accepted<br/>with evidence span| C1
    B3 -.->|low confidence| R2
    R2 --> C1
    C1 --> D1
    D4 --> E1
    R1 --> E1
    C1 --> F1
    C1 --> F2
    C1 --> F3
    C1 --> F4
    E1 --> F5
    E3 --> F5
    E2 --> F6
    C1 --> F6
    F1 --> R3
    F2 --> R3
    F3 --> R3
    F5 --> R3
    R3 --> G1
    R2 --> G1
    R1 --> G1
    F6 --> G1
    F4 --> H1
    R3 --> H1
    H1 --> H2
    RBAC --> F6
    RBAC --> H1
    RBAC --> H2
```

### How a case moves through the system

**Ingestion.** A case folder arrives as it is — typed text files, Word exports or scanned PDFs. Scans go through Indic OCR; every document is then tagged by script and language (English, Telugu script, or English with transliterated Telugu), and names and place words are normalised to a common Latin form plus a phonetic key, so that `వెంకటేష్`, `Venkatesh` and `Venkatesu` all block together later. No officer changes anything about how they write.

**Extraction.** An LLM reads each document against a fixed JSON schema (persons with role, alias and father's/husband's name; places; vehicles; phone numbers; seizures with quantity and unit; sections cited; dates). The schema forbids free text outside the fields, and every value must be returned with the span of source text it came from (document id plus character offsets) and a confidence. A deterministic validation layer then checks and normalises: AP registration numbers are matched against the state format and canonicalised; quantities are converted to litres or kilograms (`ten litres`, `10L`, `48 bottles × 180 ml` → `8.64 L`); dates in six written styles are parsed; phone numbers are checked for Indian mobile format; section strings are parsed into act + section. Fields that fail validation are kept but flagged, never silently dropped.

**Confidence-gated acceptance, not fact-by-fact review.** Reviewing each fact one by one would recreate the paperwork the system is meant to remove, so officer attention is spent in two places only. For the backlog — five years of records digitised in batch — extraction is automatic: facts at or above the confidence threshold are accepted and stored with their evidence spans, and only facts below the threshold enter a review queue, prioritised by how often the record is actually used (a case that is opened, cited in a new case, or part of a network ranks above one nobody has touched). For live use, confirmation happens at the point of decision: when a fact is used in a section suggestion, a draft, an entity merge or a risk flag, the officer sees it beside the highlighted source text and accepts, edits or rejects it there, once. Expected review load is only the share of facts below the confidence threshold — we report this percentage on the synthetic set in P5. Every acceptance, automatic or by an officer, is written to the audit log with the evidence span.

**Entity resolution.** Mentions are grouped into candidate persons in two stages. Blocking uses the phonetic key of the normalised name, so comparisons are only made within a small set. Scoring then combines name similarity (after transliteration), father's or husband's name, village, age band, shared phone and shared vehicle into one match score. A role-aware gate sits in front of merging: a mention in the mediator or panch-witness role is never merged into an accused entity on name similarity alone, because the same village names recur in both roles and a wrong merge would put an innocent witness into a criminal network. High-confidence pairs merge automatically; everything in the uncertain band goes to an officer review queue with the evidence for both sides. Accepted and rejected pairs are stored and reused as constraints.

**Knowledge graph.** Resolved persons, vehicles, places, phones, cases and officers become nodes; co-accused relationships, "used vehicle", "found at", "phone noted", and supplier disclosures from case diaries become edges. Three views are computed on top of it: networks, repeat offenders (persons with two or more cases, with the stations and districts they span), and a stock-witness flag for a mediator who appears across an unusual number of unrelated cases — a quality signal for prosecution rather than an accusation.

**Leads versus links.** Not every edge defines a network. Two people are *linked* when the record shows them accused together, sharing a vehicle or a phone across cases, or when a disclosure ("works for X", "stock supplied by Y") is corroborated — named in two or more cases, or backed by one of those hard edges. A single uncorroborated statement by one accused is kept as a *lead*: visible on the person's page, never used to connect groups. On the synthetic set this one rule is the difference between five recovered networks (Jaccard 0.67–1.00 against the planted ones, no spurious network) and a single 80-person blob that swallowed all five. Being caught at the same place is never a link either; that belongs to the hotspot layer.

**Identity review, triaged.** Resolution leaves an identity review queue (pairs in the review band, plus every witness-versus-accused pair the role gate refused to merge automatically). Officers do not see all of it. A pair is *active* only when the decision changes something: repeat-offender status, network membership, or a case opened or edited recently. Everything else is *deferred* silently and reconsidered automatically whenever pooled evidence — phones, vehicles or relation names across the two clusters — pushes the score over the auto-merge threshold. Active pairs are grouped into review cards, one per anchor person ("are these N spellings one person?"), with the evidence of every spelling side by side. On the synthetic set: 363 queue pairs → 336 active → **114 cards**, 14 deferred, 13 merged by pooled evidence; across five years of three districts' records that is minutes per station per week, not a backlog.

**Verified citations and the consistency check.** The legal module never writes a section number from memory. `data/statutes/index.json` holds only text fetched from official sources — India Code section records for the NDPS Act, BNS and BNSS, the official India Code PDFs of the A.P. Excise Act, 1968, the A.P. Prohibition Act, 1995 and the (repealed) IPC, and the Central Bureau of Narcotics copy of the NDPS small/commercial-quantity notification — each entry with its source URL, fetch date and SHA-256; `data/statutes/SOURCES.md` lists what could not be verified (the as-amended CrPC 1973, the official IPC→BNS correspondence table), which stays out of the index and is therefore never suggested. Suggestions come from rules over stored facts (substance, quantity, vehicle, derived activity, offence date, number of accused, earlier cases) through an offence→section map drafted from the verified text and awaiting legal-cell validation; BM25 retrieval attaches the exact passage; every card shows the triggering facts with their evidence spans, the passage, the source and a confidence, in English and Telugu. Sections the record cannot yet support (conspiracy, enhanced punishment after a conviction, sale of noxious drink) are shown as *conditional* with the missing fact named. A consistency check then compares what the documents cite with what the facts support and raises review flags — cited but unsupported, supported but not cited, era mismatch across 1 July 2024, citation not in the verified index — phrased for officer/prosecutor review, never as officer error. On the synthetic set: 4,393 suggestions, 0 outside the index (a tested hard rule); core charging sections precision 1.00 / recall 1.00 on the 2024–26 test cases against the map (0.92 before P8 added narrative decoy seizures — quantity *not stated* — to extraction); NDPS quantity band correct in 51 of 51 ganja cases.

**Officer-facing modules.** Each module consumes the structured record, not raw text, and each one shows its evidence: summaries and timelines cite the documents and spans they draw on; legal section suggestions are produced by retrieval over a verified statute index and are returned only with the retrieved statute text as citation, so a section that is not in the index cannot be suggested; drafts of case diaries and chargesheets are generated from structured facts only and mark every sentence with its source fact; hotspots are computed by spatial clustering of offence locations with time decay; the reoffending risk score comes from a supervised model trained on time-cutoff features (prior cases, days since last case, stations and districts spanned, quantities, known co-accused) and is shown with its top contributing factors for that person; the chatbot answers from documents the user's role is permitted to see, with the permission filter applied before retrieval so restricted content can never reach the language model (in the prototype it answers defined question types without a language model).

**Officer confirmation at the point of decision.** Sections, drafts, summaries, merges and risk flags are suggestions, each shown with the facts and evidence it rests on. The officer accepts, edits or rejects them on screen — confirming the underlying facts in the same action — and the system keeps the officer's version. Nothing unconfirmed is written into a case record or shown to another user as fact.

**Audit and delivery.** The audit log is append-only and hash-chained: every row stores the hash of the row before it, so changing, inserting or deleting any row breaks the chain, and a "verify chain" check re-hashes the whole log on demand. It stores every AI output with its evidence, model identity and version (and prompt version when a language model is used) and timestamp — facts (auto-accepted or queued), identity merges and review cards, networks, legal suggestions, consistency flags and risk scores — and every officer accept / edit / reject with the before and after values, role, jurisdiction, time and reason. One service layer (`src/service.py`) serves both the REST API (so CCTNS or any Department system can pull structured cases, entities and audit trails) and the Streamlit dashboard, the officer's working surface in Telugu and English; jurisdiction scoping lives inside that layer, so both surfaces give exactly the same scoped answers.

## 2. Requirements traceability

| Requirement (brief) | Delivered by | How it is demonstrated and measured |
|---|---|---|
| **C1 / O1** Convert messy case files into structured, searchable data | `src/ingest`, `src/extract`, structured store; confidence-gated auto-acceptance with a prioritised review queue for low-confidence facts | Per-field precision/recall against `ground_truth.json` on 300 synthetic cases: persons, vehicles, places, seizures (quantity + unit), sections, dates. Target ≥ 90 % F1 on persons and vehicles in the prototype. Also reported: percentage of facts below the confidence threshold (expected review load) and precision of the auto-accepted facts. |
| **C2** Summarise cases and build timelines | `src/summarise` | Timeline events checked against the dated events in ground truth (FIR, diaries, chargesheet, seizure); summary faithfulness scored by whether every stated fact has an evidence span. Demo: one case, summary and timeline with click-through to source. |
| **C3** Suggest legal sections grounded in case facts | `src/legal` (rules over stored facts + BM25 over the verified statute index `data/statutes/index.json`; no LLM) | Core charging sections vs the offence→section map applied to ground truth: P 1.00 / R 1.00 on the 2024–26 test cases (R 0.92 before the P8 decoy-seizure fix); unverified-section emission 0 of 4,393 (hard rule, tested); NDPS quantity band 51/51; consistency flags across all 300 cases (`reports/legal_eval.md`). Demo shows the verified statute passage, source URL and evidence spans beside each suggestion (`reports/sample_legal.md`). |
| **C4 / O3** Detect repeat offenders and networks across spelling variations | `src/resolve` (blocking on phonetic keys, phones, vehicles; weighted pairwise scoring; cannot-link constraints; role-aware gate; constrained closure), `src/graph` (leads-vs-links person projection) | Entity resolution scored as pairwise precision/recall/F1 against canonical `person_id` in `persons.json` (1,112 written variants, three scripts): **F1 0.992 overall, 0.991 on the test slice**; recall by variant type (Telugu script 0.994, initials 0.984, name order 0.995, transliteration 0.983, alias 0.942). Zero witness-into-accused merges. Repeat offenders: precision 0.92, recall 1.00. Network recovery: all five planted networks (Jaccard 0.67–1.00), zero spurious. Review load after triage: 114 cards. Demo: graph view of one network across two districts. |
| **C5 / O2** Auto-draft case diaries and chargesheets | `src/draft` (fixed English + Telugu sentence templates filled only from stored facts, verified offence-map entries, officer decisions, identity cards, the document list and the jurisdiction register; no LLM) | Charge sheet draft (case particulars, accused, sections, brief facts, property, vehicle, witnesses and mediators, Chemical Examiner status, documents) and next case-diary entry, every line carrying its fact ids; anything not in the record is a visible "[to be filled by officer]". Prototype (P9c), drafts built from the FIR and case diaries only — the real charge sheet is never read: on the 55 test cases (2024–26) with a real charge sheet, **fact recall 95.4 %** of the 857 charge-sheet facts a draft can know (dev 96.1 %), 76.2 % of all 1,073 counting submission date, signing officer and the s.173 CrPC / s.193 BNSS basis, which are left to the officer by design; **unsupported lines 0 of 7,650** (every line re-renders from its cited sources; tested on all 300 cases × both drafts × both languages); placeholders per draft mean 8.8 (charge sheet, 7–12) and 5.9 (diary entry). Misses shown, not guessed: absconding status 0/24, phones 13/18, seizure items 55/59. Disclosed: the by-design rule was extended to s.193 BNSS after the single test run (as run: 86.7 %) (`reports/draft_eval.md`). Demo: Draft tab with sources on hover; the officer's edited version is saved and before/after written to the audit log. |
| **O4** Identify crime hotspots | `src/hotspots` | Clusters compared with the four planted hotspots (`H1–H4`); recall of planted hotspots and false-cluster count. Prototype (P9a): offence locations matched to the village register, DBSCAN per offence type (≥ 5 cases within 1 km, fixed in advance) recovers **4 of 4 planted hotspots with 0 false clusters** in every time window — easy on synthetic data, where each hotspot is one village with exact coordinates; geocoding free-text places is the real-world hard part (`reports/hotspots_eval.md`). Demo: map with offence-type and period filters. |
| **O5** Role-based chatbot | `src/chat` ("Ask u-FIR", no LLM in the prototype) → role-scoped `src/service.py` | Seven question types — cases against a person (any spelling or script), persons linked to a vehicle or phone, cases in a station / district between dates, repeat offenders in my jurisdiction, sections suggested for a case, my pending review items, network of a person — in English, transliterated Telugu and Telugu script, parsed with patterns + fuzzy matching; answers come only through the service layer, so the role filter applies before anything is retrieved. Prototype (P9c): 26-question suite asked by SI, CI, District and HQ (104 answers) — **0 out-of-jurisdiction fields leaked**, every cited case visible to the asker, every question and answer in the audit log; "cases against Chintala Bhaskar" gives the SI 1 case plus "linked record exists — request access" lines for 3 districts, and HQ 5 cases. Unrecognised questions get the list of question types with examples; free-form questions are the LLM upgrade path for the pilot. |
| Works on existing records without changing how officers write | `src/ingest` (OCR, language detection, transliteration), schema-driven extraction | Demonstrated by running the pipeline on raw station files in three styles and three language modes with no pre-processing by the officer. |
| Handles name variations (transliteration, initials, order, aliases, father's name, Telugu script) | `src/ingest` normalisation + `src/resolve` | Resolution F1 reported separately per variant type (Telugu script, initials, alias, transliteration) so weaknesses are visible. |
| Every AI decision logged and reviewable | `src/audit` + officer-in-the-loop points R1–R3 (merge queue, backlog review queue, point-of-decision confirmation) | Audit viewer in the dashboard; count of AI outputs without an audit record must be 0, including auto-accepted facts; supervisors can replay any decision with its evidence, confidence and model version. Prototype (P9a): 20,847 existing AI outputs backfilled, officer decisions appended with before/after, role and reason; tests show UPDATE / DELETE are refused and tampering with any one row is detected. |
| Results via API or dashboard | `src/service.py` → `src/api` (FastAPI), `src/ui` (Streamlit) | One service layer with role scoping inside every function; the API and the dashboard are thin wrappers over it, so the same case shows the same scoped content through both. OpenAPI document at `/docs`; prototype auth by role + jurisdiction headers. Tested: an SI, CI or District Superintendent cannot obtain any field of an out-of-jurisdiction case through any function — only "a linked record exists in <district>; request access from the District office". |
| Risk prediction, pilot > 90 % | `src/risk` (features from as-of-cutoff snapshots of our own pipeline; logistic regression with per-factor contributions) | Labels from our resolved records (agreement with `reoffence_labels.csv` 0.94, κ 0.82); chosen on 2022–23 cutoffs, scored once on held-out 2024–early-2025 cutoffs (287 person-cutoffs, 65 reoffended): **ROC-AUC 0.82 [0.75–0.89], recall 0.80, precision 0.49, F1 0.61** vs rule '≥ 2 prior cases' 0.69 / 0.55 / 0.49 / 0.52 (ROC-AUC gain +0.13, CI excludes 0). Accuracy 0.77 equals 'predict no reoffence' (0.77) at 23% prevalence, so the pilot target should be stated as recall within a review budget plus high-band precision, alongside accuracy. With the budget fixed at the top 20 % of scores (fixed before computing), model and rule catch about the same share of reoffenders — **recall 0.45 [0.35–0.67] vs 0.45 [0.34–0.59], precision 0.51 vs 0.50** — the model's higher recall above comes from flagging 37 % of persons against 25 % for the rule; its gain is in ranking (ROC-AUC). Bands are rank-based within each district (High = top 10 %, Medium = next 20 %); on the test cutoffs 64 % of High, 44 % of Medium and 10 % of Low reoffended. Per-district false-positive rate 0.20–0.30, recall 0.71–0.86. Synthetic data with a planted process: a method check, not real-world accuracy (`reports/risk_eval.md`). |

## 3. Components, techniques and choices

| Component | Technique | Prototype (3-day build, synthetic data) | Pilot / production (AP State Data Centre) |
|---|---|---|---|
| Ingestion & OCR | File intake, OCR for scans, script/language detection, transliteration normalisation | Python; typed `.txt` from the synthetic set; OCR path stubbed with an open-source OCR engine on a few generated scans; `indic-transliteration` for Telugu↔Latin; rule-based script detection | Indic OCR service with Telugu models, document queue, de-skew and quality scoring; language-ID model; same normalisation code |
| Extraction | LLM with strict JSON schema, evidence spans, confidence; post-hoc rule validation | Hosted LLM API behind a provider interface (synthetic data only); pydantic schema; regex/`dateparser`-style normalisers | Open-weight multilingual LLM served on-prem behind the same interface; few-shot examples drawn from Department-reviewed cases; batch pipeline |
| Structured store | Relational tables for cases, documents, mentions, evidence spans, facts, reviews | SQLite (single file, zero setup) | PostgreSQL with row-level security by jurisdiction; full-text search |
| Entity resolution | Phonetic blocking, weighted pairwise scoring, role-aware gate, review queue | `rapidfuzz` for similarity; custom phonetic key for Indian names; thresholds tuned on `persons.json` | Same algorithm with learned weights (pairwise classifier trained on officer-reviewed pairs); incremental resolution on new cases |
| Knowledge graph & networks | Property graph; connected components, shared-asset edges, stock-witness statistic | `networkx` in memory; `pyvis` for the interactive view | Graph database at state scale (millions of mentions), with the same node/edge schema exported from the relational store |
| Case summary & timeline | Structured-fact summarisation with citations | LLM over the reviewed facts, template-constrained; timeline from dated facts | Same, on-prem model; cached per case version |
| Legal section suggestion | Rules over stored facts + BM25 over a verified statute index (act, section, text, in-force notes, source URL, SHA-256); no LLM in the prototype | Index built in P7 from official text only (India Code records and PDFs, CBN copy of the quantity notification); offence→section map drafted from the text, legal-cell validation pending; an LLM, if added later, may only re-rank retrieved candidates | Index maintained by the Department's legal cell with effective dates and circulars; CrPC 1973 and the official IPC→BNS table added once the official PDFs are obtained; same hard rule |
| Drafting | Fixed bilingual templates filled from stored facts; sentence→source links; placeholders for anything missing | No LLM: charge sheet and next case-diary entry in English and Telugu; each line re-rendered from its cited sources (unsupported lines 0, tested); officer edit + accept audited | Department-approved templates per document type; an on-prem LLM may smooth wording only if every sentence still passes the same source check |
| Hotspots | Spatial clustering with time decay (e.g. DBSCAN/grid density), per offence type | `scikit-learn` DBSCAN on offence coordinates; `folium` map | Same, plus geocoding service for places without coordinates |
| Risk model | Logistic regression on time-cutoff features built from as-of snapshots (cases and documents dated before the cutoff; resolution, triage merges and graph re-run per cutoff); top-3 factors = coefficient × standardised value, in English and Telugu; random forest kept as comparison | scikit-learn; person-grouped 5-fold CV on training cutoffs chooses feature set, regularisation and the F1-optimal threshold; bands by rank within district (top 10 % / next 20 %); no village, relation name, age, gender, caste/religion/community proxies, phone or home district among inputs (tested); scores + factors + model version logged in `risk_scores` | Retrained on Department data with time-based validation; threshold and bands agreed with the Department; drift and per-district false-positive rate / recall monitored; guardrail: prioritises review and follow-up, never arrest or bail on its own |
| Chatbot | Defined question types over the role-scoped service layer; filter before retrieval | No LLM: patterns + fuzzy matching (`rapidfuzz`) in English / transliterated Telugu / Telugu; answers list the cases and facts used; out-of-jurisdiction matches return only the request-access line; every question logged | Integrated with Department identity (role from directory); free-form questions through an on-prem LLM that sees only what the same service layer returns for that user |
| Audit log | Append-only event log with evidence, model/prompt versions, officer actions | SQLite table with hash chaining; audit viewer | Write-once store (append-only table with periodic hash anchoring), retention per Department policy |
| API | REST, OpenAPI | FastAPI | FastAPI behind the Data Centre gateway; mTLS to CCTNS/ICJS adapters |
| Dashboard | Officer working surface, Telugu + English | Streamlit | Streamlit for pilot; hardened web UI for statewide rollout if required |

## 4. Deployment and security view

The system is designed to run entirely inside government infrastructure. In the pilot and at state scale it is deployed on-premises in the AP State Data Centre; the prototype runs on a laptop with synthetic data and never touches a real record.

Access control is role-based and jurisdiction-scoped, with the role tree loaded from `data/jurisdictions.json` (station → circle → district → state). In the prototype the scope is applied inside every function of the shared service layer (`src/service.py`), which the API and the dashboard both call; a record outside the user's jurisdiction returns only "a linked record exists in <district>; request access from the District office", and a test checks that no function — search, case, document, facts, legal, person, risk, network, review queues, hotspots, audit log or any decision — returns a field of an out-of-jurisdiction case. In production the same scope object is also enforced in the structured store as a row filter and in the chatbot before retrieval. A user therefore cannot see, query or be answered about a case outside their jurisdiction, and a language model never receives content the user could not have opened themselves.

Personal data is minimised in every secondary artefact. Application and model logs mask names, phone numbers and vehicle numbers; only the audit log, which is itself access-controlled, stores them, and it stores evidence spans by reference (document id + offsets) rather than copying document text. Data is encrypted at rest (database and document store) and in transit (TLS between dashboard, API, model server and database). Model inference runs on-prem; the provider interface has no external endpoint configured in the pilot build, so no case text can leave the Data Centre. The audit log is append-only with hash chaining so that a modified or deleted entry is detectable; supervisors can replay any AI output with its inputs, evidence, model identity, prompt version and the officer's decision. Synthetic data is used for all development and demonstration; real records enter only in the pilot, under the Department's data-sharing terms, and are never used to train models that leave the Department.

## 5. Scaling path

**Prototype (now → 13 Nov).** Synthetic data, single machine, SQLite, hosted LLM API through the provider interface, all modules in one repository. Purpose: prove the design end to end and produce measured accuracy numbers against ground truth.

**Pilot (3 districts, 5–10 users, 60 days).** Deployed on-prem in the State Data Centre on a small server: PostgreSQL replaces SQLite; the open-weight multilingual model is served locally behind the same interface; the Department's historical records for the three districts are ingested in batch and new cases incrementally. Officers use the review screens daily; their accept/edit/reject decisions become the first real supervision for extraction, resolution and section suggestion. Risk model retrained on Department data with time-based validation; threshold agreed with the Department against the > 90 % target and reported with precision/recall/F1/ROC-AUC. Entity resolution switches to incremental mode and the review queue is tuned to keep officer load to minutes per day. Success criteria: extraction F1, resolution F1, zero cross-jurisdiction leakage, officer time saved per diary/chargesheet versus baseline.

**Statewide.** Horizontal scaling of the extraction workers and model server; graph database for the full entity graph; row-level security across all districts; statute index maintained by the legal cell; CCTNS/ICJS adapters on the REST API; monitoring for model drift and district-level fairness; Telugu-first UI with English toggle; training and a helpdesk. The algorithms, schema, review workflow and audit design do not change between pilot and statewide — only capacity and integrations.

## 6. Innovation highlights

> 1. **Cross-script, role-aware entity resolution with triaged review.** Names are matched across Telugu script, transliteration variants, initials, aliases and father's/husband's name — and a mediator or panch witness can never be merged into an accused on name similarity alone. Uncertain matches go to officers only when the decision changes something (repeat-offender status, network membership, a live case); the rest is deferred and settles itself as evidence pools.
> 2. **Evidence-linked extraction with confidence-gated review.** Every structured field carries the document and character span it came from plus a confidence; high-confidence facts are accepted automatically, low-confidence ones are queued by how often the record is used, and officers confirm a fact beside its highlighted source text only when they act on it.
> 3. **Leads versus links, and stock-witness detection.** A single uncorroborated statement is a lead, never a network link — the rule that keeps evidence-based networks from collapsing into one blob — and the same graph flags a mediator who recurs across many unrelated cases, a prosecution-quality signal that no manual review surfaces today.
> 4. **Verified-citation legal suggestions.** Sections are suggested only by retrieval from a verified statute index with in-force dates and old→new (IPC/CrPC → BNS/BNSS) mapping; an unverified section cannot be emitted, and every suggestion shows its statute text.
> 5. **Explainable, honestly measured risk.** Reoffending risk is computed only from what the record held on the cutoff date (resolution and networks re-run on an as-of snapshot, tested for leakage), shown with three plain-language factors per person in English and Telugu, and reported with precision, recall, F1 and ROC-AUC alongside accuracy — on the synthetic held-out years ROC-AUC 0.82 and recall 0.80 against 0.69 / 0.55 for a '2+ prior cases' rule (the model flags more people; at a fixed budget of reviewing the top 20 % both find about 45 % — reported, not hidden), while accuracy alone (0.77) cannot beat 'flag nobody'.

## 7. Build plan

**Must work by 29 Oct (proposal screenshots and video).** The vertical slice that the screening rubric scores: ingestion of the synthetic case folders; LLM extraction with evidence spans and the rule validators, with per-field precision/recall against ground truth printed as a table; the low-confidence review queue and point-of-decision confirmation screen, with the percentage of facts below threshold reported; case summary and timeline for one case; entity resolution with the role-aware gate and the review queue, scored against `persons.json`; the knowledge graph with one planted network rendered across two districts and the repeat-offender list; legal section suggestion over the P7 verified index with citations shown; the risk model trained on `reoffence_labels.csv` with accuracy, precision, recall, F1 and ROC-AUC and a per-person explanation; the audit log viewer; the REST API serving all of the above; a Streamlit dashboard good enough to screenshot in English with Telugu labels on the main screens.

**Completed by the 13 Nov demo.** Draft case diary and chargesheet generation with sentence-to-fact links and officer editing (done in P9c); the role-based chatbot with filter-before-retrieval and leakage tests (done in P9c, defined question types, no LLM); hotspot clustering and the district map; full UI polish and complete Telugu UI; OCR path demonstrated on generated scans; rehearsed demo script with the C-01 storyline end to end on one machine, offline.

**Repository layout for the build.**

```
src/
├── ingest/      file intake, OCR, script/language detection, transliteration normalisation
├── extract/     LLM extraction schema, evidence spans, rule validators
├── resolve/     blocking, scoring, role-aware gate, review queue
├── graph/       knowledge graph, networks, repeat offenders, stock-witness flag
├── legal/       verified statute index, retrieval, cited section suggestion
├── summarise/   case summary and timeline
├── draft/       case diary and chargesheet drafting (bilingual templates, sentence→source links)
├── hotspots/    spatial clustering and map
├── risk/        reoffending risk model, evaluation, explanations
├── chat/        "Ask u-FIR" query assistant (defined question types, role-scoped)
├── audit/       append-only, hash-chained audit log
├── service.py   shared role-scoped service layer (API and dashboard both call it)
├── api/         FastAPI REST API
└── ui/          Streamlit dashboard (Telugu + English)
```
