"""UI v3 screenshots and browser checks on the INVENTED register of the unit tests (never Department data).

    pip install playwright && python -m playwright install chromium
    python tools/ui_v3_screenshots.py            -> reports/ui/v3/stage1/*.png and a printed check list
    (set UFIR_CHROME to chrome.exe or msedge.exe to use an installed browser instead)

Starts tools/ui_v3_test_server.py, opens every stage-1 screen at 1920 and 1366 px in English and Telugu, records every
request the browser makes (any host other than the local server fails the run) and reads the Home tiles back for each role."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "ui" / "v3" / "stage1"
PORT = 8010
BASE = f"http://127.0.0.1:{PORT}"


def wait_up() -> None:
    for _ in range(120):
        try:
            urllib.request.urlopen(BASE + "/health", timeout=1)
            return
        except Exception:
            time.sleep(0.5)
    raise SystemExit("the test server did not start")


def main() -> int:
    from playwright.sync_api import sync_playwright
    OUT.mkdir(parents=True, exist_ok=True)
    srv = subprocess.Popen([sys.executable, str(ROOT / "tools" / "ui_v3_test_server.py"), "--port", str(PORT)], cwd=ROOT)
    try:
        wait_up()
        users = json.load(urllib.request.urlopen(BASE + "/session/demo-users"))["users"]
        ds = next(u["user_id"] for u in users if u["role"] == "DS")
        si = "si_elr"
        requests, errors, tiles = [], [], {}
        with sync_playwright() as p:
            exe = os.environ.get("UFIR_CHROME")          # an installed Chrome or Edge, where Playwright's own Chromium cannot run
            b = p.chromium.launch(executable_path=exe, args=["--no-sandbox"]) if exe else p.chromium.launch()
            for width in (1920, 1366):
                for lang in ("en", "te"):
                    ctx = b.new_context(viewport={"width": width, "height": 1080})
                    page = ctx.new_page()
                    page.on("request", lambda r: requests.append(r.url))
                    page.on("pageerror", lambda e: errors.append(str(e)))
                    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)

                    def shot(name, full=True):
                        page.wait_for_load_state("networkidle")
                        page.wait_for_timeout(250)
                        page.screenshot(path=str(OUT / f"{name}_{width}_{lang}.png"), full_page=full)

                    page.goto(f"{BASE}/app/login?lang={lang}")
                    page.wait_for_selector(".account")
                    shot("01_login")
                    for uid, name in (("hq", "02_home_hq"), (ds, "03_home_district"), (si, "04_home_si")):
                        page.goto(f"{BASE}/app/?user={uid}&lang={lang}")
                        page.wait_for_selector(".tile")
                        page.wait_for_selector(".rcard .v")
                        shot(name)
                        if width == 1920 and lang == "en":
                            tiles[uid] = [x.inner_text() for x in page.query_selector_all(".tile .v")]
                    # dark theme, sidebar unpinned, a screen from a later stage, the profile menu
                    page.goto(f"{BASE}/app/?user=hq&lang={lang}")
                    page.wait_for_selector(".tile")
                    page.click(".header-tools .iconbtn")
                    shot("05_home_hq_dark")
                    page.click(".pinrow button")
                    shot("06_home_hq_dark_unpinned", full=False)
                    page.click(".pinrow button")
                    page.click(".header-tools .iconbtn")
                    page.click("a.navitem[href='/app/review/pending-arrests']")
                    page.click(".profile > button")
                    shot("07_later_stage_and_profile", full=False)
                    ctx.close()
            b.close()
        external = sorted({u for u in requests if not u.startswith(BASE) and not u.startswith("data:")})
        print(f"screenshots: {len(list(OUT.glob('*.png')))} in {OUT.relative_to(ROOT)}")
        print(f"requests made by the browser: {len(requests)}; external: {len(external)} {external}")
        print(f"page or console errors: {len(errors)} {errors[:5]}")
        print("home tiles read from the screen:", json.dumps(tiles, ensure_ascii=False))
        return 1 if external or errors else 0
    finally:
        srv.terminate()


if __name__ == "__main__":
    raise SystemExit(main())
