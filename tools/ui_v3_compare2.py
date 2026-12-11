"""UI v3 stage 2 (case list and case page) against v2, for HQ, a district officer and an SI. Counts only: no case number, case ID
or name is printed, and nothing is written (no form is generated; the store's file and audit head are checked before and after).

    $env:UFIR_STORE = "demo2"; python tools/ui_v3_compare2.py          (add $env:UFIR_COMPARE_USER = "hq", "ds" or "si" for one user)

List: for each filter the screen can set, the number of rows UI v3 shows (the /case-list rows, filtered as web/src/pages/Cases.tsx
does) against the number v2 shows (S.list_cases, filtered as src/ui/v2/pages.py _case_list does), and the same case order.
Case page: for three cases per user - the newest, the oldest and one in the middle, plus the demo case named on the demo card
where the user may see it - everything the page reads from the API against what v2 reads from the service: the case, its
facts, the sections (suggestions, what the officer charged, the 2025 practice line, the "cases like this" block and whether v2
shows it), the forms offered, every preview's counts and fields, and the document checklist."""
from __future__ import annotations

import os
import re
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main() -> int:
    from fastapi.encoders import jsonable_encoder as J
    from fastapi.testclient import TestClient
    from src import service as S
    from src.api.main import P16_FORMS, app
    from src.insights import registry
    from src.insights import views as V
    from src.insights import views19 as W
    if not S.is_register():
        print("this comparison needs the test-data store (UFIR_STORE=demo2, demo or testdata)")
        return 2
    db = Path(S.store_info()["path"])
    quick = lambda: (db.stat().st_size, db.stat().st_mtime_ns)          # noqa: E731
    head = lambda: sqlite3.connect(f"file:{db}?mode=ro", uri=True).execute("SELECT MAX(seq) FROM audit_log").fetchone()[0]   # noqa: E731
    before, head0 = quick(), head()
    card = db.parent / ("DEMO2_CARD.md" if "demo2" in db.name else "DEMO_CARD.md")
    demo = None
    if card.exists():
        known = set(S._idx()["cases"])
        demo = next((m for m in re.findall(r"[A-Z]{2,4}_\d{4}_\d+", card.read_text(encoding="utf-8")) if m in known), None)
    c = TestClient(app)
    ds = next(k for k, v in S.DEMO_USERS.items() if v[0] == "DS")
    si = "si_krk" if "si_krk" in S.DEMO_USERS else next(k for k, v in S.DEMO_USERS.items() if v[0] == "SI")
    bad = 0

    def row(who, what, a, b):
        nonlocal bad
        ok = a == b
        bad += not ok
        print(f"{who:<18}{what:<58}{str(a):>12}{str(b):>12}  {'MATCH' if ok else 'DIFFERENT'}")

    print(f"store: {S.store_info()['label']} | audit head {head0:,} | demo case on the card: {'found' if demo else 'not found'}")
    print(f"{'user':<18}{'what':<58}{'v3':>12}{'v2':>12}  result")
    only = os.environ.get("UFIR_COMPARE_USER")                          # hq, ds or si: one user per run (the whole run takes a few minutes)
    for uid in [x for k, x in (("hq", "hq"), ("ds", ds), ("si", si)) if not only or only == k]:
        role, jur, _ = S.DEMO_USERS[uid]
        u = S.demo_user(uid)
        h = {"X-Role": role, "X-User": uid, **({"X-Jurisdiction": jur} if jur else {})}
        v3 = c.get("/case-list", headers=h).json()["items"]
        v2 = S.list_cases(u, limit=100000)["items"]                     # c_cases in src/ui/v2/core.py
        a_station = sorted(u.stations)[0]
        a_district = S._jur()[a_station]["district"]
        years = sorted({x["fir_date"][:4] for x in v2})
        q = v2[len(v2) // 2]["cr_no"].split("/")[0][:2].lower()         # a short piece of a Cr. No. (not printed)
        filters = [("no filter", {})] + [(f"year {y}", {"year": y}) for y in years] + [("a Cr. No. fragment", {"q": q})]
        if role != "SI":
            filters += [("one station", {"station": a_station}), ("one station and a year", {"station": a_station, "year": years[-1]})]
        if role == "HQ":
            filters += [("one district", {"district": a_district})]
        for name, f in filters:
            def keep(x, f=f):
                return ((role == "SI" or ((not f.get("station") or x["station_code"] == f["station"]) and (not f.get("district") or x["district"] == f["district"])))
                        and (not f.get("q") or f["q"] in x["cr_no"].lower() or f["q"] in x["case_id"].lower()) and (not f.get("year") or x["fir_date"].startswith(f["year"])))
            a = [x["case_id"] for x in v3 if keep(x)]
            b = [x["case_id"] for x in sorted((x for x in v2 if keep(x)), key=lambda x: x["fir_date"], reverse=True)]
            row(uid, f"list rows, {name}", len(a), len(b))
            row(uid, f"list order, {name} (same cases, same order)", a == b, True)
        nat = {r["case_id"]: r["nature"] for i in range(0, len(v2), 500) for r in V.case_refs(u, [x["case_id"] for x in v2[i:i + 500]])}
        row(uid, "rows whose offence type equals the register's", sum(1 for x in v3 if x["nature"] == nat.get(x["case_id"])), len(v2))
        row(uid, "accused and vehicle columns equal v2's", sum(1 for x, y in zip(v3, v2) if (x["n_accused"], x["vehicle"]) == (y["n_accused"], y["vehicle"])), len(v2))

        picks = [("newest case", v2[0]["case_id"]), ("middle case", v2[len(v2) // 2]["case_id"]), ("oldest case", v2[-1]["case_id"])]
        if demo and u.sees(demo):
            picks.append(("demo case", demo))
        for label, cid in picks:
            w = f"{label}: "
            api_case, svc_case = c.get(f"/cases/{cid}", params={"lang": "en"}, headers=h).json(), J(S.get_case(u, cid, "en"))
            row(uid, w + "case, summary sentences, timeline, persons", api_case == svc_case, True)
            row(uid, w + "summary sentences", len(api_case["summary"]), len(svc_case["summary"]))
            row(uid, w + "persons", len(api_case["persons"]), len(svc_case["persons"]))
            af, sf = c.get(f"/cases/{cid}/facts", headers=h).json(), J(S.get_facts(u, cid))
            row(uid, w + "facts (every field, value, source, confidence)", af == sf, True)
            row(uid, w + "number of facts", len(af["facts"]), len(sf["facts"]))
            docs = [c.get("/documents/" + d["doc_id"], headers=h).json() == J(S.get_document(u, d["doc_id"])) for d in svc_case["meta"]["documents"]]
            row(uid, w + "stored register row and its highlights", all(docs), True)
            al, sl = c.get(f"/cases/{cid}/legal", headers=h).json(), J(S.get_legal(u, cid))
            row(uid, w + "sections: suggestions, charged, 2025 practice line", al == sl, True)
            row(uid, w + "suggestions", len(al["suggestions"]), len(sl["suggestions"]))
            core = lambda x: sum(1 for s in x["suggestions"] if s["tier"] == "core" and s["role"] in ("prohibition", "penalty"))   # noqa: E731
            row(uid, w + "charging suggestions shown before the switch", core(al), core(sl))
            row(uid, w + "charged in the register (text equal)", al.get("charged", {}).get("charged") == sl.get("charged", {}).get("charged"), True)
            # the "cases like this one" block: shown by v2 only when the feature is on, the lists are built, the model passed its bar and there is a line
            sc = W.charging_scores() if registry.enabled("charging") and V.status().get("ok") else {}
            r2 = W.charging_for(u, cid) if sc.get("shown") else {}
            v2_shows = bool(sc.get("shown") and r2.get("top"))
            r3 = c.get(f"/cases/{cid}/charging", headers=h)
            j3 = r3.json() if r3.status_code == 200 else {}
            v3_shows = bool(V.status().get("ok") and registry.enabled("charging") and j3.get("scores", {}).get("shown") and j3.get("top"))
            row(uid, w + "'cases like this one' block shown", v3_shows, v2_shows)
            if v2_shows:
                row(uid, w + "'cases like this one' lines and share", ({k: j3.get(k) for k in ("top", "top_station", "charged", "share_charged")}, bool(j3["scores"].get("shown_station")))
                    == (J({k: r2.get(k) for k in ("top", "top_station", "charged", "share_charged")}), bool(sc.get("shown_station"))), True)
            a_forms = c.get(f"/cases/{cid}/forms", headers=h).json()["forms"]
            s_first, s_more = S.case_forms(u, cid).get("forms") or [], S.more_forms(u, cid).get("forms") or []
            row(uid, w + "forms offered", [f["form"] for f in a_forms], list(s_first) + [f["form"] for f in s_more])
            same, n_prev = True, 0
            for f in a_forms:
                for acc in (f["accused"] or [None]):
                    i = acc["index"] if acc else None
                    pa = c.get(f"/cases/{cid}/forms/{f['form']}/preview", params={"accused": i} if i else {}, headers=h).json()
                    ps = J(S.form_preview(u, f["form"], case_id=cid) if f["form"] in P16_FORMS else S.more_form_preview(u, f["form"], cid, i))
                    same, n_prev = same and pa == ps, n_prev + 1
            row(uid, w + f"{n_prev} previews: every field, value, status, source, counts", same, True)
            ck = c.get(f"/cases/{cid}/checklist", headers=h)
            row(uid, w + "document checklist rows equal", (ck.json() if ck.status_code == 200 else {}) == J(S.document_checklist(u, cid)), True)
    # an SI opening another station's case: the stub, no content
    role, jur, _ = S.DEMO_USERS[si]
    other = next(x for x in S._idx()["cases"] if not S.demo_user(si).sees(x))
    hs = {"X-Role": role, "X-User": si, "X-Jurisdiction": jur}
    stubs = [c.get(p, headers=hs) for p in (f"/cases/{other}", f"/cases/{other}/facts", f"/cases/{other}/legal", f"/cases/{other}/charging", f"/cases/{other}/forms",
                                            f"/cases/{other}/forms/fir/preview", f"/cases/{other}/checklist", f"/documents/{other}/register_text.txt")]
    ok = all(r.status_code == 403 and set(r.json()) <= {"restricted", "district", "message", "message_te", "decision_blocked"} for r in stubs)
    bad += not ok
    print(f"SI asking for another station's case, 8 addresses: {'the stub only, every one' if ok else 'NOT THE STUB'}")
    same = quick() == before and head() == head0
    bad += not same
    print(f"store file unchanged (size, modified time) and audit head still {head():,}: {'yes' if same else 'NO'}")
    print("ALL MATCH" if not bad else f"{bad} DIFFERENT")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
