# ap-hackathon — CittaAI's u-FIR submission

This is CittaAI's working repository for the **AI-Enabled Unified First Information Report (u-FIR)** hackathon run by the AI Living Labs Foundation (Government of Andhra Pradesh, managed by EY) for the AP Prohibition & Excise Department. The goal is an AI layer over five years of free-text Excise case records (FIRs, case diaries, progress reports, chargesheets, court documents) that turns them into structured, searchable data; summarises cases and builds timelines; suggests legal sections grounded in case facts; detects repeat offenders and criminal networks across spelling variations; drafts case diaries and chargesheets; identifies crime hotspots; and gives officers a role-based bilingual (Telugu/English) chatbot. Everything the AI produces is a suggestion with its evidence attached, is logged for review, and is confirmed by an officer before it enters a record. Application deadline: 30 Oct 2026, 4:53 PM IST · Shortlist: 3 Nov · Demo: 13 Nov.

## Folder structure

```
ap-hackathon/
├── PROGRESS.md          # task tracker — updated at the end of every task
├── README.md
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

Results (reports/legal_eval.md): 4,095 suggestions, **0 outside the verified index**; core charging sections vs the map applied to ground truth — test 2024–26 P 1.00 / R 0.92 / F1 0.96, dev P 1.00 / R 0.92; NDPS band agrees in 51/51 ganja cases; era agrees in 300/300. The recall shortfall is entirely decoy cases whose narrative FIRs put the seizure outside a "Seized:" line, so P5 stores no seizure fact and the engine (correctly) emits nothing — logged as P5c, not re-tuned on the test set. Consistency check: every synthetic case carries flags because the generator's citations were placeholders (`verified: false` in ground truth) — 585 supported-but-not-cited, 341 not-in-verified-index (CrPC 1973; A.P. Prohibition s.7(1)(a), a sub-clause s.7 does not have), 312 cited-but-unsupported (e.g. s.34(e) materials on a liquor-transport case), 170 cited-needs-supporting-fact (IPC 420 / BNS 318(4) on NDPL cases), 64 era mismatches (the generator's "u/s 161 CrPC" diary template). Tests: `tests/test_legal.py` (18) — the engine refuses injected map entries that point outside the index, era switch on 1 July 2024, quantity bands at 999.99 g / 1000 g / 20 kg / 20,000.01 g.
