"""UI v3 screenshots and browser checks on the INVENTED register of the unit tests (never Department data).

    pip install playwright && python -m playwright install chromium
    python tools/ui_v3_screenshots.py            -> reports/ui/v3/stage2/*.png and a printed check list
    (set UFIR_CHROME to chrome.exe or msedge.exe to use an installed browser instead)

Starts tools/ui_v3_test_server.py and opens every screen built so far at 1920 and 1366 px in English and Telugu (light, and one
set in dark). It records every request the browser makes (any host other than the local server fails the run), compares what the
screens show with what the API returns for the same user, checks that an SI who opens another station's case by its address sees
the restricted box and nothing else, and - on this invented register only - generates one form and one case file and checks that
each wrote exactly one audit entry while everything before it wrote none."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "ui" / "v3" / "stage2"
PORT = 8010
BASE = f"http://127.0.0.1:{PORT}"
HEAD = {"hq": {"X-Role": "HQ", "X-User": "hq"}, "si_elr": {"X-Role": "SI", "X-Jurisdiction": "ELR", "X-User": "si_elr"},
        "si_nzd": {"X-Role": "SI", "X-Jurisdiction": "NZD", "X-User": "si_nzd"}}


def api(path: str, user: str = "hq", **params):
    q = "?" + urllib.parse.urlencode(params) if params else ""
    return json.load(urllib.request.urlopen(urllib.request.Request(BASE + path + q, headers=HEAD[user])))


def audit_head() -> int:
    return max(r["seq"] for r in api("/audit", limit=5)["rows"])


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
    checks: list[tuple[str, bool, str]] = []
    try:
        wait_up()
        users = api("/session/demo-users")["users"]
        ds = next(u["user_id"] for u in users if u["role"] == "DS")
        HEAD[ds] = {"X-Role": "DS", "X-Jurisdiction": next(u["jurisdiction"] for u in users if u["user_id"] == ds), "X-User": ds}
        mine = api("/case-list", "si_elr")["items"]
        theirs = api("/case-list", "si_nzd")["items"][0]["case_id"]
        case = next(c["case_id"] for c in mine if c["n_accused"] and any(f["accused"] for f in api(f"/cases/{c['case_id']}/forms", "si_elr")["forms"]))
        head0 = audit_head()
        requests, errors = [], []
        with sync_playwright() as p:
            exe = os.environ.get("UFIR_CHROME")          # an installed Chrome or Edge, where Playwright's own Chromium cannot run
            b = p.chromium.launch(executable_path=exe, args=["--no-sandbox"]) if exe else p.chromium.launch()

            def session(width, lang, dark=False):
                ctx = b.new_context(viewport={"width": width, "height": 1080})
                page = ctx.new_page()
                page.on("request", lambda r: requests.append(r.url))
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.on("console", lambda m: errors.append(m.text) if m.type == "error" and "403" not in m.text else None)
                tag = f"{width}_{lang}" + ("_dark" if dark else "")

                def go(path, wait):
                    page.goto(BASE + "/app" + path + ("&" if "?" in path else "?") + f"lang={lang}")
                    page.wait_for_selector(wait)
                    page.wait_for_load_state("networkidle")
                    if dark and page.evaluate("document.documentElement.dataset.theme") != "dark":
                        page.click(".header-tools .iconbtn")
                    page.wait_for_timeout(200)

                def shot(name, full=True):
                    if full:
                        page.evaluate("window.scrollTo(0, 0)")
                        page.wait_for_timeout(100)
                    page.screenshot(path=str(OUT / f"{name}_{tag}.png"), full_page=full)
                return ctx, page, go, shot

            for width in (1920, 1366):
                for lang in ("en", "te"):
                    for dark in ((False, True) if (width, lang) == (1920, "en") else (False,)):
                        ctx, page, go, shot = session(width, lang, dark)
                        go("/?user=hq", ".rcard .v")
                        page.hover(".bars .barcol:nth-child(3) button")
                        shot("01_home_hq_bar_hovered", full=False)
                        page.click(".profile > button")
                        shot("02_profile_menu", full=False)
                        go("/cases?user=hq", "table.t tbody tr")
                        shot("03_cases_hq")
                        go("/cases?user=si_elr&year=2026", "table.t tbody tr")
                        shot("04_cases_si_year_filter")
                        page.click("table.t tbody tr >> nth=0")
                        page.wait_for_selector(".sumcard")
                        go(f"/cases/{case}?user=si_elr", ".doc mark")
                        page.hover("table.t tbody tr >> nth=1")
                        shot("05_case_facts")
                        go(f"/cases/{case}?user=si_elr&tab=summary", ".sentence")
                        shot("06_case_summary")
                        go(f"/?user=si_elr&case={case}&tab=legal", ".sugg")              # the v2-style link
                        shot("07_case_sections")
                        page.click(".switch input")
                        page.click(".sugg .btn >> nth=0")
                        page.wait_for_selector("dialog[open]")
                        shot("08_statute_dialog", full=False)
                        go(f"/cases/{case}?user=si_elr&tab=persons", ".tabs")
                        shot("09_case_persons")
                        go(f"/cases/{case}?user=si_elr&tab=forms", "#checklist")
                        page.wait_for_selector(".formcard .btn:not([disabled])")
                        shot("10_case_forms")
                        page.click(".formcard[data-form='fir'] .btn")
                        page.wait_for_selector("dialog[open] table.t")
                        shot("11_form_preview", full=False)
                        go(f"/cases/{theirs}?user=si_elr", ".restricted")
                        shot("12_other_station_restricted", full=False)
                        ctx.close()

            # ---- checks, once (1920, English)
            ctx, page, go, shot = session(1920, "en")
            go(f"/cases/{theirs}?user=si_elr&tab=forms", ".restricted")
            body = page.inner_text("#content")
            there = api(f"/cases/{theirs}", "si_nzd")["meta"]
            checks.append(("SI opens another station's case by its address: restricted box, no summary card, no tabs, no Cr. No.",
                           page.locator(".restricted").count() == 1 and page.locator(".sumcard").count() == 0 and page.locator(".tabs").count() == 0
                           and there["cr_no"] not in body, ""))
            for uid in ("hq", ds, "si_elr"):
                want = api("/case-list", uid)
                go(f"/cases?user={uid}", "#case-count")
                line = page.inner_text("#case-count")
                checks.append((f"{uid}: list count on screen equals the API", f"of {want['total']:,}" in line, line))
                y = max(c["fir_date"][:4] for c in want["items"])
                n = sum(1 for c in want["items"] if c["fir_date"].startswith(y))
                go(f"/cases?user={uid}&year={y}", "#case-count")
                checks.append((f"{uid}: count with a year filter equals the API", f"of {n:,}" in page.inner_text("#case-count"), page.inner_text("#case-count")))
                for cid in [c["case_id"] for c in want["items"]][:3]:
                    lg, fx = api(f"/cases/{cid}/legal", uid), api(f"/cases/{cid}/facts", uid)["facts"]
                    go(f"/cases/{cid}?user={uid}&tab=sections", ".charged-box")
                    acc = sum(1 for f in fx if f["field"] == "person" and (f["value"] or {}).get("role") == "accused")
                    core = [s for s in lg["suggestions"] if s["tier"] == "core" and s["role"] in ("prohibition", "penalty")]
                    ok = (page.inner_text("#sc-charged") == lg["charged"]["charged"] and page.inner_text("#sc-accused") == str(acc)
                          and page.inner_text(".charged-box .big") == lg["charged"]["charged"] and page.locator(".sugg").count() == len(core)
                          and [x.inner_text() for x in page.query_selector_all(".sugg .cite")] == [s["citation"] for s in core])
                    page.click(".switch input")
                    ok = ok and page.locator(".sugg").count() == len(lg["suggestions"])
                    checks.append((f"{uid}: a case page's charged sections, accused count and suggestions equal the API", ok, ""))
            checks.append(("no audit entry written by any page, tab, dialog or preview so far", audit_head() == head0, f"head {audit_head()}"))
            # ---- the two logged actions, on this invented register only
            go(f"/cases/{case}?user=si_elr&tab=forms", ".formcard .btn:not([disabled])")
            page.click(".formcard[data-form='fir'] .btn")
            page.wait_for_selector("#btn-generate")
            page.click("#btn-generate")
            page.wait_for_selector("#gen-line")
            line = page.inner_text("#gen-line")
            checks.append(("generating one form writes exactly one entry, and the screen names it", audit_head() == head0 + 1 and f"{head0 + 1:,}" in line, line))
            shot("13_form_generated", full=False)
            page.click("dialog[open] header .btn")
            page.click("#btn-casefile")
            page.wait_for_selector("#cf-line")
            line = page.inner_text("#cf-line")
            checks.append(("generating the case file writes exactly one entry for the batch", audit_head() == head0 + 2 and f"{head0 + 2:,}" in line, line))
            page.wait_for_load_state("networkidle")
            shot("14_case_file_and_checklist")
            ctx.close()
            b.close()
        external = sorted({u for u in requests if not u.startswith(BASE) and not u.startswith("data:") and not u.startswith("blob:")})
        checks.append((f"external requests: {len(external)} of {len(requests)}", not external, " ".join(external)))
        checks.append((f"page or console errors: {len(errors)}", not errors, " | ".join(errors[:3])))
        print(f"screenshots: {len(list(OUT.glob('*.png')))} in {OUT.relative_to(ROOT)}")
        for name, ok, note in checks:
            print(("PASS  " if ok else "FAIL  ") + name + (f"   [{note}]" if note and not ok else ""))
        return 0 if all(ok for _, ok, _ in checks) else 1
    finally:
        srv.terminate()


if __name__ == "__main__":
    raise SystemExit(main())
