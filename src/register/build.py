"""Build the register store end to end (P13 item 1): import -> persons -> legal -> hotspots -> consistency -> audit log.

    python3 -m src.register.build --xlsx "<folder>/TESTDATA.xlsx"           # everything, into data/testdata/ufir_register.db
    python3 -m src.register.build --xlsx ... --db <path> --steps import persons
    UFIR_STORE=testdata streamlit run src/ui/app.py                         # dashboard on the test register
    UFIR_STORE=testdata uvicorn src.api.main:app --port 8000                # API on the test register

Each step prints and stores its duration (store_meta 'build_timings'), which is the time table in the P13 report.
data/ufir.db is never opened.
"""
from __future__ import annotations

import argparse
import json
import resource
import sqlite3
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.register.importer import REGISTER_DB, import_register  # noqa: E402

STEPS = ["import", "jurisdiction", "persons", "legal", "hotspots", "consistency", "audit"]


def step_legal(con) -> dict:
    from src.ingest import jurisdiction as J
    from src.legal.consistency import check_case
    from src.legal.facts import facts_to_json
    from src.legal.store import LEGAL_SCHEMA, save_case_legal
    from src.legal.suggest import LegalEngine, suggest_for_case
    engine = LegalEngine()
    con.executescript(LEGAL_SCHEMA)
    n = ns = nf = 0
    for (cid,) in con.execute("SELECT case_id FROM cases ORDER BY case_id").fetchall():
        cf, res = suggest_for_case(con, cid, engine)
        chk = check_case(cf, res, engine.index)
        save_case_legal(con, cid, res, chk, facts_to_json(cf))
        n += 1; ns += len(res["suggestions"]); nf += len(chk["flags"])
    con.commit()
    return {"cases": n, "suggestions": ns, "consistency_flags": nf}


def run(xlsx: Path | None, db: Path, steps: list[str]) -> dict:
    assert db.resolve() != (ROOT / "data" / "ufir.db").resolve(), "the register never goes into data/ufir.db"
    from src.ingest import jurisdiction as J
    timings, out = {}, {}
    for s in steps:
        t0 = time.perf_counter()
        if s == "import":
            if xlsx is None:
                raise SystemExit("the import step needs --xlsx (or UFIR_TESTDATA_XLSX)")
            out[s] = import_register(xlsx, db)
        else:
            con = sqlite3.connect(db)
            if s == "jurisdiction":
                from src.register.jurisdiction_map import build as build_map
                data = build_map(con)
                J.TESTDATA_JURISDICTIONS.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
                out[s] = {"stations": sum(len(d["circles"]) for d in data["districts"]), "demo_users": len(data["demo_users"])}
            J.set_active(J.TESTDATA_JURISDICTIONS)
            if s == "persons":
                from src.register.persons import build_persons
                out[s] = build_persons(con)
            elif s == "legal":
                out[s] = step_legal(con)
            elif s == "hotspots":
                from src.hotspots.ranking import build_ranked_hotspots
                out[s] = build_ranked_hotspots(con)
            elif s == "consistency":
                from src.register.consistency import build_consistency
                out[s] = build_consistency(con)
            elif s == "audit":
                from src.audit.backfill import backfill
                from src.audit.log import verify_chain
                out[s] = {"backfill": backfill(con), "chain": verify_chain(con)}
            con.commit(); con.close()
        timings[s] = round(time.perf_counter() - t0, 2)
        print(f"[{s}] {timings[s]} s  {json.dumps(out.get(s), default=str)[:400]}", flush=True)
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE IF NOT EXISTS store_meta (key TEXT PRIMARY KEY, value TEXT)")
    prev = con.execute("SELECT value FROM store_meta WHERE key='build_timings'").fetchone()
    allt = {**(json.loads(prev[0]) if prev else {}), **timings}
    con.execute("INSERT OR REPLACE INTO store_meta VALUES ('build_timings', ?)", (json.dumps(allt),))
    con.execute("INSERT OR REPLACE INTO store_meta VALUES ('build_peak_rss_mb', ?)", (str(round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)),))
    con.commit(); con.close()
    J.set_active(None)
    return {"timings": allt, "steps": out, "db": str(db), "bytes": db.stat().st_size}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--xlsx"); ap.add_argument("--db", default=str(REGISTER_DB))
    ap.add_argument("--steps", nargs="*", default=STEPS, choices=STEPS)
    a = ap.parse_args(argv)
    import os
    x = a.xlsx or os.environ.get("UFIR_TESTDATA_XLSX")
    r = run(Path(x) if x else None, Path(a.db), a.steps)
    print(json.dumps({"timings": r["timings"], "bytes": r["bytes"]}, indent=1))


if __name__ == "__main__":
    main()
