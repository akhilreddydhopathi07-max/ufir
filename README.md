# ap-hackathon — CittaAI's u-FIR submission

This is CittaAI's working repository for the **AI-Enabled Unified First Information Report (u-FIR)** hackathon run by the AI Living Labs Foundation (Government of Andhra Pradesh, managed by EY) for the AP Prohibition & Excise Department. The goal is an AI layer over five years of free-text Excise case records (FIRs, case diaries, progress reports, chargesheets, court documents) that turns them into structured, searchable data; summarises cases and builds timelines; suggests legal sections grounded in case facts; detects repeat offenders and criminal networks across spelling variations; drafts case diaries and chargesheets; identifies crime hotspots; and gives officers a role-based bilingual (Telugu/English) chatbot. Everything the AI produces is a suggestion with its evidence attached, is logged for review, and is confirmed by an officer before it enters a record. Application deadline: 30 Oct 2026, 4:53 PM IST · Shortlist: 3 Nov · Demo: 13 Nov.

## Folder structure

```
ap-hackathon/
├── PROGRESS.md          # task tracker — updated at the end of every task
├── README.md
├── DEPLOY.md            # putting the dashboard online (GitHub + Streamlit Community Cloud)
├── demo/                # prebuilt demo store (ufir_demo.db.gz) used when data/ufir.db is absent
├── docs/                # reference material (application requirements, research notes)
├── proposal/            # numbered sections of the submission proposal
├── data/                # synthetic case records and ground-truth labels
├── src/                 # prototype code (Python, FastAPI, SQLite, Streamlit)
└── tests/               # unit and accuracy tests
```

## Data

**All data in this repository is synthetic.** No real Excise case records, personal data or Department documents are stored here. Names, places, vehicles, seizures and case narratives in `data/` are generated for development and demonstration only; any resemblance to real persons or cases is coincidental.

## Dataset

`src/generate_data.py` builds the dataset from a fixed seed (`20261024`), so every run reproduces the same files. **The dataset is fully synthetic**: every person, village, officer, vehicle, phone number and case narrative is invented, and no real Excise record was used or consulted. It exists so that each component of the system can be scored against known answers.

| File | What it holds | Used by |
|---|---|---|
| `data/jurisdictions.json` | 3 districts → 8 circles → 20 stations, with coordinates, station officers, named places (with lat/long) and the four role scopes (station / circle / district / state) | role-based access control, hotspot map |
| `data/raw_documents/<case_id>/*.txt` | ~1,000 free-text documents for 300 cases — one FIR, 1–3 case-diary entries and (for about a third of cases) a chargesheet. **This is the only input the pipeline is allowed to read.** | extraction, summaries, drafting |
| `data/ground_truth.json` | Per case: canonical person IDs with roles (accused / witness / disclosed associate) and every spelling used in the text; vehicles with every written form; places with lat/long; seizures with normalised quantity and unit; offence type; sections; dates; network group | accuracy measurement for every component |
| `data/persons.json` | 156 canonical persons (138 accused-pool, 18 panch witnesses) with given-name transliteration variants, aliases, father's name, village, phone, repeat-offender and network flags, plus the 5 planted networks and all vehicles | entity-resolution and network scoring |
| `data/reoffence_labels.csv` | One row per person per half-yearly cutoff (2022-01 → 2025-07) with only the features knowable at that date and whether the person was named in a new case within the next 12 months (positive rate ≈ 17.5 %) | risk-score training and evaluation |
| `data/summary_stats.json` | Counts printed at the end of a run | README, proposal |

What is deliberately messy, because real records are: case files are written in three station styles (formal numbered, narrative, telegraphic) and three language modes (English, English with transliterated Telugu, Telugu script); the same person is written as `Kotha Ramu`, `K. Ramu`, `Ramudu Kotha`, `Ramu @ Pandu`, `Ramu s/o Narayana` or `కొత్త రాము`; vehicle numbers appear as `AP 07 BX 4521`, `AP07BX4521`, `AP-07-BX-4521` or `ap07bx4521`; quantities as `10 ltrs`, `ten litres`, `10L`, `2 kg 500 gms`; dates as `12/03/2023`, `12-3-23`, `12th March 2023`. Cases before 1 July 2024 cite IPC/CrPC provisions alongside Excise/NDPS sections; later cases cite BNS/BNSS. About 40 % of cases are against unknown or absconded persons (wash destructions, abandoned stock), which is normal for Excise detections and is what makes the hotspot layer useful.

Planted structure to detect: 34 repeat offenders (2–6 cases each, 25 of them across more than one station, 10 across districts); five networks that share vehicles, phones, co-accused and supplier disclosures in case diaries (`N1` Kolakaluru Lanka arrack, `N2` NH-16 NDPL transport, `N3` Peddapuram–Kakinada ganja, `N4` Guntur East belt shops, `N5` Amalapuram–Machilipatnam coastal ring); and four hotspots (`H1`–`H4`) with 17–19 cases each.

**Legal sections are placeholders.** Every section in `ground_truth.json` carries `"verified": false`. They are plausible references for the offence type, not authoritative citations; task P7 verifies them against statute text and the system never presents an unverified section as fact.

## Extraction and summary pipeline (P5)

Runs entirely without a language model. `src/llm.py` is the provider interface: `rules` (default; every module works with it), `ollama` (a local open-weight model, auto-detected at `http://localhost:11434`, no key), and placeholders for `anthropic` / `openai` / `gemini` that only activate when a key is added to `.env` (copy `.env.example`). The rules path is the floor; a model provider plugs in behind the same schema and is scored by the same evaluator.

```
pip install -r requirements.txt
python3 -m src.extract.run                       # raw_documents → data/ufir.db (facts + evidence spans)
python3 -m src.extract.evaluate                  # reports/extraction_eval.md + .json (dev vs test, by language, robustness)
python3 -m src.summarise.run GNV_2021_004 MTM_2021_002   # reports/sample_summaries.md
python3 -m pytest -q tests
```

| Module | What it does |
|---|---|
| `src/ingest/` | loads `data/raw_documents/<case>/*.txt`; rule-based language-mode detection (english / mixed / telugu); Telugu→Latin transliteration and a phonetic key for Indian names (`indic-transliteration`); OCR stub |
| `src/extract/schema.py` | pydantic schema: persons (role, alias, relation s/o·w/o·d/o, age, village), places, vehicles, phones, seizures, sections, dates — every fact with an evidence span (doc id + character offsets) and a confidence |
| `src/extract/validators.py` | AP vehicle → `AP07BX4521`; quantities (`ten litres`, `10L`, `2 kg 500 gms`, `48 btls × 180 ml`) → litres / kg; six date styles → ISO; Indian mobile numbers; section strings → {act, section, offence/procedural} |
| `src/extract/rules.py` | cue-word and pattern extraction in English, transliterated Telugu and Telugu script (`A1/A2`, `accused`, `nindithudu`/`నిందితుడు`, `s/o`, `r/o`, `@ alias`, `mediators`/`మధ్యవర్తులు`, `works for`, …); confidence from rule strength + validator pass; threshold 0.8 → `auto_accepted` / `needs_review` |
| `src/extract/store.py` | SQLite `data/ufir.db`: `cases`, `documents`, `mentions`, `evidence_spans`, `facts` |
| `src/extract/evaluate.py` | the only module that reads `ground_truth.json`; per-field P/R/F1 by language, dev vs test, review load, auto-accept precision, robustness probe |
| `src/summarise/` | template summaries (English + Telugu) and timelines built only from stored facts; every sentence carries the fact ids it came from |

### Honesty rules for accuracy numbers

1. The extractor never reads `ground_truth.json`, `persons.json` or the generator's name/place lists. There is no gazetteer of names or places; the only word lists are document vocabulary (role cue words, units, act names, months).
2. Rules were written and tuned only on cases dated **2021–2023 (dev set, 153 cases)**. Final numbers are reported only on cases dated **2024–2026 (test set, 147 cases)**, which were not inspected while writing rules. Both are shown side by side in `reports/extraction_eval.md`.
3. **The dataset and the rules have the same author.** The synthetic documents come from a finite set of station templates, so clean-text scores on the test set measure template coverage, not real-world robustness. `reports/extraction_eval.md` therefore also reports a robustness probe (lowercased text, punctuation removed, 3 % character typos) and the confidence scheme's behaviour under it. On real records, expect the rules path to sit well below the clean numbers; that gap is what the model-provider path and the pilot are for.
4. Legal sections are extracted as written; they are still placeholders marked `verified: false` until P7.

### P5b robustness hardening

Name, place and role extraction no longer depends on capitalisation: spans are anchored on cue words and structure (`A1/A2`, `accused`/`nindithudu`/`నిందితుడు`, `s/o w/o d/o`, `r/o`, `aged`, `@`, `mediators`/`మధ్యవర్తులు`, `works for`/`supplier`, `village/grama/గ్రామం`) and bounded by terminator words; section references parse without punctuation (`Sec 34e AP Excise Act 1968`, `u s 34 a`). Confidence is lowered when the evidence looks degraded — no capitalisation in a Latin span, a cue word matched with a typo, a cue-only name with no relation/village/age, a fragment or repeated-letter token, a spelling that is rare in the corpus but nearly duplicates a common one (an unsupervised first pass over the input documents; no ground truth) — so that under corruption errors go to the review queue instead of being auto-accepted.

Leakage control: tuning used only corrupted copies of the 2021–2023 dev set with a different typo seed (`seed_salt`) from the test-set evaluation; the 2024–2026 test set was run exactly once, after tuning. Result (`reports/extraction_eval.md`, before/after table): auto-accept precision under lowercase and no-punctuation rose from 0.98 / 0.91 to 1.00 / 1.00; under 3 % typos from 0.93 to **0.97 — short of the 0.98 target by 0.01**, and left there rather than re-tuned on the test set. The price is review load: 14.5 % of facts on clean text (was 0.5 %), 25 % under typos, 42 % under lowercasing, because the penalties cannot distinguish a legitimate spelling variant from a typo without officer feedback. Calibrating that threshold on officer-reviewed facts is pilot work.

Two decisions adopted in P5b: cross-mention person grouping belongs to P6 (`src/resolve`); the summariser's within-case grouping is marked provisional and will be replaced by resolved entities. Station, circle and district come from the case folder name + `data/jurisdictions.json` (authoritative); the station/district header facts in documents are kept as evidence only. The only use of `jurisdictions.json` inside the extractor is to strip the `<station> mandal` suffix from chargesheet addresses.

## Entity resolution, knowledge graph and networks (P6)

```
python3 -m src.extract.run        # (re)build data/ufir.db facts
python3 -m src.resolve.run        # resolve → graph → networks → stock witnesses → reports/resolution_eval.{md,json},
                                  # reports/repeat_offenders.csv, reports/network_N5.html, proposal/assets/network_N5.png
```

| Module | What it does |
|---|---|
| `src/resolve/normalise.py` | Telugu→Latin, honorific stripping, suffix merging (`Subba Rao`→`subbarao`, `Ravi Kumar`→`ravi`), initials (`K.`, `చ.`), alias split; phonetic key tuned for Telugu names (aspirates, v/w, ee/i, oo/u, double letters, -u/-a/-am/-ayya/-ulu endings, Rao handling) |
| `src/resolve/resolver.py` | blocking on every full-token phonetic key + concatenation key + shared phone + shared vehicle; pairwise features (name similarity with initial compatibility, relation-name similarity, village, age consistency adjusted for years between cases ±3, shared phone/vehicle across cases, district, alias); weighted score → auto-merge ≥ 0.95 / review ≥ 0.80 / reject; cannot-link (gender marker conflict, impossible age, conflicting relation name, two different accused in one document, an accused vs the associate he named); **role-aware gate** (witness/mediator/complainant/officer never auto-merged with an accused — review only); name floor (context can confirm a name, never replace it); constrained transitive closure; stores `resolved_persons`, `mention_links`, `identity_review_queue` |
| `src/resolve/evaluate.py` | pairwise P/R/F1 vs `persons.json` ids (overall + test slice), recall by variant type, witness→accused merge audit, repeat-offender P/R |
| `src/graph/build.py` | networkx graph (persons, cases, vehicles, phones, places; accused_in, witness_in, co_accused, used_vehicle, phone_of, found_at, disclosed_associate); person projection on co-accused / shared vehicle / shared phone / **corroborated** disclosed-associate links (a single uncorroborated statement is a lead, not a link; shared place is never a link); network components; recurring-mediator and strict stock-witness flags; `graph_edges`, `networks`, `stock_witness_flags` tables |
| `src/graph/evaluate.py`, `src/graph/visualise.py` | planted-network recovery (best component, Jaccard, spurious vs under-merge residues), stock-witness check; pyvis HTML and matplotlib PNG |

Honesty rules for P6: resolution and graph building read only `data/ufir.db` (extracted mentions); `persons.json` and `ground_truth.json` are opened only by the two `evaluate.py` modules. Weights, thresholds and the name floor were tuned only on mentions from 2021–2023 cases; the test slice (every pair with at least one 2024–2026 mention) is reported alongside. The near-duplicate-spelling penalties were removed from extraction in P6 (identity is the resolver's question), which lowered extraction auto-accept precision under 3 % typos from 0.97 to 0.93 — reported, not re-tuned.

### P6b — review triage and hero visual

`src/resolve/triage.py` tiers the identity review queue: a pair is **active** only when the decision changes repeat-offender status, network membership, or touches a recent (2026) case; everything else is **deferred** and reconsidered automatically when pooled evidence (phones, vehicles, relation names across the two clusters) crosses the auto-merge threshold. Active pairs become review **cards** (one per anchor person, candidates with evidence side by side) in `identity_review_cards`; the queue table carries `tier`, `card_id` and `pooled_score`. The review floor was raised from 0.80 to 0.90 on dev evidence only (precision of dev pairs scored 0.80–0.90 was 0.22; 0.90–0.95 was 0.81); the auto threshold was not lowered because the dev band is not high-precision. `src/graph/hero.py` draws the proposal visual (`proposal/assets/network_N5.png`): persons on a ring, cases collapsed to district-coloured counts, likely duplicates shown as one node with an "officer review" badge, one uncorroborated lead as a dashed grey edge, legend outside the plot. Set `UFIR_TELUGU_FONT` (e.g. `Nirmala UI` on Windows) to also render `network_N5_telugu.png` with Telugu spellings in brackets; the Linux VM has no shaped Telugu font, so that file is not produced there.

## Verified legal section suggestion (P7)

`python3 -m src.legal.build_index` (fetch from official sources; `--offline` rebuilds from the cached downloads in `data/statutes/raw/`, which are not committed) builds **`data/statutes/index.json`** — 80 sections plus the two cannabis rows of the NDPS quantity notification, from official sources only: India Code REST section records (NDPS Act 1985, BNS 2023, BNSS 2023), India Code official PDFs (A.P. Excise Act 1968, A.P. Prohibition Act 1995, IPC 1860 as amended, from its repealed-act record) and the Central Bureau of Narcotics scan of S.O. 1055(E) (ganja: small quantity 1000 g, commercial 20 kg). Every entry stores act, section, title, full text, the in-force statement exactly as the source gives it, source URL, fetch date and the SHA-256 of the text (plus the SHA-256 of the PDF it was cut from). Nothing is typed from memory. **`data/statutes/SOURCES.md`** lists what was verified and what was not: the as-amended CrPC 1973 (the old India Code server did not respond; the new portal holds only a scanned 1974 original) and the official IPC→BNS correspondence table (BPR&D PDF refused automated fetches) are *not verified — needs manual check*, are kept out of the index and can therefore never be suggested.

**`data/statutes/offence_section_map.json`** — 52 entries (34 charging, 18 procedural), each citing an index id, with the conditions that select it: substance class (arrack / liquor other than arrack / ganja / fermented wash / marked currency), activity derived from stored facts (possession, transport = vehicle + seizure, sale = marked currency, manufacture materials = wash), NDPS quantity band (small < 1000 g; intermediate; commercial > 20 kg — exactly 1 kg and 20 kg fall in band B on the statutory wording, flagged for the legal cell), vehicle → confiscation (A.P. Excise s.45(3), A.P. Prohibition s.12, NDPS s.60(3)), offence date → IPC/CrPC before 1 July 2024 and BNS/BNSS from that date (the switch date is quoted from the BNS/BNSS s.1 footnotes on India Code), number of accused and earlier cases (conspiracy / enhanced-punishment entries as *conditional*). The whole table is **drafted from statute text; to be validated by the Department's legal cell before pilot**.

`python3 -m src.legal.run` builds suggestions and consistency flags for all 300 cases → `reports/legal_eval.{md,json}` and `reports/sample_legal.md` (GNV_2021_004, PDP_2025_002); `--case <id>` prints one case as JSON. Engine: `src/legal/facts.py` (stored facts → case facts with provenance; no raw text), `suggest.py` (rule layer + BM25 passage attachment + the hard rule), `consistency.py` (flags phrased for officer/prosecutor review), `evaluate.py`, `retrieval.py` (dependency-free BM25), `index.py`. Each card: act + section, plain-language reason (English + Telugu), triggering facts with evidence spans, verified statute passage, source URL, fetch date, hash, confidence, tier (core / conditional with the missing fact named / procedural).

Results (reports/legal_eval.md, after the P8 decoy fix): 4,393 suggestions, **0 outside the verified index**; core charging sections vs the map applied to ground truth — test 2024–26 P 1.00 / R 1.00 (R 0.92 in P7), dev P 1.00 / R 1.00; NDPS band agrees in 51/51 ganja cases; era agrees in 300/300. The P7 recall shortfall was entirely decoy cases: narrative decoy FIRs never write the quantity bought, P5's seizure rule is quantity-anchored, so no seizure fact was stored and the engine (correctly) emitted nothing — fixed by P5c in P8 (below). Consistency check: every synthetic case carries flags because the generator's citations were placeholders (`verified: false` in ground truth) — 645 supported-but-not-cited, 341 not-in-verified-index (CrPC 1973; A.P. Prohibition s.7(1)(a), a sub-clause s.7 does not have), 286 cited-but-unsupported (e.g. s.34(e) materials on a liquor-transport case), 170 cited-needs-supporting-fact (IPC 420 / BNS 318(4) on NDPL cases), 64 era mismatches (the generator's "u/s 161 CrPC" diary template). Tests: `tests/test_legal.py` (18) — the engine refuses injected map entries that point outside the index, era switch on 1 July 2024, quantity bands at 999.99 g / 1000 g / 20 kg / 20,000.01 g.

## P8 — decoy seizure fix (P5c) and reoffending risk model

### P5c — narrative decoy seizures

Narrative decoy FIRs say *that* the decoy bought liquor with marked notes but never *how much*; P5's seizure rule is quantity-anchored, so 20 of 29 decoy cases had no seizure fact at all (P7's hypothesis that the seizure merely sat outside a "Seized:" line was wrong — the quantity is not in these documents). `src/extract/rules.py` now records such seizures with quantity **not stated** (never a guessed number): "the decoy purchased liquor with marked currency", "decoy vyakti purchased saara with marked notes", the Telugu "డికాయ్ … గుర్తు పెట్టిన కరెన్సీ నోట్లు … కొనుగోలు", and the diaries' "sample of ID arrack sold to (the) decoy" / "డికాయ్‌కు విక్రయించిన నాటుసారా". Generic "liquor" with no arrack cue nearby goes to review. Narrative facts are numbered after all existing facts of a case, so every pre-P5c fact id (and every resolution link) is unchanged. Written on the 2021–23 decoy documents only; the test set was run once after freezing. Test 2024–26, case-level seizure items: decoy recall **0.333 → 1.000** (precision 1.00), cases with a seizure fact 137 → 147 of 147; under 3 % typos decoy recall 0.267 → 0.867. No other extraction field changed; auto-accept precision 1.0 clean. Legal decoy recall 0.333 → 1.000. Details: `reports/extraction_eval.md` (P5c section), `reports/extraction_eval_p5c_before.json`.

### Reoffending risk (src/risk)

`python3 -m src.risk.run` → `reports/risk_eval.{md,json}`, `reports/sample_risk_cards.md`, `proposal/assets/risk_metrics.png`, scores + factors in `data/ufir.db` table `risk_scores`.

* **As-of snapshots** (`snapshot.py`): for each cutoff (1 Jan / 1 Jul) the store is cut to cases with FIR date before the cutoff and documents dated before it; resolution, P6b triage merges and the graph are re-run with the deployed P6 code (`src/resolve/run.resolve_pipeline`, factored out of `main`). A snapshot with every document reproduces the deployed resolution and networks exactly.
* **Features** (`features.py`, our pipeline only): prior cases, days since last case, stations / districts spanned, counts by offence type, litres / kg seized, highest NDPS band (verified P7 thresholds), co-accused, network membership and size, uncorroborated leads naming the person, cases with a vehicle. **Not used (fairness design):** village, father's/husband's name, age, gender, caste/religion/community proxies incl. name tokens, phone, home-district identity.
* **Labels** (`labels.py`): accused in a new case within 12 months, from our resolved records. Agreement with `data/reoffence_labels.csv` (evaluation only): 0.939, κ 0.82; disagreements come from resolution merges/splits.
* **Split / choice:** train 2022-01-01 … 2023-07-01 (194 rows); test 2024-01-01, 2024-07-01, 2025-01-01 (287 rows, 108 people, 65 reoffended). Feature set, regularisation and the F1-optimal threshold (0.218) chosen by person-grouped CV on train only; test scored once.
* **Test results** (95 % person-clustered bootstrap CI): logistic regression ROC-AUC **0.82 [0.75–0.89]**, recall 0.80 [0.68–0.93], precision 0.49 [0.37–0.60], F1 0.61 [0.50–0.70], accuracy 0.77; rule "≥ 2 prior cases" ROC-AUC 0.69, recall 0.55, precision 0.49, F1 0.52, accuracy 0.77; "predict no reoffence" accuracy 0.77. Model − rule: ROC-AUC +0.13 [+0.07, +0.19], F1 +0.09 [-0.01, +0.18] (not clear). Accuracy cannot separate the systems at 23% prevalence and is below the brief's 90 % — reported, not hidden. Random forest: ROC-AUC 0.80 but its CV threshold flags almost everyone (precision 0.27); comparison only. Strict check (train only on cutoffs ≤ 2023-01-01): ROC-AUC 0.76.
* **Per district:** false-positive rate 0.20–0.30, recall 0.71–0.86 — within sampling noise at 17–28 reoffenders per district; to be monitored in the pilot.
* **Explanations:** top 3 risk-raising factors per person = coefficient × standardised value, merged into plain sentences in English and Telugu ("5 earlier cases across 3 districts", "member of a detected network of 9 people").
* **Guardrails** (report + every card): prioritises review and follow-up, never arrest or bail on its own; every factor visible and contestable; every score logged with its model version. As of 2026-10-25: 153 accused persons scored (P8 threshold bands 44 high / 53 medium / 56 low; replaced in P9a by rank-based district bands: 17 / 31 / 105).
* **Synthetic caveat:** the generator planted the reoffending process; these numbers show the method end to end, not real-world accuracy (measured in the pilot).
* Tests: `tests/test_risk.py` — every fact behind a feature predates the cutoff; deleting all post-cutoff data or injecting a future-dated charge sheet changes no feature; excluded attributes absent and never read.

## P9a — audit log, service layer, API, dashboard, hotspots

Run from the repository root after the pipeline (P5–P8):

```
python3 -m src.resolve.run            # resolution, graph, review cards (P9a fix below)
python3 -m src.risk.run               # risk scores, rank-based district bands, risk chart
python3 -m src.legal.run              # also stores every case's suggestions + consistency flags (legal_suggestions, consistency_flags)
python3 -m src.audit.backfill         # logs every existing AI output into the hash-chained audit log (idempotent)
python3 -m src.hotspots.evaluate      # reports/hotspots_eval.{md,json}, reports/hotspots_map.html
streamlit run src/ui/app.py           # dashboard (theme in .streamlit/config.toml)
uvicorn src.api.main:app --port 8000  # REST API, OpenAPI docs at http://localhost:8000/docs
```

### Risk presentation (no re-tuning)

* **Review budget fixed at 20 % before computing**, applied to the stored P8 test predictions: officers review the top 20 % of scores at each test cutoff. Recall @ top 20 %: model **0.45 [0.35–0.67]**, rule "≥ 2 prior cases" **0.45 [0.34–0.59]**, random order 0.20; precision within the 20 %: 0.51 vs 0.50. At the same review effort the model and the rule find about the same reoffenders; the model's advantage is ranking (ROC-AUC 0.82 vs 0.69).
* `proposal/assets/risk_metrics.png` re-ordered (ROC-AUC, Recall, Recall @ top 20 %, F1, Precision, Accuracy last with the note "77% did not reoffend — accuracy alone rewards flagging no one") with the requested title "Catches 80% of reoffenders vs 55% for the prior-cases rule". Caveat: those two recalls are at different flag rates (model 37 % of persons, rule 25 %). **P9b:** the proposal now uses the like-for-like title ("Ranks reoffenders better (ROC-AUC 0.82 vs 0.69); at a 20 % review budget both find 45%") as `proposal/assets/risk_metrics.png`; the 80-vs-55 version is kept, unused, as `proposal/assets/risk_metrics_80v55_unused.png`.
* **Bands are rank-based within each district**: High = top 10 % of scored persons in the same district, Medium = next 20 %, Low = rest. Cards read e.g. "High — top 7% in East Godavari" plus the score. Current: 17 high / 31 medium / 105 low. On the test cutoffs 64 % of High, 44 % of Medium and 10 % of Low reoffended. Model unchanged (`risk-lr-27f2bdab27`).

### Audit log (src/audit)

* `audit_log` (in `data/ufir.db`): one row per AI output or officer action — actor, role, jurisdiction, object, case, stations in scope, action, before/after JSON, reason, model version, `prev_hash`, `row_hash` = SHA-256 over the row including the previous hash. Triggers refuse UPDATE and DELETE; `verify_chain()` re-hashes every row and reports the first broken one. Limit: dropping the newest rows leaves a valid shorter chain, so deployment anchors the head hash outside the database (signed daily digest).
* Backfill: 20,847 AI outputs (14,146 facts auto-accepted or queued, 227 identity merges, 114 review cards, 21 networks, 4,393 legal suggestions, 1,506 consistency flags, 440 risk scores). Re-running appends nothing; a changed output is appended as a new row, so history is kept.
* Officer decisions (accept / edit / reject facts and legal suggestions, acknowledge / dismiss / corrected for consistency flags, same / different / unsure for identity cards) are written to the audit log and to `officer_decisions`, which is overlaid on read — a pipeline re-run never erases a decision.

### Shared service layer (src/service.py)

* Every read and write goes through it; the API and the dashboard are thin wrappers. Roles from `data/jurisdictions.json`: **SI** (one station), **CI** (one circle), **DS** — District Superintendent (one district), **HQ** (state). Scope is checked inside every function.
* Out of jurisdiction, nothing but `{"restricted": true, "district": …, "message": "a linked record exists in <district>; request access from the District office"}` (Telugu text included). Persons with records in several jurisdictions show only the spellings, roles and cases inside the user's scope; their risk band and score are shown but the factors are withheld (they draw on records outside the scope); network edges are built only from cases the user can see; an identity card can be decided only by a user who sees every record on it.
* Search: one box over case id, Cr. No., station, vehicle, phone, document text and person names in any spelling or script ("చ. భాస్కర్" finds Chintala Bhaskar).

### API (src/api)

FastAPI, OpenAPI at `/docs`. Prototype auth: headers `X-Role` (SI | CI | DS | HQ), `X-Jurisdiction` (station code, circle or district), `X-User`. Resources: cases (list / search / detail, `lang=te`), documents with evidence spans, facts, persons (search by any spelling, detail, risk card, network), networks (links and leads separate), legal suggestions + consistency flags, review queues (identity cards, low-confidence facts) with decision endpoints, hotspots, audit log + `/audit/verify`. Out-of-jurisdiction records answer **403** with the stub only.

### Dashboard (src/ui/app.py)

Sign-in panel with four demo users (SI Machilipatnam, CI Machilipatnam circle, District Superintendent Krishna, HQ) and an English / తెలుగు toggle (labels and buttons in `src/ui/i18n.py`). Screens: Search; Case (document with highlighted evidence spans, facts panel, summary + timeline in English or Telugu, legal cards with statute text and official source link, consistency flags "for review", accept / edit / reject); Person (spellings, cases by district, risk card with rank band, top 3 factors and guardrail, network graph); Networks (NET003 hero graph, links and leads listed separately); Hotspot map; Review queue (114 identity cards side by side, low-confidence facts with context); Audit log with "Verify chain". Deep links for demos: `?user=si_mtm&page=case&case=MTM_2024_004&tab=legal&lang=te`. Screenshots: `proposal/assets/screenshots/p9a_*.png`.

### Hotspots (src/hotspots)

Offence locations are matched to the village register in `data/jurisdictions.json` (300 of 300 cases matched to a village of their own station); DBSCAN with haversine distance per offence type, parameters fixed before looking (≥ 5 cases within 1 km); optional date window; folium map. Against the four planted hotspots (labels read only by `evaluate.py`): **4 of 4 recovered, 0 clusters away from a planted hotspot**, in all years and in both 2021–23 and 2024–26. Easy on synthetic data — each hotspot is one village with exact coordinates; geocoding free-text places is the real-world difficulty. Sensitivity: with ≥ 3 cases, 12 clusters of which 7 not near a planted hotspot.

### Fix found while building the review queue

P6b stored review cards with **pre-merge person ids**: after the pooled-evidence merges, person ids are renumbered, and 243 of 450 person entries on the cards pointed at another person's id (the card's own evidence was right; the id label was stale). `src/resolve/triage.py` now maps each card's cluster roots to current ids (`remap_cards`). Still 114 cards; no resolution, network or risk number changed.

### Tests (25 new, 153 in total)

`tests/test_audit.py` (chain verifies; UPDATE/DELETE refused; editing, re-hashing or deleting one row detected; backfill idempotent), `tests/test_service.py` (for SI, CI and DS: no service function, called with the ids, names, vehicles and phones of out-of-jurisdiction cases, returns any of them — only the stub; scope sizes; search across scripts; decisions audited with before/after; legal edits must be verified sections; partial-scope risk cards hide factors), `tests/test_api.py` (smoke tests for every resource, headers, 403 stub, decisions and chain verification).

## P9b — polish, hosting, demo video

### Dashboard polish (presentation only — no scores, rules or decisions changed)

* **Person:** officers see only the three plain-language risk factors; the log-odds weights, factor values, model version and score record sit behind a closed **Details: model weights** expander (kept for audit and contest).
* **Review queue:** internal codes are gone. Each card says *why it needs a person* in plain words ("Decides whether someone is a repeat offender", "One record is a witness or officer, the other an accused — these are never merged automatically") and *what the records say* for every record against the first one ("Same father's / husband's name, same village (Bhatlapalem), same vehicle (AP07BJ3085), ages fit — but different spelling"). The raw score is shown only as **Strong match** (≥ 0.95, the resolver's automatic-merge threshold) or **Moderate match**. Low-confidence facts show *found as* ("named as a mediator / panch witness") and *why it needs a look* ("no age, village or father's name next to the name") instead of rule names. Wording lives in `src/ui/explain.py` (English + Telugu).
* **Case:** the list is labelled "Cases in your jurisdiction" and shows no selection when an out-of-jurisdiction id is typed; the page then shows only "Case PDP_2025_002" and the blocked message.
* **Telugu:** every screen was checked with the toggle on. Translated in P9b: table headers (facts, timeline, networks, links/leads, hotspots, audit log), legal tier/role badges and the source line, person details (father/husband, village, age, alias), district and station names, substances, network size, edge types, decision and audit action names, review reasons, the pager label, the risk details. Left in English on purpose: names and document text as recorded, statute text and official section titles, ids, the term "log-odds" inside the details expander.
* Fix found on the way: legal cards printed the unit twice ("96 bottles bottles", "20 ltrs L") — `src/legal/facts.py` now adds a unit only to a bare number. No suggestion, flag or metric changed (`reports/legal_eval.md` identical; `reports/sample_legal.md` text only).
* Screenshots retaken in `proposal/assets/screenshots/` (9 updated + 2 Telugu: `p9b_case_telugu.png`, `p9b_review_card_telugu.png`).

### Runs from a fresh clone (Streamlit Community Cloud)

* `demo/ufir_demo.db.gz` (6 MB; synthetic) is committed: `python3 -m src.demo_db build` writes it from `data/ufir.db` (drops build-only tables — three in P9b, two from P9c, which keeps the identity review queue for the drafts — clears officer decisions, checks the audit chain). When `data/ufir.db` is absent — a fresh clone or the hosted app — `src/service.select_store()` decompresses it to the temp folder and uses that copy; the copy is replaced after 24 h and on every restart, and the app says so under the banner. `UFIR_DEMO=1` forces demo mode locally. A missing store is now an error, never a silently created empty file.
* `src/ui/requirements.txt` — only what the dashboard imports (Community Cloud reads the file next to the entrypoint first). `runtime.txt` records Python 3.12, but Community Cloud takes the version **only** from *Advanced settings* (see DEPLOY.md). `.streamlit/config.toml`: theme + `toolbarMode = "minimal"`.
* `.gitignore`: `.env.*` (except `.env.example`), test/tool caches, scratch folders; `demo/ufir_demo.db.gz` explicitly kept. The two old diagram drafts under `Claude outputs/` that were committed in P4/P5 are no longer tracked (they stay in those older commits).
* **DEPLOY.md** — click-by-click: GitHub repository (GitHub Desktop or command line), share.streamlit.io deployment (main file `src/ui/app.py`, Python 3.12), private-repository access and sharing, reset / wake / logs.

### Demo video

`proposal/demo-video-script.md` — 3:00, 11 scenes (Telugu FIR → highlights → summary EN/TE → verified sections + 34(e) flag → linked records the SI cannot open → HQ: eight spellings, three districts → NET003 links vs leads → risk card + guardrail → identity decision → audit log + verify → SI blocked + on-prem), with what to click, what to say, what to notice, and Windows recording tips. Every on-screen value in the script was checked against a fresh demo store.

### Tests

`tests/test_p9b.py` (7): demo store complete with a valid audit chain and no officer decisions; the app falls back to the demo store when `data/ufir.db` is absent and decisions still work; the demo copy resets after the period; a missing store is an error; plain-language wording (agreements, differences, no internal codes).

## P9c — drafting and the query assistant (no LLM)

### Drafts: charge sheet and next case-diary entry (src/draft, C5 / O2)

* `templates.py` holds every sentence as a fixed English + Telugu template; `build.py` fills the slots only from stored facts, verified offence-map entries, officer decisions, identity review cards, the case's document list and the jurisdiction register. Every line carries its sources (`F…` fact ids, `MAP:`, `SUG:`, `DEC:`, `CARD:`, `DOC:`, `JUR:`); the dashboard shows them as footnotes with the evidence on hover.
* Charge sheet sections: case particulars (Cr. No., station, district, FIR and raid dates, place), accused (name, age, father, residence, other spellings, status, identity notes), sections, brief facts, property / seizure list with quantities, vehicle, witnesses and mediators, Chemical Examiner report status, list of documents, submission block. Sections: officer-accepted suggestions; if none, the engine's core suggestions marked "suggested — pending officer decision"; sections the FIR cites are listed separately.
* Anything not in the record is a visible **[to be filled by officer]** / **[అధికారి నింపాలి]** — the court, submission date, the accused's status and so on are never guessed.
* The charge sheet draft uses only the documents before the charge sheet (FIR, case diaries); the case's real charge sheet is never read, so it can be the reference in the evaluation.
* **Evaluation** (`python3 -m src.draft.evaluate` → `reports/draft_eval.md`): on the 55 test cases (2024–26) with a real charge sheet, **fact recall 95.4 %** of the 857 charge-sheet facts a draft can know (dev 96.1 % of 696); 76.2 % of all 1,073 counting submission date, signing officer and the s.173 CrPC / s.193 BNSS basis, which are left to the officer by design. **Unsupported lines 0 of 7,650** (test) and 0 of 6,188 (dev): each line is re-rendered from its cited sources, all inside the draft's basis — and a test checks this for all 300 cases × both drafts × both languages. Placeholders per draft: charge sheet mean 8.8 (median 9, range 7–12), diary entry 5.9 (median 6, range 5–7). Misses (shown as placeholders or simply absent, never invented): absconding status 0 of 24 (only stated in the charge sheet itself), phones 13 of 18, seizure items 55 of 59, witnesses / mediators / officers 161 of 164.
* **Disclosed correction:** the by-design rule first named only s.173 CrPC (all dev cases are before 1 July 2024). On the single test run, all 86 "missed offence sections" were s.193 BNSS, the same provision under the new code; the rule now names both, the generator did not change. As run, test recall was 86.7 % — kept unchanged in `reports/draft_eval_asrun.md` / `.json`.
* **Dashboard:** Case → **Draft** tab: choose charge sheet or next diary entry and English or తెలుగు → Generate → edit the text → **Accept draft** saves the officer's version (table `officer_drafts`) and writes generated text, sources, officer text and placeholders left to the audit log (action `accept` or `accept_edited`). API: `GET /cases/{id}/draft`, `GET /cases/{id}/drafts`, `POST /cases/{id}/draft/accept`.

### Ask u-FIR (src/chat, O5)

* No LLM. `assistant.py` recognises seven question types in English, transliterated Telugu keywords and Telugu script, with patterns + fuzzy keyword matching (`rapidfuzz`): cases against <person, any spelling or script>; persons linked to <vehicle / phone>; cases in <station / district> between <dates>; repeat offenders in my jurisdiction; sections suggested for <case>; my pending review items; network of <person>. Examples: "Bhaskar meeda kesulu", "vahanam AP16DA3571 evaridi", "Krishna district lo 2024 kesulu", "malli malli nerasthulu".
* Answers come only from `src/service.py` (new: `persons_linked_to`, `cases_between`, `repeat_offenders`), so the role filter applies before anything is retrieved. Every answer lists the case ids and facts it used; out-of-jurisdiction matches return only "a linked record exists in <district>; request access from the District office". Every question and answer is written to the audit log (event `query`).
* Unrecognised questions get the list of question types with clickable examples; the page footer says free-form questions are the LLM upgrade path for the pilot. API: `POST /ask`.
* **Tests** (`tests/test_chat.py`): 26 questions asked by SI, CI, District Superintendent and HQ (104 answers) — 0 out-of-jurisdiction fields leaked (secret-string scan of every answer, as in `test_service.py`), every cited case visible to the asker, 26 audit rows per user; the same question is scoped by role (SI ⊂ CI ⊂ District ⊂ HQ); out-of-jurisdiction questions get only the stub. Cited cases over the suite: SI 41, CI 77, District 114, HQ 379.
* Search change: a name typed in part now finds every spelling that contains it ("Bhaskar" finds "Chintala Bhaskar"), unless a typed initial contradicts it ("చ. భాస్కర్" still returns only Chintala Bhaskar — the demo script's search).

### Fixes

* Demo video scene 11: "u-FIR is designed to run on-premise in the State Data Centre — no case data leaves the Department."
* Review cards: when the pair evidence inside a card disagrees (some pairs same person, some not, 3 or more records), the badge is **Mixed — check each pair** instead of Strong match (16 of 114 cards for HQ).
* Case page facts table: this document's facts in reading order, needs-review rows marked "● needs review" and highlighted; "Show all documents" lists the whole case. The case header still gives the total (e.g. 87 facts, 7 needing review).
* Drafts found a leak the tests caught: the identity-card evidence behind a draft line listed a person from another district; draft sources now show only this case's persons.
* `src/demo_db.py` keeps `identity_review_queue` in the demo store (the drafts' identity notes read it).
* Found by the clone test on the device VM: the facts-table row tint uses the pandas Styler, which needs jinja2 ≥ 3.1.2; with the VM's system jinja2 3.0.3 the Case page failed. The tint is now optional (the "● needs review" marker still shows) and `jinja2>=3.1.2` is declared in both requirements files (the hosted install already got it through folium).

### Screenshots

`proposal/assets/screenshots/p9c_draft_chargesheet_en.png`, `p9c_draft_chargesheet_te.png`, `p9c_ask_si.png`, `p9c_ask_hq.png` (same question, SI vs HQ); `p9a_case_view_evidence.png` and `p9a_review_queue.png` retaken with the new facts table and the Mixed badge.

### Clone test (hosted app)

PASSED. Fresh clone of the P9c tree (no `data/ufir.db`), new Python 3.12.3 venv with only `src/ui/requirements.txt` (streamlit 1.65.0, pandas 3.1.0, scikit-learn 1.9.1, numpy 2.5.4, jinja2 3.1.6), app run headless and opened in Chromium: 8 screens × (SI EN, HQ EN, HQ TE) plus Draft (charge sheet EN and TE, diary entry EN), Ask u-FIR (SI and HQ, transliterated Telugu, an unrecognised question), a review card and the audit log = 35 loads, 0 errors, 0 server tracebacks, demo notice on every screen. Recorded through the UI: one edited charge-sheet draft accepted (`accept_edited`), one identity decision, four questions — six new audit entries (20,848–20,853), chain verified. Second clone on the device VM (Python 3.10, system packages): 16 screen runs (SI EN, HQ TE, with the Draft tab and an Ask question), 0 exceptions.

### Tests (17 new, 177 in total)

`tests/test_draft.py` (6), `tests/test_chat.py` (10), `tests/test_api.py` (+1: draft and ask endpoints); the `tests/test_service.py` leak test now also calls the draft, accept and query-helper functions with out-of-jurisdiction case ids, vehicles and phones (and the other districts by name).

## P10 — proposal deck

The submission is one file: `proposal/u-FIR_CittaAI_Proposal.pdf` (20 pages, 2.03 MB; the form allows 4 MB; final copy in `SUBMIT/`), exported from
`proposal/u-FIR_CittaAI_Proposal.pptx`. Slides: title and links · screener map (criterion → evidence → slide) · the problem in the
brief's words · what we built · architecture · requirements coverage · C1/O1, C4/O3, C3, C2 + C5/O2, O5 + O4, risk · usability ·
privacy and security · how we measured · scalability and the 60-day pilot · impact (measured proxies, pilot metrics with baselines,
no invented savings) · assumptions and closing line · Appendix A (detailed architecture) · Appendix B (where each number comes from).
`proposal/assets/deck_contact_sheet.png` shows every slide.

* Built by `proposal/build/build_deck.js` (pptxgenjs) from images cropped and compressed by `proposal/build/make_images.py`;
  see `proposal/build/README.md`. Numbers are typed from `reports/*.md` and `PROGRESS.md` only, and Appendix B lists each one.
* P11 final build: no placeholders — the link boxes on slide 1 and the team/entity/contact slide were removed; slide 18 ends with "Working prototype, source code, tests and evaluation reports available to the Department on request; live demo at the presentation round."
* `proposal/demo-video-script.md` now includes the Draft tab (scene 5, 15 s) and Ask u-FIR (scene 6, 10 s) within 3:00.

## P12–P13 — the Department's test register (presentation round, 11 Dec 2026)

The Department supplied a test register (`TESTDATA.xlsx`: one row per case, 5,098 cases, two districts, 14 stations, January 2025 – October 2026; English only; accused pseudonymised as "Test Accused-N"; no FIR narrative). **It is confidential: it is read in place, never committed, and `data/testdata/` is git-ignored.** Reports hold counts and aggregates only. Everything else in this repository is still synthetic.

* **P12 — run as-is** (`src/testdata/`, `reports/testdata/P12_validation.md`): every module on all 5,098 cases with no source change; a verdict for every row of the proposal's slide 6.
* **P13 — improvements** (`src/register/`, `src/hotspots/ranking.py`, `src/ui/register_pages.py`, `reports/testdata/P13_improvements.md`): tuned on 2025 cases, scored once on 2026.

```
python3 -m src.register.build --xlsx "<folder>/TESTDATA.xlsx"     # import → persons → legal → hotspots → consistency → audit (about 2 minutes)
UFIR_STORE=testdata streamlit run src/ui/app.py                    # dashboard on the test register   (PowerShell: $env:UFIR_STORE = "testdata")
UFIR_STORE=testdata uvicorn src.api.main:app --port 8000           # API on the test register
python3 -m src.register.evaluate --db data/testdata/ufir_register.db --xlsx "<folder>/TESTDATA.xlsx"
```

Without `UFIR_STORE` the API and the dashboard run on the synthetic store exactly as before. `data/ufir.db` is never opened by the register code.

| Module | What it does |
|---|---|
| `src/register/importer.py` | Register row → case, two documents, facts with the register cell as evidence (accused by pseudonymised id, seizures, sections, date, place with coordinates). The free-text extractor is not used on register rows. |
| `src/register/mask.py` | Masks third-party names in place cells, phone numbers and vehicle numbers **before anything is stored**; by default also withholds door / street detail in place cells (`UFIR_MASK_PLACE_DETAIL=0` keeps it). |
| `src/register/sections.py` | Section normaliser: every spelling → Act + section + clause; "8(a)" vs "8A" decided from the verified statute text and the paired section; rules and orders listed, not resolved. |
| `src/register/persons.py` | Person = pseudonymised id + village + mandal. Ids 4, 7 and 23 are placeholders and are never linked. Results are labelled "pseudonymised records". |
| `src/hotspots/ranking.py` | The proposal's fixed rule (5+ cases of one offence type within 1 km) on the register's coordinates, ranked by recency and offence type. `ranking_eval.py` shows the ranking is an ordering for review, not a forecast. |
| `src/register/consistency.py` | How each offence type was charged ("what officers charged") and which stations differ — for legal-cell review, never an error list. |
| `src/register/summary.py` | Case summary of a register row in English and Telugu; states the register date and sections; says a register row has no narrative. |
| `src/service.py` | `UFIR_STORE` store selection; the store says what it is (`store_meta.kind`), which switches the station register (`data/jurisdictions_testdata.json`) and the sign-in list; `overview`, `register_summary`, `ranked_hotspots`, `consistency_view` — all scoped by role. The Circle Inspector role is pending a station → circle list. |
| `src/chat/assistant.py` | Register questions: cases and seizures by station / offence type / period, ranked hotspots, charging practice; 4-digit crime numbers; typed phone or vehicle numbers masked before logging. |
| `src/ui/register_pages.py` | Overview (ranked hotspots · cases and seizures · section consistency · repeat accused and risk guardrail) and the ranked-hotspot page. |

Footer on test-data screens and slides: "Department test data: accused pseudonymised, personal details masked". Tests: `tests/test_testdata_register.py` (9) and `tests/test_register.py` (47) run on an invented workbook; no Department data is used in tests.

### P14 — presentation round

* Demo store: `python3 -m src.register.demo_store freeze` once, `… reset` before every rehearsal; run the dashboard with `UFIR_STORE=demo`. The audit log then always starts at the same entry, so the numbers in `proposal/demo-script-testdata.md` match. `reset` writes `data/testdata/DEMO_CARD.md` (not committed) with the demo case and the links.
* P17 — UI v2 for the demo's test-data screens, beside v1: `streamlit run src/ui/app_v2.py` with `UFIR_STORE=demo` (or `testdata`). New files only (`src/ui/app_v2.py`, `src/ui/v2/`), the same service layer, the same deep links. Top navigation (Overview, Hotspots, Cases, Ask u-FIR, Forms, Audit log), drill-down from the overview to a hotspot's cases and the case, an offline interactive map (Altair, no tiles, no CDN), Department forms in a dialog, Ask u-FIR as a chat screen, Telugu labels, responsive layout. Person, Networks, Review queue, Search and the synthetic store stay on v1 (`src/ui/app.py`), which is the fallback; tag `demo-safe-p16` is the state before P17. P17a made v1 faster: the store is selected once per process, and the offline map image and the audit-log read are cached. Scripts: `proposal/demo-script-v2.md`; checks: `tests/test_ui_v2.py`, `tests/test_p17a.py`.
* P16 — the Department's own forms (FIR s.173 BNSS, charge sheet, I.D. liquor destruction proposal, vehicle confiscation proposal) are pre-filled from the register: `src/forms/` (values with sources in `fields.py`, in-place filling of the Department's blank .docx in `inplace.py`, positions in `data/forms/maps/*.json`). The blank forms are read from the machine's Formats folder (`UFIR_FORMS_DIR` overrides) and are never committed; without them the same values come out in a plain rebuilt layout. Unknown fields print as a yellow "[to be filled by officer]"; caste, religion, date of birth, passport, Aadhaar and identification marks are never filled. Fill rates: `python3 -m src.forms.measure --render 60` → `reports/testdata/p16_metrics/fill_rates.json`. Needs `python-docx`.
* Maps: the **offline map** is the default on the hotspot screens of both stores and needs no internet. The interactive map needs internet (scripts and tiles are fetched online); switch **Offline map** off to show it, or start with `UFIR_OFFLINE_MAP=0`.
* On the test-data store the case screen shows charging sections by default; procedural and confiscation sections are behind a switch.
* Presentation material in `proposal/`: `u-FIR_CittaAI_Presentation_11Dec.pptx` / `.pdf` (the proposal deck plus slides 19–21 "on your test data"), `demo-script-testdata.md`, `qa-sheet.md`, `rehearsal-checklist.md`.

## Review lists and register checks (P18, UI v2)

Seven review lists on the Department test data, under **Review lists** in UI v2: pending arrests, leads for cases with no named accused, repeat accused, a quantity check, a substance check, shared coordinates and a register-health page per station. They are lists for review, never conclusions.

    $env:UFIR_STORE = "demo"
    python -m src.insights.build          # writes data\testdata\ufir_demo.insights.db beside the store; the store is only read
    streamlit run src/ui/app_v2.py --server.port 8501

Each feature has a switch in `src/insights/registry.py`; `$env:UFIR_FEATURES_OFF = "leads,quantity"` hides features for one run. Method, parameters and results: `reports/testdata/designs/` and `reports/testdata/P18_review_lists.md`.

## Patterns (P19, UI v2)

A second page, **Patterns**, built from the same derived file (`python -m src.insights.build`): where next (villages beside map cells), manufacturing belts, movement, co-accused groups, brand and hazard words, yield by detecting unit (HQ only) and spike alerts. The source-word flag failed its hand check and is off; `$env:UFIR_FEATURES_ON = "source"` shows it for one run. Method and results: `reports/testdata/designs/` and `reports/testdata/P19_patterns.md`.

## Forms, rules and charging practice (P20, UI v2)

    python -m src.rules.build             # reads the Department's Act and G.O. PDFs in place; writes data\testdata\dept_rules.json (not committed)
    python -m src.insights.build          # also scores charging practice

A case's **Department forms** section now offers six more forms filled in place (notice s.35(3), grounds of arrest s.47(1), intimation s.48(1), remand report, letter of advice, case diary), a **case file** (every form in one zip, one audit entry) and a **document checklist**. **Ask u-FIR** answers "what does section 59 of the Excise Act say" with the text itself. A case's **Sections** shows how cases like it were charged. Results: `reports/testdata/P20_forms_rules_charging.md`.

## Reports, questions and platform (P22, UI v2)

    python -m src.insights.build                                   # as before; the new pages read the same derived file
    python -m src.register.incremental --xlsx <newer file> --db <working store> [--dry-run] [--rebuild]
    python tools/p22_scope_check.py <scratch copy of a store>      # out-of-scope and masking checks; writes audit entries, so use a copy
    python tools/telugu_sheet.py                                   # reports/telugu_proofreading_sheet.csv

Two new pages. **Reports**: a station scorecard (counts for one station, no ranking of stations), a monthly review report as a Word file in u-FIR's own layout (marked "u-FIR report, not a Department form"; counts only; one audit entry) and a weekly digest of what changed in the latest week of the register. **AI components**: for every analytic component its method, inputs, 2025 and 2026 results, limits and what it never uses, including what failed or is switched off (risk study, hotspot weighting, map-cell weighting, "recently risen", source flag). No language model is used today; scanned FIRs are not processed today.

Every list on the Review lists, Patterns and Reports pages can be exported as masked CSV or Excel (one audit entry per export; routes under 5 entries are never written; HQ-only stays HQ-only). **Ask u-FIR** has 20 more question types (pending arrests, leads, repeat accused, register checks, where next, belts, movement, groups, words, unit yield, spikes, charging, forms for a case, scorecard, digest) in English, Telugu and Telugu typed in English letters; the question set is `data/ask/questions_p22.json`. The **API** has endpoints for all of it (`/docs`). The incremental import adds only new or changed cases from a newer register file, writes a counts-only report, and refuses `data/ufir.db` and any `ufir_demo*.db`; it is tested on an invented file only.

Switches: `scorecard`, `monthly_report`, `digest`, `ask_insights`, `exports`, `incremental_import`, `ai_components`, `next_drawing` in `src/insights/registry.py`. Design and results: `reports/testdata/designs/p22_reports_questions_platform.md`, `reports/testdata/P22_reports_platform.md`.

## Presentation build (P24)

    powershell -ExecutionPolicy Bypass -File tools\run_demo.ps1       # reset the presentation store, start v2 (8501) and v1 synthetic (8502), open the first script page
    powershell -ExecutionPolicy Bypass -File tools\check_demo.ps1     # self-check: PASS or FAIL per line; does not change the store
    python -m src.register.demo2 status                                # also: reset, scan
    python -m src.register.demo2 build --xlsx "<folder>\TESTDATA.xlsx" # build it again from the register (about 3 minutes)

The presentation store is `data/testdata/ufir_demo2.db` (`UFIR_STORE=demo2`), with a frozen copy beside it; the earlier demo stores are untouched and remain the fallback. It is built with the fixed masking and the village list from the register's own village and mandal columns (a word next to a title or initials is masked even if it is also a village name), shows the 2025 practice line at section level, and carries the derived outputs' build log in its main audit trail (audit head 148,594 after a reset). Script: `proposal/demo-script-v3.md`. Handout: `proposal/u-FIR_results_at_a_glance.docx` and `.pdf`. No language model is used; that, scanned FIRs and voice intake are pilot work (roadmap slide 22 of the presentation copy).

## UI v3 (branch `ui-v3`)

**What it is.** A single-page app (React, Vite, TypeScript) in `web/`, served by the existing FastAPI app under `/app`. It shows the same screens as UI v2 (Streamlit) on the test-data stores: Home, Cases and the case page, Department forms, Ask u-FIR, the eight review lists, the eight pattern pages, the three reports, AI components and the audit log. v1 and v2 are unchanged and still start the same way. The production build (`web/dist`) is committed, so running it needs Python only.

**Start it.**

    powershell -ExecutionPolicy Bypass -File tools\run_v3.ps1                # UFIR_STORE=demo2, API on port 8000, opens http://localhost:8000/app/
    powershell -ExecutionPolicy Bypass -File tools\run_v3.ps1 -Store demo    # another store (a name or a store file's path)

or by hand: `$env:UFIR_STORE = "demo2"; python -m uvicorn src.api.main:app --port 8000`, then open `http://localhost:8000/app/`. Starting never resets or changes a store. `tools\run_v3.ps1` has not been run on Windows yet (see its header). `?user=<demo user id>` signs in as that demo user, as in v1 and v2; `?lang=te` opens in Telugu.

**Rebuild `web/`** (Node 18 or later is needed only for this):

    cd web; npm install; npm run build        # writes web/dist, which is committed
    python tools/export_i18n.py                # after changing src/ui/i18n.py or web/src/strings/v3.json

**Endpoints added for it.** Each is read-only, takes the caller from the same `X-Role` / `X-Jurisdiction` / `X-User` headers, sits over an existing scoped service function and has a test in `tests/test_ui_v3_api.py`:

| Endpoint | Returns |
|---|---|
| `GET /session/demo-users` | the sign-in list (id, title, role, jurisdiction) and the store's kind and label |
| `GET /overview` | the overview figures for the caller's scope |
| `GET /register/summary` | cases and seizures grouped by station, offence, month, year or district |
| `GET /case-list` | the case list with the offence type |
| `GET /stations` | the stations in the caller's scope |
| `GET /hotspots/ranked` | the hotspot list in v2's order |
| `GET /case-refs?ids=` | Cr. No., date, station and offence type for up to 200 case ids in scope |
| `GET /cases/{id}/description` | the stored masked description with its highlights |
| `GET /review/notes` | the notes v2 prints on the review pages |
| `GET /export-lists` | the lists the export panel offers |
| `GET /ask/examples` | the suggestion questions v2 shows |

`GET /audit` also accepts `event_type=query` now (v2's "Questions" filter). The app itself is served at `/app` and `/app/assets`.

**Rules it follows.**
- Every read and write goes through the API with the role headers; the front end never reads a database, and role scoping is the service's, unchanged. An SI asking for another station gets the refusal and no rows.
- Viewing a page writes nothing to the audit log. A question, a generated form, a generated report and an export write one entry each. "Verify chain" writes nothing.
- Nothing v2 hides is shown: the risk score stays hidden, switched-off features stay off, movement routes with fewer than 5 entries are never shown.
- Offline: no CDN, no external fonts, no map tiles; the only requests are to this API. System fonts only.
- No language model is used and no scanned FIRs are processed today; the Ask and AI components pages say so.
- English and Telugu. Strings come from `src/ui/i18n.py` (exported, never retyped); strings new in v3 are in `web/src/strings/v3.json` and listed for proofreading in `reports/ui/v3/new_telugu_strings.csv`.

**Not verified.** Not run on Windows, in Edge or in Chrome on the presenting laptop; the presentation store has not been opened in a browser (its figures were compared through the API, read-only); generated Word and Excel files were not opened in Word or Excel; the new Telugu strings are not proofread; accessibility was checked with axe only, not with a screen reader. The full list is in `reports/ui/v3/SUMMARY.md`; a ten-minute click-through for Windows is in `reports/ui/v3/WINDOWS_CHECKLIST.md`.

### Jury round (December 2026)

Clickable home metrics with metric pages (`/app/metrics/:measure`), an Ask u-FIR pop-up on every screen, all review items in one list
(`/app/review`), all patterns on one page with a decision pathway (`/app/patterns`), a report builder (`/app/reports/builder`),
stations' own Department forms (`/app/forms?tab=custom`), and infographic digest and audit pages. Earlier screens and endpoints are
unchanged. What changed, the new endpoints, how to run it on a Mac (`tools/run_v3_mac.sh`) and how to test it: `CHANGES_JURY_ROUND.md`;
walkthroughs and sample files: `demo/jury_tests/`; tests: `tests/test_jury_round.py`.

### New FIR flow (switch `new_fir`, off by default)

A five-step page in UI v3, **Case work → New FIR**: upload a typed FIR (.txt, .docx, text PDF), read the facts live with the existing rule extractor, look for people already known (the resolver's own scoring, against cases entered here and the synthetic case set), suggest the station from the selected store's own village counts and assign an officer, register the case and mark its life-cycle stages. Cases go to their own store, `data/intake/ufir_intake.db` (git-ignored), with its own chained audit log; the selected store is only read. The original file is not kept. The text read from it is saved in the New FIR store on this laptop so the case page can show it, and is wiped by reset. A registered case opens as a full case page (`/app/registered/<id>`: facts, summary, sections cited, persons, forms note, life cycle).

    powershell -ExecutionPolicy Bypass -File tools\run_v3.ps1 -NewFir      # or: $env:UFIR_FEATURES_ON = "new_fir" before starting the API
    python -m src.intake reset                                              # empty the New FIR store
    python -m src.intake status

Scanned pages are read only when an OCR engine is found at run time (optional: `pip install pytesseract` and the Tesseract program on PATH); without it the page says "Scanned pages: pilot work". No new required dependency. Sample files, the answer key and the found-against-expected report are in `demo/new_fir/`; the 90-second click path is `proposal/demo-step-new-fir.md`. Tests: `tests/test_new_fir.py`. Endpoints: `/intake/*` (404 while the switch is off). The stage list is drawn from the Department's forms and is to be confirmed. The FIR form is not pre-filled from this flow.
