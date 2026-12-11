"""UI v3 stage 4 (forms, reports, Ask u-FIR) against v2. Counts only: no case number, name or place is printed.

    $env:UFIR_STORE = "demo2"; python tools/ui_v3_compare4.py              read-only: scorecards, monthly previews, digest, destruction previews
    $env:UFIR_STORE = "<a COPY of a store>"; python tools/ui_v3_compare4.py --ask
                                                                            the three demo questions, v3 (POST /ask) against v2 (the assistant);
                                                                            each question is logged in the COPY - never run this on a real store

v3 is what the API returns to the page; v2 is what src/ui/v2 reads from the service for the same user and choice."""
from __future__ import annotations

import os
import re
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main() -> int:
    import json
    from fastapi.encoders import jsonable_encoder
    J = lambda x: json.loads(json.dumps(jsonable_encoder(x)))          # noqa: E731  (what the page receives: JSON, so integer keys become text)
    from fastapi.testclient import TestClient
    from src import service as S
    from src.api.main import app
    if not S.is_register():
        print("this comparison needs a test-data store")
        return 2
    db = Path(S.store_info()["path"])
    quick = lambda: (db.stat().st_size, db.stat().st_mtime_ns)          # noqa: E731
    head = lambda: sqlite3.connect(f"file:{db}?mode=ro", uri=True).execute("SELECT MAX(seq) FROM audit_log").fetchone()[0]   # noqa: E731
    c = TestClient(app)
    ds = next(k for k, v in S.DEMO_USERS.items() if v[0] == "DS")
    si = "si_krk" if "si_krk" in S.DEMO_USERS else next(k for k, v in S.DEMO_USERS.items() if v[0] == "SI")
    H = lambda uid: {"X-Role": S.DEMO_USERS[uid][0], "X-User": uid, **({"X-Jurisdiction": S.DEMO_USERS[uid][1]} if S.DEMO_USERS[uid][1] else {})}   # noqa: E731
    bad = 0

    def row(who, what, a, b):
        nonlocal bad
        ok = a == b
        bad += not ok
        print(f"{who:<18}{what:<64}{str(a):>14}{str(b):>14}  {'MATCH' if ok else 'DIFFERENT'}")

    def leaves(x) -> int:
        return sum(leaves(v) for v in x.values()) if isinstance(x, dict) else sum(leaves(v) for v in x) if isinstance(x, list) else 1

    if "--ask" in sys.argv:
        if "frozen" in db.name or db.parent == ROOT / "data" / "testdata":
            print("refused: --ask logs every question; run it only on a copy of a store outside data/testdata")
            return 2
        from src.chat import assistant as A
        card = (ROOT / "data" / "testdata" / "DEMO2_CARD.md").read_text(encoding="utf-8")
        restricted = next(m.group(0).strip("`") for m in re.finditer(r"`?sections suggested for [A-Z]{2,4}_\d{4}_\d+`?", card))
        u = S.demo_user(si)
        print(f"store: a copy ({db.name}) | user {si} | audit head before {head():,}")
        for label, q in (("counts by offence type in 2026", "how many cases by offence type in 2026"), ("section 8 of the Prohibition Act", "what does section 8 of the Prohibition Act say"),
                         ("the restricted question on the demo card", restricted)):
            a = c.post("/ask", json={"question": q, "lang": "en"}, headers=H(si)).json()
            b = J(A.answer(u, q, "en"))
            strip = lambda x: {k: v for k, v in x.items() if k != "audit_seq"}          # noqa: E731
            row(si, f"{label}: same answer (all but the entry number)", strip(a) == strip(b), True)
            row(si, f"{label}: one entry each", (a.get("audit_seq") is not None, b.get("audit_seq") == (a.get("audit_seq") or 0) + 1), (True, True))
            if label.startswith("counts"):
                k = {x["key"]: x["cases"] for x in a["items"]}
                row(si, "  Illicitly Distilled - Liquor / Fermented Jaggery Wash", (k.get("Illicitly Distilled - Liquor"), k.get("Fermented Jaggery Wash")), (132, 114))
            elif label.startswith("section"):
                row(si, "  passages returned, word for word (references)", len(a["items"]), len(b["items"]))
                row(si, "  a passage from the verified index and from the supplied Act", sorted({ln.rsplit("[", 1)[-1] for ln in a["lines"] if ln.endswith("]")}),
                    ["Department-supplied text]", "verified index]"])
            else:
                row(si, "  restricted box, no items, no case links", (bool(a.get("restricted")), len(a.get("items") or []), len((a.get("sources") or {}).get("cases") or [])), (True, 0, 0))
        print(f"audit head after {head():,} (this is the copy)")
        print("ALL MATCH" if not bad else f"{bad} DIFFERENT")
        return 1 if bad else 0

    before, head0 = quick(), head()
    print(f"store: {S.store_info()['label']} | audit head {head0:,}")
    print(f"{'user':<18}{'what':<64}{'v3':>14}{'v2':>14}  result")
    only = os.environ.get("UFIR_COMPARE_USER")
    for uid in [x for k, x in (("hq", "hq"), ("ds", ds), ("si", si)) if not only or only == k]:
        u, h = S.demo_user(uid), H(uid)
        sts = c.get("/reports/scorecard", headers=h).json()["stations"]
        row(uid, "scorecard stations offered", [s["code"] for s in sts], [s["code"] for s in S.scorecard_stations(u)])
        same, figs = True, 0
        for s in sts:
            a, b = c.get(f"/reports/scorecard/{s['code']}", headers=h).json(), J(S.station_scorecard(u, s["code"]))
            same, figs = same and a == b, figs + leaves(b)
        row(uid, f"every scorecard figure, {len(sts)} station(s) ({figs:,} values)", same, True)
        months = sorted(r["key"] for r in S.register_summary(u, "month")["rows"])
        latest = months[-1]
        scopes = [("one station", sts[0]["code"], None)] + ([("a district", None, u.district or S._jur()[sts[0]["code"]]["district"])] if u.role in ("HQ", "DS") else []) + ([("all stations", None, None)] if u.role == "HQ" else [])
        for name, st_, di in scopes:
            a = c.get("/reports/monthly", params={k: v for k, v in (("month", latest), ("station", st_), ("district", di)) if v}, headers=h).json()
            b = J(S.monthly_report_preview(u, latest, st_, di))
            row(uid, f"monthly preview {latest}, {name}: every figure", a == b, True)
            row(uid, f"monthly preview {latest}, {name}: total this / prev / year ago", tuple(a["total"].values()), tuple(b["total"].values()))
        a, b = c.get("/reports/digest", headers=h).json(), J(S.weekly_digest(u))
        row(uid, "digest: every row and count", a == b, True)
        row(uid, "digest: spikes / entered / repeat cases / pending crossed", tuple(a["counts"][k] for k in ("spikes", "entered", "repeat_cases", "pending_crossed")),
            tuple(b["counts"][k] for k in ("spikes", "entered", "repeat_cases", "pending_crossed")))
        row(uid, "digest: the week", (a["week"]["from"], a["week"]["to"]), (b["week"]["from"], b["week"]["to"]))
        code = sts[0]["code"]
        for label, st_, s0, s1 in (("latest month", code, f"{latest}-01", f"{latest}-31"), ("October 2026", si.split("_")[1].upper() if uid != "hq" and u.role == "SI" else code, "2026-10-01", "2026-10-31")):
            if st_ not in u.stations:
                continue
            a = c.get("/forms/destruction/preview", params={"station": st_, "start": s0, "end": s1}, headers=h).json()
            b = J(S.form_preview(u, "destruction", station=st_, start=s0, end=s1))
            row(uid, f"destruction proposal, {label}, first station: every field", a == b, True)
            tot = lambda x: next((f["value"] for f in x.get("fields", []) if f["key"] == "total.litres"), None)   # noqa: E731
            row(uid, f"destruction proposal, {label}: cases / litres / pre-filled of fields", (a.get("n_rows"), tot(a), a["counts"]["filled"], a["counts"]["fields"]),
                (b.get("n_rows"), tot(b), b["counts"]["filled"], b["counts"]["fields"]))
    # the demo-script figures
    if not only or only == "hq":
        g = c.get("/reports/digest", headers=H("hq")).json()
        row("hq", "demo script: digest week 25 to 31 Oct 2026", (g["week"]["from"], g["week"]["to"]), ("2026-10-25", "2026-10-31"))
        row("hq", "demo script: digest 1 · 4 · 1 · 31", tuple(g["counts"][k] for k in ("spikes", "entered", "repeat_cases", "pending_crossed")), (1, 4, 1, 31))
    if "KRK" in S._jur() and (not only or only == "si"):
        p = c.get("/forms/destruction/preview", params={"station": "KRK", "start": "2026-10-01", "end": "2026-10-31"}, headers=H("si_krk")).json()
        tot = next(f["value"] for f in p["fields"] if f["key"] == "total.litres")
        row("si_krk", "demo script: Korukonda Oct 2026 proposal 19 cases · 245 litres", (p["n_rows"], float(tot)), (19, 245.0))
        row("si_krk", "demo script: 83 of 126 fields pre-filled", (p["counts"]["filled"], p["counts"]["fields"]), (83, 126))
        other = next(s for s in sorted(S.demo_user("hq").stations) if s != "KRK")
        hs = H("si_krk")
        codes = [c.get(f"/reports/scorecard/{other}", headers=hs).status_code, c.get("/reports/monthly", params={"month": "2026-10", "station": other}, headers=hs).status_code,
                 c.get("/reports/digest", params={"station": other}, headers=hs).status_code,
                 c.get("/forms/destruction/preview", params={"station": other, "start": "2026-10-01", "end": "2026-10-31"}, headers=hs).status_code]
        row("si_krk", "another station: scorecard / monthly / digest / destruction", codes, [403, 403, 403, 403])
    same = quick() == before and head() == head0
    bad += not same
    print(f"store file unchanged (size, modified time) and audit head still {head():,}: {'yes' if same else 'NO'}")
    print("ALL MATCH" if not bad else f"{bad} DIFFERENT")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
