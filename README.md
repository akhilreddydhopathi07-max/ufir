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
