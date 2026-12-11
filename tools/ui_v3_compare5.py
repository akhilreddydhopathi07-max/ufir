"""UI v3 stage 5 (AI components, audit log) against v2. Read-only; counts and entry numbers only are printed.

    $env:UFIR_STORE = "demo2"; python tools/ui_v3_compare5.py

v3 is what the API returns to the page; v2 is what src/ui/v2 reads from the service for the same user and filter. Nothing here
asks, generates or exports. "Verify chain" writes nothing (tests/test_ui_v3_api.py checks that), so it is compared too. The store's
size, file time and audit head are printed before and after."""
from __future__ import annotations

import json
import sqlite3
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main() -> int:
    from fastapi.encoders import jsonable_encoder
    from fastapi.testclient import TestClient
    from src import service as S
    from src.api.main import app
    J = lambda x: json.loads(json.dumps(jsonable_encoder(x)))          # noqa: E731
    if not S.is_register():
        print("this comparison needs a test-data store")
        return 2
    db = Path(S.store_info()["path"])
    quick = lambda: (db.stat().st_size, db.stat().st_mtime_ns)          # noqa: E731
    head = lambda: sqlite3.connect(f"file:{db}?mode=ro", uri=True).execute("SELECT MAX(seq) FROM audit_log").fetchone()[0]   # noqa: E731
    q0, h0 = quick(), head()
    print(f"store {db.name}: {q0[0]:,} bytes, audit head {h0:,}")
    c = TestClient(app)
    ds = next(k for k, v in S.DEMO_USERS.items() if v[0] == "DS")
    si = "si_krk" if "si_krk" in S.DEMO_USERS else next(k for k, v in S.DEMO_USERS.items() if v[0] == "SI")
    H = lambda uid: {"X-Role": S.DEMO_USERS[uid][0], "X-User": uid, **({"X-Jurisdiction": S.DEMO_USERS[uid][1]} if S.DEMO_USERS[uid][1] else {})}   # noqa: E731
    bad = 0

    def row(who, what, a, b):
        nonlocal bad
        ok = a == b
        bad += not ok
        print(f"{who:<18}{what:<58}{str(a):>22}{str(b):>22}  {'MATCH' if ok else 'DIFFERENT'}")

    v2 = S.ai_components()
    v3 = c.get("/ai-components", headers=H("hq")).json()
    row("all", "AI components: every text of every component", "equal" if v3 == J(v2) else "differs", "equal")
    row("all", "AI components: number of components", len(v3["components"]), len(v2["components"]))
    for st, k in sorted(Counter(x["status"] for x in v2["components"]).items()):
        row("all", f"AI components with status '{st}'", sum(1 for x in v3["components"] if x["status"] == st), k)
    row("all", "AI components v2 counts as not shown", len(v3["not_shown"]), len(v2["not_shown"]))
    for uid in ("hq", ds, si):
        for label, ev, ot in (("all entries", None, None), ("officer actions", "officer_action", None), ("u-FIR outputs", "ai_output", None), ("questions", "query", None),
                              ("object: Department form", None, "department_form"), ("object: section suggestion", None, "legal_suggestion")):
            a = c.get("/audit", params={k: v for k, v in (("limit", 50), ("event_type", ev), ("object_type", ot)) if v}, headers=H(uid)).json()
            b = J(S.audit_log(S.demo_user(uid), limit=300, object_type=ot, event_type=ev))          # v2's own call
            row(uid, f"audit log, {label}: entries visible", a["total_visible"], b["total_visible"])
            if not ev and not ot:
                row(uid, "audit log: newest ten rows (every stored field)", "equal" if a["rows"][:10] == b["rows"][:10] else "differs", "equal")
                row(uid, "audit log: newest entry number", a["rows"][0]["seq"] if a["rows"] else None, b["rows"][0]["seq"] if b["rows"] else None)
    from src.audit import log as AL
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    want = AL.verify_chain(con)
    con.close()
    got = c.get("/audit/verify", headers=H("hq")).json()
    row("hq", "verify chain: intact, entries checked", (got["ok"], got["rows_checked"]), (want["ok"], want["rows_checked"]))
    row("hq", "verify chain: hash start", got.get("head_hash", "")[:16], want.get("head_hash", "")[:16])
    q1, h1 = quick(), head()
    print(f"store after: {q1[0]:,} bytes, audit head {h1:,} -> {'UNCHANGED' if (q0, h0) == (q1, h1) else 'CHANGED'}")
    print("ALL MATCH" if not bad and (q0, h0) == (q1, h1) else f"{bad} DIFFERENT")
    return 0 if not bad and (q0, h0) == (q1, h1) else 1


if __name__ == "__main__":
    sys.exit(main())
