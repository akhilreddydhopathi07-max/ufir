"""SQLite structured store: cases, documents, mentions, evidence_spans, facts (data/ufir.db)."""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from ..ingest.loader import Document
from .schema import CaseExtraction

ROOT = Path(__file__).resolve().parents[2]
DB_PATH = ROOT / "data" / "ufir.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS cases (
  case_id TEXT PRIMARY KEY, station TEXT, district TEXT, cr_no TEXT, fir_date TEXT, n_documents INTEGER,
  extracted_at TEXT DEFAULT CURRENT_TIMESTAMP, provider TEXT);
CREATE TABLE IF NOT EXISTS documents (
  doc_id TEXT PRIMARY KEY, case_id TEXT, file TEXT, doc_type TEXT, language TEXT, source TEXT, n_chars INTEGER, text TEXT,
  FOREIGN KEY(case_id) REFERENCES cases(case_id));
CREATE TABLE IF NOT EXISTS facts (
  fact_id TEXT PRIMARY KEY, case_id TEXT, doc_id TEXT, field TEXT, value_json TEXT, normalized_json TEXT,
  confidence REAL, status TEXT, rule TEXT, validator_ok INTEGER,
  FOREIGN KEY(case_id) REFERENCES cases(case_id), FOREIGN KEY(doc_id) REFERENCES documents(doc_id));
CREATE TABLE IF NOT EXISTS evidence_spans (
  fact_id TEXT PRIMARY KEY, doc_id TEXT, start INTEGER, end INTEGER, text TEXT,
  FOREIGN KEY(fact_id) REFERENCES facts(fact_id));
CREATE TABLE IF NOT EXISTS mentions (
  mention_id INTEGER PRIMARY KEY AUTOINCREMENT, fact_id TEXT, doc_id TEXT, field TEXT, raw_text TEXT, start INTEGER, end INTEGER,
  FOREIGN KEY(fact_id) REFERENCES facts(fact_id));
CREATE INDEX IF NOT EXISTS idx_facts_case ON facts(case_id, field);
CREATE INDEX IF NOT EXISTS idx_facts_status ON facts(status);
CREATE INDEX IF NOT EXISTS idx_mentions_doc ON mentions(doc_id);
"""


def connect(path: Path = DB_PATH) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path)
    con.executescript(SCHEMA)
    return con


def save_case(con: sqlite3.Connection, ce: CaseExtraction, docs: list[Document], provider: str = "rules") -> None:
    fir = next((f.normalized.get("iso") for f in ce.facts if f.field == "date" and f.value.get("event_type") == "fir"), None)
    con.execute("DELETE FROM mentions WHERE doc_id IN (SELECT doc_id FROM documents WHERE case_id=?)", (ce.case_id,))
    con.execute("DELETE FROM evidence_spans WHERE fact_id IN (SELECT fact_id FROM facts WHERE case_id=?)", (ce.case_id,))
    con.execute("DELETE FROM facts WHERE case_id=?", (ce.case_id,))
    con.execute("DELETE FROM documents WHERE case_id=?", (ce.case_id,))
    con.execute("INSERT OR REPLACE INTO cases(case_id, station, district, cr_no, fir_date, n_documents, provider) VALUES (?,?,?,?,?,?,?)",
                (ce.case_id, ce.station, ce.district, ce.cr_no, fir, len(docs), provider))
    con.executemany("INSERT INTO documents(doc_id, case_id, file, doc_type, language, source, n_chars, text) VALUES (?,?,?,?,?,?,?,?)",
                    [(d.doc_id, d.case_id, d.file, d.doc_type, d.language, d.source, len(d.text), d.text) for d in docs])
    con.executemany("INSERT INTO facts(fact_id, case_id, doc_id, field, value_json, normalized_json, confidence, status, rule, validator_ok) VALUES (?,?,?,?,?,?,?,?,?,?)",
                    [(f.fact_id, f.case_id, f.evidence.doc_id, f.field, json.dumps(f.value, ensure_ascii=False), json.dumps(f.normalized, ensure_ascii=False),
                      f.confidence, f.status, f.rule, None if f.validator_ok is None else int(f.validator_ok)) for f in ce.facts])
    con.executemany("INSERT INTO evidence_spans(fact_id, doc_id, start, end, text) VALUES (?,?,?,?,?)",
                    [(f.fact_id, f.evidence.doc_id, f.evidence.start, f.evidence.end, f.evidence.text) for f in ce.facts])
    con.executemany("INSERT INTO mentions(fact_id, doc_id, field, raw_text, start, end) VALUES (?,?,?,?,?,?)",
                    [(f.fact_id, f.evidence.doc_id, f.field, f.evidence.text, f.evidence.start, f.evidence.end) for f in ce.facts])


def load_case_facts(con: sqlite3.Connection, case_id: str) -> list[dict]:
    rows = con.execute("""SELECT f.fact_id, f.doc_id, f.field, f.value_json, f.normalized_json, f.confidence, f.status, f.rule,
                                 e.start, e.end, e.text FROM facts f JOIN evidence_spans e ON e.fact_id=f.fact_id
                          WHERE f.case_id=? ORDER BY f.fact_id""", (case_id,)).fetchall()
    return [{"fact_id": r[0], "doc_id": r[1], "field": r[2], "value": json.loads(r[3]), "normalized": json.loads(r[4]), "confidence": r[5],
             "status": r[6], "rule": r[7], "evidence": {"doc_id": r[1], "start": r[8], "end": r[9], "text": r[10]}} for r in rows]


def load_case_meta(con: sqlite3.Connection, case_id: str) -> dict | None:
    r = con.execute("SELECT case_id, station, district, cr_no, fir_date, n_documents, provider FROM cases WHERE case_id=?", (case_id,)).fetchone()
    if not r:
        return None
    docs = con.execute("SELECT doc_id, file, doc_type, language FROM documents WHERE case_id=? ORDER BY file", (case_id,)).fetchall()
    return {"case_id": r[0], "station": r[1], "district": r[2], "cr_no": r[3], "fir_date": r[4], "n_documents": r[5], "provider": r[6],
            "documents": [{"doc_id": d[0], "file": d[1], "doc_type": d[2], "language": d[3]} for d in docs]}
