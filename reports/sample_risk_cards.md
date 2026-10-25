# P8 — Sample risk cards (N5 network)

Scored as of 2026-10-25 with model `risk-lr-27f2bdab27` (logistic regression chosen on 2022–2023 training cutoffs; held-out test ROC-AUC 0.82 [0.75–0.89], on synthetic data). Bands are ranks within the person's district: High = top 10 % of scored persons, Medium = next 20 %, Low = rest.

## Kakarla Siva — RP0056

**High — top 7 % in East Godavari** · score 0.61 (rank 3 of 45 scored persons in East Godavari; as of 2026-10-25; audit log `risk_scores.score_id = 298`)

*అధిక — తూర్పు గోదావరి జిల్లాలో టాప్ 7 %*

**Top factors**

1. 5 earlier cases across 3 districts — *గతంలో 5 కేసులు — 3 జిల్లాల్లో*  (adds +0.55 to the log-odds)
2. largest earlier ganja seizure in the commercial NDPS quantity band — *గత అతిపెద్ద గంజాయి స్వాధీనం: వాణిజ్య పరిమాణ శ్రేణి*  (adds +0.54 to the log-odds)
3. member of a detected network of 9 people — *9 మంది ఉన్న గుర్తించిన నెట్‌వర్క్‌లో సభ్యుడు*  (adds +0.34 to the log-odds)

Record used: 5 cases as accused (GNT_W_2023_010, STP_2023_010, GNV_2025_008, GNV_2025_027, RCP_2025_007); last case 313 days before the scoring date; network size 9; 0 uncorroborated lead(s); vehicle in 3 case(s).

> For prioritising review and follow-up only — never a basis for arrest, bail or any adverse action on its own. Every factor can be contested; this score and every action on it are logged in the audit trail.
>
> సమీక్ష, ఫాలో-అప్ ప్రాధాన్యత కోసం మాత్రమే — అరెస్టు, బెయిల్ లేదా ఏ ప్రతికూల చర్యకూ ఇది ఒక్కటే ఆధారం కాదు. ప్రతి అంశాన్ని సవాలు చేయవచ్చు; ఈ స్కోరు, దానిపై ప్రతి చర్య ఆడిట్ ట్రయిల్‌లో నమోదవుతాయి.

Contest a factor: mark it wrong (wrong merge, stale lead, closed case) — it is removed, the score recomputed and both versions logged.

## Chintala Bhaskar — RP0065

**Medium — top 16 % in East Godavari** · score 0.37 (rank 7 of 45 scored persons in East Godavari; as of 2026-10-25; audit log `risk_scores.score_id = 305`)

*మధ్యస్థ — తూర్పు గోదావరి జిల్లాలో టాప్ 16 %*

**Top factors**

1. member of a detected network of 9 people — *9 మంది ఉన్న గుర్తించిన నెట్‌వర్క్‌లో సభ్యుడు*  (adds +0.34 to the log-odds)
2. 3 earlier cases across 2 districts — *గతంలో 3 కేసులు — 2 జిల్లాల్లో*  (adds +0.26 to the log-odds)
3. vehicle used in 3 earlier cases — *3 గత కేసుల్లో వాహనం వినియోగం*  (adds +0.26 to the log-odds)

Record used: 3 cases as accused (MTM_2021_002, RCP_2023_007, AMP_2024_007); last case 769 days before the scoring date; network size 9; 0 uncorroborated lead(s); vehicle in 3 case(s).

> For prioritising review and follow-up only — never a basis for arrest, bail or any adverse action on its own. Every factor can be contested; this score and every action on it are logged in the audit trail.
>
> సమీక్ష, ఫాలో-అప్ ప్రాధాన్యత కోసం మాత్రమే — అరెస్టు, బెయిల్ లేదా ఏ ప్రతికూల చర్యకూ ఇది ఒక్కటే ఆధారం కాదు. ప్రతి అంశాన్ని సవాలు చేయవచ్చు; ఈ స్కోరు, దానిపై ప్రతి చర్య ఆడిట్ ట్రయిల్‌లో నమోదవుతాయి.

Contest a factor: mark it wrong (wrong merge, stale lead, closed case) — it is removed, the score recomputed and both versions logged.

## Gopi Madala — RP0102

**High — top 11 % in Krishna** · score 0.46 (rank 5 of 47 scored persons in Krishna; as of 2026-10-25; audit log `risk_scores.score_id = 318`)

*అధిక — కృష్ణా జిల్లాలో టాప్ 11 %*

**Top factors**

1. member of a detected network of 9 people — *9 మంది ఉన్న గుర్తించిన నెట్‌వర్క్‌లో సభ్యుడు*  (adds +0.34 to the log-odds)
2. largest earlier ganja seizure in the intermediate NDPS quantity band — *గత అతిపెద్ద గంజాయి స్వాధీనం: మధ్యస్థ పరిమాణ శ్రేణి*  (adds +0.33 to the log-odds)
3. 3 earlier cases across 2 districts — *గతంలో 3 కేసులు — 2 జిల్లాల్లో*  (adds +0.26 to the log-odds)

Record used: 3 cases as accused (MTM_2021_002, RCP_2022_004, MTM_2023_004); last case 1158 days before the scoring date; network size 9; 0 uncorroborated lead(s); vehicle in 3 case(s).

> For prioritising review and follow-up only — never a basis for arrest, bail or any adverse action on its own. Every factor can be contested; this score and every action on it are logged in the audit trail.
>
> సమీక్ష, ఫాలో-అప్ ప్రాధాన్యత కోసం మాత్రమే — అరెస్టు, బెయిల్ లేదా ఏ ప్రతికూల చర్యకూ ఇది ఒక్కటే ఆధారం కాదు. ప్రతి అంశాన్ని సవాలు చేయవచ్చు; ఈ స్కోరు, దానిపై ప్రతి చర్య ఆడిట్ ట్రయిల్‌లో నమోదవుతాయి.

Contest a factor: mark it wrong (wrong merge, stale lead, closed case) — it is removed, the score recomputed and both versions logged.
