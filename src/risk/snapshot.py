"""As-of-cutoff snapshots of the structured store.

A risk feature at cutoff date C may only use what the Department's system would have held on the morning of C:
cases whose FIR date is before C, and of those only documents dated before C (a case diary or charge sheet written after
C does not exist yet). Identity resolution, triage merges and the network graph are then RE-RUN on that snapshot with the
same P6 pipeline (src/resolve/run.resolve_pipeline): a later case can bridge two spellings or connect two groups, and that
must not leak backwards into an earlier score.

The document date is the document's own extracted date fact (FIR date for an FIR, diary date for a diary, charge-sheet
date for a charge sheet). A document without one is excluded (conservative).
"""
from __future__ import annotations

import datetime as dt
import json
import sqlite3
from dataclasses import dataclass
from pathlib import Path

from ..extract.store import DB_PATH, SCHEMA

DOC_EVENT = {"fir": "fir", "case_diary": "case_diary", "chargesheet": "chargesheet"}


def document_dates(con: sqlite3.Connection) -> dict[str, str]:
    """doc_id -> ISO date of the document itself (best date fact whose event type matches the document type)."""
    types = dict(con.execute("SELECT doc_id, doc_type FROM documents"))
    best: dict[str, tuple] = {}
    for doc_id, vj, nj, status, conf in con.execute("SELECT doc_id, value_json, normalized_json, status, confidence FROM facts WHERE field='date'"):
        ev = json.loads(vj).get("event_type")
        iso = json.loads(nj).get("iso")
        if not iso or ev != DOC_EVENT.get(types.get(doc_id)):
            continue
        key = (status == "auto_accepted", conf)
        if doc_id not in best or key > best[doc_id][0]:
            best[doc_id] = (key, iso)
    return {d: v[1] for d, v in best.items()}


@dataclass
class Snapshot:
    cutoff: str
    con: sqlite3.Connection        # in-memory store holding only what existed before the cutoff
    n_cases: int
    n_documents: int
    state: dict | None = None      # resolve_pipeline() output


def make_snapshot(cutoff: str | dt.date, db_path: Path = DB_PATH, run_pipeline: bool = True) -> Snapshot:
    cutoff = cutoff.isoformat() if isinstance(cutoff, dt.date) else cutoff
    src = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    ddates = document_dates(src)
    mem = sqlite3.connect(":memory:")
    mem.executescript(SCHEMA)
    cases = src.execute("SELECT case_id, station, district, cr_no, fir_date, n_documents, extracted_at, provider FROM cases WHERE fir_date < ?", (cutoff,)).fetchall()
    keep_cases = {r[0] for r in cases}
    docs = [r for r in src.execute("SELECT doc_id, case_id, file, doc_type, language, source, n_chars, text FROM documents")
            if r[1] in keep_cases and ddates.get(r[0]) is not None and ddates[r[0]] < cutoff]
    keep_docs = {r[0] for r in docs}
    mem.executemany("INSERT INTO cases(case_id, station, district, cr_no, fir_date, n_documents, extracted_at, provider) VALUES (?,?,?,?,?,?,?,?)", cases)
    mem.executemany("INSERT INTO documents VALUES (?,?,?,?,?,?,?,?)", docs)
    facts = [r for r in src.execute("SELECT fact_id, case_id, doc_id, field, value_json, normalized_json, confidence, status, rule, validator_ok FROM facts")
             if r[2] in keep_docs]
    mem.executemany("INSERT INTO facts VALUES (?,?,?,?,?,?,?,?,?,?)", facts)
    keep_facts = {r[0] for r in facts}
    mem.executemany("INSERT INTO evidence_spans VALUES (?,?,?,?,?)",
                    [r for r in src.execute("SELECT fact_id, doc_id, start, end, text FROM evidence_spans") if r[0] in keep_facts])
    mem.commit()
    src.close()
    snap = Snapshot(cutoff, mem, len(cases), len(docs))
    if run_pipeline:
        from ..resolve.run import resolve_pipeline
        snap.state = resolve_pipeline(mem)
    return snap
