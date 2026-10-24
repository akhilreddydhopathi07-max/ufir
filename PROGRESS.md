# PROGRESS — CittaAI u-FIR submission

Deadline: **30 Oct 2026, 4:53 PM IST** · Shortlist: 3 Nov · Demo: 13 Nov
Update this table at the end of every task (status, date, files created/changed, one-line note). Commit after each task with the task number in the message.

| # | Task | Status | Date | Files | Notes |
|---|---|---|---|---|---|
| P0 | Cowork project context | Done | 2026-10-24 | — | Context confirmed |
| P1 | Application form requirements | Done | 2026-10-24 | docs/application-requirements.md | Single proposal file ≤4 MB; no other fields |
| A1 | Entity details (name, type, incorporation date, website) | To do | — | — | Must be ready before 30 Oct |
| P2 | Assumptions & Scope | Done | 2026-10-24 | proposal/02-assumptions-and-scope.md | Added minority-class accuracy note |
| P3 | Synthetic dataset with ground truth | Done | 2026-10-24 | src/generate_data.py, data/jurisdictions.json, data/raw_documents/ (300 cases, 1,017 docs), data/ground_truth.json, data/persons.json, data/reoffence_labels.csv, data/summary_stats.json, README.md (Dataset section) | Seeded; 156 persons, 34 repeaters, 5 networks, 4 hotspots; reoffence positive rate 17.5 %; all sections verified:false |
| P4 | Architecture diagram + proposal section | Done | 2026-10-24 | proposal/04-architecture.md, proposal/assets/architecture-simple.{svg,png}, proposal/assets/architecture-detailed.{mmd,svg,png}, src/<13 modules>/__init__.py | P4b fixes applied: confidence-gated fact acceptance (backlog queue by usage + point-of-decision confirmation) replaces fact-by-fact review; simple 16:9 slide diagram added; detailed diagram renamed as technical appendix |
| P5 | Extraction + summary pipeline | Done | 2026-10-24 | src/llm.py, src/ingest/{loader,language,translit,ocr}.py, src/extract/{schema,validators,rules,store,run,evaluate}.py, src/summarise/{summarise,run}.py, tests/ (74 tests), reports/extraction_eval.{md,json}, reports/sample_summaries.md, requirements.txt, .env.example, README (P5 section + honesty rules) | Rules-only, no LLM key; Ollama not reachable from this VM. Test-set F1 (2024–26): persons 0.994, vehicles/phones/seizures/sections/dates 1.000, places 0.996; review load 0.5 %, auto-accept precision 1.0. Robustness probe: lowercase → persons 0.21, no punctuation → sections 0.38 — clean scores reflect template coverage, not real-world robustness |
| P6 | Entity resolution + network graph | To do | — | | |
| P7 | Legal section suggestion with citations | To do | — | | |
| P8 | Risk score + explanations + accuracy report | To do | — | | |
| P9 | Hosted prototype link + demo video | To do | — | | |
| P10 | Proposal deck → PDF ≤4 MB | To do | — | | |
| P11 | Final audit + submit by morning of 30 Oct | To do | — | | |
| S0 | Repo setup (structure, README, PROGRESS, git init) | Done | 2026-10-24 | README.md, PROGRESS.md, docs/, proposal/, data/, src/, tests/ | First commit: "Project setup, requirements and assumptions" |
