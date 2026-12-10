"""P24: the presentation store ("demo2"), beside the earlier demo stores, which this module never opens for writing.

    python -m src.register.demo2 build --xlsx "<folder>/TESTDATA.xlsx"    build, check, freeze and reset (about 3 minutes)
    python -m src.register.demo2 reset                                   working copy := frozen copy (before every rehearsal and the demo)
    python -m src.register.demo2 status                                  both copies: cases, audit head, chain, whether the working copy is clean
    python -m src.register.demo2 scan                                    remaining name patterns in the store, counts only

    $env:UFIR_STORE = "demo2"                                            the dashboard and the API then use data/testdata/ufir_demo2.db

What is different from the earlier demo store
  * descriptions are masked at import with the P18b rules and the village list from the register's own columns (src/register/importer.py);
  * the "how this offence type was charged in 2025" line is at section level (store_meta practice_level = section);
  * every P18 to P22 derived table is built beside it (ufir_demo2.insights.db) and the derived outputs' build log is joined to the
    store's main audit trail: one entry per derived output, counts only.
The frozen copy holds no question, decision, form or export entry, so the first logged action of a demo is always the same entry number.
"""
from __future__ import annotations

import datetime as dt
import json
import re
import sqlite3
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.register.demo_store import DEMO_SI_STATION, _copy, _ro, head, pick_demo_case  # noqa: E402

D = ROOT / "data" / "testdata"
BUILD, FROZEN, WORKING, CARD = D / "ufir_demo2_build.db", D / "ufir_demo2_frozen.db", D / "ufir_demo2.db", D / "DEMO2_CARD.md"
STEPS = ["import", "persons", "legal", "hotspots", "consistency", "audit", "meta", "insights", "join", "freeze", "reset"]
BUILD_STEPS = ["persons", "legal", "hotspots", "consistency", "audit"]
BASE = "http://localhost:8501/"
PROTECTED = ("ufir_demo.db", "ufir_demo_frozen.db", "ufir_register.db", "ufir_testdata.db", "ufir.db")


def insights_of(store: Path) -> Path:
    return store.with_name(store.stem + ".insights.db")


def _guard(path: Path) -> None:
    if Path(path).name in PROTECTED:
        raise SystemExit(f"refused: {Path(path).name} is not a demo2 file and is never written here")


def join_build_log(store: Path, derived: Path) -> dict:
    """One audit entry in the store per derived output (counts only), in the order they were built. Run once, on the build copy."""
    _guard(store)
    from src.audit import log as audit
    con = sqlite3.connect(store)
    if con.execute("SELECT count(*) FROM audit_log WHERE object_type = 'derived_output'").fetchone()[0]:
        con.close()
        raise SystemExit("the derived outputs' log is already joined to this store")
    d = sqlite3.connect(f"{derived.resolve().as_uri()}?mode=ro", uri=True)
    rows = d.execute("SELECT seq, ts, output_type, counts_json, hash FROM build_log ORDER BY seq").fetchall()
    d.close()
    first = audit.append_many(con, [{"actor_type": "system", "actor_id": "insights_build", "event_type": "system", "object_type": "derived_output", "object_id": ot,
                                     "action": "build", "before": None, "after": {"counts": json.loads(cj), "build_log_seq": seq, "build_log_hash": h}, "ts": ts}
                                    for seq, ts, ot, cj, h in rows])
    v = audit.verify_chain(con)
    con.close()
    return {"joined": len(rows), "first_seq": first[0] if first else None, "last_seq": first[-1] if first else None, "chain_ok": v["ok"], "head_seq": v["head_seq"]}


def set_meta(store: Path) -> None:
    _guard(store)
    con = sqlite3.connect(store)
    for k, v in {"practice_level": "section", "demo_store": "demo2", "masking": "P18b rules with the register's village list (P24)",
                 "demo2_built_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")}.items():
        con.execute("INSERT OR REPLACE INTO store_meta VALUES (?,?)", (k, v))
    con.commit()
    con.close()


TITLE = (r"(?:sub[\s-]*inspector|inspector|head\s*constable|constable|superintendent|commissioner|tahsildar|sarpanch|mediators?|panchayatdars?|witness(?:es)?|"
         r"v\.?r\.?o\.?|v\.?r\.?a\.?|s\.?h\.?o\.?)")
SCAN = {"sri_smt_mr": re.compile(r"(?i)\b(?:sri|smt|shri|mr|mrs|kum)\b\.?\s+[A-Z]"), "relation_s/o_d/o_w/o": re.compile(r"(?i)\b[swdc]\s?/\s?o\b\.?\s*[A-Z][a-z]"),
        "house_of_then_a_capitalised_word": re.compile(r"(?i:\b(?:house|shop|field|land|shed|hut|premises|residence)\s+of)\s+[A-Z][a-z]{2,}"),
        "initials_then_a_name": re.compile(r"\b(?:[A-Z]\s?\.\s?){1,6}\s?[A-Z][a-z]{2,}"),
        "title_then_a_capitalised_word": re.compile(r"(?i:\b" + TITLE + r"\b)\s*[,:-]?\s*(?!\[)(?:[A-Z]\s?\.\s?)*[A-Z][a-z]{2,}"),
        "ten_digit_number": re.compile(r"(?<!\d)[6-9]\d{9}(?!\d)"), "vehicle_number": re.compile(r"\b[A-Z]{2}[\s-]?\d{1,2}[\s-]?[A-Z]{1,3}[\s-]?\d{4}\b")}
_TRADE = re.compile(r"(?i)^(?:[A-Z]\s?\.\s?)+\s?(?:liquor|liquors|liqour|liquior|arrack|wash|whisky|whiskey|brandy|rum|vodka|gin|wine|beer|bottles?)\b")


def scan(store: Path) -> dict:
    """Cells of the store that still match a name pattern, by column. Counts only: no text leaves this function.
    A title followed by an office or trade word ("Inspector, Prohibition and Excise") is not counted."""
    from src.register.mask import SAFE
    from src.testdata.register import HEAD, TEXT_COLS
    con = _ro(store)
    label = {HEAD[c]: c for c in TEXT_COLS}
    out = {"cells": Counter(), "matches": {c: Counter() for c in ("description", "place", "detected_by")}, "with_a_mask": Counter(), "village_initial": 0}
    for (text,) in con.execute("SELECT text FROM documents WHERE file = 'register_text.txt'"):
        col = None
        for line in text.split("\n"):
            head_, sep, rest = line.partition(": ")
            if sep and head_ in label:
                col, line = label[head_], rest
            if col not in out["matches"]:
                continue
            if col == "place":                                    # the last two parts are the village and the mandal: shown by design, and some
                parts = line.split(",")                           # village names are written with an initial letter - counted on their own line
                out["village_initial"] += bool(SCAN["initials_then_a_name"].search(",".join(parts[-2:])))
                line = ",".join(parts[:-2])
            for k, rx in SCAN.items():
                hits = []
                for m in rx.finditer(line):
                    s = m.group(0)
                    if k == "initials_then_a_name" and _TRADE.match(s):
                        continue
                    if k in ("title_then_a_capitalised_word", "house_of_then_a_capitalised_word") and re.findall(r"[A-Za-z]+", s)[-1].lower() in SAFE:
                        continue
                    hits.append(s)
                out["matches"][col][k] += bool(hits)
            out["with_a_mask"][col] += "masked]" in line
    out["cells"] = con.execute("SELECT count(*) FROM register_cases").fetchone()[0]
    con.close()
    return {"cases": out["cells"], "lines_with_a_mask": dict(out["with_a_mask"]), "lines_still_matching": {c: dict(v) for c, v in out["matches"].items()},
            "place_cells_whose_village_or_mandal_name_is_written_with_an_initial": out["village_initial"]}


def write_card(h: dict, case: dict | None, other: str | None) -> None:
    n, si = h["head_seq"], "si_" + DEMO_SI_STATION.lower()
    L = ["# Demo card for the presentation store (demo2) - NOT committed (names the demo case)", "",
         f"Working store: `{h['path']}` - {h['cases']:,} cases - audit log starts at entry **{n:,}** (chain verified: {h['chain_ok']})", "",
         "Every question, generated form, report and export adds exactly one audit entry. Page views add none.", "",
         "| Logged action | Audit entry |", "|---|---|"] + [f"| {i} | {n + i:,} |" for i in range(1, 8)]
    L += ["", f"* HQ overview: {BASE}?user=hq&page=overview", f"* SI overview: {BASE}?user={si}&page=overview"]
    if case:
        L += [f"* Demo case: **{case['case_id']}** ({case['date']}, {case['litres']:g} litres) - chosen by rule (pick_demo_case in src/register/demo_store.py)",
              f"* Case, sections: {BASE}?user={si}&page=case&case={case['case_id']}&tab=legal", f"* Case, forms: {BASE}?user={si}&page=case&case={case['case_id']}&tab=draft"]
    if other:
        L += [f"* The restricted question, as SI {DEMO_SI_STATION}: `sections suggested for {other}`"]
    CARD.write_text("\n".join(L) + "\n", encoding="utf-8")


def demo_ids(store: Path) -> dict:
    case = pick_demo_case(store)
    con = _ro(store)
    r = con.execute("SELECT case_id FROM register_cases WHERE station_code <> ? AND nature='Illicitly Distilled - Liquor' AND date>='2026-01-01' ORDER BY case_id LIMIT 1",
                    (DEMO_SI_STATION,)).fetchone()
    con.close()
    return {"case": case, "other": r[0] if r else None}


def cmd_reset() -> dict:
    if not FROZEN.exists():
        raise SystemExit("no frozen demo2 store - run: python -m src.register.demo2 build --xlsx <TESTDATA.xlsx>")
    _copy(FROZEN, WORKING)
    if insights_of(FROZEN).exists():
        _copy(insights_of(FROZEN), insights_of(WORKING))
    for ext in ("-journal", "-wal", "-shm"):
        p = Path(str(WORKING) + ext)
        if p.exists():
            p.write_bytes(b"")
    h = head2(WORKING)
    assert h["chain_ok"] and h["officer_and_query_rows"] == 0, h
    ids = demo_ids(WORKING)
    write_card(h, ids["case"], ids["other"])
    print("reset:", json.dumps(h))
    print(f"audit log starts at entry {h['head_seq']:,}; the first logged action in the demo is entry {h['head_seq'] + 1:,}")
    return h


def cmd_status() -> int:
    ok = True
    for p in (FROZEN, WORKING):
        print(json.dumps(head2(p)) if p.exists() else f"{p.relative_to(ROOT)}: missing")
        ok &= p.exists()
    if ok:
        a, b = head2(FROZEN), head2(WORKING)
        ahead = b["head_seq"] - a["head_seq"]
        print(f"working copy is {ahead} audit entries ahead of the frozen copy" + (" - reset before the demo" if ahead else " - clean"))
        print("review lists file:", "present" if insights_of(WORKING).exists() else "MISSING - run: python -m src.register.demo2 reset")
    return 0 if ok else 1


def head2(path: Path) -> dict:
    h = head(path)
    con = _ro(path)
    h["derived_rows"] = con.execute("SELECT count(*) FROM audit_log WHERE object_type = 'derived_output'").fetchone()[0]
    h["officer_and_query_rows"] -= h["derived_rows"] + con.execute("SELECT count(*) FROM audit_log WHERE event_type = 'system' AND object_type <> 'derived_output'").fetchone()[0]
    con.close()
    return h


def cmd_build(xlsx: Path | None, steps: list[str]) -> None:
    from src.register import build as B
    for s in steps:
        if s == "import":
            if not xlsx:
                raise SystemExit("the import step needs --xlsx")
            if BUILD.exists():
                BUILD.unlink()
            B.run(xlsx, BUILD, ["import"])
        elif s in BUILD_STEPS:
            B.run(None, BUILD, [s])                               # the station list is the committed data/jurisdictions_testdata.json; it is not rewritten
        elif s == "meta":
            set_meta(BUILD)
        elif s == "insights":
            from src.insights import build as IB
            print(json.dumps(IB.build(BUILD)["source"]))
        elif s == "join":
            print("join:", json.dumps(join_build_log(BUILD, insights_of(BUILD))))
        elif s == "freeze":
            h = head2(BUILD)
            if h["officer_and_query_rows"]:
                raise SystemExit(f"the build copy already holds {h['officer_and_query_rows']} question / decision entries - build it again")
            _copy(BUILD, FROZEN)
            _copy(insights_of(BUILD), insights_of(FROZEN))
            print("frozen:", json.dumps(head2(FROZEN)))
            print("scan:", json.dumps(scan(FROZEN)))
        elif s == "reset":
            cmd_reset()


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    cmd = a.pop(0) if a else "status"
    if cmd == "build":
        xlsx = Path(a[a.index("--xlsx") + 1]) if "--xlsx" in a else None
        steps = a[a.index("--steps") + 1].split(",") if "--steps" in a else STEPS
        cmd_build(xlsx, steps)
        return 0
    if cmd == "reset":
        cmd_reset()
        return 0
    if cmd == "scan":
        print(json.dumps(scan(WORKING if WORKING.exists() else FROZEN), indent=1))
        return 0
    return cmd_status()


if __name__ == "__main__":
    raise SystemExit(main())
