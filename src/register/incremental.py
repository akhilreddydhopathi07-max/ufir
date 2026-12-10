"""P22 item 8: incremental import of a newer register file.

    python -m src.register.incremental --xlsx "<newer file>.xlsx" --db data/testdata/<store>.db [--dry-run] [--rebuild]

Each row of the newer file is built exactly as the full import builds it (same masking, same facts). A case is
  new        when the store does not hold it;
  changed    when its masked cells or its structured columns differ from what the store holds;
  unchanged  otherwise (left as it is);
  missing    when the store holds it and the newer file does not (reported and kept, never deleted).
Only new and changed cases are written. An import report (counts only) is written beside the store, and one audit entry is added.
Persons, legal suggestions, hotspots, consistency and the review lists are built over all cases, so they must be re-run after an
import that wrote anything: --rebuild does that. A station that the store does not know needs the full build.

It refuses data/ufir.db and any demo store (ufir_demo*.db). Tested on an invented register file only (tests/test_p22.py);
it has not been run on a second Department file, because there is only one.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import sqlite3
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.extract.store import save_case  # noqa: E402
from src.register.importer import build_case, place_words  # noqa: E402
from src.testdata.register import read_rows  # noqa: E402

NOT_COMPARED = ("s_no", "split")            # the row number moves when rows are added; the dev/test split is ours
REBUILD_STEPS = ["persons", "legal", "hotspots", "consistency"]


def refuse(db: Path) -> None:
    p = Path(db).resolve()
    if p == (ROOT / "data" / "ufir.db").resolve():
        raise ValueError("refused: data/ufir.db is the synthetic store and is never written by a register import")
    if p.name.lower().startswith("ufir_demo"):
        raise ValueError(f"refused: {p.name} is a demo store; import into a working store and build a new demo store from it")


def _norm(v):
    if isinstance(v, bool):
        return int(v)
    if isinstance(v, (int, float)):
        return round(float(v), 6)
    return v


def _digest(reg: dict, texts: list[str]) -> str:
    body = json.dumps([[k, _norm(v)] for k, v in reg.items() if k not in NOT_COMPARED] + sorted(texts), ensure_ascii=False, sort_keys=False)
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


def stored(con: sqlite3.Connection) -> dict:
    """case_id -> (digest of what the store holds, station code, {column: value})."""
    cols = [r[1] for r in con.execute("PRAGMA table_info(register_cases)")]
    texts = defaultdict(list)
    for cid, text in con.execute("SELECT case_id, text FROM documents WHERE source = 'register'"):
        texts[cid].append(text)
    out = {}
    for row in con.execute("SELECT * FROM register_cases"):
        reg = dict(zip(cols, row))
        out[reg["case_id"]] = (_digest(reg, texts.get(reg["case_id"], [])), reg["station_code"], reg)
    return out


def plan(xlsx: Path, db: Path) -> dict:
    """Read both sides and classify every case. Writes nothing."""
    rows, meta = read_rows(Path(xlsx))
    con = sqlite3.connect(f"{Path(db).resolve().as_uri()}?mode=ro", uri=True)
    try:
        have = stored(con)
    finally:
        con.close()
    out = {"new": [], "changed": [], "unchanged": [], "missing": [], "built": {}, "columns": Counter(), "sheet": meta["sheet"]}
    seen = set()
    places = place_words(rows)                               # the same village list the full import uses
    for r in rows:
        ce, docs, reg, _ = build_case(r, places)
        seen.add(r.case_id)
        h = _digest(reg, [d.text for d in docs])
        if r.case_id not in have:
            out["new"].append(r.case_id)
        elif have[r.case_id][0] != h:
            out["changed"].append(r.case_id)
            old = have[r.case_id][2]
            diff = [k for k, v in reg.items() if k not in NOT_COMPARED and _norm(v) != _norm(old.get(k))]
            out["columns"].update(diff or ["masked text only"])
        else:
            out["unchanged"].append(r.case_id)
            continue
        out["built"][r.case_id] = (ce, docs, reg)
    out["missing"] = sorted(set(have) - seen)
    out["known_stations"] = sorted({v[1] for v in have.values()})
    out["new_stations"] = sorted({reg["station_code"] for _, _, reg in out["built"].values()} - set(out["known_stations"]))
    return out


def _by_station(p: dict) -> dict:
    code = lambda cid: cid.rsplit("_", 2)[0]                                   # noqa: E731
    out = defaultdict(lambda: {"new": 0, "changed": 0, "unchanged": 0, "missing": 0})
    for k in ("new", "changed", "unchanged", "missing"):
        for cid in p[k]:
            out[code(cid)][k] += 1
    return dict(sorted(out.items()))


def report(p: dict, xlsx: Path, db: Path, applied: bool, rebuilt: list[str]) -> dict:
    """Counts only: no case number, no name, no text."""
    wrote = len(p["new"]) + len(p["changed"])
    return {"what": "incremental register import", "at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "file": Path(xlsx).name, "store": Path(db).name,
            "applied": applied, "cases": {k: len(p[k]) for k in ("new", "changed", "unchanged", "missing")}, "by_station": _by_station(p),
            "changed_columns": dict(sorted(p["columns"].items())), "new_stations": p["new_stations"], "rebuilt": rebuilt,
            "to_do": ([] if not wrote or not applied else [s for s in REBUILD_STEPS + ["insights"] if s not in rebuilt]),
            "note": "Missing cases are kept in the store. Counts only; no content."}


def apply(xlsx: Path, db: Path, dry_run: bool = False, rebuild: bool = False, report_path: Path | None = None) -> dict:
    refuse(db)
    p = plan(xlsx, db)
    if p["new_stations"] and not dry_run:
        raise ValueError(f"the newer file has {len(p['new_stations'])} station(s) the store does not know; run the full build (python -m src.register.build)")
    rebuilt = []
    if not dry_run and p["built"]:
        con = sqlite3.connect(db)
        for cid, (ce, docs, reg) in p["built"].items():
            save_case(con, ce, docs, provider="register")
            con.execute("UPDATE cases SET station=?, district=?, cr_no=?, fir_date=? WHERE case_id=?", (reg["station"], reg["district"], reg["cr_no"], reg["date"], cid))
            con.execute("INSERT OR REPLACE INTO register_cases VALUES (" + ",".join("?" * len(reg)) + ")", list(reg.values()))
        n = con.execute("SELECT count(*) FROM register_cases").fetchone()[0]
        con.execute("INSERT OR REPLACE INTO store_meta VALUES ('cases', ?)", (str(n),))
        from src.audit import log as audit
        audit.append(con, {"actor_type": "system", "actor_id": "incremental_import", "event_type": "system", "object_type": "register_import",
                           "object_id": dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%S"), "action": "import",
                           "scope_stations": sorted({reg["station_code"] for _, _, reg in p["built"].values()}),
                           "before": None, "after": {k: len(p[k]) for k in ("new", "changed", "unchanged", "missing")}}, commit=False)
        con.commit()
        con.close()
        if rebuild:
            from src.register import build as B
            B.run(None, Path(db), REBUILD_STEPS)
            from src.insights import build as IB
            IB.build(Path(db))
            rebuilt = REBUILD_STEPS + ["insights"]
    rep = report(p, xlsx, db, applied=not dry_run, rebuilt=rebuilt)
    path = Path(report_path) if report_path else Path(db).with_name(f"{Path(db).stem}.import_{dt.datetime.now().strftime('%Y%m%d_%H%M%S')}.json")
    path.write_text(json.dumps(rep, indent=1), encoding="utf-8")
    rep["report_path"] = str(path)
    return rep


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--xlsx", required=True)
    ap.add_argument("--db", required=True)
    ap.add_argument("--dry-run", action="store_true", help="classify and write the report; change nothing in the store")
    ap.add_argument("--rebuild", action="store_true", help="after writing, re-run persons, legal, hotspots, consistency and the review lists")
    ap.add_argument("--report")
    a = ap.parse_args(argv)
    try:
        rep = apply(Path(a.xlsx), Path(a.db), a.dry_run, a.rebuild, Path(a.report) if a.report else None)
    except ValueError as e:
        print(str(e))
        return 2
    print(json.dumps({k: rep[k] for k in ("applied", "cases", "changed_columns", "to_do", "report_path")}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
