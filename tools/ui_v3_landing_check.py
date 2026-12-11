"""The landing page at the front door (GET /), checked in a browser on INVENTED data only (tools/ui_v3_test_server.py --rich).

    python tools/ui_v3_landing_check.py [prefix]     -> reports/ui/v3/landing/<prefix>*.png and a printed PASS / FAIL list
    prefix defaults to "a_". Set UFIR_CHROME to chrome.exe or msedge.exe to use an installed browser.
    Set UFIR_LANDING_DIST to check a build in another folder before it replaces landing/dist.

Checked at 390 and 1366 px wide, in English and Telugu: the page and every file it asks for load, nothing is asked of another
host, no console errors, no sideways scrolling, the agreed wording is on the page, "Talk to us" is hidden, and "See the demo"
lands on the app's sign-in in the same language. Opening the page writes no audit entry. Nothing in the repository's data/ is read."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "ui" / "v3" / "landing"
PORT = 8015
BASE = f"http://127.0.0.1:{PORT}"
EN_SENTENCE = "u-FIR is designed to run, and to keep the case records, inside the Department's own data centre. Today's prototype runs on one laptop, offline."
EN_PILL = "Designed for the Department's data centre"
FOOTER = "Built by CittaAI for the u-FIR challenge."
CAPTION = "The headquarters Home screen from the working prototype, taken on an invented register."


def wait_up() -> None:
    for _ in range(240):
        try:
            urllib.request.urlopen(BASE + "/health", timeout=1)
            return
        except Exception:
            time.sleep(0.5)
    raise SystemExit("the test server did not start")


def status(path: str) -> int:
    try:
        return urllib.request.urlopen(BASE + path, timeout=5).status
    except urllib.error.HTTPError as e:
        return e.code


def audit_head() -> int:
    req = urllib.request.Request(BASE + "/audit?limit=1", headers={"X-Role": "HQ", "X-User": "hq"})
    return json.load(urllib.request.urlopen(req))["rows"][0]["seq"]


def main() -> int:
    from playwright.sync_api import sync_playwright
    prefix = sys.argv[1] if len(sys.argv) > 1 else "a_"
    widths = [390, 1366] + ([1280, 1920] if prefix != "a_" else [])
    OUT.mkdir(parents=True, exist_ok=True)
    srv = subprocess.Popen([sys.executable, str(ROOT / "tools" / "ui_v3_test_server.py"), "--port", str(PORT), "--rich"], cwd=ROOT, env=dict(os.environ))
    checks: list[tuple[str, bool, str]] = []

    def check(name: str, ok: bool, note: str = "") -> None:
        checks.append((name, bool(ok), note))

    try:
        wait_up()
        head0 = audit_head()
        with sync_playwright() as p:
            exe = os.environ.get("UFIR_CHROME")
            browser = p.chromium.launch(executable_path=exe) if exe else p.chromium.launch()
            for width in widths:
                height = {390: 844, 1280: 720, 1366: 768, 1920: 1080}[width]
                for lang in ("en", "te"):
                    tag = f"{width} {lang}"
                    ctx = browser.new_context(viewport={"width": width, "height": height}, reduced_motion="reduce")
                    page = ctx.new_page()
                    errors: list[str] = []
                    outside: list[str] = []
                    failed: list[str] = []
                    kinds: set[str] = set()
                    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
                    page.on("pageerror", lambda e: errors.append(str(e)))
                    page.on("request", lambda r: outside.append(r.url) if urlparse(r.url).scheme in ("http", "https", "ws", "wss") and urlparse(r.url).netloc != f"127.0.0.1:{PORT}" else None)

                    def on_response(r):
                        if r.status >= 400:
                            failed.append(f"{r.status} {r.url}")
                        kinds.add(Path(urlparse(r.url).path).suffix)
                    page.on("response", on_response)
                    page.on("requestfailed", lambda r: failed.append("failed " + r.url))

                    page.goto(BASE + "/")
                    page.wait_for_load_state("networkidle")
                    if lang == "te":                          # switch with the page's own control (inside the menu on a phone)
                        btn = page.locator('[data-lang="te"]:visible').first
                        if btn.count() == 0:
                            page.locator("[data-menu-toggle]").click()
                            btn = page.locator('[data-lang="te"]:visible').first
                        btn.click()
                        if page.locator("#menu:visible").count():
                            page.keyboard.press("Escape")
                        page.reload()                         # the choice survives a reload
                        page.wait_for_load_state("networkidle")
                    page.evaluate("document.fonts.ready")
                    total = page.evaluate("document.documentElement.scrollHeight")
                    for y in range(0, total, height // 2):    # walk the page so every lazy image is asked for
                        page.evaluate(f"window.scrollTo(0, {y})")
                        page.wait_for_timeout(60)
                    page.wait_for_load_state("networkidle")
                    page.evaluate("window.scrollTo(0, 0)")
                    page.wait_for_timeout(250)

                    check(f"{tag}: page language is {lang}", page.evaluate("document.documentElement.lang") == lang)
                    check(f"{tag}: style sheet, script, font and images loaded, none failed",
                          not failed and {".css", ".js", ".woff2", ".webp"} <= kinds, "; ".join(failed[:3]) or str(sorted(kinds)))
                    imgs = page.evaluate("[...document.images].filter(i => i.getClientRects().length).map(i => [i.currentSrc, i.complete && i.naturalWidth > 0])")
                    check(f"{tag}: every image on show is drawn ({len(imgs)})", imgs and all(ok for _, ok in imgs), str([s for s, ok in imgs if not ok][:3]))
                    font = "Noto Sans Telugu" if lang == "te" else "Manrope"
                    fams = page.evaluate("[...document.fonts].filter(f => f.status === 'loaded').map(f => f.family.replace(/[\"']/g, ''))")
                    check(f"{tag}: the page's own font is in use ({font})", font in fams, str(sorted(set(fams))))
                    check(f"{tag}: no request to another host", not outside, "; ".join(outside[:3]))
                    check(f"{tag}: no console errors", not errors, "; ".join(errors[:3]))
                    sw = page.evaluate("[document.documentElement.scrollWidth, window.innerWidth]")
                    check(f"{tag}: no sideways scrolling", sw[0] <= sw[1], str(sw))
                    talk = page.locator("[data-talk]")
                    check(f"{tag}: 'Talk to us' is hidden ({talk.count()} controls)", talk.count() == 4 and page.locator("[data-talk]:visible").count() == 0)
                    body = page.inner_text("body")
                    if lang == "en":
                        check(f"{tag}: data-centre sentence and pill as agreed", EN_SENTENCE in body and EN_PILL in body and "Inside the Department's data centre" not in body)
                        check(f"{tag}: footer line and hero caption", FOOTER in body and CAPTION in body)
                    else:
                        te = page.evaluate("[...document.querySelectorAll('.trust-text, .trust-pill span')].map(e => [e.textContent, e.getAttribute('data-te')])")
                        check(f"{tag}: Telugu shown for the data-centre sentence and pill",
                              any("ల్యాప్‌టాప్" in t for t, _ in te) and all(t == d for t, d in te if d) and EN_PILL not in body)
                    # for the pictures only: decode every image now, so a tall full-page picture never catches one undrawn
                    page.evaluate("document.querySelectorAll('img').forEach(i => { i.decoding = 'sync'; i.loading = 'eager'; })")
                    page.evaluate("Promise.all([...document.images].map(i => i.decode().catch(() => 0)))")
                    page.wait_for_timeout(500)
                    page.screenshot(path=str(OUT / f"{prefix}landing_{width}_{lang}_top.png"))
                    page.screenshot(path=str(OUT / f"{prefix}landing_{width}_{lang}_full.png"), full_page=True)
                    trust = page.locator(".trust-text").nth(2)
                    trust.scroll_into_view_if_needed()
                    page.wait_for_timeout(400)
                    page.screenshot(path=str(OUT / f"{prefix}landing_{width}_{lang}_trust.png"))
                    if prefix != "a_" and width >= 1280:      # the hero's floating cards and role tags sit inside the hero, on screen
                        page.evaluate("window.scrollTo(0, 0)")
                        boxes = page.evaluate("""[...document.querySelectorAll('.float-card, [class*="role-tag"], .hero-tag')].filter(e => e.getClientRects().length).map(e => { const r = e.getBoundingClientRect(); return [Math.round(r.left), Math.round(r.right), Math.round(r.top), Math.round(r.bottom)]; })""")
                        check(f"{tag}: hero cards and tags inside the window ({len(boxes)})", boxes and all(l >= 0 and r <= width for l, r, _, _ in boxes), str(boxes))

                    # hand-off: "See the demo" opens the app's sign-in in the same language
                    page.evaluate("window.scrollTo(0, 0)")
                    demo = page.locator("[data-demo]:visible").first
                    demo.click()
                    page.wait_for_url("**/app/**")
                    page.wait_for_selector(".login-card")
                    page.wait_for_load_state("networkidle")
                    url = urlparse(page.url)
                    check(f"{tag}: 'See the demo' lands on the app sign-in (opened as /app/) with lang={lang}",
                          url.path in ("/app/", "/app/login") and f"lang={lang}" in url.query and page.evaluate("document.documentElement.lang") == lang
                          and page.locator(".account").count() >= 1, page.url)
                    page.screenshot(path=str(OUT / f"{prefix}handoff_signin_{width}_{lang}.png"))
                    check(f"{tag}: still no request to another host or console error after the hand-off", not outside and not errors, "; ".join((outside + errors)[:3]))
                    ctx.close()
            browser.close()
        check("opening the page wrote no audit entry", audit_head() == head0, f"{head0} -> {audit_head()}")
        check("/app/ still returns the app", status("/app/") == 200 and status("/app/cases") == 200)
        check("components.html and telugu-strings.csv are not served", status("/components.html") == 404 and status("/telugu-strings.csv") == 404)
        check("API routes answer as before (/health, /session/demo-users, /docs)", status("/health") == 200 and status("/session/demo-users") == 200 and status("/docs") == 200)
    finally:
        srv.terminate()
    bad = [c for c in checks if not c[1]]
    for name, ok, note in checks:
        print(("PASS  " if ok else "FAIL  ") + name + (f"   [{note}]" if note and not ok else ""))
    print(f"\n{len(checks) - len(bad)} of {len(checks)} passed; screenshots in {OUT}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
