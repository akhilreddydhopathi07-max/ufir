# Entity-resolution evaluation (rules resolver, no LLM)

Mentions: 4344 (labelled 2265) · candidate pairs 577965 · cannot-link pairs 36072 · auto-merge pairs 124663 · clusters 286 (227 with >1 mention) · thresholds auto ≥ 0.95, review ≥ 0.9.

Weights and thresholds were tuned only on mentions from 2021–2023 cases. The test slice counts every pair with at least one mention from a 2024–2026 case.

## Pairwise resolution quality

| Slice | True pairs | Predicted pairs | TP | Precision | Recall | F1 |
|---|---|---|---|---|---|---|
| All mentions | 70618 | 70297 | 69876 | 0.994 | 0.990 | **0.992** |
| **Test slice (≥1 mention from 2024–26)** | 51993 | 51721 | 51378 | 0.993 | 0.988 | **0.991** |

## Recall by variant type (true pairs)

| Variant type | True pairs | Recall | Test-slice pairs | Test-slice recall |
|---|---|---|---|---|
| alias | 72 | 0.9028 | 52 | 0.9615 |
| exact | 5691 | 0.9924 | 4018 | 0.991 |
| initials | 23373 | 0.986 | 17364 | 0.9838 |
| name_order | 6667 | 0.9958 | 4725 | 0.9947 |
| partial_name | 9672 | 0.987 | 6973 | 0.9868 |
| telugu_script | 16620 | 0.9949 | 12481 | 0.9942 |
| transliteration_spelling | 8523 | 0.9851 | 6380 | 0.9834 |

## Role-aware gate

- Wrong witness→accused auto-merges (different ground-truth persons in one cluster): **0**
- Clusters that mix a witness/officer mention with an accused mention: 0 (only possible when the same canonical person genuinely appears in both roles)
- Identity review queue: **349 cluster pairs**, of which 143 are role-gated (witness/officer vs accused) and the rest fall in the review score band

## Identity review queue — triage (P6b)

A pair is ACTIVE only when the decision changes something: repeat-offender status, network membership, or a recent (2026) case. Everything else is DEFERRED and reconsidered automatically when pooled evidence (phones, vehicles, relation names across the two clusters) crosses the auto-merge threshold.

- Queue pairs: 363 → **active 336**, deferred 14, auto-merged by pooled evidence 13
- Active pairs grouped into **114 review cards** ("are these N spellings one person?"): cards by number of persons {2: 47, 3: 26, 4: 9, 5: 10, 6: 5, 7: 5, 8: 3, 9: 1, 10: 1, 11: 3, 12: 2, 13: 1, 14: 1}
- Why active: {'adds cases to a repeat offender': 62, 'changes network membership': 172, 'changes repeat-offender status': 170, 'recent case (2026)': 268}

| Queue reason | Dev pairs | Dev precision | Test pairs | Test precision |
|---|---|---|---|---|
| score_in_review_band | 10 | 0.1 | 41 | 0.0 |
| role_gated | 10 | 0.0 | 25 | 0.0 |
| context_strong_but_name_weak | 18 | 0.056 | 42 | 0.071 |

Band precision is reported for calibration only; thresholds are set on dev data.

## Repeat offenders (≥ 2 cases as accused)

- Ground truth: 34 · predicted: 38 · correct: 35 · **precision 0.921 · recall 1.000**
- Correctly found repeaters spanning ≥ 2 stations: 27; spanning ≥ 2 districts: 12

## Planted-network recovery (person projection: co-accused · shared vehicle · shared phone · disclosed associate)

| Network | GT members | Best component (resolved persons → distinct people) | GT members recovered | Jaccard | Districts |
|---|---|---|---|---|---|
| N1 Kolakaluru Lanka arrack suppliers | 6 | NET001: 10 → 9 | 6/6 | **0.67** | East Godavari, Guntur |
| N2 NH-16 NDPL transport ring | 7 | NET004: 8 → 8 | 6/7 | **0.67** | Guntur, Krishna |
| N3 Peddapuram–Kakinada ganja transit | 6 | NET002: 10 → 6 | 6/6 | **1.00** | East Godavari, Guntur |
| N4 Guntur East belt-shop syndicate | 5 | NET005: 6 → 6 | 5/5 | **0.83** | Guntur |
| N5 Amalapuram–Machilipatnam coastal ring | 5 | NET003: 9 → 7 | 5/5 | **0.71** | East Godavari, Guntur, Krishna |

- Components of size ≥ 3: 8; spurious networks (≥ 3 distinct people, Jaccard < 0.3 with every planted network): **0**; under-merge residues (≥ 3 resolved persons that are really 1–2 people): 3
- Jaccard below 1.0 is mostly extra members: single-case co-accused of a network member are linked by evidence even though the planted list omits them.
- Person-projection edges: 301 (co-accused 89, shared vehicle 87, shared phone 69, disclosed associate 56)

## Stock-witness flag (mediators recurring across unrelated cases)

- Recurring mediators (≥ 5 cases as mediator): 19 resolved persons; ground truth has 18 reused panch witnesses — recurring-mediator precision 1.00, recall 1.00
- **Stock-witness flag** (strict: recurring AND no accused shared between any two of their cases): 4 persons; all 3 map to ground-truth reused witnesses (precision 1.00). Recall against the plain reuse list is 0.17 by design: a mediator who keeps appearing in the same gang's cases shares accused across cases and is a recurring mediator, not a stock witness.

| Person | Flag | Cases | Case pairs sharing an accused | Stations | Districts |
|---|---|---|---|---|---|
| Tummala Raghu | stock_witness | 18 | 0 | 6 | Krishna |
| Gorantla Ramu | stock_witness | 17 | 0 | 7 | Krishna |
| Gudivada Subbarao | stock_witness | 14 | 0 | 7 | Krishna |
| Gudivada Subbarao | stock_witness | 13 | 0 | 5 | Krishna |
| Bathula Durga Rao | recurring_mediator | 64 | 18 | 7 | East Godavari |
| Chintala Ganesh | recurring_mediator | 55 | 18 | 8 | Guntur |
| Ganta Peddi Raju | recurring_mediator | 49 | 13 | 8 | Guntur |
| Bandaru Adi Narayana | recurring_mediator | 45 | 12 | 8 | Guntur |
| Palli Durga Rao | recurring_mediator | 44 | 9 | 7 | East Godavari |
| Dasari Durga Rao | recurring_mediator | 43 | 8 | 8 | Guntur |
| Chekka Koteswara Rao | recurring_mediator | 43 | 8 | 8 | Guntur |
| Nalluri Mohammad Rafi | recurring_mediator | 42 | 7 | 7 | East Godavari |
| Dasari Naga Mani | recurring_mediator | 39 | 1 | 8 | Guntur |
| Bandaru Padmavathi | recurring_mediator | 25 | 2 | 7 | Krishna |
| Tummala Mastan Basha | recurring_mediator | 23 | 1 | 7 | Krishna |
| Kakarla Siva | recurring_mediator | 22 | 1 | 7 | Krishna |
| Madala Venkatesh arranged | recurring_mediator | 21 | 2 | 7 | Krishna |
| Chekka Sivaiah | recurring_mediator | 18 | 1 | 7 | Krishna |
| Karri Subbarao | recurring_mediator | 15 | 2 | 5 | Krishna |
