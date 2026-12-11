"""UI v3 (web/): the three read-only endpoints the single-page app adds, on the invented register of test_p18. No test data is read.
They take the caller from the same three headers as every other endpoint, return what the service returns, and write nothing."""
import sqlite3

import pytest

from test_p18 import reg  # noqa: F401  (invented register)

pytest.importorskip("httpx")
STUB = {"restricted", "district", "message", "message_te"}


def _head(reg_):
    con = sqlite3.connect(reg_["db"])
    n = con.execute("SELECT MAX(seq) FROM audit_log").fetchone()[0]
    con.close()
    return n


@pytest.fixture()
def api(reg):  # noqa: F811
    from fastapi.testclient import TestClient
    from src.api.main import app                             # importing the app selects the default store ...
    reg["S"].configure(reg["db"])                            # ... so point the service back at the invented register
    return TestClient(app)


def test_demo_users_is_the_sign_in_list_and_nothing_more(reg, api):  # noqa: F811
    S = reg["S"]
    r = api.get("/session/demo-users")                       # no headers: this is the list the login page shows
    assert r.status_code == 200
    body = r.json()
    assert set(body) == {"store", "users"} and set(body["store"]) == {"kind", "label"}
    assert body["store"] == {"kind": "register", "label": S.store_info()["label"]}
    assert all(set(u) == {"user_id", "title", "role", "jurisdiction"} for u in body["users"])
    assert {u["user_id"]: (u["role"], u["jurisdiction"], u["title"]) for u in body["users"]} == {k: tuple(v) for k, v in S.DEMO_USERS.items()}
    assert not any(u["role"] == "CI" for u in body["users"])  # the circle view is not offered on the register


def test_overview_and_summary_equal_the_service_for_each_role(reg, api):  # noqa: F811
    S, h0 = reg["S"], _head(reg)
    ds_id = next(k for k, v in S.DEMO_USERS.items() if v[0] == "DS")
    district = S.DEMO_USERS[ds_id][1]
    for headers, user in (({"X-Role": "HQ"}, reg["hq"]), ({"X-Role": "DS", "X-Jurisdiction": district}, S.make_user("DS", district)),
                          ({"X-Role": "SI", "X-Jurisdiction": "ELR"}, reg["si"])):
        ov = api.get("/overview", headers=headers)
        assert ov.status_code == 200 and ov.json()["total"] == S.overview(user)["total"]
        for g in ("station", "offence", "month", "year", "district"):
            got = api.get(f"/register/summary?group_by={g}", headers=headers)
            want = S.register_summary(user, g)
            assert got.status_code == 200 and got.json()["rows"] == want["rows"] and got.json()["total"] == want["total"], (headers, g)
    hq, si = api.get("/overview", headers={"X-Role": "HQ"}).json(), api.get("/overview", headers={"X-Role": "SI", "X-Jurisdiction": "ELR"}).json()
    assert si["total"]["cases"] < hq["total"]["cases"] and {r["key"] for r in si["by_station"]} == {"Eluru"}
    one = api.get("/register/summary?group_by=month&station=ELR", headers={"X-Role": "HQ"}).json()
    assert one["total"] == si["total"]                        # HQ filtered to a station sees that station's figures
    assert _head(reg) == h0                                   # reads write nothing


def test_si_asking_for_another_station_gets_the_stub_only(reg, api):  # noqa: F811
    h0 = _head(reg)
    for g in ("station", "month", "offence"):
        r = api.get(f"/register/summary?group_by={g}&station=NZD", headers={"X-Role": "SI", "X-Jurisdiction": "ELR"})
        assert r.status_code == 403
        body = r.json()
        assert body["restricted"] is True and set(body) <= STUB and "rows" not in body and "total" not in body
    assert _head(reg) == h0


def test_headers_are_required_and_bad_input_is_refused(api):
    assert api.get("/overview").status_code == 422
    assert api.get("/register/summary").status_code == 422
    assert api.get("/overview", headers={"X-Role": "XX"}).status_code == 401
    assert api.get("/overview", headers={"X-Role": "SI", "X-Jurisdiction": "NOPE"}).status_code == 401
    assert api.get("/register/summary?group_by=person", headers={"X-Role": "HQ"}).status_code == 422


def test_the_built_app_is_served_under_app_and_loads_nothing_from_outside(api):
    import pathlib
    import re
    dist = pathlib.Path(__file__).resolve().parents[1] / "web" / "dist"
    if not (dist / "index.html").exists():
        pytest.skip("web/dist is not built")
    home = api.get("/app/")
    assert home.status_code == 200 and "text/html" in home.headers["content-type"] and '<div id="root">' in home.text
    for deep in ("/app/login", "/app/cases/ELR_2026_1001", "/app/review/pending-arrests"):      # deep links load the app; the data still needs the headers
        assert api.get(deep).text == home.text
    assets = re.findall(r'(?:src|href)="(/app/assets/[^"]+)"', home.text)
    assert assets and all(api.get(a).status_code == 200 for a in assets)
    assert api.get("/app/../requirements.txt").status_code in (200, 404) and "fastapi" not in api.get("/app/%2e%2e/requirements.txt").text
    assert not re.search(r'(?:src|href)="(?:https?:)?//', home.text)                             # no CDN, no external font
    files = sorted((dist / "assets").iterdir())
    assert {f.suffix for f in files} <= {".js", ".css", ".woff2"}                                # the script, the style sheet and the app's own font files
    for f in files:
        if f.suffix == ".woff2":                                                                # a font stored in the app (binary): it is served, nothing to scan
            assert api.get("/app/assets/" + f.name).status_code == 200
            continue
        text = f.read_text(encoding="utf-8")
        assert not re.search(r"@import|url\(\s*['\"]?(?:https?:)?//|fonts\.googleapis|unpkg|jsdelivr|cdnjs|tile\.openstreetmap", text), f.name


# ------------------------------------------------------------------------------------------------ stage 2: the case list and the case page
ELR = {"X-Role": "SI", "X-Jurisdiction": "ELR", "X-User": "si_elr"}
NZD = {"X-Role": "SI", "X-Jurisdiction": "NZD", "X-User": "si_nzd"}
HQ = {"X-Role": "HQ", "X-User": "hq"}


def _page_reads(api, cid, h):
    """Every request the v3 case page makes for one case, all five tabs and every preview. Returns the responses."""
    out = [api.get(f"/cases/{cid}", params={"lang": "en"}, headers=h), api.get(f"/cases/{cid}/facts", headers=h), api.get(f"/cases/{cid}/legal", headers=h),
           api.get(f"/cases/{cid}/charging", headers=h), api.get(f"/cases/{cid}/forms", headers=h), api.get(f"/cases/{cid}/checklist", headers=h)]
    if out[0].status_code == 200:
        out += [api.get("/documents/" + d["doc_id"], headers=h) for d in out[0].json()["meta"]["documents"]]
    for f in (out[4].json().get("forms", []) if out[4].status_code == 200 else [{"form": "fir", "accused": None}]):
        for a in (f["accused"] or [None]):
            out.append(api.get(f"/cases/{cid}/forms/{f['form']}/preview", params={"accused": a["index"]} if a else {}, headers=h))
    return out


def test_case_list_is_the_v2_list_with_the_offence_type(reg, api):  # noqa: F811
    from src.insights import views as V
    S, h0 = reg["S"], _head(reg)
    for h, user in ((HQ, reg["hq"]), (ELR, reg["si"]), (NZD, reg["nzd"])):
        got = api.get("/case-list", headers=h).json()
        want = S.list_cases(user, limit=100000)                                   # what v2's list reads
        assert got["total"] == want["total"] == len(got["items"])
        assert [{k: v for k, v in x.items() if k != "nature"} for x in got["items"]] == want["items"]
        nature = {r["case_id"]: r["nature"] for r in V.case_refs(user, [x["case_id"] for x in want["items"]])}
        assert all(x["nature"] == nature[x["case_id"]] and x["nature"] for x in got["items"])
        assert all(user.sees(x["case_id"]) for x in got["items"])
        assert [x["fir_date"] for x in got["items"]] == sorted((x["fir_date"] for x in got["items"]), reverse=True)        # newest first
    assert len(api.get("/case-list", headers=ELR).json()["items"]) < len(api.get("/case-list", headers=HQ).json()["items"])
    assert api.get("/case-list").status_code == 422 and _head(reg) == h0


def test_si_opening_another_stations_case_gets_the_stub_and_no_content(reg, api):  # noqa: F811
    h0 = _head(reg)
    theirs = next(c for c in reg["ids"].values() if c.startswith("NZD_"))
    con = sqlite3.connect(reg["db"])
    words = {r[0] for r in con.execute("SELECT cr_no FROM register_cases WHERE case_id=?", (theirs,))} | {"Test Accused", "Sampleveedhi"}
    con.close()
    for r in _page_reads(api, theirs, ELR) + [api.get(f"/cases/{theirs}/leads", headers=ELR), api.get(f"/documents/{theirs}/register_text.txt", headers=ELR),
                                              api.post(f"/cases/{theirs}/forms/fir", headers=ELR), api.post(f"/cases/{theirs}/case-file", headers=ELR)]:
        assert r.status_code == 403, r.request.url
        body = r.json()
        assert body["restricted"] is True and set(body) <= STUB | {"decision_blocked"}, r.request.url
        assert not any(w in r.text for w in words), r.request.url                 # no case content
    assert _head(reg) == h0                                                      # a refused generate writes nothing
    assert all(r.status_code == 200 for r in _page_reads(api, theirs, NZD)[:3])   # the own station's SI does see it


def test_viewing_writes_nothing_and_generating_writes_exactly_one_entry(reg, api):  # noqa: F811
    h0 = _head(reg)
    mine = next(c for c in reg["ids"].values() if c.startswith("ELR_") and api.get(f"/cases/{c}/forms", headers=ELR).json()["forms"])
    api.get("/case-list", headers=ELR)
    reads = _page_reads(api, mine, ELR)
    assert all(r.status_code == 200 for r in reads) and len(reads) >= 8
    assert _head(reg) == h0                                                      # the list, the case, every tab and every preview
    form = api.get(f"/cases/{mine}/forms", headers=ELR).json()["forms"][0]["form"]
    g = api.post(f"/cases/{mine}/forms/{form}", headers=ELR)
    assert g.status_code == 200 and g.content[:2] == b"PK"
    assert _head(reg) == h0 + 1 and int(g.headers["X-Audit-Seq"]) == h0 + 1 and g.headers["X-Layout"] in ("department", "rebuilt")
    _page_reads(api, mine, ELR)
    assert _head(reg) == h0 + 1                                                  # looking again writes nothing
    z = api.post(f"/cases/{mine}/case-file", headers=ELR)
    assert z.status_code == 200 and z.content[:2] == b"PK" and int(z.headers["X-Forms"]) >= 1
    assert _head(reg) == h0 + 2 and int(z.headers["X-Audit-Seq"]) == h0 + 2      # ONE entry for the whole batch
    ck = api.get(f"/cases/{mine}/checklist", headers=ELR).json()
    assert ck.get("case_file_seq") == h0 + 2 and _head(reg) == h0 + 2


# ------------------------------------------------------------------------------------------------ stage 3: review lists and patterns
LIST_READS = ["/review/pending-arrests", "/review/no-accused", "/review/repeat-accused", "/review/quantity", "/review/substance", "/review/shared-coordinates",
              "/review/shared-coordinates?heavy_only=true", "/review/register-health", "/charging/unusual", "/patterns/where-next?limit=200",
              "/patterns/where-next?kind=cell&limit=200", "/patterns/belts", "/patterns/movement", "/patterns/words/brand", "/patterns/words/hazard", "/patterns/spikes"]


def _case_ids(body) -> set:
    """Every case ID anywhere in a response."""
    out = set()
    if isinstance(body, dict):
        for k, v in body.items():
            if k in ("case_id",) and isinstance(v, str):
                out.add(v)
            elif k in ("case_ids", "cases") and isinstance(v, list) and all(isinstance(x, str) for x in v):
                out |= set(v)
            else:
                out |= _case_ids(v)
    elif isinstance(body, list):
        for x in body:
            out |= _case_ids(x)
    return out


def test_stage3_reads_write_nothing_and_an_si_sees_only_the_own_station(reg, api):  # noqa: F811
    h0 = _head(reg)
    theirs = [c for c in reg["ids"].values() if c.startswith("NZD_")]
    mine = [c for c in reg["ids"].values() if c.startswith("ELR_")]
    for url in LIST_READS + ["/stations", "/hotspots/ranked", "/review/notes", "/export-lists", "/patterns/groups", "/insights/status"]:
        r = api.get(url, headers=ELR)
        assert r.status_code == 200, url
        assert not (_case_ids(r.json()) - set(mine)), url                    # no other station's case anywhere in the answer
        body = {k: v for k, v in r.json().items() if k != "districts"}       # /patterns/spikes carries the station-to-district map, no case data
        assert "NZD" not in str(body) and "Nuzvid" not in str(body), url
        if "?" not in url and url.startswith(("/review/", "/patterns/", "/charging/")) and url != "/review/notes" and url != "/patterns/groups":
            s = api.get(url, params={"station": "NZD"}, headers=ELR)          # asking for another station by name: the stub only
            assert s.status_code == 403 and set(s.json()) <= STUB, url
    assert [x["code"] for x in api.get("/stations", headers=ELR).json()["stations"]] == ["ELR"]
    assert api.get("/case-refs", params={"ids": ",".join(theirs)}, headers=ELR).json() == {"cases": []}
    got = api.get("/case-refs", params={"ids": ",".join(mine + theirs)}, headers=ELR).json()["cases"]
    assert {x["case_id"] for x in got} == set(mine) and [x["date"] for x in got] == sorted((x["date"] for x in got), reverse=True)
    assert api.get("/case-refs", params={"ids": ",".join(["X"] * 201)}, headers=ELR).status_code == 422
    for c in theirs:
        r = api.get(f"/cases/{c}/description", headers=ELR)
        assert r.status_code == 403 and set(r.json()) <= STUB and "seized" not in r.text
        r = api.get("/patterns/spikes/cases", params={"station": "NZD", "nature": "Illicitly Distilled - Liquor", "end": "2026-09-30"}, headers=ELR)
        assert r.status_code == 403
    flagged = api.get("/review/quantity", headers=ELR).json()["rows"][0]["case_id"]
    assert api.get(f"/cases/{flagged}/description", headers=ELR).json()["text"]          # the stored description of a flagged case
    assert api.get("/patterns/unit-yield", headers=ELR).status_code == 403                 # HQ only
    assert "unit_yield" not in {x["name"] for x in api.get("/export-lists", headers=ELR).json()["lists"]}
    assert "unit_yield" in {x["name"] for x in api.get("/export-lists", headers=HQ).json()["lists"]}
    assert api.get("/patterns/words/source", headers=HQ).status_code == 404               # switched off stays off
    for c in api.get("/hotspots/ranked", headers=ELR).json()["clusters"]:
        assert set(c["stations"]) <= {"ELR"}
    mv = api.get("/patterns/movement", headers=HQ).json()
    assert all(f["entries"] >= mv["min_flow"] == 5 for f in mv["flows"])               # a route under 5 entries never reaches the page
    assert _head(reg) == h0                                                              # viewing writes nothing


def test_stage3_an_export_writes_exactly_one_entry(reg, api):  # noqa: F811
    h0 = _head(reg)
    r = api.post("/exports/pending", params={"format": "csv"}, headers=ELR)
    assert r.status_code == 200 and int(r.headers["X-Audit-Seq"]) == h0 + 1 and _head(reg) == h0 + 1
    assert int(r.headers["X-Rows"]) == len(api.get("/lists/pending", headers=ELR).json()["rows"])
    assert "NZD" not in r.content.decode("utf-8-sig")
    x = api.post("/exports/movement", params={"format": "xlsx"}, headers=HQ)
    assert x.status_code == 200 and x.content[:2] == b"PK" and _head(reg) == h0 + 2
    refused = api.post("/exports/pending", params={"format": "csv", "station": "NZD"}, headers=ELR)
    assert refused.status_code == 403 and _head(reg) == h0 + 2                            # a refused export writes nothing


# ------------------------------------------------------------------------------------------------ stage 4: forms, reports, Ask u-FIR
def test_stage4_reads_write_nothing_and_an_si_gets_only_the_stub_for_another_station(reg, api):  # noqa: F811
    h0 = _head(reg)
    month = max(r["key"] for r in api.get("/register/summary", params={"group_by": "month"}, headers=ELR).json()["rows"])
    y, m = month.split("-")
    period = {"start": f"{month}-01", "end": f"{month}-28"}
    for url, params in (("/reports/scorecard", {}), ("/reports/scorecard/ELR", {}), ("/reports/monthly", {"month": month, "station": "ELR"}),
                        ("/reports/digest", {}), ("/forms/destruction/preview", {"station": "ELR", **period}), ("/ask/examples", {})):
        r = api.get(url, params=params, headers=ELR)
        assert r.status_code == 200, url
        assert "NZD" not in r.text and "Nuzvid" not in r.text, url
    assert [s["code"] for s in api.get("/reports/scorecard", headers=ELR).json()["stations"]] == ["ELR"]
    for url, params in (("/reports/scorecard/NZD", {}), ("/reports/monthly", {"month": month, "station": "NZD"}), ("/reports/digest", {"station": "NZD"}),
                        ("/forms/destruction/preview", {"station": "NZD", **period})):
        r = api.get(url, params=params, headers=ELR)
        assert r.status_code == 403 and set(r.json()) <= STUB, url
    for url, params in (("/reports/monthly", {"month": month, "station": "NZD"}), ("/forms/destruction", {"station": "NZD", **period}),
                        ("/exports/digest_pending", {"format": "csv", "station": "NZD"})):
        r = api.post(url, params=params, headers=ELR)
        assert r.status_code == 403 and set(r.json()) <= STUB, url
    own = api.get("/reports/monthly", params={"month": month, "station": "ELR"}, headers=ELR).json()
    dist = api.get("/reports/monthly", params={"month": month, "district": "Eluru"}, headers=ELR).json()   # the own district: still only the own station's counts
    assert dist["total"] == own["total"] and dist["offence"] == own["offence"]
    assert _head(reg) == h0                                                                      # viewing and every refusal write nothing


def test_stage4_each_logged_action_writes_exactly_one_entry(reg, api):  # noqa: F811
    h0 = _head(reg)
    month = max(r["key"] for r in api.get("/register/summary", params={"group_by": "month"}, headers=ELR).json()["rows"])
    f = api.post("/forms/destruction", params={"station": "ELR", "start": f"{month}-01", "end": f"{month}-30"}, headers=ELR)
    assert f.status_code == 200 and f.content[:2] == b"PK" and int(f.headers["X-Audit-Seq"]) == h0 + 1 and _head(reg) == h0 + 1
    r = api.post("/reports/monthly", params={"month": month, "station": "ELR", "lang": "te"}, headers=ELR)
    assert r.status_code == 200 and r.content[:2] == b"PK" and int(r.headers["X-Audit-Seq"]) == h0 + 2 and _head(reg) == h0 + 2
    e = api.post("/exports/digest_pending", params={"format": "csv"}, headers=ELR)
    assert e.status_code == 200 and int(e.headers["X-Audit-Seq"]) == h0 + 3 and _head(reg) == h0 + 3
    a = api.post("/ask", json={"question": "how many cases by offence type in 2026", "lang": "en"}, headers=ELR).json()
    assert a["recognised"] and a["audit_seq"] == h0 + 4 and _head(reg) == h0 + 4
    assert sum(x["cases"] for x in a["items"]) == sum(1 for c in reg["ids"].values() if c.startswith("ELR_2026"))
    theirs = next(c for c in reg["ids"].values() if c.startswith("NZD_"))
    b = api.post("/ask", json={"question": f"sections suggested for {theirs}", "lang": "en"}, headers=ELR).json()
    assert b.get("restricted") and not b.get("items") and "seized" not in str(b.get("lines")) and _head(reg) == h0 + 5      # the red box, logged once


def test_stage5_trust_pages_read_and_verify_write_nothing_and_keep_the_role_scope(reg, api):  # noqa: F811
    """AI components and the audit log: the endpoints return what the service returns; viewing, filtering, paging and verifying the
    chain write nothing; an SI's audit list is the service's list for that SI and never holds an entry scoped outside the station."""
    import json
    S = reg["S"]
    api.post("/ask", json={"question": "how many cases by offence type in 2026", "lang": "en"}, headers=ELR)     # something of the SI's to list
    api.post("/ask", json={"question": "how many cases by offence type in 2026", "lang": "en"}, headers={"X-Role": "HQ"})
    h0 = _head(reg)
    comps = api.get("/ai-components", headers=ELR)
    want = json.loads(json.dumps(S.ai_components()))
    assert comps.status_code == 200 and comps.json() == want
    assert "No language model is used today. Scanned FIRs are not processed today." in want["statement"]["en"]
    assert all(c["status"] != "shown" for c in want["components"] if c["key"] in want["not_shown"])
    for headers, user in ((ELR, reg["si"]), ({"X-Role": "HQ"}, reg["hq"])):
        for params in ({}, {"event_type": "query"}, {"object_type": "query"}, {"event_type": "ai_output", "object_type": "fact"}, {"limit": 50, "offset": 50}):
            got = api.get("/audit", params=params, headers=headers)
            kw = {"limit": params.get("limit", 100), "offset": params.get("offset", 0), "object_type": params.get("object_type"), "event_type": params.get("event_type")}
            assert got.status_code == 200 and got.json() == json.loads(json.dumps(S.audit_log(user, **kw))), (headers, params)
    si, hq = api.get("/audit", params={"limit": 1000}, headers=ELR).json(), api.get("/audit", params={"limit": 1000}, headers={"X-Role": "HQ"}).json()
    assert 0 < si["total_visible"] < hq["total_visible"] and si["not_in_your_jurisdiction"] > 0
    assert all(set(json.loads(r["scope_stations"])) <= {"ELR"} for r in si["rows"])          # nothing scoped outside the SI's station
    seqs = [r["seq"] for r in hq["rows"]]
    assert seqs == sorted(seqs, reverse=True)                                                 # newest first
    v = api.get("/audit/verify", headers=ELR).json()
    assert v["ok"] and v["rows_checked"] == h0 and v["head_seq"] == h0
    assert _head(reg) == h0                                                                   # viewing, filtering and verifying wrote nothing
