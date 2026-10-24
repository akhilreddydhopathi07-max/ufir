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
