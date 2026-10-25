# P7 — sample legal suggestion cards

Two cases: GNV_2021_004 (NDPL transport, IPC/CrPC era) and PDP_2025_002 (ganja with a vehicle, BNS/BNSS era). Every card cites a verified index entry; the sections cited in the documents are synthetic placeholders (see legal_eval.md).

## GNV_2021_004

Era: **old** (offence date 2021-03-26); substances: liquor; activities (derived from stored facts): possession, transport; vehicle: True; accused on record: 1; accused seen in other cases: True.

Sections cited in the documents: A.P. Excise Act, 1968 s.34(a), A.P. Excise Act, 1968 s.34(e), CrPC, 1973 s.161, IPC, 1860 s.420

### Core suggestions

#### A.P. Excise Act, 1968 s.34(a) — Penalties for illegal import, etc

*core · penalty · confidence 0.90*

**Why:** An intoxicant was possessed / transported / sold without licence or permit: s.34(a) punishes whoever imports, exports, transports, manufactures, collects, possesses or sells any intoxicant in contravention of the Act. (Overlaps with the Prohibition Act penalty — legal cell to confirm which penal provision is charged.)

**ఎందుకు:** లైసెన్స్ లేదా అనుమతి లేకుండా మత్తు పదార్థం కలిగి ఉండటం / రవాణా / అమ్మకం: సెక్షన్ 34(a) ప్రకారం చట్టానికి విరుద్ధంగా మత్తు పదార్థాన్ని దిగుమతి, ఎగుమతి, రవాణా, తయారీ, సేకరణ, కలిగి ఉండటం లేదా అమ్మకం చేసినవారికి శిక్ష.

**Triggering facts (evidence):**

* `GNV_2021_004:F011` seizure — liquor bottles: 480 btls bottles (conf 0.90, auto_accepted) — `GNV_2021_004/01_fir.txt` chars 649–657: “480 btls”

**Statute passage (verified text):**

> (a) imports, exports, transports, manufactures, collects or possesses or sells any intoxicant; or

Source: [indiacode_official_pdf](https://indiacode.gov.in/handle/123456789/492857) · fetched 2026-10-24 · sha256 `b03c9cc7b7fc89f6…` · index `APEA_1968:34`

#### A.P. Excise Act, 1968 s.45 — Liability of certain things to confiscation

*core · confiscation · confidence 0.90 · retrieval rank 4*

**Why:** The seized intoxicant / materials are liable to confiscation under s.45; where a vehicle carried them, s.45(3) extends confiscation to the conveyance.

**ఎందుకు:** స్వాధీనం చేసుకున్న మత్తు పదార్థం / ముడిసరుకు సెక్షన్ 45 ప్రకారం జప్తుకు లోబడి ఉంటాయి; వాహనంలో రవాణా చేస్తే సెక్షన్ 45(3) ప్రకారం వాహనం కూడా జప్తుకు లోబడుతుంది.

**Triggering facts (evidence):**

* `GNV_2021_004:F011` seizure — liquor bottles: 480 btls bottles (conf 0.90, auto_accepted) — `GNV_2021_004/01_fir.txt` chars 649–657: “480 btls”

**Statute passage (verified text):**

> (3) any receptacle, package, or covering in which anything liable to confiscation under clause (1) or clause (2), is found, and the other contents, if any, of such receptacle, package or covering and any animal, vehicle, vessel, raft or other conveyance used for carrying the same: 2[XXXX]

Source: [indiacode_official_pdf](https://indiacode.gov.in/handle/123456789/492857) · fetched 2026-10-24 · sha256 `a5d4ad4bc443b132…` · index `APEA_1968:45`

#### A.P. Prohibition Act, 1995 s.12 — Things liable to confiscation

*core · confiscation · confidence 0.90*

**Why:** Under s.12 the liquor by means of which the offence was committed is liable to confiscation along with receptacles and the animals, carts or other vehicles used to hold or carry it.

**ఎందుకు:** సెక్షన్ 12 ప్రకారం నేరానికి ఉపయోగించిన మద్యం, దాని పాత్రలతో పాటు దాన్ని ఉంచిన లేదా తీసుకెళ్లిన జంతువులు, బండ్లు లేదా ఇతర వాహనాలు జప్తుకు లోబడి ఉంటాయి.

**Triggering facts (evidence):**

* `GNV_2021_004:F011` seizure — liquor bottles: 480 btls bottles (conf 0.90, auto_accepted) — `GNV_2021_004/01_fir.txt` chars 649–657: “480 btls”

**Statute passage (verified text):**

> Without prejudice to the powers of the Excise Officers under section 46 of the Andhra Pradesh Excise Act, 1968 (Act 17 of 1968), in case in which an offence has been committed against this Act, the liquor by means of which the offence has been committed shall be liable to confiscation along with the receptacles, pages, coverings, animals, vessels, carts or other vehicles used to hold or carry the same.

Source: [indiacode_official_pdf](https://indiacode.gov.in/handle/123456789/492847) · fetched 2026-10-24 · sha256 `36bae56f80c49361…` · index `APPA_1995:12`

#### A.P. Prohibition Act, 1995 s.7 — Prohibition of selling, buying and consumption of liquor

*core · prohibition · confidence 0.90*

**Why:** Liquor other than arrack was possessed / transported otherwise than in accordance with the Prohibition Act or the Excise Act: s.7 prohibits selling, buying, possession and consumption of liquor otherwise than as the Acts allow.

**ఎందుకు:** ఈ రెండు చట్టాల నిబంధనలకు అనుగుణంగా కాకుండా మద్యం కలిగి ఉండటం / రవాణా చేయడం: సెక్షన్ 7 ప్రకారం చట్టం అనుమతించిన విధంగా తప్ప మద్యం అమ్మకం, కొనుగోలు, కలిగి ఉండటం, సేవించడం నిషేధం.

**Triggering facts (evidence):**

* `GNV_2021_004:F011` seizure — liquor bottles: 480 btls bottles (conf 0.90, auto_accepted) — `GNV_2021_004/01_fir.txt` chars 649–657: “480 btls”

**Statute passage (verified text):**

> The selling, buying, being in possession and consumption of liquor, otherwise than in accordance with the provisions of this Act, or as the case may be, the Andhra Pradesh Excise Act, 1968 (Act 17 of 1968) is hereby prohibited.

Source: [indiacode_official_pdf](https://indiacode.gov.in/handle/123456789/492847) · fetched 2026-10-24 · sha256 `4928e520fc360620…` · index `APPA_1995:7`

#### A.P. Prohibition Act, 1995 s.8(b) — Punishment for buying, selling consumption of liquors

*core · penalty · confidence 0.90*

**Why:** Penalty for possessing, collecting, buying, selling, transporting, producing or manufacturing liquor other than arrack except in accordance with the Excise Act: s.8(b)(i) — imprisonment of six months to eight years and fine of not less than two lakh rupees.

**ఎందుకు:** అబ్కారీ చట్టానికి అనుగుణంగా కాకుండా సారా కాని మద్యం కలిగి ఉండటం, సేకరణ, కొనుగోలు, అమ్మకం, రవాణా, ఉత్పత్తి లేదా తయారీకి శిక్ష: సెక్షన్ 8(b)(i) — ఆరు నెలల నుండి ఎనిమిది సంవత్సరాల జైలు, కనీసం రెండు లక్షల జరిమానా.

**Triggering facts (evidence):**

* `GNV_2021_004:F011` seizure — liquor bottles: 480 btls bottles (conf 0.90, auto_accepted) — `GNV_2021_004/01_fir.txt` chars 649–657: “480 btls”

**Statute passage (verified text):**

> (b) 1[possesses, collects, buys, 2[sells, transports,] produces or manufactures any liquor other than arrack except in accordance with the provisions of the Andhra Pradesh Excise Act, 1968 (Act 17 of 1968) or the terms of any rule, notification, order, licence or permit issued thereunder] shall be punished,-

Source: [indiacode_official_pdf](https://indiacode.gov.in/handle/123456789/492847) · fetched 2026-10-24 · sha256 `2b5c15ccf50963eb…` · index `APPA_1995:8`

### Conditional suggestions

#### A.P. Excise Act, 1968 s.44 — Enhanced punishment after previous conviction

*conditional · penalty · confidence 0.36*

**Why:** An accused appears in earlier excise cases: if a previous conviction under s.34, 35, 37, 38 or 40 is on record, s.44 doubles the punishment.

**ఎందుకు:** ఒక నిందితుడు గతంలో అబ్కారీ కేసుల్లో ఉన్నాడు: సెక్షన్ 34, 35, 37, 38 లేదా 40 కింద గత దోషనిర్ధారణ రికార్డు ఉంటే, సెక్షన్ 44 ప్రకారం శిక్ష రెట్టింపు.

**Needs before it can be charged:** a record of a previous CONVICTION under s.34/35/37/38/40 — earlier cases against the accused are on record (identity resolution), convictions are not

**Triggering facts (evidence):**

* `GNV_2021_004:F011` seizure — liquor bottles: 480 btls bottles (conf 0.90, auto_accepted) — `GNV_2021_004/01_fir.txt` chars 649–657: “480 btls”
* `GNV_2021_004:F019` person — accused Hanumantha Rao Kakarla (conf 0.90, auto_accepted) — `GNV_2021_004/01_fir.txt` chars 574–596: “Hanumantha Rao Kakarla”

**Statute passage (verified text):**

> If any person, after having been previously convicted of an offence punishable under section 34, section 35, section 37, section 38 or section 40 or under the corresponding provisions of any enactment repealed by this Act, subsequently commits and is convicted of an offence punishable under any of those sections, he shall be liable to twice the punishment which might be imposed on a first conviction under this Act: Provided that nothing in this section shall prevent any offence which might otherwise have been tried summarily under 1[Chapter XXI of the Code of Criminal Procedure, 1973], from being so tried.

Source: [indiacode_official_pdf](https://indiacode.gov.in/handle/123456789/492857) · fetched 2026-10-24 · sha256 `094422c19810cfb5…` · index `APEA_1968:44`

#### A.P. Prohibition Act, 1995 s.25A — Enhanced punishment after previous conviction

*conditional · penalty · confidence 0.36*

**Why:** An accused appears in earlier cases: if a previous conviction under the Prohibition Act is on record, s.25A allows up to twice the punishment.

**ఎందుకు:** ఒక నిందితుడు గత కేసుల్లో ఉన్నాడు: నిషేధ చట్టం కింద గత దోషనిర్ధారణ రికార్డు ఉంటే, సెక్షన్ 25A ప్రకారం రెట్టింపు వరకు శిక్ష.

**Needs before it can be charged:** a record of a previous CONVICTION under the Prohibition Act

**Triggering facts (evidence):**

* `GNV_2021_004:F011` seizure — liquor bottles: 480 btls bottles (conf 0.90, auto_accepted) — `GNV_2021_004/01_fir.txt` chars 649–657: “480 btls”
* `GNV_2021_004:F019` person — accused Hanumantha Rao Kakarla (conf 0.90, auto_accepted) — `GNV_2021_004/01_fir.txt` chars 574–596: “Hanumantha Rao Kakarla”

**Statute passage (verified text):**

> If any person after having been previously convicted of an offence punishable under this Act, subsequently commits and is convicted of an offence punishable under this Act, he shall be liable upto twice the punishment which might be imposed on the first conviction under this Act.]

Source: [indiacode_official_pdf](https://indiacode.gov.in/handle/123456789/492847) · fetched 2026-10-24 · sha256 `cc2b995ae70ac785…` · index `APPA_1995:25A`

#### IPC, 1860 s.420 — Cheating and dishonestly inducing delivery of property

*conditional · penalty · confidence 0.36*

**Why:** s.420 IPC (cheating and dishonestly inducing delivery of property) needs a deceived person and a delivery of property; nothing in the stored facts shows this.

**ఎందుకు:** ఐపీసీ సెక్షన్ 420 (మోసం చేసి ఆస్తి అప్పగింత) కోసం మోసపోయిన వ్యక్తి మరియు ఆస్తి అప్పగింత ఉండాలి; నిల్వ చేసిన వాస్తవాల్లో ఇది కనిపించడం లేదు.

**Needs before it can be charged:** facts of deception inducing a person to deliver property — transporting non-duty-paid liquor is an excise contravention, not by itself cheating

**Triggering facts (evidence):**

* `GNV_2021_004:F011` seizure — liquor bottles: 480 btls bottles (conf 0.90, auto_accepted) — `GNV_2021_004/01_fir.txt` chars 649–657: “480 btls”
* `GNV_2021_004:F008` date — raid date 2021-03-26 (conf 0.90, auto_accepted) — `GNV_2021_004/01_fir.txt` chars 370–385: “26th March 2021”

**Statute passage (verified text):**

> Whoever cheats and thereby dishonestly induces the person deceived to deliver any property to any person, or to make, alter or destroy the whole or any part of a valuable security, or anything which is signed or sealed, and which is capable of being converted into a valuable security, shall be punished with imprisonment of either description for a term which may extend to seven years, and shall also be liable to fine.

Source: [indiacode_official_pdf](https://indiacode.gov.in/handle/123456789/488475) · fetched 2026-10-24 · sha256 `2d70cdef2e2e210b…` · index `IPC_1860:420`

### Procedural suggestions

#### A.P. Excise Act, 1968 s.53 — Power to arrest without warrant, to seize articles liable for confiscation and to make searches

*procedural · procedural · confidence 0.72*

**Why:** Arrest without warrant, seizure of articles liable to confiscation and search — the power the excise officer acted under.

**ఎందుకు:** వారంట్ లేకుండా అరెస్టు, జప్తుకు లోబడే వస్తువుల స్వాధీనం మరియు సోదా — అబ్కారీ అధికారి వ్యవహరించిన అధికారం.

**Triggering facts (evidence):**

* `GNV_2021_004:F011` seizure — liquor bottles: 480 btls bottles (conf 0.90, auto_accepted) — `GNV_2021_004/01_fir.txt` chars 649–657: “480 btls”

**Statute passage (verified text):**

> (b) seize and detain any excisable or other article which he has reason to believe to be liable to confiscation under this Act, or and other law for the time being in force, relating to excise revenue; and

Source: [indiacode_official_pdf](https://indiacode.gov.in/handle/123456789/492857) · fetched 2026-10-24 · sha256 `8c17aa6782d93f40…` · index `APEA_1968:53`

#### A.P. Excise Act, 1968 s.57 — Report by investigating officer

*procedural · procedural · confidence 0.72*

**Why:** The excise officer's report on completion of investigation is deemed a police report before the Magistrate.

**ఎందుకు:** దర్యాప్తు పూర్తయిన తర్వాత అబ్కారీ అధికారి నివేదిక మేజిస్ట్రేట్ ముందు పోలీసు నివేదికగా పరిగణించబడుతుంది.

**Triggering facts (evidence):**

* `GNV_2021_004:F011` seizure — liquor bottles: 480 btls bottles (conf 0.90, auto_accepted) — `GNV_2021_004/01_fir.txt` chars 649–657: “480 btls”

**Statute passage (verified text):**

> If, on any investigation by an excise officer, not below the rank of a Prohibition and Excise Sub-Inspector, 9[or Special Enforcement Bureau Officer not below the rank of a Sub-Inspector] a it appears that there is sufficient evidence to justify the prosecution of the accused, the investigating officer shall submit a report, which shall, for the purpose of 10[section 190 of the Code of Criminal Procedure, 1973], be deemed to be a police report, to a Magistrate having jurisdiction to inquire into or try the case and empowered to take cognizance of offences on police reports.

Source: [indiacode_official_pdf](https://indiacode.gov.in/handle/123456789/492857) · fetched 2026-10-24 · sha256 `0fd4b29bc45e4a5d…` · index `APEA_1968:57`

#### A.P. Excise Act, 1968 s.60A — Non-bailable offences

*procedural · procedural · confidence 0.72*

**Why:** Offences under s.34 sub-clause (1) are non-bailable.

**ఎందుకు:** సెక్షన్ 34 ఉపవాక్యం (1) కింద నేరాలు బెయిల్ రహితం.

**Triggering facts (evidence):**

* `GNV_2021_004:F011` seizure — liquor bottles: 480 btls bottles (conf 0.90, auto_accepted) — `GNV_2021_004/01_fir.txt` chars 649–657: “480 btls”

**Statute passage (verified text):**

> The offences punishable under sub-clause (1) of section 34 or section 37-A shall be non-bailable and the provisions of the Code of Criminal Procedure, 1973, with respect to non-bailable offences shall apply to those offences.]

Source: [indiacode_official_pdf](https://indiacode.gov.in/handle/123456789/492857) · fetched 2026-10-24 · sha256 `dffa2905f7d61e10…` · index `APEA_1968:60A`

#### A.P. Prohibition Act, 1995 s.11A — Grant of bail

*procedural · procedural · confidence 0.72*

**Why:** Bail for offences under s.8(b)(i), s.8(e), s.8B or s.8C may be granted only after the prosecuting officer is heard, with reasons recorded.

**ఎందుకు:** సెక్షన్ 8(b)(i), 8(e), 8B లేదా 8C కింద నేరాలకు బెయిల్ ప్రాసిక్యూషన్ అధికారిని విన్న తర్వాత, కారణాలు నమోదు చేసి మాత్రమే మంజూరు చేయవచ్చు.

**Triggering facts (evidence):**

* `GNV_2021_004:F011` seizure — liquor bottles: 480 btls bottles (conf 0.90, auto_accepted) — `GNV_2021_004/01_fir.txt` chars 649–657: “480 btls”

**Statute passage (verified text):**

> Notwithstanding anything contained in the Code of Criminal Procedure, 1973 no Court shall grant any bail to any person accused of an offence under 8[sub-clause (i) or sub-clause (ii) or sub-clause (iii) of clause clause (b) or under clause (e) of section 8, section 8-B or section 8-C] unless the prosecuting officer is given an opportunity to oppose the application and the Court shall record reasons while granting the bail.]

Source: [indiacode_official_pdf](https://indiacode.gov.in/handle/123456789/492847) · fetched 2026-10-24 · sha256 `038928d8de09e4ea…` · index `APPA_1995:11A`

#### A.P. Prohibition Act, 1995 s.21 — Arrest of offenders and seizure of contraband liquor and articles without warrant

*procedural · procedural · confidence 0.72 · retrieval rank 3*

**Why:** Arrest without warrant, seizure of contraband liquor and search of persons, vehicles and packages under the Prohibition Act.

**ఎందుకు:** నిషేధ చట్టం కింద వారంట్ లేకుండా అరెస్టు, నిషిద్ధ మద్యం స్వాధీనం, వ్యక్తులు, వాహనాలు, ప్యాకేజీల సోదా.

**Triggering facts (evidence):**

* `GNV_2021_004:F011` seizure — liquor bottles: 480 btls bottles (conf 0.90, auto_accepted) — `GNV_2021_004/01_fir.txt` chars 649–657: “480 btls”

**Statute passage (verified text):**

> (c) may search any person, vessel, vehicle, animal, package, receptacle or covering, upon whom or in which, he may have reasonable cause to suspect any such liquor or other article or to be concealed.

Source: [indiacode_official_pdf](https://indiacode.gov.in/handle/123456789/492847) · fetched 2026-10-24 · sha256 `8ea582975216a27f…` · index `APPA_1995:21`

> **Note:** For cases before 1 July 2024 the CrPC 1973 counterparts (ss. 41, 154, 161, 165, 173) apply, but they are NOT in the verified index (see SOURCES.md) and are therefore never emitted as suggestions; the card shows a 'manual check' note instead.

> 2024 జూలై 1కి ముందు కేసులకు సీఆర్‌పీసీ 1973 సెక్షన్లు (41, 154, 161, 165, 173) వర్తిస్తాయి, కానీ అవి ధృవీకరించిన సూచికలో లేవు (SOURCES.md చూడండి); కాబట్టి సూచనగా ఇవ్వబడవు — కార్డులో 'మాన్యువల్ తనిఖీ' గమనిక మాత్రమే.

### Consistency flags (for officer/prosecutor review)

* `cited_but_unsupported` — For officer/prosecutor review: A.P. Excise Act, 1968 s.34(e) is cited; the stored facts (substance, quantity, vehicle, activity, date) do not show the elements of this section — please confirm the basis or consider the suggested sections.
  * అధికారి/ప్రాసిక్యూటర్ సమీక్ష కోసం: A.P. Excise Act, 1968 సె.34(e) ఉదహరించారు; నిల్వ చేసిన వాస్తవాలు (పదార్థం, పరిమాణం, వాహనం, చర్య, తేదీ) ఈ సెక్షన్ అంశాలను చూపడం లేదు — ఆధారాన్ని ధృవీకరించండి లేదా సూచించిన సెక్షన్లను పరిశీలించండి.
* `cited_not_in_verified_index` — For officer/prosecutor review: CrPC, 1973 s.161 is cited; it could not be checked against official text (section not in verified index) — manual check against the statute is needed.
  * అధికారి/ప్రాసిక్యూటర్ సమీక్ష కోసం: CrPC, 1973 సె.161 ఉదహరించారు; అధికారిక పాఠంతో సరిపోల్చలేకపోయాం (section not in verified index) — చట్టంతో మాన్యువల్ తనిఖీ అవసరం.
* `cited_needs_supporting_fact` — For officer/prosecutor review: IPC, 1860 s.420 is cited; it needs: facts of deception inducing a person to deliver property — transporting non-duty-paid liquor is an excise contravention, not by itself cheating.
  * అధికారి/ప్రాసిక్యూటర్ సమీక్ష కోసం: IPC, 1860 సె.420 ఉదహరించారు; దీనికి అవసరం: facts of deception inducing a person to deliver property — transporting non-duty-paid liquor is an excise contravention, not by itself cheating.
* `supported_but_not_cited` — For officer/prosecutor review: The stored facts support A.P. Prohibition Act, 1995 s.7 (Prohibition of selling, buying and consumption of liquor) but it is not cited in the documents — consider adding it.
  * అధికారి/ప్రాసిక్యూటర్ సమీక్ష కోసం: నిల్వ చేసిన వాస్తవాలు A.P. Prohibition Act, 1995 సె.7 (Prohibition of selling, buying and consumption of liquor)ను సమర్థిస్తున్నాయి కానీ పత్రాల్లో ఉదహరించలేదు — చేర్చడాన్ని పరిశీలించండి.
* `supported_but_not_cited` — For officer/prosecutor review: The stored facts support A.P. Prohibition Act, 1995 s.8(b) (Punishment for buying, selling consumption of liquors) but it is not cited in the documents — consider adding it.
  * అధికారి/ప్రాసిక్యూటర్ సమీక్ష కోసం: నిల్వ చేసిన వాస్తవాలు A.P. Prohibition Act, 1995 సె.8(b) (Punishment for buying, selling consumption of liquors)ను సమర్థిస్తున్నాయి కానీ పత్రాల్లో ఉదహరించలేదు — చేర్చడాన్ని పరిశీలించండి.

## PDP_2025_002

Era: **new** (offence date 2025-01-21); substances: ganja; activities (derived from stored facts): possession, transport; vehicle: True; accused on record: 4; accused seen in other cases: True.

Sections cited in the documents: BNSS, 2023 s.180, NDPS Act, 1985 s.20(b)(ii)(B), NDPS Act, 1985 s.25, NDPS Act, 1985 s.29, NDPS Act, 1985 s.8(c)

### Core suggestions

#### NDPS Act, 1985 s.20(b)(ii)(B) — Punishment for contravention in relation to cannabis plant and cannabis.

*core · penalty · confidence 0.90 · retrieval rank 7*

**Why:** Ganja between the small quantity (1 kg) and the commercial quantity (20 kg): s.20(b)(ii)(B) — rigorous imprisonment up to ten years and fine up to one lakh rupees.

**ఎందుకు:** గంజాయి పరిమాణం చిన్న పరిమాణం (1 కిలో) కంటే ఎక్కువ, వాణిజ్య పరిమాణం (20 కిలోలు) కంటే తక్కువ: సెక్షన్ 20(b)(ii)(B) — పది సంవత్సరాల వరకు కఠిన కారాగారం మరియు ఒక లక్ష రూపాయల వరకు జరిమానా.

**Quantity band:** 2500 g → *intermediate* (small < 1000 g, commercial > 20000 g; [S.O. 1055(E)](https://www.cbn.gov.in/pdf/qtynotif.pdf), index `NDPS_SO1055E_2001:ganja`)

**Triggering facts (evidence):**

* `PDP_2025_002:F011` seizure — dry ganja: 2 kg 500 gms kg (conf 0.90, auto_accepted) — `PDP_2025_002/01_fir.txt` chars 628–640: “2 kg 500 gms”

**Statute passage (verified text):**

> (B) and involves quantity lesser than commercial quantity but greater than small quantity, with rigorous imprisonment for a term which may extend to ten years, and with fine which may extend to one lakh rupees;

Source: [indiacode_api_section_record](https://indiacode.gov.in/handle/123456789/521090) · fetched 2026-10-24 · sha256 `3349e80e693080e1…` · index `NDPS_1985:20`

#### NDPS Act, 1985 s.60 — Liability of illicit drugs, substances, plants, articles and conveyances to confiscation.

*core · confiscation · confidence 0.90*

**Why:** The seized ganja is liable to confiscation under s.60(1); where a conveyance carried it, s.60(3) makes the conveyance liable to confiscation unless the owner proves it was used without his knowledge or connivance.

**ఎందుకు:** స్వాధీనం చేసుకున్న గంజాయి సెక్షన్ 60(1) ప్రకారం జప్తుకు లోబడి ఉంటుంది; వాహనంలో రవాణా చేస్తే, యజమాని తనకు తెలియకుండా వాడారని నిరూపిస్తే తప్ప, సెక్షన్ 60(3) ప్రకారం వాహనం జప్తుకు లోబడుతుంది.

**Triggering facts (evidence):**

* `PDP_2025_002:F011` seizure — dry ganja: 2 kg 500 gms kg (conf 0.90, auto_accepted) — `PDP_2025_002/01_fir.txt` chars 628–640: “2 kg 500 gms”

**Statute passage (verified text):**

> (3) Any animal or conveyance used in carrying any narcotic drug or psychotropic substance 2[or controlled substances], or any article liable to confiscation under sub-section (1) or sub-section (2) shall be liable to confiscation, unless the owner of the animal or conveyance proves that it was so used without the knowledge or connivance of the owner himself, his agent, if any, and the person-in-charge of the animal or conveyance and that each of them had taken all reasonable precautions against such use.

Source: [indiacode_api_section_record](https://indiacode.gov.in/handle/123456789/521149) · fetched 2026-10-24 · sha256 `4ecbacd348f6c3e1…` · index `NDPS_1985:60`

#### NDPS Act, 1985 s.8(c) — Prohibition of certain operations.

*core · prohibition · confidence 0.90 · retrieval rank 3*

**Why:** Ganja (cannabis) was seized: s.8(c) prohibits producing, possessing, selling, purchasing or transporting any narcotic drug except for medical or scientific purposes under licence.

**ఎందుకు:** గంజాయి స్వాధీనం: సెక్షన్ 8(c) ప్రకారం వైద్య లేదా శాస్త్రీయ ప్రయోజనాల కోసం లైసెన్స్ కింద తప్ప ఏ మాదకద్రవ్యాన్ని ఉత్పత్తి, కలిగి ఉండటం, అమ్మకం, కొనుగోలు లేదా రవాణా చేయడం నిషేధం.

**Triggering facts (evidence):**

* `PDP_2025_002:F011` seizure — dry ganja: 2 kg 500 gms kg (conf 0.90, auto_accepted) — `PDP_2025_002/01_fir.txt` chars 628–640: “2 kg 500 gms”

**Statute passage (verified text):**

> (b) cultivate the opium poppy or any cannabis plant; or (c) produce, manufacture, possess, sell, purchase, transport, warehouse, use, consume, import inter-State, export inter-State, import into India, export from India or tranship any narcotic drug or psychotropic substance, except for medical or scientific purposes and in the manner and to the extent provided by the provisions of this Act or the rules or orders made thereunder and in a case where any such provision, imposes any requirement by way of licence, permit or authorisation also in accordance with the terms and conditions of such licence, permit or authorisation: Provided that, and subject to the other provisions of this Act and the rules made thereunder, the prohibition against the cultivation of the cannabis plant for the production of ganja or the production, possession, use, consumption, purchase, sale, transport, warehousi

Source: [indiacode_api_section_record](https://indiacode.gov.in/handle/123456789/521074) · fetched 2026-10-24 · sha256 `e99a4ad22caba3dc…` · index `NDPS_1985:8`

### Conditional suggestions

#### NDPS Act, 1985 s.25 — Punishment for allowing premises, etc., to be used for commission of an offence.

*conditional · penalty · confidence 0.36*

**Why:** A vehicle is on record: s.25 applies only if its owner or person in control knowingly permitted it to be used by another for the offence; confiscation of the vehicle itself is under s.60(3).

**ఎందుకు:** వాహనం రికార్డులో ఉంది: యజమాని లేదా నియంత్రణలో ఉన్న వ్యక్తి తెలిసి మరొకరు నేరానికి వాడేందుకు అనుమతిస్తేనే సెక్షన్ 25 వర్తిస్తుంది; వాహనం జప్తు సెక్షన్ 60(3) కింద.

**Needs before it can be charged:** the owner / person in control of the conveyance is a different person who knowingly permitted its use — s.25 targets the person who allows a conveyance or premises to be used, not the transporter

**Triggering facts (evidence):**

* `PDP_2025_002:F011` seizure — dry ganja: 2 kg 500 gms kg (conf 0.90, auto_accepted) — `PDP_2025_002/01_fir.txt` chars 628–640: “2 kg 500 gms”
* `PDP_2025_002:F010` vehicle — vehicle AP09DK1480 (conf 0.95, auto_accepted) — `PDP_2025_002/01_fir.txt` chars 708–721: “AP 09 DK-1480”

**Statute passage (verified text):**

> 1[25. Punishment for allowing premises, etc., to be used for commission of an offence.-- Whoever, being the owner or occupier or having the control or use of any house, room, enclosure, space, place, animal or conveyance, knowingly permits it to be used for the commission by any other person of an offence punishable under any provision of this Act, shall be punishable with the punishment provided for that offence.]

Source: [indiacode_api_section_record](https://indiacode.gov.in/handle/123456789/521095) · fetched 2026-10-24 · sha256 `d7660cb64a5f2421…` · index `NDPS_1985:25`

#### NDPS Act, 1985 s.31 — Enhanced punishment for offences after previous conviction.

*conditional · penalty · confidence 0.36*

**Why:** An accused appears in earlier cases: if a previous NDPS conviction is on record, s.31 provides enhanced punishment (up to one and one-half times).

**ఎందుకు:** ఒక నిందితుడు గత కేసుల్లో ఉన్నాడు: గత ఎన్‌డీపీఎస్ దోషనిర్ధారణ రికార్డు ఉంటే, సెక్షన్ 31 ప్రకారం పెంచిన శిక్ష (ఒకటిన్నర రెట్లు వరకు).

**Needs before it can be charged:** a record of a previous CONVICTION under the NDPS Act

**Triggering facts (evidence):**

* `PDP_2025_002:F011` seizure — dry ganja: 2 kg 500 gms kg (conf 0.90, auto_accepted) — `PDP_2025_002/01_fir.txt` chars 628–640: “2 kg 500 gms”
* `PDP_2025_002:F032` person — accused P. Venkatesh (conf 0.95, auto_accepted) — `PDP_2025_002/02_case_diary_1.txt` chars 169–181: “P. Venkatesh”
* `PDP_2025_002:F034` person — accused Chintala Durgarao (conf 0.95, auto_accepted) — `PDP_2025_002/02_case_diary_1.txt` chars 221–238: “Chintala Durgarao”
* `PDP_2025_002:F030` person — accused Naga Raju Yarlagadda (conf 0.95, auto_accepted) — `PDP_2025_002/02_case_diary_1.txt` chars 123–143: “Naga Raju Yarlagadda”

**Statute passage (verified text):**

> 1[31. Enhanced punishment for offences after previous conviction. -- (1) If any person who has been convicted of the commission of, or attempt to commit, or abetment of, or criminal conspiracy to commit, any of the offences punishable under this Act is subsequently convicted of the commission of, or attempt to commit, or abetment of, or criminal conspiracy to commit, an offence punishable under this Act with the same amount of punishment shall be punished for the second and every subsequent offence with rigorous imprisonment for a term which may extend to 2[one and one-half times of the maximum term of imprisonment, and also be liable to fine which shall extend to 3[one and one-half times of the maximum amount] of fine.

Source: [indiacode_api_section_record](https://indiacode.gov.in/handle/123456789/521105) · fetched 2026-10-24 · sha256 `421a4c3869f3e63f…` · index `NDPS_1985:31`

#### BNS, 2023 s.3(5) — General explanations.

*conditional · general · confidence 0.32*

**Why:** Two or more accused acted together (case on/after 1 July 2024): s.3(5) BNS attributes a criminal act done in furtherance of a common intention to each of them.

**ఎందుకు:** ఇద్దరు లేదా అంతకంటే ఎక్కువ నిందితులు కలిసి చేశారు (2024 జూలై 1 తర్వాత కేసు): ఉమ్మడి ఉద్దేశంతో చేసిన నేర చర్యను బీఎన్ఎస్ సెక్షన్ 3(5) ప్రతి ఒక్కరికీ ఆపాదిస్తుంది.

**Needs before it can be charged:** facts showing a common intention shared by the accused

**Triggering facts (evidence):**

* `PDP_2025_002:F011` seizure — dry ganja: 2 kg 500 gms kg (conf 0.90, auto_accepted) — `PDP_2025_002/01_fir.txt` chars 628–640: “2 kg 500 gms”
* `PDP_2025_002:F009` date — raid date 2025-01-21 (conf 0.90, auto_accepted) — `PDP_2025_002/01_fir.txt` chars 334–351: “21st January 2025”
* `PDP_2025_002:F018` person — accused యార్లగడ్డ నాగరాజు (conf 0.80, auto_accepted) — `PDP_2025_002/01_fir.txt` chars 496–513: “యార్లగడ్డ నాగరాజు”
* `PDP_2025_002:F032` person — accused P. Venkatesh (conf 0.95, auto_accepted) — `PDP_2025_002/02_case_diary_1.txt` chars 169–181: “P. Venkatesh”
* `PDP_2025_002:F034` person — accused Chintala Durgarao (conf 0.95, auto_accepted) — `PDP_2025_002/02_case_diary_1.txt` chars 221–238: “Chintala Durgarao”
* `PDP_2025_002:F030` person — accused Naga Raju Yarlagadda (conf 0.95, auto_accepted) — `PDP_2025_002/02_case_diary_1.txt` chars 123–143: “Naga Raju Yarlagadda”

**Statute passage (verified text):**

> (5) When a criminal act is done by several persons in furtherance of the common intention of all, each of such persons is liable for that act in the same manner as if it were done by him alone.

Source: [indiacode_api_section_record](https://indiacode.gov.in/handle/123456789/545495) · fetched 2026-10-24 · sha256 `f3a4497a63ba9f23…` · index `BNS_2023:3`

#### NDPS Act, 1985 s.29 — Punishment for abetment and criminal conspiracy.

*conditional · penalty · confidence 0.32*

**Why:** Two or more accused are on record: if abetment or a criminal conspiracy is established, s.29 punishes it with the punishment provided for the offence.

**ఎందుకు:** ఇద్దరు లేదా అంతకంటే ఎక్కువ నిందితులు రికార్డులో ఉన్నారు: ప్రేరణ లేదా నేర కుట్ర నిరూపితమైతే, సెక్షన్ 29 ప్రకారం నేరానికి నిర్ధారించిన శిక్షే విధిస్తారు.

**Needs before it can be charged:** evidence that the accused abetted or agreed (criminal conspiracy) to commit the offence — more than one accused is on record but the agreement itself is not a stored fact

**Triggering facts (evidence):**

* `PDP_2025_002:F011` seizure — dry ganja: 2 kg 500 gms kg (conf 0.90, auto_accepted) — `PDP_2025_002/01_fir.txt` chars 628–640: “2 kg 500 gms”
* `PDP_2025_002:F018` person — accused యార్లగడ్డ నాగరాజు (conf 0.80, auto_accepted) — `PDP_2025_002/01_fir.txt` chars 496–513: “యార్లగడ్డ నాగరాజు”
* `PDP_2025_002:F032` person — accused P. Venkatesh (conf 0.95, auto_accepted) — `PDP_2025_002/02_case_diary_1.txt` chars 169–181: “P. Venkatesh”
* `PDP_2025_002:F034` person — accused Chintala Durgarao (conf 0.95, auto_accepted) — `PDP_2025_002/02_case_diary_1.txt` chars 221–238: “Chintala Durgarao”
* `PDP_2025_002:F030` person — accused Naga Raju Yarlagadda (conf 0.95, auto_accepted) — `PDP_2025_002/02_case_diary_1.txt` chars 123–143: “Naga Raju Yarlagadda”

**Statute passage (verified text):**

> (1) Whoever abets, or is a party to a criminal conspiracy to commit, an offence punishable under this Chapter, shall, whether such offence be or be not committed in consequence of such abetment or in pursuance of such criminal conspiracy, and notwithstanding anything contained in section 116 of the Indian Penal Code (45 of 1860), be punishable with the punishment provided for the offence.

Source: [indiacode_api_section_record](https://indiacode.gov.in/handle/123456789/521103) · fetched 2026-10-24 · sha256 `3eded5965be1c8e4…` · index `NDPS_1985:29`

### Procedural suggestions

#### BNSS, 2023 s.105 — Recording of search and seizure through audio video electronic means..

*procedural · procedural · confidence 0.72*

**Why:** Case on/after 1 July 2024: the search and seizure, including the seizure list, must be recorded by audio-video electronic means under s.105 BNSS.

**ఎందుకు:** 2024 జూలై 1 తర్వాత కేసు: సోదా మరియు స్వాధీనం, జప్తు జాబితా సహా, బీఎన్ఎస్ఎస్ సెక్షన్ 105 ప్రకారం ఆడియో-వీడియో ద్వారా రికార్డు చేయాలి.

**Triggering facts (evidence):**

* `PDP_2025_002:F011` seizure — dry ganja: 2 kg 500 gms kg (conf 0.90, auto_accepted) — `PDP_2025_002/01_fir.txt` chars 628–640: “2 kg 500 gms”
* `PDP_2025_002:F009` date — raid date 2025-01-21 (conf 0.90, auto_accepted) — `PDP_2025_002/01_fir.txt` chars 334–351: “21st January 2025”

**Statute passage (verified text):**

> The process of conducting search of a place or taking possession of any property, article or thing under this Chapter or under section 185, including preparation of the list of all things seized in the course of such search and seizure and signing of such list by witnesses, shall be recorded through any audio-video electronic means preferably mobile phone and the police officer shall without delay forward such recording to the District Magistrate, Sub-divisional Magistrate or Judicial Magistrate of the first class.

Source: [indiacode_api_section_record](https://indiacode.gov.in/handle/123456789/546641) · fetched 2026-10-24 · sha256 `2007eb5fde6a7897…` · index `BNSS_2023:105`

#### BNSS, 2023 s.173 — Information in cognizable cases.

*procedural · procedural · confidence 0.72*

**Why:** Case on/after 1 July 2024: the FIR is recorded under s.173 BNSS (the CrPC s.154 counterpart).

**ఎందుకు:** 2024 జూలై 1 తర్వాత కేసు: ఎఫ్ఐఆర్ బీఎన్ఎస్ఎస్ సెక్షన్ 173 ప్రకారం నమోదు (సీఆర్‌పీసీ సెక్షన్ 154 స్థానంలో).

**Triggering facts (evidence):**

* `PDP_2025_002:F011` seizure — dry ganja: 2 kg 500 gms kg (conf 0.90, auto_accepted) — `PDP_2025_002/01_fir.txt` chars 628–640: “2 kg 500 gms”
* `PDP_2025_002:F009` date — raid date 2025-01-21 (conf 0.90, auto_accepted) — `PDP_2025_002/01_fir.txt` chars 334–351: “21st January 2025”

**Statute passage (verified text):**

> (i) orally, it shall be reduced to writing by him or under his direction, and be read over to the informant; and every such information, whether given in writing or reduced to writing as aforesaid, shall be signed by the person giving it;

Source: [indiacode_api_section_record](https://indiacode.gov.in/handle/123456789/546648) · fetched 2026-10-24 · sha256 `bcc1e88ae3521f8c…` · index `BNSS_2023:173`

#### BNSS, 2023 s.180 — Examination of witnesses by police.

*procedural · procedural · confidence 0.72*

**Why:** Case on/after 1 July 2024: witness statements are recorded under s.180 BNSS (the CrPC s.161 counterpart).

**ఎందుకు:** 2024 జూలై 1 తర్వాత కేసు: సాక్షుల వాంగ్మూలాలు బీఎన్ఎస్ఎస్ సెక్షన్ 180 ప్రకారం నమోదు (సీఆర్‌పీసీ సెక్షన్ 161 స్థానంలో).

**Triggering facts (evidence):**

* `PDP_2025_002:F011` seizure — dry ganja: 2 kg 500 gms kg (conf 0.90, auto_accepted) — `PDP_2025_002/01_fir.txt` chars 628–640: “2 kg 500 gms”
* `PDP_2025_002:F009` date — raid date 2025-01-21 (conf 0.90, auto_accepted) — `PDP_2025_002/01_fir.txt` chars 334–351: “21st January 2025”

**Statute passage (verified text):**

> (1) Any police officer making an investigation under this Chapter, or any police officer not below such rank as the State Government may, by general or special order, prescribe in this behalf, acting on the requisition of such officer, may examine orally any person supposed to be acquainted with the facts and circumstances of the case.

Source: [indiacode_api_section_record](https://indiacode.gov.in/handle/123456789/546281) · fetched 2026-10-24 · sha256 `3ead0fb23597aaf7…` · index `BNSS_2023:180`

#### BNSS, 2023 s.185 — Search by police officer.

*procedural · procedural · confidence 0.72*

**Why:** Case on/after 1 July 2024: search by the investigating officer is under s.185 BNSS (the CrPC s.165 counterpart).

**ఎందుకు:** 2024 జూలై 1 తర్వాత కేసు: దర్యాప్తు అధికారి సోదా బీఎన్ఎస్ఎస్ సెక్షన్ 185 ప్రకారం (సీఆర్‌పీసీ సెక్షన్ 165 స్థానంలో).

**Triggering facts (evidence):**

* `PDP_2025_002:F011` seizure — dry ganja: 2 kg 500 gms kg (conf 0.90, auto_accepted) — `PDP_2025_002/01_fir.txt` chars 628–640: “2 kg 500 gms”
* `PDP_2025_002:F009` date — raid date 2025-01-21 (conf 0.90, auto_accepted) — `PDP_2025_002/01_fir.txt` chars 334–351: “21st January 2025”

**Statute passage (verified text):**

> (1) Whenever an officer in charge of a police station or a police officer making an investigation has reasonable grounds for believing that anything necessary for the purposes of an investigation into any offence which he is authorised to investigate may be found in any place within the limits of the police station of which he is in charge, or to which he is attached, and that such thing cannot in his opinion be otherwise obtained without undue delay, such officer may, after recording in writing the grounds of his belief in the case-diary and specifying in such writing, so far as possible, the thing for which search is to be made, search, or cause search to be made, for such thing in any place within the limits of such station.

Source: [indiacode_api_section_record](https://indiacode.gov.in/handle/123456789/546286) · fetched 2026-10-24 · sha256 `c0a437e82b41e3df…` · index `BNSS_2023:185`

#### BNSS, 2023 s.193 — Report of police officer on completion of investigation.

*procedural · procedural · confidence 0.72*

**Why:** Case on/after 1 July 2024: the final report / charge sheet is under s.193 BNSS (the CrPC s.173 counterpart).

**ఎందుకు:** 2024 జూలై 1 తర్వాత కేసు: తుది నివేదిక / ఛార్జిషీట్ బీఎన్ఎస్ఎస్ సెక్షన్ 193 ప్రకారం (సీఆర్‌పీసీ సెక్షన్ 173 స్థానంలో).

**Triggering facts (evidence):**

* `PDP_2025_002:F011` seizure — dry ganja: 2 kg 500 gms kg (conf 0.90, auto_accepted) — `PDP_2025_002/01_fir.txt` chars 628–640: “2 kg 500 gms”
* `PDP_2025_002:F009` date — raid date 2025-01-21 (conf 0.90, auto_accepted) — `PDP_2025_002/01_fir.txt` chars 334–351: “21st January 2025”

**Statute passage (verified text):**

> (6) When such report is in respect of a case to which section 190 applies, the police officer shall forward to the Magistrate along with the report—

Source: [indiacode_api_section_record](https://indiacode.gov.in/handle/123456789/546293) · fetched 2026-10-24 · sha256 `24f6730b6afbde3f…` · index `BNSS_2023:193`

#### BNSS, 2023 s.35 — When police may arrest without warrant.

*procedural · procedural · confidence 0.72*

**Why:** Case on/after 1 July 2024: arrest without warrant is governed by s.35 BNSS (the CrPC s.41 counterpart).

**ఎందుకు:** 2024 జూలై 1 తర్వాత కేసు: వారంట్ లేకుండా అరెస్టు బీఎన్ఎస్ఎస్ సెక్షన్ 35 ప్రకారం (సీఆర్‌పీసీ సెక్షన్ 41 స్థానంలో).

**Triggering facts (evidence):**

* `PDP_2025_002:F011` seizure — dry ganja: 2 kg 500 gms kg (conf 0.90, auto_accepted) — `PDP_2025_002/01_fir.txt` chars 628–640: “2 kg 500 gms”
* `PDP_2025_002:F009` date — raid date 2025-01-21 (conf 0.90, auto_accepted) — `PDP_2025_002/01_fir.txt` chars 334–351: “21st January 2025”

**Statute passage (verified text):**

> (1) Any police officer may without an order from a Magistrate and without a warrant, arrest any person—

Source: [indiacode_api_section_record](https://indiacode.gov.in/handle/123456789/546143) · fetched 2026-10-24 · sha256 `9b7b3066443e72b3…` · index `BNSS_2023:35`

#### NDPS Act, 1985 s.37 — Offences to be cognizable and non-bailable.

*procedural · procedural · confidence 0.72*

**Why:** Every NDPS offence is cognizable; for commercial quantity the s.37(1)(b) bail conditions apply.

**ఎందుకు:** ప్రతి ఎన్‌డీపీఎస్ నేరం కాగ్నిజబుల్; వాణిజ్య పరిమాణానికి సెక్షన్ 37(1)(b) బెయిల్ షరతులు వర్తిస్తాయి.

**Triggering facts (evidence):**

* `PDP_2025_002:F011` seizure — dry ganja: 2 kg 500 gms kg (conf 0.90, auto_accepted) — `PDP_2025_002/01_fir.txt` chars 628–640: “2 kg 500 gms”

**Statute passage (verified text):**

> (i) the Public Prosecutor has been given an opportunity to oppose the application for such release, and

Source: [indiacode_api_section_record](https://indiacode.gov.in/handle/123456789/521119) · fetched 2026-10-24 · sha256 `1b0aa2d3f3162264…` · index `NDPS_1985:37`

#### NDPS Act, 1985 s.42 — Power of entry, search, seizure and arrest without warrant or authorisation.

*procedural · procedural · confidence 0.72*

**Why:** Entry, search, seizure and arrest without warrant — the grounds of belief must be recorded and sent to the superior as s.42 requires.

**ఎందుకు:** వారంట్ లేకుండా ప్రవేశం, సోదా, స్వాధీనం, అరెస్టు — సెక్షన్ 42 ప్రకారం నమ్మకానికి కారణాలు నమోదు చేసి పై అధికారికి పంపాలి.

**Triggering facts (evidence):**

* `PDP_2025_002:F011` seizure — dry ganja: 2 kg 500 gms kg (conf 0.90, auto_accepted) — `PDP_2025_002/01_fir.txt` chars 628–640: “2 kg 500 gms”

**Statute passage (verified text):**

> [42. Power of entry, search, seizure and arrest without warrant or authorisation.-- (l) Any such officer (being an officer superior in rank to a peon, sepoy or constable) of the departments of central excise, narcotics, customs, revenue intellegence or any other department of the Central Government including para-military forces or armed forces as is empowered in this behalf by general or special order by the Central Government, or any such officer (being an officer superior in rank to a peon, sepoy or constable) of the revenue, drugs control, excise, police or any other department of a State Government as is empowered in this behalf by general or special order of the State Government, if he has reason to believe from personal knowledge or information given by any person and taken down in writing that any narcotic drug, or psychotropic substance, or controlled substance in respect of whi

Source: [indiacode_api_section_record](https://indiacode.gov.in/handle/123456789/521125) · fetched 2026-10-24 · sha256 `e51d7bc77a49faf8…` · index `NDPS_1985:42`

#### NDPS Act, 1985 s.43 — Power of seizure and arrest in public place.

*procedural · procedural · confidence 0.72 · retrieval rank 6*

**Why:** Seizure and arrest in a public place (including a conveyance in transit) without warrant.

**ఎందుకు:** బహిరంగ ప్రదేశంలో (రవాణాలో ఉన్న వాహనం సహా) వారంట్ లేకుండా స్వాధీనం మరియు అరెస్టు.

**Triggering facts (evidence):**

* `PDP_2025_002:F011` seizure — dry ganja: 2 kg 500 gms kg (conf 0.90, auto_accepted) — `PDP_2025_002/01_fir.txt` chars 628–640: “2 kg 500 gms”

**Statute passage (verified text):**

> 1[43. Power of seizure and arrest in public place. -- Any officer of any of the departments mentioned in section 42 may

Source: [indiacode_api_section_record](https://indiacode.gov.in/handle/123456789/521126) · fetched 2026-10-24 · sha256 `317b112cc1db6384…` · index `NDPS_1985:43`

#### NDPS Act, 1985 s.49 — Power to stop and search conveyance.

*procedural · procedural · confidence 0.72 · retrieval rank 4*

**Why:** A vehicle is on record: s.49 is the power to stop and search a conveyance suspected of transporting a narcotic drug.

**ఎందుకు:** వాహనం రికార్డులో ఉంది: మాదకద్రవ్య రవాణాకు అనుమానిత వాహనాన్ని ఆపి సోదా చేసే అధికారం సెక్షన్ 49.

**Triggering facts (evidence):**

* `PDP_2025_002:F011` seizure — dry ganja: 2 kg 500 gms kg (conf 0.90, auto_accepted) — `PDP_2025_002/01_fir.txt` chars 628–640: “2 kg 500 gms”
* `PDP_2025_002:F010` vehicle — vehicle AP09DK1480 (conf 0.95, auto_accepted) — `PDP_2025_002/01_fir.txt` chars 708–721: “AP 09 DK-1480”

**Statute passage (verified text):**

> (a) rummage and search the conveyance or part thereof; (b) examine and search any goods on the animal or in the conveyance;

Source: [indiacode_api_section_record](https://indiacode.gov.in/handle/123456789/521133) · fetched 2026-10-24 · sha256 `58121eb35343818d…` · index `NDPS_1985:49`

#### NDPS Act, 1985 s.50 — Conditions under which search of persons shall be conducted.

*procedural · procedural · confidence 0.72*

**Why:** Where a person was searched, s.50 conditions (option to be searched before a Gazetted Officer or Magistrate) must be shown to have been followed.

**ఎందుకు:** వ్యక్తిని సోదా చేస్తే, సెక్షన్ 50 షరతులు (గెజిటెడ్ అధికారి లేదా మేజిస్ట్రేట్ ముందు సోదా ఎంపిక) పాటించినట్లు చూపాలి.

**Triggering facts (evidence):**

* `PDP_2025_002:F011` seizure — dry ganja: 2 kg 500 gms kg (conf 0.90, auto_accepted) — `PDP_2025_002/01_fir.txt` chars 628–640: “2 kg 500 gms”

**Statute passage (verified text):**

> 1[(5) When an officer duly authorised under section 42 has reason to believe that it is not possible to take the person to be searched to the nearest Gazetted Officer or Magistrate without the possibility of the person to be searched parting with possession of any narcotic drug or psychotropic substance, or controlled substance or article or document, he may, instead of taking such person to the nearest Gazetted Officer or Magistrate, proceed to search the person as provided under section100 of the Code of Criminal Procedure, 1973 (2 of 1974).

Source: [indiacode_api_section_record](https://indiacode.gov.in/handle/123456789/521134) · fetched 2026-10-24 · sha256 `892291d9be4d0d06…` · index `NDPS_1985:50`

#### NDPS Act, 1985 s.52A — Disposal of seized narcotic drugs and psychotropic substances.

*procedural · procedural · confidence 0.72*

**Why:** Inventory, sampling and certification of the seized drug before the Magistrate for disposal under s.52A.

**ఎందుకు:** సెక్షన్ 52A కింద స్వాధీనం చేసుకున్న మాదకద్రవ్యం జాబితా, నమూనా, మేజిస్ట్రేట్ ధృవీకరణ.

**Triggering facts (evidence):**

* `PDP_2025_002:F011` seizure — dry ganja: 2 kg 500 gms kg (conf 0.90, auto_accepted) — `PDP_2025_002/01_fir.txt` chars 628–640: “2 kg 500 gms”

**Statute passage (verified text):**

> (c) allowing to draw representative samples of such drugs or substances, in the presence of such magistrate and certifying the correctness of any list of samples so drawn.

Source: [indiacode_api_section_record](https://indiacode.gov.in/handle/123456789/521138) · fetched 2026-10-24 · sha256 `d221b98cf96ef38e…` · index `NDPS_1985:52A`

#### NDPS Act, 1985 s.57 — Report of arrest and seizure.

*procedural · procedural · confidence 0.72*

**Why:** A full report of the arrest and seizure must reach the immediate superior within 48 hours.

**ఎందుకు:** అరెస్టు మరియు స్వాధీనం పూర్తి నివేదిక 48 గంటల్లో పై అధికారికి చేరాలి.

**Triggering facts (evidence):**

* `PDP_2025_002:F011` seizure — dry ganja: 2 kg 500 gms kg (conf 0.90, auto_accepted) — `PDP_2025_002/01_fir.txt` chars 628–640: “2 kg 500 gms”

**Statute passage (verified text):**

> Whenever any person makes any arrest or seizure under this Act, he shall, within forty-eight hours next after such arrest or seizure, make a full report of all the particulars of such arrest or seizure to his immediate official superior.

Source: [indiacode_api_section_record](https://indiacode.gov.in/handle/123456789/521145) · fetched 2026-10-24 · sha256 `4849e1441fad6d89…` · index `NDPS_1985:57`

### Consistency flags (for officer/prosecutor review)

* `cited_needs_supporting_fact` — For officer/prosecutor review: NDPS Act, 1985 s.25 is cited; it needs: the owner / person in control of the conveyance is a different person who knowingly permitted its use — s.25 targets the person who allows a conveyance or premises to be used, not the transporter.
  * అధికారి/ప్రాసిక్యూటర్ సమీక్ష కోసం: NDPS Act, 1985 సె.25 ఉదహరించారు; దీనికి అవసరం: the owner / person in control of the conveyance is a different person who knowingly permitted its use — s.25 targets the person who allows a conveyance or premises to be used, not the transporter.
* `cited_needs_supporting_fact` — For officer/prosecutor review: NDPS Act, 1985 s.29 is cited; it needs: evidence that the accused abetted or agreed (criminal conspiracy) to commit the offence — more than one accused is on record but the agreement itself is not a stored fact.
  * అధికారి/ప్రాసిక్యూటర్ సమీక్ష కోసం: NDPS Act, 1985 సె.29 ఉదహరించారు; దీనికి అవసరం: evidence that the accused abetted or agreed (criminal conspiracy) to commit the offence — more than one accused is on record but the agreement itself is not a stored fact.
