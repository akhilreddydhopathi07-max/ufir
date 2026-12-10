"""UI v3 figures against v2's, for HQ, a district officer and an SI (counts only; nothing is written and no row is printed).

    $env:UFIR_STORE = "demo2"; python tools/ui_v3_compare.py

For each user and filter the Home page can set, reads what UI v3 requests from the API (with that user's three headers) and
what v2 reads from the service for the same user and filter (src/ui/v2: register_summary by month for the tiles; the pending,
spike, quantity and substance views for the review lists), and prints both with MATCH or DIFFERENT. Exit code 1 on any difference."""
from __future__ import annotations

import hashlib
import os
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main() -> int:
    from fastapi.testclient import TestClient
    from src import service as S
    from src.api.main import app
    from src.insights import views as V
    from src.insights import views19 as W
    if not S.is_register():
        print("this comparison needs the test-data store (UFIR_STORE=demo2, demo or testdata)")
        return 2
    db = Path(S.store_info()["path"])
    quick = lambda: (db.stat().st_size, db.stat().st_mtime_ns)          # noqa: E731
    head = lambda: sqlite3.connect(f"file:{db}?mode=ro", uri=True).execute("SELECT MAX(seq) FROM audit_log").fetchone()[0]   # noqa: E731
    before, head0 = quick(), head()
    c = TestClient(app)
    hq = "hq"
    ds = next(k for k, v in S.DEMO_USERS.items() if v[0] == "DS")
    si = os.environ.get("UFIR_COMPARE_SI") or ("si_krk" if "si_krk" in S.DEMO_USERS else next(k for k, v in S.DEMO_USERS.items() if v[0] == "SI"))
    ds_user = S.demo_user(ds)
    a_station = sorted(ds_user.stations)[0]
    runs = [(hq, None, None), (hq, None, ds_user.district), (hq, a_station, None), (ds, None, None), (ds, a_station, None), (si, None, None)]
    bad = 0
    print(f"store: {S.store_info()['label']} | audit head {head0:,}")
    print(f"{'user':<18}{'filter':<26}{'figure':<26}{'v3 (API)':>16}{'v2 (service)':>16}  result")
    for uid, station, district in runs:
        role, jur, _ = S.DEMO_USERS[uid]
        u = S.demo_user(uid)
        h = {"X-Role": role, "X-User": uid, **({"X-Jurisdiction": jur} if jur else {})}
        st = station if role != "SI" else None                          # exactly what v2's _kpis() passes
        di = district if role == "HQ" and not station else None
        q = {k: v for k, v in (("station", st), ("district", di)) if v}
        api = c.get("/register/summary", params={"group_by": "month", **q}, headers=h).json()["total"]
        svc = S.register_summary(u, "month", station=st, district=di)["total"]
        rows = [(k, api[k], svc[k]) for k in ("cases", "litres", "kgs", "vehicles", "arrested", "to_be_arrested")]
        off_api = sum(r["cases"] for r in c.get("/register/summary", params={"group_by": "offence", **q}, headers=h).json()["rows"])
        rows.append(("cases, by offence (sum)", off_api, sum(r["cases"] for r in S.register_summary(u, "offence", station=st, district=di)["rows"])))
        for name, url, key, fn in (("pending arrests", "/review/pending-arrests", "rows", V.pending), ("quantity check", "/review/quantity", "rows", V.quantity),
                                   ("substance check", "/review/substance", "rows", V.substance), ("spike alerts", "/patterns/spikes", "current", W.spike_alerts)):
            r = c.get(url, params=q, headers=h)
            rows.append((name, len(r.json()[key]) if r.status_code == 200 else f"HTTP {r.status_code}", len(fn(u, st, di)[key])))
        pend = c.get("/review/pending-arrests", params=q, headers=h).json()["rows"]
        rows.append(("pending, person named", sum(1 for x in pend if not x["placeholder_only"]), sum(1 for x in V.pending(u, st, di)["rows"] if not x["placeholder_only"])))
        f = "none" if not q else ", ".join(f"{k}={v}" for k, v in q.items())
        for name, a, b in rows:
            ok = a == b
            bad += not ok
            fmt = lambda x: f"{x:,.1f}" if isinstance(x, float) else (f"{x:,}" if isinstance(x, int) else str(x))   # noqa: E731
            print(f"{uid:<18}{f:<26}{name:<26}{fmt(a):>16}{fmt(b):>16}  {'MATCH' if ok else 'DIFFERENT'}")
    # an SI asking for another station: the stub and nothing else
    role, jur, _ = S.DEMO_USERS[si]
    other = next(s for s in sorted(S.demo_user(hq).stations) if s != jur)
    r = c.get("/register/summary", params={"group_by": "month", "station": other}, headers={"X-Role": role, "X-User": si, "X-Jurisdiction": jur})
    stub = r.status_code == 403 and set(r.json()) <= {"restricted", "district", "message", "message_te"}
    bad += not stub
    print(f"SI asking for another station: HTTP {r.status_code}, keys {sorted(r.json())} -> {'stub only' if stub else 'NOT THE STUB'}")
    same = quick() == before and head() == head0
    bad += not same
    print(f"store file unchanged (size, modified time) and audit head still {head():,}: {'yes' if same else 'NO'}")
    print("ALL MATCH" if not bad else f"{bad} DIFFERENT")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
