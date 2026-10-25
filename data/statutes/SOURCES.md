# Statute sources — what was verified and what was not

Built 2026-10-24 by `python3 -m src.legal.build_index`. Every entry in `index.json` was fetched from the source named below on that date; nothing was typed from memory. `sha256_text` is the SHA-256 of the stored section text; `pdf_sha256` pins the exact official PDF a section was cut from. Raw downloads are kept in `data/statutes/raw/` (not committed; re-fetch and compare hashes).

## Official sources used

| Act / document | Source | How the text was obtained | Fetched |
|---|---|---|---|
| The Narcotic Drugs and Psychotropic Substances Act, 1985 (61 of 1985) | India Code (Legislative Dept.) section records — https://indiacode.gov.in/act/fe1456eb-e02e-41f2-8338-f134677bbe99/sections | REST API `https://indiacode.gov.in/server/api/discover/search/objects?f.identifier_collection=SECTION,equals&f.act_id=AC_CEN_2_2_00029_198561_1517807326222,equals` → `dc.identifier.section_page_note` (text) and `dc.identifier.section_footnote` (amendment / commencement notes), HTML stripped | 2026-10-24 |
| The Bharatiya Nyaya Sanhita, 2023 (45 of 2023) | India Code (Legislative Dept.) section records — https://indiacode.gov.in/act/4bb3e636-ed67-4731-8fb1-7ebfd83e1584/sections | REST API `https://indiacode.gov.in/server/api/discover/search/objects?f.identifier_collection=SECTION,equals&f.act_id=AC_CEN_5_23_00048_2023-45_1719292564123,equals` → `dc.identifier.section_page_note` (text) and `dc.identifier.section_footnote` (amendment / commencement notes), HTML stripped | 2026-10-24 |
| The Bharatiya Nagarik Suraksha Sanhita, 2023 (46 of 2023) | India Code (Legislative Dept.) section records — https://indiacode.gov.in/act/72592ac7-d084-4545-95d3-0c98dc49fac3/sections | REST API `https://indiacode.gov.in/server/api/discover/search/objects?f.identifier_collection=SECTION,equals&f.act_id=AC_CEN_5_23_00049_202346_1719552320687,equals` → `dc.identifier.section_page_note` (text) and `dc.identifier.section_footnote` (amendment / commencement notes), HTML stripped | 2026-10-24 |
| The Andhra Pradesh Excise Act, 1968 (Act 17 of 1968) | India Code official PDF — https://indiacode.gov.in/handle/123456789/492857 | PDF `https://indiacode.gov.in/server/api/core/bitstreams/4d106916-d870-42e7-bb42-a6808753b22a/content` (SHA-256 `cf01d73d363750b87699ef90dada562a24687ef0381181e18fbab3fd5675f5d3`, 36 pages); text layer read with pdfplumber, watermark removed, sections cut at headings matching the PDF's own arrangement of sections | 2026-10-24 |
| The Andhra Pradesh Prohibition Act, 1995 (Act 17 of 1995) | India Code official PDF — https://indiacode.gov.in/handle/123456789/492847 | PDF `https://indiacode.gov.in/server/api/core/bitstreams/aeae58af-3ca8-4088-9a58-c77a3dfbf096/content` (SHA-256 `91ff6ba2ca1a40c6f756fb98805ba2f64afd8890050fc8e3488837eaf60040eb`, 15 pages); text layer read with pdfplumber, watermark removed, sections cut at headings matching the PDF's own arrangement of sections | 2026-10-24 |
| The Indian Penal Code, 1860 (45 of 1860) — repealed by the Bharatiya Nyaya Sanhita, 2023 | India Code official PDF — https://indiacode.gov.in/handle/123456789/488475 | PDF `https://indiacode.gov.in/server/api/core/bitstreams/337c7a03-60c6-4953-8dd6-90e65c343629/content` (SHA-256 `fa8878e0208e0942e51bcf7e437efa7b6d25baecb04f4cd83da30df44c977f85`, 119 pages); text layer read with pdfplumber, watermark removed, sections cut at headings matching the PDF's own arrangement of sections | 2026-10-24 |
| Notification S.O. 1055(E) dated 19 October 2001 (small quantity and commercial quantity under s.2(viia) and s.2(xxiiia) NDPS Act) | Central Bureau of Narcotics (Dept. of Revenue) scanned copy — https://www.cbn.gov.in/pdf/qtynotif.pdf | scanned PDF (SHA-256 `5b5aa09826cef4e6ed22dfa3db4a8d7ee454efb646d3179c89e3ba7592358bd4`); the Ganja and Cannabis-resin rows were transcribed from the page images because the OCR layer is unreadable. **Official but not one of the three named sources; confirm against the eGazette copy before pilot.** | 2026-10-24 |

## Verified sections (in `index.json`)

| Index id | Act | Section | Title | Kind | Era | Source page / record |
|---|---|---|---|---|---|---|
| `NDPS_1985:1` | NDPS Act, 1985 | 1 | Short title, extent and commencement. | general | both | record `2e85b65d` |
| `NDPS_1985:2` | NDPS Act, 1985 | 2 | Definitions. | definition | both | record `808747da` |
| `NDPS_1985:8` | NDPS Act, 1985 | 8 | Prohibition of certain operations. | prohibition | both | record `1e3a2ead` |
| `NDPS_1985:20` | NDPS Act, 1985 | 20 | Punishment for contravention in relation to cannabis plant and cannabi | offence | both | record `76794c66` |
| `NDPS_1985:25` | NDPS Act, 1985 | 25 | Punishment for allowing premises, etc., to be used for commission of a | offence | both | record `9c844da0` |
| `NDPS_1985:27` | NDPS Act, 1985 | 27 | Punishment for consumption of any narcotic drug or psychotropic substa | offence | both | record `b99a9b61` |
| `NDPS_1985:28` | NDPS Act, 1985 | 28 | Punishment for attempts to commit offences. | offence | both | record `4fd909de` |
| `NDPS_1985:29` | NDPS Act, 1985 | 29 | Punishment for abetment and criminal conspiracy. | offence | both | record `85d18c1f` |
| `NDPS_1985:31` | NDPS Act, 1985 | 31 | Enhanced punishment for offences after previous conviction. | offence | both | record `4357fe21` |
| `NDPS_1985:37` | NDPS Act, 1985 | 37 | Offences to be cognizable and non-bailable. | procedural | both | record `f14b739f` |
| `NDPS_1985:42` | NDPS Act, 1985 | 42 | Power of entry, search, seizure and arrest without warrant or authoris | procedural | both | record `cf18571e` |
| `NDPS_1985:43` | NDPS Act, 1985 | 43 | Power of seizure and arrest in public place. | procedural | both | record `0ffbaa4b` |
| `NDPS_1985:49` | NDPS Act, 1985 | 49 | Power to stop and search conveyance. | procedural | both | record `d06d9a63` |
| `NDPS_1985:50` | NDPS Act, 1985 | 50 | Conditions under which search of persons shall be conducted. | procedural | both | record `a264cc51` |
| `NDPS_1985:52A` | NDPS Act, 1985 | 52A | Disposal of seized narcotic drugs and psychotropic substances. | procedural | both | record `340c249d` |
| `NDPS_1985:54` | NDPS Act, 1985 | 54 | Presumption from possession of illicit articles. | procedural | both | record `3fb1829f` |
| `NDPS_1985:57` | NDPS Act, 1985 | 57 | Report of arrest and seizure. | procedural | both | record `9a9df53d` |
| `NDPS_1985:60` | NDPS Act, 1985 | 60 | Liability of illicit drugs, substances, plants, articles and conveyanc | confiscation | both | record `3a540783` |
| `BNS_2023:1` | BNS, 2023 | 1 | Short title, commencement and application. | general | new | record `6720ad33` |
| `BNS_2023:3` | BNS, 2023 | 3 | General explanations. | general | new | record `361a0766` |
| `BNS_2023:61` | BNS, 2023 | 61 | Criminal conspiracy. | offence | new | record `50955548` |
| `BNS_2023:275` | BNS, 2023 | 275 | Sale of noxious food or drink. | offence | new | record `79103c84` |
| `BNS_2023:292` | BNS, 2023 | 292 | Punishment for public nuisance in cases not otherwise provided for. | offence | new | record `2dccc187` |
| `BNS_2023:318` | BNS, 2023 | 318 | Cheating. | offence | new | record `38669dab` |
| `BNS_2023:358` | BNS, 2023 | 358 | Repeal and savings. | general | new | record `c20a35b0` |
| `BNSS_2023:1` | BNSS, 2023 | 1 | Short title, extent and commencement. | general | new | record `970333c9` |
| `BNSS_2023:35` | BNSS, 2023 | 35 | When police may arrest without warrant. | procedural | new | record `302fb630` |
| `BNSS_2023:103` | BNSS, 2023 | 103 | Persons in charge of closed place to allow search. | procedural | new | record `dfb2ecc5` |
| `BNSS_2023:105` | BNSS, 2023 | 105 | Recording of search and seizure through audio video electronic means.. | procedural | new | record `0e3f6596` |
| `BNSS_2023:106` | BNSS, 2023 | 106 | Power of police officer to seize certain property. | procedural | new | record `36586394` |
| `BNSS_2023:173` | BNSS, 2023 | 173 | Information in cognizable cases. | procedural | new | record `a0db5735` |
| `BNSS_2023:176` | BNSS, 2023 | 176 | Procedure for investigation. | procedural | new | record `5459ea55` |
| `BNSS_2023:180` | BNSS, 2023 | 180 | Examination of witnesses by police. | procedural | new | record `cce7dd81` |
| `BNSS_2023:183` | BNSS, 2023 | 183 | Recording of confessions and statements. | procedural | new | record `bd12690e` |
| `BNSS_2023:185` | BNSS, 2023 | 185 | Search by police officer. | procedural | new | record `c8961dc7` |
| `BNSS_2023:193` | BNSS, 2023 | 193 | Report of police officer on completion of investigation. | procedural | new | record `ac56afcd` |
| `BNSS_2023:531` | BNSS, 2023 | 531 | Repeal and savings. | general | new | record `08972475` |
| `APEA_1968:1` | A.P. Excise Act, 1968 | 1 | Short title, extent and commencement | general | both | PDF p.4 |
| `APEA_1968:2` | A.P. Excise Act, 1968 | 2 | Definitions | definition | both | PDF p.4-7 |
| `APEA_1968:13` | A.P. Excise Act, 1968 | 13 | Manufacture, etc., of excisable article prohibited except under a lice | prohibition | both | PDF p.9-10 |
| `APEA_1968:14` | A.P. Excise Act, 1968 | 14 | Possession of excisable articles in excess of the quantity prescribed | prohibition | both | PDF p.10 |
| `APEA_1968:15` | A.P. Excise Act, 1968 | 15 | Sale or buying of excisable article without licence prohibited | prohibition | both | PDF p.10 |
| `APEA_1968:34` | A.P. Excise Act, 1968 | 34 | Penalties for illegal import, etc | offence | both | PDF p.16-17 |
| `APEA_1968:35` | A.P. Excise Act, 1968 | 35 | Penalty for rendering denatured spirit fit for human consumption | offence | both | PDF p.17 |
| `APEA_1968:36` | A.P. Excise Act, 1968 | 36 | Penalty for misconduct of licensees, etc | offence | both | PDF p.17-18 |
| `APEA_1968:37` | A.P. Excise Act, 1968 | 37 | Penalty for adulteration, etc. by licensed vendor or manufacturer | offence | both | PDF p.18-19 |
| `APEA_1968:37A` | A.P. Excise Act, 1968 | 37A | Penalty for adulteration resulting in death etc | offence | both | PDF p.19-20 |
| `APEA_1968:39` | A.P. Excise Act, 1968 | 39 | Manufacture, sale or possession by one person on account of another | offence | both | PDF p.20 |
| `APEA_1968:42` | A.P. Excise Act, 1968 | 42 | Presumption as to commission of offence in certain cases | procedural | both | PDF p.21 |
| `APEA_1968:43A` | A.P. Excise Act, 1968 | 43A | Punishment for allowing premises etc., to be used for Commission of an | offence | both | PDF p.21 |
| `APEA_1968:44` | A.P. Excise Act, 1968 | 44 | Enhanced punishment after previous conviction | offence | both | PDF p.21-22 |
| `APEA_1968:45` | A.P. Excise Act, 1968 | 45 | Liability of certain things to confiscation | confiscation | both | PDF p.22 |
| `APEA_1968:46` | A.P. Excise Act, 1968 | 46 | Confiscation by Prohibition and Excise Officers in certain cases | confiscation | both | PDF p.22-23 |
| `APEA_1968:50` | A.P. Excise Act, 1968 | 50 | Penalty for abetment | offence | both | PDF p.25 |
| `APEA_1968:50B` | A.P. Excise Act, 1968 | 50B | Penalty for Criminal Conspiracy | offence | both | PDF p.25-26 |
| `APEA_1968:53` | A.P. Excise Act, 1968 | 53 | Power to arrest without warrant, to seize articles liable for confisca | procedural | both | PDF p.27 |
| `APEA_1968:55` | A.P. Excise Act, 1968 | 55 | Power to search without warrant | procedural | both | PDF p.27-28 |
| `APEA_1968:57` | A.P. Excise Act, 1968 | 57 | Report by investigating officer | procedural | both | PDF p.28 |
| `APEA_1968:60A` | A.P. Excise Act, 1968 | 60A | Non-bailable offences | procedural | both | PDF p.29-30 |
| `APPA_1995:1` | A.P. Prohibition Act, 1995 | 1 | Short title, extent and commencement | general | both | PDF p.3 |
| `APPA_1995:2` | A.P. Prohibition Act, 1995 | 2 | Definitions | definition | both | PDF p.3-4 |
| `APPA_1995:7` | A.P. Prohibition Act, 1995 | 7 | Prohibition of selling, buying and consumption of liquor | prohibition | both | PDF p.5 |
| `APPA_1995:7A` | A.P. Prohibition Act, 1995 | 7A | Prohibition of Production etc., of arrack | prohibition | both | PDF p.5 |
| `APPA_1995:7B` | A.P. Prohibition Act, 1995 | 7B | Prohibition of Boot Legging Activities | prohibition | both | PDF p.5 |
| `APPA_1995:8` | A.P. Prohibition Act, 1995 | 8 | Punishment for buying, selling consumption of liquors | offence | both | PDF p.5-6 |
| `APPA_1995:8A` | A.P. Prohibition Act, 1995 | 8A | Penalty for manufacture or storage of illicitly distilled alcoholic li | offence | both | PDF p.6 |
| `APPA_1995:8B` | A.P. Prohibition Act, 1995 | 8B | Penalty for sale, export, import and transport of alcoholic liquor man | offence | both | PDF p.6-7 |
| `APPA_1995:8C` | A.P. Prohibition Act, 1995 | 8C | Penalty for Conspiracy | offence | both | PDF p.7 |
| `APPA_1995:11A` | A.P. Prohibition Act, 1995 | 11A | Grant of bail | procedural | both | PDF p.7 |
| `APPA_1995:12` | A.P. Prohibition Act, 1995 | 12 | Things liable to confiscation | confiscation | both | PDF p.8 |
| `APPA_1995:13` | A.P. Prohibition Act, 1995 | 13 | Confiscation of things by prohibition and Excise Officers in certain c | confiscation | both | PDF p.8-9 |
| `APPA_1995:21` | A.P. Prohibition Act, 1995 | 21 | Arrest of offenders and seizure of contraband liquor and articles with | procedural | both | PDF p.12 |
| `APPA_1995:25A` | A.P. Prohibition Act, 1995 | 25A | Enhanced punishment after previous conviction | offence | both | PDF p.13 |
| `APPA_1995:29` | A.P. Prohibition Act, 1995 | 29 | Offences to be reported, etc | procedural | both | PDF p.13-14 |
| `IPC_1860:1` | IPC, 1860 | 1 | Title and extent of operation of the Code | general | old | PDF p.14 |
| `IPC_1860:34` | IPC, 1860 | 34 | Acts done by several persons in furtherance of common intention | offence | old | PDF p.19 |
| `IPC_1860:120B` | IPC, 1860 | 120B | Punishment of criminal conspiracy | offence | old | PDF p.35 |
| `IPC_1860:273` | IPC, 1860 | 273 | Sale of noxious food or drink | offence | old | PDF p.67 |
| `IPC_1860:290` | IPC, 1860 | 290 | Punishment for public nuisance in cases not otherwise provided for | offence | old | PDF p.69 |
| `IPC_1860:420` | IPC, 1860 | 420 | Cheating and dishonestly inducing delivery of property | offence | old | PDF p.103 |
| `NDPS_SO1055E_2001:ganja` | NDPS Act, 1985 | S.O. 1055(E) row 55 | Small and commercial quantity — Ganja | quantity_notification | both | PDF p.2 |
| `NDPS_SO1055E_2001:cannabis_resin` | NDPS Act, 1985 | S.O. 1055(E) row 23 | Small and commercial quantity — Cannabis and cannabis resin | quantity_notification | both | PDF p.1 |

## In-force information, exactly as the source states it

* **NDPS Act, 1985** — commencement: 14th November, 1985, vide notification No. S.O. 821(E), dated 14th November, 1985, see Gazette of India, Extraordinary, Part II, sec. 3(ii).; repealed flag on the India Code record: false.
* **BNS, 2023** — commencement: 1st July, 2024, except the provision of sub-section (2) of section 106, vide notification No. S.O. 850(E), dated, 23rd day of February, 2024, see Gazette of India, Extraordinary, Part II, sec. 3(ii).; repealed flag on the India Code record: false.
* **BNSS, 2023** — commencement: 1st July, 2024,[ except the provisions of the entry relation to Section 106(2) in the first Schedule], vide notification No. S.O. 848(E), dated, 23rd day of February, 2024, see Gazette of India, Extraordinary, Part II, sec. 3(ii).; repealed flag on the India Code record: false.
* **A.P. Excise Act, 1968** — commencement: (3) It shall come into force on such date as the Government may, by notification, appoint.; repealed flag on the India Code record: false; item title on source: The Andhra Pradesh Excise Act, 1968.; enactment date on source: 1968-08-29.
* **A.P. Prohibition Act, 1995** — commencement: (3) It shall come into force on such date as the Government may, by notification, appoint.; repealed flag on the India Code record: false; item title on source: The Andhra Pradesh Prohibition Act, 1995.; enactment date on source: 1995-02-20.
* **IPC, 1860** — commencement: not stated on the fetched record; repealed flag on the India Code record: None; item title on source: The Indian Penal Code, 45 of 1860 (Rep., Act 45 of 2023); enactment date on source: 1860.

The IPC→BNS / CrPC→BNSS switch date used by the engine (1 July 2024) is taken from the Section 1 footnotes of the BNS and BNSS records on India Code (notifications S.O. 850(E) and S.O. 848(E) of 23 February 2024), quoted in `index.json` under `BNS_2023:1` and `BNSS_2023:1`.

## Not verified — needs manual check (kept OUT of the index)

* **CrPC, 1973** — sections 41, 100, 102, 154, 157, 161, 164, 165, 173: India Code (new portal) holds only a scanned copy of the Code as enacted in 1974 (OCR text, pre-amendment wording, e.g. no s.41(1)(b) conditions as amended in 2009); the consolidated 'as amended' PDF lived on the old indiacode.nic.in server, which did not respond during the build. Download the consolidated CrPC 1973 PDF (file A1974-02.pdf) from India Code or the Legislative Department once reachable, drop it into data/statutes/raw/, and re-run with --offline after adding it to PDF_ACTS.
* **IPC→BNS / CrPC→BNSS correspondence** — sections (whole table): No section-wise correspondence table was found on India Code / legislative.gov.in / mha.gov.in. The Bureau of Police Research and Development hosts 'COMPARISON SUMMARY BNS to IPC' (https://bprd.nic.in/uploads/pdf/COMPARISON%20SUMMARY%20BNS%20to%20IPC%20.pdf) but the site refused automated fetches. The offence map therefore lists old-era and new-era sections side by side from the verified texts themselves instead of relying on a mapping table; download the BPR&D PDF manually to cross-check.
* **NDPS quantity notification — full table** — sections all rows other than Ganja and Cannabis resin: Only the two cannabis rows were transcribed from the scanned official copy; the rest of the table is not needed for this dataset.
* **A.P. Excise Act / A.P. Prohibition Act — commencement notifications** — sections s.1(3) commencement dates: Both Acts commence 'on such date as the Government may, by notification, appoint'; the A.P. Gazette notifications are not on India Code. The index records what the source states (in force; repealed = false on the India Code record as of the fetch date).

## Offence → section map

`offence_section_map.json` was **drafted from the statute text above; to be validated by the Department's legal cell before pilot.** It only ever points at index ids, so a section that is not verified cannot be suggested.
