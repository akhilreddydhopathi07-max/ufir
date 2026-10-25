# Hotspots (O4) — DBSCAN on geocoded offence locations

Parameters fixed before looking at results: a hotspot is ≥ 5 cases of one offence type within 1 km (DBSCAN, haversine). A planted hotspot counts as recovered when a cluster of a matching offence type has its centre within 2 km of the planted place. Planted hotspot labels are read only by this evaluation.

Geocoding of the 300 cases: 300 matched to a village of their own station in the jurisdiction master, 0 to a village elsewhere in the district, 0 left at the station's coordinates (not clustered).

| Window | Recall of planted hotspots (per-type clustering) | Clusters found | Clusters not near a planted hotspot | Recall (all offences pooled) |
|---|---|---|---|---|
| all years | 100% (4 of 4) | 5 | 0 | 100% |
| 2021–2023 | 100% (4 of 4) | 4 | 0 | 100% |
| 2024–2026 | 100% (4 of 4) | 4 | 0 | 100% |

## Planted hotspots

| Hotspot | Description | Recovered by (all years) |
|---|---|---|
| H1 | Kolakaluru Lanka (Tenali) — ID arrack distillation belt | ARRACK-1, WASH-1 |
| H2 | NH-16 Keesara Checkpost (Gannavaram) — NDPL transport interceptions | LIQUOR-1 |
| H3 | Kandrakota (Peddapuram) — ganja transit from Agency area | GANJA-1 |
| H4 | Sangadigunta (Guntur East) — belt shops / sale without licence | LIQUOR-2 |

## Clusters found (all years)

| Cluster | Offence type | Cases | Main places | Districts | Span | Near a planted hotspot? |
|---|---|---|---|---|---|---|
| ARRACK-1 | ID arrack | 9 | Kolakaluru Lanka (9) | Guntur | 2022-02-22 → 2026-08-07 | yes |
| WASH-1 | Fermented wash / distillation | 9 | Kolakaluru Lanka (9) | Guntur | 2021-03-05 → 2026-02-06 | yes |
| LIQUOR-1 | Liquor (NDPL / sale without licence) | 19 | NH-16 Keesara Checkpost (19) | Krishna | 2021-03-26 → 2026-09-05 | yes |
| LIQUOR-2 | Liquor (NDPL / sale without licence) | 17 | Sangadigunta (17) | Guntur | 2021-04-26 → 2026-03-10 | yes |
| GANJA-1 | Ganja (NDPS) | 18 | Kandrakota (18) | East Godavari | 2021-01-10 → 2026-08-26 | yes |

A cluster that is not near a planted hotspot is not necessarily wrong: it is a real concentration of cases in the synthetic data that the generator did not label as a hotspot. Officers judge it on the map.

## Sensitivity (reported only; the parameters above were fixed in advance)

| min cases | recall | clusters | not near a planted hotspot |
|---|---|---|---|
| 3 | 100% | 12 | 7 |
| 4 | 100% | 7 | 2 |
| 5 | 100% | 5 | 0 |
| 6 | 100% | 5 | 0 |
| 8 | 100% | 5 | 0 |

Map: reports/hotspots_map.html (case points coloured by offence type, detected hotspots as circles; planted labels are not drawn).
