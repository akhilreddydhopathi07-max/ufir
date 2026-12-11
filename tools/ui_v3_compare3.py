"""UI v3 stage 3 (review lists and patterns) against v2, for HQ, a district officer and an SI. Counts only: no case number, name or
place is printed, and nothing is written (no export is made; the store's file and audit head are checked before and after).

    $env:UFIR_STORE = "demo2"; python tools/ui_v3_compare3.py          (add $env:UFIR_COMPARE_USER = "hq", "ds" or "si" for one user)

v3: what the API returns to the page, filtered and counted the way web/src/pages/Review.tsx and Patterns.tsx do.
v2: what src/ui/v2/insights.py and patterns.py read from the views, filtered and counted the way those screens do.
Every tile and the default row count of every table, for no filter, one station and (HQ) one district."""
from __future__ import annotations

import os
import re
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main() -> int:
    from fastapi.testclient import TestClient
    from src import service as S
    from src.api.main import app
    from src.insights import registry
    from src.insights import views as V
    from src.insights import views19 as W
    if not S.is_register() or not V.status().get("ok"):
        print("this comparison needs the test-data store with its review lists built (UFIR_STORE=demo2)")
        return 2
    db = Path(S.store_info()["path"])
    quick = lambda: (db.stat().st_size, db.stat().st_mtime_ns)          # noqa: E731
    head = lambda: sqlite3.connect(f"file:{db}?mode=ro", uri=True).execute("SELECT MAX(seq) FROM audit_log").fetchone()[0]   # noqa: E731
    before, head0 = quick(), head()
    c = TestClient(app)
    ds = next(k for k, v in S.DEMO_USERS.items() if v[0] == "DS")
    si = "si_krk" if "si_krk" in S.DEMO_USERS else next(k for k, v in S.DEMO_USERS.items() if v[0] == "SI")
    on = registry.enabled
    bad = 0

    def row(who, flt, what, a, b):
        nonlocal bad
        ok = a == b
        bad += not ok
        print(f"{who:<18}{flt:<16}{what:<46}{str(a):>14}{str(b):>14}  {'MATCH' if ok else 'DIFFERENT'}")

    print(f"store: {S.store_info()['label']} | audit head {head0:,}")
    print(f"{'user':<18}{'filter':<16}{'figure':<46}{'v3':>14}{'v2':>14}  result")
    only = os.environ.get("UFIR_COMPARE_USER")
    for uid in [x for k, x in (("hq", "hq"), ("ds", ds), ("si", si)) if not only or only == k]:
        role, jur, _ = S.DEMO_USERS[uid]
        u = S.demo_user(uid)
        h = {"X-Role": role, "X-User": uid, **({"X-Jurisdiction": jur} if jur else {})}
        st0 = sorted(u.stations)[0]
        filters = [("none", None, None)]
        if role != "SI":
            filters.append(("one station", st0, None))
        if role == "HQ":
            filters.append(("one district", None, S._jur()[st0]["district"]))
        for fname, station, district in filters:
            q = {k: v for k, v in (("station", station), ("district", district)) if v}
            A = lambda path, **kw: c.get(path, params={**q, **kw}, headers=h).json()   # noqa: E731
            w = lambda what, a, b: row(uid, fname, what, a, b)                        # noqa: E731
            if on("pending"):
                a, b = A("/review/pending-arrests"), V.pending(u, station, district)
                for x, nm in ((a, "v3"), (b, "v2")):
                    x["_ph"] = sum(r["placeholder_only"] for r in x["rows"])
                w("pending: cases / placeholder only", (len(a["rows"]), a["_ph"]), (len(b["rows"]), b["_ph"]))
                w("pending: with a named person", len(a["rows"]) - a["_ph"], len(b["rows"]) - b["_ph"])
                w("pending: over 365 days (both kinds)", sum(a["bands"]["over 365"].values()), sum(b["bands"]["over 365"].values()))
                w("pending: default table rows", sum(not r["placeholder_only"] for r in a["rows"]), len([r for r in b["rows"] if not r["placeholder_only"]]))
                w("pending: age band table", a["bands"], b["bands"])
            if on("leads"):
                a, b = A("/review/no-accused"), V.leads(u, station, district)
                w("no named accused: cases / with a lead", (len(a["rows"]), a["with_lead"]), (len(b["rows"]), b["with_lead"]))
                w("no named accused: default table rows", sum(1 for r in a["rows"] if r["n_leads"]), len([r for r in b["rows"] if r["n_leads"]]))
            if on("habitual"):
                a, b = A("/review/repeat-accused"), V.habitual(u, station, district)
                w("repeat accused: persons", len(a["rows"]), len(b["rows"]))
                w("repeat accused: provisions shown", len(a["provisions"]), len(b["provisions"]))
            if on("quantity"):
                a, b = A("/review/quantity"), V.quantity(u, station, district)
                w("quantity: differences / pattern", (len(a["rows"]), sum(r["count_as_litres"] for r in a["rows"])), (len(b["rows"]), sum(r["count_as_litres"] for r in b["rows"])))
            if on("substance"):
                w("substance: cases", len(A("/review/substance")["rows"]), len(V.substance(u, station, district)["rows"]))
            if on("coords"):
                a, b = A("/review/shared-coordinates", heavy_only="true"), V.shared_points(u, station, district, True)
                w("coordinates (5+): points / cases", (len(a["rows"]), a["cases"]), (len(b["rows"]), b["cases"]))
                a, b = A("/review/shared-coordinates", heavy_only="false"), V.shared_points(u, station, district, False)
                w("coordinates (all): points / cases", (len(a["rows"]), a["cases"]), (len(b["rows"]), b["cases"]))
            if on("charging"):
                a, b = A("/charging/unusual"), W.charging_unusual(u, station, district)
                w("charging: listed / compared", (len(a["rows"]), a["scored"]) if a["scores"]["shown"] else None, (len(b["rows"]), b["scored"]) if b["scores"]["shown"] else None)
            if on("health"):
                a, b = A("/review/register-health"), V.health(u, station, district)
                w("register health: stations / total row", (len(a["rows"]), a["total"]), (len(b["rows"]), b["total"]))
            # hotspots: v2 hot_panel with no offence picked
            cl = c.get("/hotspots/ranked", headers=h).json()["clusters"]
            cl = [x for x in cl if role == "SI" or ((station in x["stations"]) if station else (not district or district in x["districts"]))]
            v2c = S.ranked_hotspots(u)["clusters"]
            if role != "SI":
                v2c = [x for x in v2c if station in x["stations"]] if station else [x for x in v2c if district in x["districts"]] if district else v2c
            w("hotspots: in selection / shown", (len(cl), min(50, len(cl))), (len(v2c), len(v2c[:50])))
            w("hotspots: same ranking", [x["cluster_id"] for x in cl[:50]] == [x["cluster_id"] for x in v2c[:50]], True)
            if on("forecast"):
                for kind in ("village", "cell"):
                    a, b = A("/patterns/where-next", kind=kind, limit=200), W.where_next(u, station, district, kind)
                    w(f"where next {kind}: areas / recently risen", (a["areas"], a["recently_risen"]), (b["areas"], b["recently_risen"]))
                    w(f"where next {kind}: table rows", len(a["rows"][:100]), len(b["rows"][:100]))
                    w(f"where next {kind}: test figures", a["scores"], b["scores"])
            if on("belts"):
                a, b = A("/patterns/belts"), W.belts(u, station, district)
                w("belts: belts / villages", (len(a["belts"]), len(a["villages"])), (len(b["belts"]), len(b["villages"])))
                w("belts: persistence figures", a["persistence"], b["persistence"])
            if on("movement"):
                a, b = A("/patterns/movement"), W.movement(u, station, district)
                w("movement: entries / moved / pct", (a["entries"], a["moved"], a["moved_pct"]), (b["entries"], b["moved"], b["moved_pct"]))
                w("movement: flows (5+ entries)", len(a["flows"]), len(b["flows"]))
                w("movement: smallest flow shown", min([f["entries"] for f in a["flows"]] or [None]) if a["flows"] else None, min([f["entries"] for f in b["flows"]]) if b["flows"] else None)
            if on("groups") and fname == "none":
                w("co-accused groups", len(c.get("/patterns/groups", headers=h).json()["rows"]), len(W.groups(u)["rows"]))
            for kind in ("brand", "hazard"):
                if on(kind):
                    a, b = A(f"/patterns/words/{kind}"), W.word_flags(u, kind, station, district)
                    w(f"{kind} words: cases / words", (a["cases"], len(a["names"])), (b["cases"], len(b["names"])))
            if on("units"):
                r = c.get("/patterns/unit-yield", params=q, headers=h)
                if role == "HQ":
                    a, b = r.json(), W.unit_yield(u, station, district)
                    w("detecting units: rows (all offence types)", sum(x["nature"] == "All offence types" for x in a["rows"]), sum(x["nature"] == "All offence types" for x in b["rows"]))
                else:
                    w("detecting units: refused for a non-HQ user", r.status_code, 403)
            if on("spikes"):
                a, b = A("/patterns/spikes"), W.spike_alerts(u, station, district)
                w("spike alerts: now / earlier starts", (len(a["current"]), len(a["starts"])), (len(b["current"]), len(b["starts"])))
    # an SI and the new endpoints
    role, jur, _ = S.DEMO_USERS[si]
    u = S.demo_user(si)
    hs = {"X-Role": role, "X-User": si, "X-Jurisdiction": jur}
    others = [x for x in S._idx()["cases"] if not u.sees(x)][:600]
    got = []
    for i in range(0, len(others), 150):
        got += c.get("/case-refs", params={"ids": ",".join(others[i:i + 150])}, headers=hs).json()["cases"]
    desc = [c.get(f"/cases/{x}/description", headers=hs).status_code for x in others[:20]]
    hot = c.get("/hotspots/ranked", headers=hs).json()["clusters"]
    sts = [x["code"] for x in c.get("/stations", headers=hs).json()["stations"]]
    ok = not got and set(desc) == {403} and all(set(x["stations"]) <= {jur} for x in hot) and sts == [jur]
    bad += not ok
    print(f"SI and the new endpoints: other stations' case refs {len(got)} of {len(others)} asked; descriptions {sorted(set(desc))}; "
          f"hotspots outside the station {sum(not set(x['stations']) <= {jur} for x in hot)}; stations listed {len(sts)} -> {'none of another station' if ok else 'LEAK'}")
    same = quick() == before and head() == head0
    bad += not same
    print(f"store file unchanged (size, modified time) and audit head still {head():,}: {'yes' if same else 'NO'}")
    print("ALL MATCH" if not bad else f"{bad} DIFFERENT")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
