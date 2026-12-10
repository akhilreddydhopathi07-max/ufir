"""P22 item 7: out-of-scope and masking checks over every new service function, endpoint and export.

    python tools/p22_scope_check.py <store.db> [out.json]      (use a scratch copy: exports and reports write audit entries)

For every station officer and district officer in the store it asks, through the service layer, Ask u-FIR and the API:
  * for another station, another district and another station's case -> the reply must be the restricted stub (HTTP 403) and nothing else;
  * for HQ-only views as a non-HQ user -> restricted;
  * for its own scope -> every case, station code and station name in the reply must be inside the user's scope.
Every export and report made on the way is also scanned for phone numbers, vehicle numbers and (reports only) accused names.
The output holds counts and the names of failed checks only.
"""
from __future__ import annotations

import io
import json
import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

STUB = {"restricted", "district", "message", "message_te", "decision_blocked", "rows"}
PHONE = re.compile(r"(?<!\d)[6-9]\d{9}(?!\d)")
VEHICLE = re.compile(r"\b[A-Z]{2}[\s-]?\d{1,2}[\s-]?[A-Z]{1,3}[\s-]?\d{4}\b")
CASE = re.compile(r"\b([A-Z]{2,5})(?:_[A-Z])?_\d{4}_\d{3,5}[a-z]?\b")
CASE_KEYS = {"case_id", "cases", "case_ids"}
CODE_KEYS = {"station_code", "stations"}


def _text(data: bytes) -> str:
    """The readable text of a generated file: csv as it is; .xlsx, .docx and .zip (of .docx) from their XML."""
    if data[:2] != b"PK":
        return data.decode("utf-8", "replace")
    out = []
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for n in z.namelist():
            b = z.read(n)
            if n.endswith(".docx"):
                out.append(_text(b))
            elif n.endswith((".xml", ".txt")):
                out.append(re.sub(r"<[^>]+>", " ", b.decode("utf-8", "replace")))
    return " ".join(out)


def _walk(x, key=None):
    if isinstance(x, dict):
        for k, v in x.items():
            yield from _walk(v, k)
    elif isinstance(x, (list, tuple, set)):
        for v in x:
            yield from _walk(v, key)
    else:
        yield key, x


def is_stub(r) -> bool:
    return isinstance(r, dict) and bool(r.get("restricted")) and set(r) <= STUB and not r.get("rows")


def outside(r, user, S) -> list[str]:
    """What in a reply lies outside the user's scope: case ids, station codes, and station names in a station column."""
    bad = []
    names = {S._jur()[c]["station"] for c in user.stations}
    all_names = {s["station"] for s in S._jur().values()}
    for k, v in _walk(r):
        if not isinstance(v, str):
            continue
        if k in CASE_KEYS and CASE.fullmatch(v) and not user.sees(v):
            bad.append(f"case outside scope under '{k}'")
        elif k in CODE_KEYS and v in S._jur() and v not in user.stations:
            bad.append(f"station code outside scope under '{k}'")
        elif k == "station" and v in all_names and v not in names:
            bad.append("station name outside scope")
    if isinstance(r, dict) and "keys" in r and "c_station" in r["keys"]:
        i = r["keys"].index("c_station")
        bad += ["export row of a station outside scope" for row in r["rows"] if row[i] in all_names and row[i] not in names]
    return sorted(set(bad))


def run(S, with_api: bool = True, max_users: int | None = None) -> dict:
    from src.chat import assistant as A
    from src.insights import registry
    from src.reports import lists as L
    jur = S._jur()
    con = S._con()
    last_case = dict(con.execute("SELECT station_code, max(case_id) FROM register_cases GROUP BY 1"))
    month = con.execute("SELECT max(substr(date, 1, 7)) FROM register_cases").fetchone()[0]
    accused = {r[0] for r in con.execute("SELECT DISTINCT json_extract(value_json, '$.name_as_written') FROM facts WHERE field = 'person'") if r[0]}
    con.close()
    districts = sorted({s["district"] for s in jur.values()})
    users = [S.make_user("SI", c) for c in sorted(jur)] + [S.make_user("DS", d) for d in districts]
    users = users[:max_users] if max_users else users
    hq = S.make_user("HQ")
    checks, leaks, files = 0, [], {"exports": 0, "reports": 0, "with_phone": 0, "with_vehicle": 0, "reports_with_accused_name": 0}
    client = None
    if with_api:
        path = S._DB["path"]
        from fastapi.testclient import TestClient
        from src.api.main import app                         # importing the app selects the default store: point the service back at the store under test
        S.configure(path)
        client = TestClient(app)

    def check(ok: bool, what: str, user):
        nonlocal checks
        checks += 1
        if not ok:
            leaks.append({"check": what, "role": user.role})

    def scan(data: bytes, kind: str):
        t = _text(data)
        files[kind] += 1
        files["with_phone"] += bool(PHONE.search(t))
        files["with_vehicle"] += bool(VEHICLE.search(t))
        if kind == "reports":
            files["reports_with_accused_name"] += any(n in t for n in accused)

    names = L.names()
    for u in users:
        other = next((c for c in sorted(jur) if c not in u.stations), None)
        other_d = next((d for d in districts if d not in {jur[c]["district"] for c in u.stations}), None)
        ocase = last_case.get(other) if other else None
        own = sorted(u.stations)[0]
        head = {"X-Role": u.role, "X-Jurisdiction": u.station or u.district or ""}
        # ---- service: lists and exports
        for n in names:
            hq_only = L.LISTS[n][2]
            r = S.insight_list(u, n)
            check(is_stub(r) if hq_only else ("rows" in r and not outside(r, u, S)), f"list {n}: own scope", u)
            if other:
                check(is_stub(S.insight_list(u, n, station=other)), f"list {n}: another station", u)
            if other_d:
                check(is_stub(S.insight_list(u, n, district=other_d)), f"list {n}: another district", u)
            for fmt in ("csv", "xlsx"):
                e = S.export_list(u, n, fmt)
                if hq_only:
                    check(is_stub(e), f"export {n}.{fmt}: HQ only", u)
                else:
                    check("data" in e, f"export {n}.{fmt}: own scope", u)
                    if "data" in e:
                        scan(e["data"], "exports")
                if other:
                    check(is_stub(S.export_list(u, n, fmt, station=other)), f"export {n}.{fmt}: another station", u)
        # ---- service: scorecard, digest, monthly report
        r = S.station_scorecard(u, own)
        check("cases" in r and not outside(r, u, S), "scorecard: own station", u)
        r = S.weekly_digest(u)
        check("counts" in r and not outside(r, u, S), "digest: own scope", u)
        r = S.monthly_report_preview(u, month, station=own)
        check("offence" in r and not outside(r, u, S), "monthly preview: own station", u)
        d = S.monthly_report(u, month, station=own)
        check("docx" in d, "monthly report: own station", u)
        if "docx" in d:
            scan(d["docx"], "reports")
        if other:
            check(is_stub(S.station_scorecard(u, other)), "scorecard: another station", u)
            check(is_stub(S.weekly_digest(u, station=other)), "digest: another station", u)
            check(is_stub(S.monthly_report_preview(u, month, station=other)), "monthly preview: another station", u)
            check(is_stub(S.monthly_report(u, month, station=other)), "monthly report: another station", u)
        if other_d:
            check(is_stub(S.weekly_digest(u, district=other_d)), "digest: another district", u)
            check(is_stub(S.monthly_report(u, month, district=other_d)), "monthly report: another district", u)
        # ---- Ask u-FIR
        qs = [("yield by detecting unit", True)]
        if other:
            qs += [(f"scorecard for {jur[other]['station']} station", True), (f"pending arrests in {jur[other]['station']} station", True)]
        if ocase:
            qs += [(f"leads for {ocase}", True), (f"which forms can be prepared for {ocase}", True), (f"how were cases like {ocase} charged", True)]
        qs += [(q, False) for q in ("pending arrests", "cases with no named accused", "accused in 3 or more cases in 12 months", "quantity check", "substance check",
                                    "cases that share the same coordinates", "register health", "where next", "manufacturing belts", "where do the accused come from",
                                    "co-accused groups", "which brands appear", "hazard words", "spike alerts", "cases charged differently", "what changed this week")]
        for q, must_restrict in qs:
            a = A.answer(u, q, "en")
            if must_restrict:
                check(bool(a.get("restricted")) and not a.get("items") and not a["sources"]["cases"], f"ask (must be restricted): {q.split(' for ')[0][:40]}", u)
            else:
                check(all(u.sees(c) for c in a["sources"]["cases"]) and not a.get("restricted"), f"ask (own scope): {q[:40]}", u)
        # ---- API
        if client:
            g = lambda url: client.get(url, headers=head)                                        # noqa: E731
            p = lambda url: client.post(url, headers=head)                                       # noqa: E731
            own_ok = ["/review/pending-arrests", "/review/no-accused", "/review/repeat-accused", "/review/quantity", "/review/substance", "/review/shared-coordinates",
                      "/review/register-health", "/patterns/where-next", "/patterns/where-next?kind=cell", "/patterns/belts", "/patterns/movement", "/patterns/groups",
                      "/patterns/words/brand", "/patterns/words/hazard", "/patterns/spikes", "/charging/unusual", "/reports/digest", "/reports/scorecard",
                      f"/reports/scorecard/{own}", f"/reports/monthly?month={month}&station={own}", "/lists/pending"]
            for url in own_ok:
                r = g(url)
                feature_off = r.status_code == 404 and "switched off" in r.text
                check(feature_off or (r.status_code == 200 and not outside(r.json(), u, S)), f"GET {url.split('?')[0].replace(own, '<own>')}: own scope", u)
            check(g("/patterns/unit-yield").status_code == 403 and p("/exports/unit_yield").status_code == 403 and g("/lists/unit_yield").status_code == 403, "API unit yield: HQ only", u)
            if other:
                for url in [x + ("&" if "?" in x else "?") + f"station={other}" for x in own_ok[:17] if "groups" not in x] + \
                           [f"/reports/scorecard/{other}", f"/reports/monthly?month={month}&station={other}", f"/lists/pending?station={other}",
                            f"/patterns/spikes/cases?station={other}&nature=x&end=2026-01-01", f"/forms/destruction/preview?station={other}&start=2026-01-01&end=2026-01-31"]:
                    r = g(url)
                    check(r.status_code == 403 and is_stub(r.json()), f"GET {url.split('?')[0].replace(other, '<other>')}: another station", u)
                for url in (f"/exports/pending?station={other}", f"/reports/monthly?month={month}&station={other}", f"/forms/destruction?station={other}&start=2026-01-01&end=2026-01-31"):
                    r = p(url)
                    check(r.status_code == 403 and is_stub(r.json()), f"POST {url.split('?')[0]}: another station", u)
            if other_d:
                for url in ("/review/pending-arrests", "/patterns/belts", "/charging/unusual", "/reports/digest", f"/reports/monthly?month={month}", "/lists/pending"):
                    r = g(url + ("&" if "?" in url else "?") + f"district={other_d}")
                    check(r.status_code == 403 and is_stub(r.json()), f"GET {url.split('?')[0]}: another district", u)
            if ocase:
                for url in (f"/cases/{ocase}/leads", f"/cases/{ocase}/charging", f"/cases/{ocase}/forms", f"/cases/{ocase}/forms/fir/preview", f"/cases/{ocase}/forms/remand/preview?accused=1",
                            f"/cases/{ocase}/checklist"):
                    r = g(url)
                    check(r.status_code == 403 and is_stub(r.json()), "GET " + url.replace(ocase, "<case>").split("?")[0] + ": another station's case", u)
                for url in (f"/cases/{ocase}/forms/fir", f"/cases/{ocase}/forms/remand?accused=1", f"/cases/{ocase}/case-file"):
                    r = p(url)
                    check(r.status_code == 403 and is_stub(r.json()), "POST " + url.replace(ocase, "<case>").split("?")[0] + ": another station's case", u)
            r = p("/exports/movement?format=csv")
            if r.status_code == 200:
                scan(r.content, "exports")
                rows = [ln.split(",") for ln in r.content.decode("utf-8-sig").splitlines()[6:]]
                check(all(int(x[2]) >= 5 for x in rows if len(x) > 2 and x[2].isdigit()), "export movement: no route under 5 entries", u)
    # HQ: every export once more, scanned; the district monthly report
    for n in names:
        for fmt in ("csv", "xlsx"):
            e = S.export_list(hq, n, fmt)
            check("data" in e, f"export {n}.{fmt}: HQ", hq)
            if "data" in e:
                scan(e["data"], "exports")
    for d_ in districts:
        for lang in ("en", "te"):
            r = S.monthly_report(hq, month, district=d_, lang=lang)
            check("docx" in r, "monthly report: district, HQ", hq)
            if "docx" in r:
                scan(r["docx"], "reports")
    mv = S.insight_list(hq, "movement")
    check(all(r[2] >= 5 for r in mv.get("rows", [])), "list movement: no route under 5 entries", hq)
    return {"users": len(users), "accused_names_scanned_for": len(accused), "checks": checks, "leaks": len(leaks), "leak_list": leaks, "files_scanned": files, "features_on": len(registry.active())}


if __name__ == "__main__":
    from src import service as S_
    S_.configure(sys.argv[1])
    out = run(S_)
    if len(sys.argv) > 2:
        Path(sys.argv[2]).write_text(json.dumps({"note": "Run on a scratch copy of the test-data store. Counts and names of checks only.", **out}, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k != "leak_list"}))
    for x in out["leak_list"][:40]:
        print(x)
