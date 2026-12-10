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
    for f in (dist / "assets").iterdir():
        text = f.read_text(encoding="utf-8")
        assert not re.search(r"@import|url\(\s*['\"]?(?:https?:)?//|fonts\.googleapis|unpkg|jsdelivr|cdnjs|tile\.openstreetmap", text), f.name
