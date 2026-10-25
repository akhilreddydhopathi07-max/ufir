"""Backfill the audit log with every AI output already in data/ufir.db (idempotent: an output already logged with the same
content is not logged again; a changed output is logged as a new row, so history is kept).

    python3 -m src.audit.backfill
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.audit.log import append_many, ensure, verify_chain  # noqa: E402
from src.extract.store import DB_PATH  # noqa: E402
from src.ingest.jurisdiction import station_code_from_case_id  # noqa: E402


def _sha(path: Path) -> str:
    return hashlib.sha1(path.read_bytes()).hexdigest()[:8] if path.exists() else "na"


def _content_key(after) -> str:
    return hashlib.sha1(json.dumps(after, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()


def collect(con: sqlite3.Connection) -> list[dict]:
    st = station_code_from_case_id
    v_ext = "rules-extractor@" + _sha(ROOT / "src" / "extract" / "rules.py")
    v_res = "resolver@" + hashlib.sha1((_sha(ROOT / "src" / "resolve" / "resolver.py") + _sha(ROOT / "src" / "resolve" / "triage.py")).encode()).hexdigest()[:8]
    v_graph = "graph@" + _sha(ROOT / "src" / "graph" / "build.py")
    v_legal = "legal-rules@" + _sha(ROOT / "data" / "statutes" / "offence_section_map.json") + "+index@" + _sha(ROOT / "data" / "statutes" / "index.json")
    out = []
    # ---- facts (auto-accepted, and those queued for review)
    q = """SELECT f.fact_id, f.case_id, f.doc_id, f.field, f.value_json, f.normalized_json, f.confidence, f.status, f.rule, e.start, e.end, e.text
           FROM facts f JOIN evidence_spans e ON e.fact_id=f.fact_id ORDER BY f.case_id, f.fact_id"""
    for fid, cid, did, field, vj, nj, conf, status, rule, s, e, txt in con.execute(q):
        out.append({"actor_type": "ai", "actor_id": "extractor", "event_type": "ai_output", "object_type": "fact", "object_id": fid, "case_id": cid,
                    "scope_stations": [st(cid)], "action": "auto_accepted" if status == "auto_accepted" else "queued_for_review",
                    "after": {"field": field, "value": json.loads(vj), "normalized": json.loads(nj), "confidence": conf, "status": status, "rule": rule,
                              "evidence": {"doc_id": did, "start": s, "end": e, "text": txt}}, "model_version": v_ext})
    # ---- identity merges (resolved persons built from more than one mention)
    mem = defaultdict(list)
    for fid, pid, cid, role in con.execute("SELECT fact_id, person_id, case_id, role FROM mention_links ORDER BY fact_id"):
        mem[pid].append((fid, cid, role))
    names = dict(con.execute("SELECT person_id, canonical_name FROM resolved_persons"))
    for pid, ms in sorted(mem.items()):
        if len(ms) < 2:
            continue
        cases = sorted({c for _, c, _ in ms})
        out.append({"actor_type": "ai", "actor_id": "resolver", "event_type": "ai_output", "object_type": "identity_merge", "object_id": pid,
                    "scope_stations": [st(c) for c in cases], "action": "auto_merged",
                    "after": {"person_id": pid, "canonical_name": names.get(pid), "mention_fact_ids": [f for f, _, _ in ms], "cases": cases},
                    "model_version": v_res})
    for cid_, n, persons, reasons, status in con.execute("SELECT card_id, n_persons, persons_json, reasons_json, status FROM identity_review_cards ORDER BY card_id"):
        ps = json.loads(persons)
        cases = sorted({c for p in ps for _, c, _ in mem.get(p, [])})
        out.append({"actor_type": "ai", "actor_id": "resolver", "event_type": "ai_output", "object_type": "identity_review_card", "object_id": cid_,
                    "scope_stations": [st(c) for c in cases], "action": "queued_for_review",
                    "after": {"persons": ps, "reasons": json.loads(reasons)}, "model_version": v_res})
    for nid, size, members in con.execute("SELECT network_id, size, members_json FROM networks ORDER BY network_id"):
        ms = [m.replace("person:", "") for m in json.loads(members)]
        cases = sorted({c for p in ms for _, c, _ in mem.get(p, [])})
        out.append({"actor_type": "ai", "actor_id": "graph", "event_type": "ai_output", "object_type": "network", "object_id": nid,
                    "scope_stations": [st(c) for c in cases], "action": "detected", "after": {"size": size, "members": ms}, "model_version": v_graph})
    # ---- legal suggestions and consistency flags
    for sid, cid, card in con.execute("SELECT suggestion_id, case_id, card_json FROM legal_suggestions ORDER BY suggestion_id"):
        c = json.loads(card)
        out.append({"actor_type": "ai", "actor_id": "legal_engine", "event_type": "ai_output", "object_type": "legal_suggestion", "object_id": sid,
                    "case_id": cid, "scope_stations": [st(cid)], "action": "suggested",
                    "after": {"citation": c["citation"], "tier": c["tier"], "index_id": c["index_id"], "sha256_text": c["sha256_text"],
                              "confidence": c["confidence"], "triggering_facts": [t["fact_id"] for t in c["triggering_facts"]]},
                    "model_version": v_legal})
    for fid, cid, ftype, fj in con.execute("SELECT flag_id, case_id, flag_type, flag_json FROM consistency_flags ORDER BY flag_id"):
        f = json.loads(fj)
        out.append({"actor_type": "ai", "actor_id": "legal_consistency", "event_type": "ai_output", "object_type": "consistency_flag", "object_id": fid,
                    "case_id": cid, "scope_stations": [st(cid)], "action": "flagged_for_review",
                    "after": {"type": ftype, "act": f["act"], "section": f["section"], "text_en": f["text_en"]}, "model_version": v_legal})
    # ---- risk scores
    try:
        risk = con.execute("SELECT score_id, person_id, cutoff, purpose, model_version, score, band, district, top_pct, factors_json FROM risk_scores ORDER BY score_id").fetchall()
    except sqlite3.OperationalError:
        risk = []
    for sid, pid, cutoff, purpose, mv, score, band, district, top_pct, facs in risk:
        cases = sorted({c for _, c, _ in mem.get(pid, [])})
        out.append({"actor_type": "ai", "actor_id": "risk_model", "event_type": "ai_output", "object_type": "risk_score",
                    "object_id": f"{pid}@{cutoff}:{purpose}", "scope_stations": [st(c) for c in cases], "action": "scored",
                    "after": {"person_id": pid, "cutoff": cutoff, "purpose": purpose, "score": score, "band": band, "district": district,
                              "top_pct": top_pct, "factors": [f["text_en"] for f in json.loads(facs)]}, "model_version": mv})
    return out


def backfill(con: sqlite3.Connection) -> dict:
    ensure(con)
    seen = set()
    for ot, oid, after in con.execute("SELECT object_type, object_id, after_json FROM audit_log WHERE event_type='ai_output'"):
        seen.add((ot, oid, _content_key(json.loads(after) if after else None)))
    new = [e for e in collect(con) if (e["object_type"], e["object_id"], _content_key(json.loads(json.dumps(e.get("after"), default=str)))) not in seen]
    append_many(con, new)
    counts = defaultdict(int)
    for e in new:
        counts[e["object_type"]] += 1
    return {"appended": len(new), "by_type": dict(counts)}


def main():
    con = sqlite3.connect(DB_PATH)
    r = backfill(con)
    print("audit backfill:", json.dumps(r))
    print("chain:", json.dumps(verify_chain(con)))


if __name__ == "__main__":
    main()
