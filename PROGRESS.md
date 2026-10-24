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
| P5 | Extraction + summary pipeline | Done | 2026-10-25 | src/llm.py, src/ingest/{loader,language,translit,ocr,jurisdiction}.py, src/extract/{schema,validators,rules,store,run,evaluate}.py, src/summarise/{summarise,run}.py, tests/ (81 tests), reports/extraction_eval.{md,json}, reports/extraction_eval_p5_baseline.{md,json}, reports/sample_summaries.md, requirements.txt, .env.example, README (P5 + P5b sections, honesty rules) | Rules-only, no LLM key; Ollama not reachable from the VM. P5b hardening (cue-anchored, case-insensitive, punctuation-tolerant; evidence-quality confidence penalties; tuned on corrupted dev set with separate seed; test set run once): test F1 persons 0.994 clean / 0.994 lowercase (was 0.21) / 0.951 no-punct / 0.864 typos; sections 1.00 under no-punct (was 0.38). Auto-accept precision 1.00 / 1.00 / 1.00 / 0.97 (typos; target 0.98 missed by 0.01, not re-tuned). Review load 14.5 % clean, 42 % lowercase, 25 % typos — reported honestly. Station/district now authoritative from jurisdictions.json; within-case grouping provisional until P6 |
| P6 | Entity resolution + network graph | Done | 2026-10-25 | src/resolve/{normalise,resolver,evaluate,run}.py, src/graph/{build,evaluate,visualise}.py, tests/test_resolve.py (100 tests total), reports/resolution_eval.{md,json}, reports/repeat_offenders.csv, reports/network_N5.html, proposal/assets/network_N5.png, data/ufir.db (resolved_persons, mention_links, identity_review_queue, graph_edges, networks, stock_witness_flags), README (P6 section) | Resolution pairwise F1 0.992 (test slice 0.991), 0 witness→accused wrong merges, review queue 1,567 cluster pairs; repeat offenders P 0.92 / R 1.00; all 5 planted networks recovered (Jaccard 0.67–1.00, 0 spurious); stock-witness flag precision 1.0. Identity penalties removed from extraction → extraction review load 7.8 % clean / 13.8 % typos; typos auto-accept precision 0.93 (<0.98, reported not re-tuned) |
| P7 | Legal section suggestion with citations | To do | — | | |
| P8 | Risk score + explanations + accuracy report | To do | — | | |
| P9 | Hosted prototype link + demo video | To do | — | | |
| P10 | Proposal deck → PDF ≤4 MB | To do | — | | |
| P11 | Final audit + submit by morning of 30 Oct | To do | — | | |
| S0 | Repo setup (structure, README, PROGRESS, git init) | Done | 2026-10-24 | README.md, PROGRESS.md, docs/, proposal/, data/, src/, tests/ | First commit: "Project setup, requirements and assumptions" |
