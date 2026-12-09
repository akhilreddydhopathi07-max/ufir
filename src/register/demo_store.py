"""Frozen demo store for the presentation (P14 item d).

    python3 -m src.register.demo_store freeze    # once: clean copy of data/testdata/ufir_register.db -> ufir_demo_frozen.db
    python3 -m src.register.demo_store reset     # before every rehearsal and before the demo: frozen -> ufir_demo.db
    python3 -m src.register.demo_store status    # where the working copy stands now
    python3 -m src.register.demo_store image     # proposal/assets/testdata_ranked_hotspots_top20.png (offline fallback, aggregates only)

    UFIR_STORE=demo streamlit run src/ui/app.py  # the demo always runs on the working copy   (PowerShell: $env:UFIR_STORE = "demo")

The frozen copy never changes, so the audit log always starts at the same entry: the first thing logged in a demo gets the
next number, the second the one after, and the demo script's numbers match every time. `reset` also writes
data/testdata/DEMO_CARD.md (not committed: it names the demo case) with the case, the deep links and the expected entry numbers.
Stop the dashboard before `reset` (the working copy is replaced).
"""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
D = ROOT / "data" / "testdata"
SOURCE, FROZEN, WORKING, CARD = D / "ufir_register.db", D / "ufir_demo_frozen.db", D / "ufir_demo.db", D / "DEMO_CARD.md"
# The SI segment: one station with illicit-liquor cases, hotspots wholly inside it and repeat accused (see proposal/demo-script-testdata.md)
DEMO_SI_STATION = "KRK"
BASE = "http://localhost:8501/"


def _copy(src: Path, dst: Path) -> None:
    """Plain chunked copy with a size and checksum check (shutil's fast path cut a 424 MB copy short on a mounted folder)."""
    import hashlib
    import os
    a = hashlib.sha256()
    with open(src, "rb") as f, open(dst, "wb") as g:
        while True:
            b = f.read(8 << 20)
            if not b:
                break
            a.update(b); g.write(b)
        g.flush(); os.fsync(g.fileno())
    c = hashlib.sha256()
    with open(dst, "rb") as f:
        for b in iter(lambda: f.read(8 << 20), b""):
            c.update(b)
    if src.stat().st_size != dst.stat().st_size or a.digest() != c.digest():
        raise SystemExit(f"copy of {src.name} to {dst.name} is incomplete - run the command again")


def _ro(path: Path) -> sqlite3.Connection:
    return sqlite3.connect(f"file:{path}?mode=ro&immutable=1", uri=True)


def head(path: Path) -> dict:
    con = _ro(path)
    try:
        from src.audit.log import verify_chain
        v = verify_chain(con)
        q = con.execute("SELECT COUNT(*) FROM audit_log WHERE event_type <> 'ai_output'").fetchone()[0]
        return {"path": str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path), "mb": round(path.stat().st_size / 1e6, 1), "audit_rows": v["rows_checked"], "chain_ok": v["ok"],
                "head_seq": v["head_seq"], "head_hash": v["head_hash"], "officer_and_query_rows": q,
                "cases": con.execute("SELECT COUNT(*) FROM cases").fetchone()[0]}
    finally:
        con.close()


def pick_demo_case(path: Path, station: str = DEMO_SI_STATION) -> dict | None:
    """The legal-segment case, chosen by rule (never by hand) so it is representative, not flattering:
    the commonest offence type (Illicitly Distilled Liquor) charged the commonest way (PA 7B r/w 8B), in 2026, one named and
    arrested accused who is not a placeholder id and appears in other cases of the same station, a seizure equal to the
    median for the offence type, inside the station's highest-ranked hotspot, with nothing masked in the row.
    Ties: the accused with most cases, then the latest date."""
    con = _ro(path)
    med = sorted(r[0] for r in con.execute("SELECT litres FROM register_cases WHERE nature='Illicitly Distilled - Liquor'"))
    med = med[len(med) // 2]
    rank_of = {}
    for rank, ids, st in con.execute("SELECT rank, case_ids_json, stations_json FROM hotspot_clusters ORDER BY rank"):
        if json.loads(st) == [station]:
            for c in json.loads(ids):
                rank_of.setdefault(c, rank)
    best = None
    for cid, date, litres in con.execute(
            "SELECT case_id, date, litres FROM register_cases WHERE station_code=? AND nature='Illicitly Distilled - Liquor' AND charge_pattern='PA 7B r/w 8B' "
            "AND date>='2026-01-01' AND n_accused_named=1 AND n_arrested=1 AND has_placeholder_id=0 AND vehicles=0 AND litres=?", (station, med)):
        if cid not in rank_of:
            continue
        text = con.execute("SELECT text FROM documents WHERE case_id=? AND file='register_text.txt'", (cid,)).fetchone()[0]
        if "masked]" in text:
            continue
        pid = con.execute("SELECT person_id FROM mention_links WHERE case_id=?", (cid,)).fetchone()[0]
        n = con.execute("SELECT n_cases FROM resolved_persons WHERE person_id=?", (pid,)).fetchone()[0]
        if n < 2:
            continue
        key = (rank_of[cid], -n, -int(date.replace("-", "")))
        if best is None or key < best[0]:
            best = (key, {"case_id": cid, "date": date, "litres": litres, "person_id": pid, "accused_cases": n, "hotspot_rank_all_stations": rank_of[cid],
                          "median_litres_for_offence_type": med})
    con.close()
    return best[1] if best else None


def write_card(h: dict, case: dict | None, other: str | None = None):
    n = h["head_seq"]
    si = "si_" + DEMO_SI_STATION.lower()
    L = ["# Demo card — NOT committed (names the demo case)", "",
         f"Working store: `{h['path']}` · {h['cases']:,} cases · audit log starts at entry **{n:,}** (chain verified: {h['chain_ok']})", "",
         "Every question asked and every decision recorded adds exactly one audit entry:", "",
         "| Action in the demo | Audit entry |", "|---|---|"]
    L += [f"| {i}{'st' if i == 1 else 'nd' if i == 2 else 'rd' if i == 3 else 'th'} logged action | {n + i:,} |" for i in range(1, 7)]
    L += ["", "## Deep links (dashboard on port 8501)", "",
          f"* HQ overview: {BASE}?user=hq&page=overview", f"* HQ ranked hotspots: {BASE}?user=hq&page=hotspots",
          f"* SI overview: {BASE}?user={si}&page=overview", f"* SI Ask u-FIR: {BASE}?user={si}&page=ask",
          f"* Audit log (SI): {BASE}?user={si}&page=audit", f"* Telugu: add `&lang=te` to any link"]
    if case:
        L += ["", "## Legal-segment case", "",
              f"* Case: **{case['case_id']}** ({case['date']}, {case['litres']:g} litres, the median for the offence type)",
              f"* Why this one: chosen by rule — commonest offence type, charged the commonest way, median seizure, accused in {case['accused_cases']} cases of the station, "
              f"inside hotspot ranked {case['hotspot_rank_all_stations']} across the 14 stations in the test data. See `pick_demo_case` in src/register/demo_store.py.",
              f"* Case, legal tab: {BASE}?user={si}&page=case&case={case['case_id']}&tab=legal",
              f"* The accused's other cases: {BASE}?user={si}&page=person&person={case['person_id']}",
              f"* Ask: `sections suggested for {case['case_id']}`",
              f"* Blocked for another SI (not logged): {BASE}?user=si_elr&page=case&case={case['case_id']}"]
    if other:
        L += ["", "## The \"restricted\" question (segment 3, third logged action)", "",
              f"* As SI {DEMO_SI_STATION}, ask: `sections suggested for {other}` — a case of another station; the answer is only the restricted box."]
    CARD.write_text("\n".join(L) + "\n", encoding="utf-8")


def cmd_freeze():
    if not SOURCE.exists():
        raise SystemExit(f"{SOURCE.relative_to(ROOT)} not found - build it first: python3 -m src.register.build --xlsx <TESTDATA.xlsx>")
    h = head(SOURCE)
    if h["officer_and_query_rows"]:
        raise SystemExit(f"the source store already holds {h['officer_and_query_rows']} question / decision entries - rebuild it so the frozen copy starts clean")
    _copy(SOURCE, FROZEN)
    print("frozen:", json.dumps(head(FROZEN)))
    cmd_reset()


def cmd_reset():
    if not FROZEN.exists():
        raise SystemExit("no frozen store - run: python3 -m src.register.demo_store freeze")
    _copy(FROZEN, WORKING)
    for ext in ("-journal", "-wal", "-shm"):               # a leftover journal of an earlier session must not be replayed onto the fresh copy
        p = Path(str(WORKING) + ext)
        if p.exists():
            p.write_bytes(b"")
    h = head(WORKING)
    assert h["chain_ok"] and h["officer_and_query_rows"] == 0, h
    case = pick_demo_case(WORKING)
    con = _ro(WORKING)
    r = con.execute("SELECT case_id FROM register_cases WHERE station_code <> ? AND nature='Illicitly Distilled - Liquor' AND date>='2026-01-01' ORDER BY case_id LIMIT 1",
                    (DEMO_SI_STATION,)).fetchone()
    con.close()
    write_card(h, case, r[0] if r else None)
    print("reset:", json.dumps(h))
    print(f"audit log starts at entry {h['head_seq']:,}; the first logged action in the demo is entry {h['head_seq'] + 1:,}")
    print(f"demo card: {CARD.relative_to(ROOT)}")


def cmd_status():
    for p in (FROZEN, WORKING):
        print(json.dumps(head(p)) if p.exists() else f"{p.relative_to(ROOT)}: missing")
    if FROZEN.exists() and WORKING.exists():
        a, b = head(FROZEN), head(WORKING)
        print(f"working copy is {b['head_seq'] - a['head_seq']} audit entries ahead of the frozen copy" + (" - reset before the demo" if b["head_seq"] != a["head_seq"] else " - clean"))


def cmd_image():
    """Reads the store read-only (no service layer), so it also works where the folder does not allow SQLite to write."""
    from src.hotspots.ranking import load_ranked
    from src.ingest.jurisdiction import TESTDATA_JURISDICTIONS, load_jurisdictions
    from src.ui.register_pages import offline_figure
    con = _ro(FROZEN if FROZEN.exists() else SOURCE)
    cl = load_ranked(con)
    con.close()
    stations = [{"station": v["station"], "lat": v["lat"], "lon": v["lon"]} for v in load_jurisdictions(TESTDATA_JURISDICTIONS)["by_code"].values()]
    fig = offline_figure(cl[:20], stations, f"Top 20 of {len(cl)} ranked hotspots, as of {cl[0]['as_of']} — Department test data (aggregates only)")
    out = ROOT / "proposal" / "assets" / "testdata_ranked_hotspots_top20.png"
    fig.savefig(out, dpi=150)
    print(f"wrote {out.relative_to(ROOT)}")


if __name__ == "__main__":
    cmds = {"freeze": cmd_freeze, "reset": cmd_reset, "status": cmd_status, "image": cmd_image}
    if len(sys.argv) != 2 or sys.argv[1] not in cmds:
        raise SystemExit("usage: python3 -m src.register.demo_store " + " | ".join(cmds))
    cmds[sys.argv[1]]()
