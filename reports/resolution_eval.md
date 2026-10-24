# Entity-resolution evaluation (rules resolver, no LLM)

Mentions: 4344 (labelled 2265) · candidate pairs 577965 · cannot-link pairs 36072 · auto-merge pairs 124663 · clusters 299 (227 with >1 mention) · thresholds auto ≥ 0.95, review ≥ 0.8.

Weights and thresholds were tuned only on mentions from 2021–2023 cases. The test slice counts every pair with at least one mention from a 2024–2026 case.

## Pairwise resolution quality

| Slice | True pairs | Predicted pairs | TP | Precision | Recall | F1 |
|---|---|---|---|---|---|---|
| All mentions | 70618 | 70261 | 69840 | 0.994 | 0.989 | **0.992** |
| **Test slice (≥1 mention from 2024–26)** | 51993 | 51701 | 51358 | 0.993 | 0.988 | **0.991** |

## Recall by variant type (true pairs)

| Variant type | True pairs | Recall | Test-slice pairs | Test-slice recall |
|---|---|---|---|---|
| alias | 72 | 0.8889 | 52 | 0.9423 |
| exact | 5691 | 0.9924 | 4018 | 0.991 |
| initials | 23373 | 0.9859 | 17364 | 0.9837 |
| name_order | 6667 | 0.9958 | 4725 | 0.9947 |
| partial_name | 9672 | 0.9841 | 6973 | 0.9845 |
| telugu_script | 16620 | 0.9946 | 12481 | 0.9941 |
| transliteration_spelling | 8523 | 0.9851 | 6380 | 0.9834 |

## Role-aware gate

- Wrong witness→accused auto-merges (different ground-truth persons in one cluster): **0**
- Clusters that mix a witness/officer mention with an accused mention: 0 (only possible when the same canonical person genuinely appears in both roles)
- Identity review queue: **1567 cluster pairs**, of which 404 are role-gated (witness/officer vs accused) and the rest fall in the review score band

## Repeat offenders (≥ 2 cases as accused)

- Ground truth: 34 · predicted: 39 · correct: 36 · **precision 0.923 · recall 1.000**
- Correctly found repeaters spanning ≥ 2 stations: 28; spanning ≥ 2 districts: 12

## Planted-network recovery (person projection: co-accused · shared vehicle · shared phone · disclosed associate)

| Network | GT members | Best component (resolved persons → distinct people) | GT members recovered | Jaccard | Districts |
|---|---|---|---|---|---|
| N1 Kolakaluru Lanka arrack suppliers | 6 | NET001: 10 → 9 | 6/6 | **0.67** | East Godavari, Guntur |
| N2 NH-16 NDPL transport ring | 7 | NET004: 8 → 8 | 6/7 | **0.67** | Guntur, Krishna |
| N3 Peddapuram–Kakinada ganja transit | 6 | NET002: 10 → 6 | 6/6 | **1.00** | East Godavari, Guntur |
| N4 Guntur East belt-shop syndicate | 5 | NET005: 6 → 6 | 5/5 | **0.83** | Guntur |
| N5 Amalapuram–Machilipatnam coastal ring | 5 | NET003: 10 → 7 | 5/5 | **0.71** | East Godavari, Guntur, Krishna |

- Components of size ≥ 3: 9; spurious networks (≥ 3 distinct people, Jaccard < 0.3 with every planted network): **0**; under-merge residues (≥ 3 resolved persons that are really 1–2 people): 4
- Jaccard below 1.0 is mostly extra members: single-case co-accused of a network member are linked by evidence even though the planted list omits them.
- Person-projection edges: 335 (co-accused 105, shared vehicle 95, shared phone 79, disclosed associate 56)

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
