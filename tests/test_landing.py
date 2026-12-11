"""The landing page (landing/dist) at the front door: GET / returns the page and /assets/... the files it asks for.
It needs no sign-in, reads no store and writes no audit entry; /app and every API route stay as they were.
Runs on the invented register of test_p18. No test data is read."""
import os
import re
import sqlite3
from pathlib import Path

import pytest

from test_p18 import reg  # noqa: F401  (invented register)

pytest.importorskip("httpx")
ROOT = Path(__file__).resolve().parents[1]
DIST = Path(os.environ.get("UFIR_LANDING_DIST") or ROOT / "landing" / "dist").resolve()   # the same folder the app serves
pytestmark = pytest.mark.skipif(not (DIST / "index.html").is_file(), reason="landing/dist is not built")


def _head(reg_):
    con = sqlite3.connect(reg_["db"])
    n = con.execute("SELECT MAX(seq) FROM audit_log").fetchone()[0]
    con.close()
    return n


@pytest.fixture()
def api(reg):  # noqa: F811
    from fastapi.testclient import TestClient
    from src.api.main import app
    reg["S"].configure(reg["db"])
    return TestClient(app)


def _asked_for():
    """Every file the built page and its style sheet ask for, as paths under the site root."""
    html = (DIST / "index.html").read_text(encoding="utf-8")
    css = (DIST / "assets" / "css" / "site.css").read_text(encoding="utf-8")
    paths = set(re.findall(r'(?:src|href)="(assets/[^"#?]+)"', html))
    for srcset in re.findall(r'srcset="([^"]+)"', html):
        paths |= {part.strip().split()[0] for part in srcset.split(",") if part.strip().startswith("assets/")}
    paths |= {"assets/fonts/" + f for f in re.findall(r"url\(\.\./fonts/([^)]+)\)", css)}
    return html, sorted(paths)


def test_front_door_returns_the_page_without_sign_in_and_writes_nothing(reg, api):  # noqa: F811
    head = _head(reg)
    r = api.get("/")                                         # no headers at all
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/html")
    assert r.headers["cache-control"] == "no-cache"
    assert r.text == (DIST / "index.html").read_text(encoding="utf-8")
    assert _head(reg) == head


def test_every_file_the_page_asks_for_loads(reg, api):  # noqa: F811
    html, paths = _asked_for()
    kinds = {".css": "text/css", ".js": "javascript", ".woff2": "font/woff2", ".webp": "image/webp", ".svg": "image/svg+xml"}
    assert {Path(p).suffix for p in paths} == set(kinds)     # style sheet, script, fonts, images and the icon are all asked for
    for p in paths:
        r = api.get("/" + p)
        assert r.status_code == 200, p
        assert kinds[Path(p).suffix] in r.headers["content-type"], p
        assert r.content == (DIST / p).read_bytes(), p
    # nothing on the page points at another host
    assert not re.findall(r'(?:src|href|srcset|action)="(?:https?:)?//', html)


def test_page_content_as_agreed(reg, api):  # noqa: F811
    html = api.get("/").text
    demo = re.findall(r'<a\b[^>]*\bdata-demo\b[^>]*>', html)
    assert demo and all('href="/app/"' in a for a in demo)   # "See the demo" opens the app's sign-in
    talk = re.findall(r'<a\b[^>]*\bdata-talk\b[^>]*>', html)
    assert talk and all(re.search(r"\shidden[\s>]", a) for a in talk)   # no contact address yet: both controls are hidden
    assert "Built by CittaAI for the u-FIR challenge." in html
    assert "Designed for the Department's data centre" in html
    assert "Today's prototype runs on one laptop, offline." in html
    assert "Inside the Department's data centre" not in html and "records stay, inside" not in html


def test_other_files_in_the_folder_are_not_served(reg, api):  # noqa: F811
    for p in ("/components.html", "/telugu-strings.csv", "/index.html", "/assets/../components.html", "/assets/", "/assets/css/", "/assets/css/site.css.map"):
        assert api.get(p).status_code == 404, p


def test_app_and_api_routes_are_as_before(reg, api):  # noqa: F811
    from src.api.main import app
    paths = [getattr(r, "path", "") for r in app.routes]
    # the landing routes are the only ones at / and under /assets, so no API route is shadowed
    assert paths.count("/") == 1 and [p for p in paths if p.startswith("/assets")] == ["/assets/{path:path}"]
    web = ROOT / "web" / "dist" / "index.html"
    if web.is_file():
        for p in ("/app", "/app/", "/app/cases"):
            r = api.get(p)
            assert r.status_code == 200 and r.text == web.read_text(encoding="utf-8"), p
        asset = re.search(r'/app/assets/[^"]+\.js', web.read_text(encoding="utf-8")).group(0)
        assert api.get(asset).status_code == 200
    assert api.get("/health").status_code == 200
    assert api.get("/session/demo-users").status_code == 200
    assert api.get("/openapi.json").status_code == 200
    spec = api.get("/openapi.json").json()["paths"]
    assert "/" not in spec and not [p for p in spec if p.startswith("/assets")]
    assert api.get("/cases").status_code in (401, 403, 422) or api.get("/cases").status_code == 200   # unchanged by the landing page: still answered by the API
    assert "text/html" not in api.get("/cases").headers.get("content-type", "")
