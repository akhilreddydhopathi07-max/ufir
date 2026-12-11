"""UI v3 theme (the landing page's look in the app): screenshots and layout checks in a browser, on INVENTED data only
(tools/ui_v3_test_server.py --rich, the invented sample FIR in demo/new_fir/, a temporary New FIR store).

    python tools/ui_v3_theme_check.py            -> reports/ui/v3/theme/*.png and a printed PASS / FAIL list
    python tools/ui_v3_theme_check.py --before   -> only before_*.png (run against the build before the theme change)
    python tools/ui_v3_theme_check.py --hero F   -> only the headquarters Home screen at 1920 px, English, light, saved as F,
                                                    with the store chip and the footer line hidden in this script only
    (set UFIR_CHROME to chrome.exe or msedge.exe to use an installed browser)

Checked at 1366x768 and 1920x1080, in English and Telugu, light and dark: no sideways scrolling, no clipped text in pills,
tabs, chips, tags or buttons, a visible 3 px focus ring on every control, the app's own fonts in use, no console errors and
no request to another host. Nothing in the repository's data/ is read or written."""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "ui" / "v3" / "theme"
DEMO = ROOT / "demo" / "new_fir"
PORT = 8018
BASE = f"http://127.0.0.1:{PORT}"
CASE = "ELR_2026_1009"
SIZES = {1366: 768, 1920: 1080}

# In the page: text that does not fit its pill, tab, chip, tag or button (cut off, or running outside the window).
CLIPPED = """() => {
  const out = [];
  const sel = '.btn, .chip, .tag, .seg button, .tabs button, .badge, .stchip, .scope, .review-line, .review-note, .src-officer, .stepper li, .pill, .select';
  for (const e of document.querySelectorAll(sel)) {
    const r = e.getBoundingClientRect();
    if (!r.width || !r.height) continue;
    const cut = e.tagName !== 'SELECT' && (e.scrollWidth > e.clientWidth + 1 || e.scrollHeight > e.clientHeight + 1);
    let host = e.parentElement, hidden = false;
    while (host && host !== document.body) { const o = getComputedStyle(host); if (o.overflowX !== 'visible' && host.scrollWidth > host.clientWidth + 1) { hidden = true; break; } host = host.parentElement; }
    const off = !hidden && (r.right > window.innerWidth + 1 || r.left < -1);
    if (cut || off) out.push((e.className || e.tagName) + ': ' + (e.innerText || '').slice(0, 40));
  }
  return out;
}"""
# In the page, after one Tab press (so the browser shows keyboard focus): every control gets the 3 px ring in the focus colour.
FOCUS = """() => {
  const want = getComputedStyle(document.documentElement).getPropertyValue('--focus').trim().toLowerCase();
  const hex = (c) => { const m = c.match(/\\d+/g); return m ? '#' + m.slice(0, 3).map((x) => (+x).toString(16).padStart(2, '0')).join('') : c; };
  const bad = []; let n = 0;
  for (const e of document.querySelectorAll('a[href], button:not([disabled]), input:not([disabled]), select, summary, [tabindex="0"]')) {
    const r = e.getBoundingClientRect();
    if ((!r.width || !r.height) && !e.classList.contains('sr')) continue;
    if (e.closest('[hidden]')) continue;
    e.focus();
    if (document.activeElement !== e) continue;
    n++;
    if (e.classList.contains('pt')) { const s = getComputedStyle(e.querySelector('.ptshape')); if (hex(s.stroke) !== want) bad.push('pt'); continue; }
    const t = e.classList.contains('sr') && e.nextElementSibling ? e.nextElementSibling : e;
    const s = getComputedStyle(t);
    if (s.outlineStyle === 'none' || parseFloat(s.outlineWidth) < 3 || hex(s.outlineColor) !== want) bad.push((e.className || e.tagName) + ': ' + (e.innerText || e.id || '').slice(0, 30));
  }
  document.activeElement && document.activeElement.blur();
  return [n, bad];
}"""


def wait_up() -> None:
    for _ in range(240):
        try:
            urllib.request.urlopen(BASE + "/health", timeout=1)
            return
        except Exception:
            time.sleep(0.5)
    raise SystemExit("the test server did not start")


def main() -> int:
    from playwright.sync_api import sync_playwright
    before = "--before" in sys.argv
    hero = sys.argv[sys.argv.index("--hero") + 1] if "--hero" in sys.argv else None
    OUT.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="ufir_theme_"))
    env = {**os.environ, "UFIR_FEATURES_ON": "new_fir", "UFIR_INTAKE_DB": str(tmp / "intake.db")}
    srv = subprocess.Popen([sys.executable, str(ROOT / "tools" / "ui_v3_test_server.py"), "--port", str(PORT), "--rich"], cwd=ROOT, env=env)
    checks: list[tuple[str, bool, str]] = []
    errors: list[str] = []
    outside: list[str] = []
    views = 0
    try:
        wait_up()
        with sync_playwright() as p:
            exe = os.environ.get("UFIR_CHROME")
            b = p.chromium.launch(executable_path=exe, args=["--no-sandbox"]) if exe else p.chromium.launch()

            def session(width: int, lang: str, dark: bool = False):
                ctx = b.new_context(viewport={"width": width, "height": SIZES[width]})
                page = ctx.new_page()
                page.on("request", lambda r: outside.append(r.url) if urlparse(r.url).scheme in ("http", "https", "ws", "wss") and urlparse(r.url).netloc != f"127.0.0.1:{PORT}" else None)
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.on("console", lambda m: errors.append(page.url + " " + m.text) if m.type == "error" else None)

                def go(path: str, wait: str = "#content h1") -> None:
                    page.goto(BASE + "/app" + path + ("&" if "?" in path else "?") + f"lang={lang}")
                    page.wait_for_selector(wait, timeout=20000)
                    page.wait_for_load_state("networkidle")
                    if (page.evaluate("document.documentElement.dataset.theme") == "dark") != dark:
                        page.click(".header-tools .iconbtn, .login-tools .iconbtn")
                    page.evaluate("document.fonts.ready")
                    page.wait_for_timeout(200)

                def shot(name: str, full: bool = True) -> None:
                    page.evaluate("""() => { const s = document.createElement('style'); s.id = 'shot-pin';
                      s.textContent = '.header,.sidebar{position:absolute !important}'; document.head.appendChild(s); window.scrollTo(0, 0); }""")
                    page.wait_for_timeout(150)
                    page.screenshot(path=str(OUT / f"{name}_{width}_{lang}{'_dark' if dark else ''}.png"), full_page=full)
                    page.evaluate("() => document.getElementById('shot-pin')?.remove()")
                return ctx, page, go, shot

            if hero:                                            # stage C: the picture for the landing page's hero
                ctx, page, go, _ = session(1920, "en")
                page.set_viewport_size({"width": 1920, "height": 1216})     # the size landing/scripts/hero-images.py expects
                go("/?user=hq")
                # The register here is INVENTED, so the 'Department test data' chip and footer line would be wrong on the
                # landing page. They are hidden for this one picture, here in the script; the app itself is not changed.
                page.add_style_tag(content=".header-tools .badge, #page-footer { visibility: hidden !important; }")
                page.wait_for_timeout(300)
                page.screenshot(path=hero)
                ctx.close(); b.close()
                print("hero picture:", hero)
                return 0

            if before:
                ctx, page, go, shot = session(1366, "en")
                go("/login", ".login-card"); shot("before_signin")
                go("/?user=hq"); shot("before_home")
                go(f"/cases/{CASE}?tab=facts", ".tabs"); shot("before_register_case_facts")
                ctx.close(); b.close()
                print("before pictures written")
                return 0

            # ---- 1. the New FIR flow once (SI Eluru), for the step 2 and step 3 pictures and a registered case
            ctx, page, go, shot = session(1366, "en")
            go("/new-fir?user=si_elr", "#nf-step1")
            page.set_input_files("#nf-file", str(DEMO / "sample_fir_en.txt"))
            page.wait_for_selector("#nf-facts", timeout=60000)
            r2 = page.locator('#nf-facts tbody tr[data-field="seizure"]').first      # one correction and one added person, so the officer marks show
            r2.locator("button", has_text="Correct").click(); r2.locator("input").nth(1).fill("21"); r2.locator("button", has_text="Done").click()
            page.click("#nf-add-btn"); page.fill('.nf-add-in[data-k="name_as_written"]', "Added Person"); page.fill('.nf-add-in[data-k="village"]', "Gadarada"); page.click("#nf-add-ok")
            page.wait_for_timeout(200)
            shot("09_new_fir_step2_facts")
            checks.append(("New FIR step 2: 'corrected' and 'added by the officer' carry the officer's mark (solid green, tick)",
                           page.locator("#nf-facts .tag.officer").count() >= 1 and page.locator("#nf-facts .src-officer").count() >= 1, ""))
            page.click("#nf-next2"); page.wait_for_selector("#nf-step3")
            cand = page.locator("#nf-step3 .nf-cand").first
            dashed = cand.evaluate("e => getComputedStyle(e).borderTopStyle")
            cand.locator(".seg button").first.click(); page.wait_for_selector(".nf-logged")
            same = cand.locator('.seg button[aria-pressed="true"]').evaluate("e => [getComputedStyle(e).borderTopStyle, getComputedStyle(e, '::before').content]")
            checks.append(("New FIR step 3: a match candidate has the dashed blue outline; 'Same person' turns solid green with a tick",
                           dashed == "dashed" and same[0] == "solid" and "✓" in same[1], f"{dashed} {same}"))
            shot("10_new_fir_step3_already_known")
            page.click("#nf-next3"); page.wait_for_selector("#nf-step4")
            page.click("#nf-assign"); page.wait_for_selector("#nf-assigned")
            page.click("#nf-next4"); page.wait_for_selector("#nf-step5")
            page.click("#nf-register"); page.wait_for_selector("#rc-sum")
            rcase = urlparse(page.url).path.split("/")[-1]
            page.click("#rc-mark"); page.wait_for_timeout(600)
            ctx.close()

            hq, si = "user=hq", "user=si_elr"
            reg_tabs = [("facts", "05a_register_case_facts"), ("summary", "05b_register_case_summary"), ("sections", "05c_register_case_sections"),
                        ("persons", "05d_register_case_persons"), ("forms", "05e_register_case_forms")]
            rc_tabs = [("facts", "11a_registered_case_facts"), ("persons", "11b_registered_case_persons"), ("lifecycle", "11c_registered_case_life_cycle")]
            pages = [("01_signin", "/login", ".login-card", "all4"), ("02_home", f"/?{hq}", "#content h1", "all4"), ("03_cases", f"/cases?{hq}", "table.t", "en")]
            pages += [(name, f"/cases/{CASE}?tab={tab}&{hq}", ".tabs", "all4" if tab in ("facts", "sections") else "en") for tab, name in reg_tabs]
            pages += [("06_review_quantity", f"/review/quantity?{hq}", ".pageline", "en"), ("07_patterns_hotspots", f"/patterns/hotspots?{hq}", ".pageline", "en"),
                      ("08_forms", f"/forms?{hq}", "#content h1", "en"), ("08b_ask", f"/ask?{hq}", "#content h1", "en")]
            pages += [(name, f"/registered/{rcase}?tab={tab}&{si}", ".tabs", "all4" if tab in ("persons", "lifecycle") else "en") for tab, name in rc_tabs]
            pages += [("12_audit_log", f"/trust/audit?{hq}", "#content h1", "en")]

            # ---- 2. every page at both sizes, both languages, light and dark
            for width in SIZES:
                for lang in ("en", "te"):
                    for dark in (False, True):
                        ctx, page, go, shot = session(width, lang, dark)
                        tag = f"{width} {lang} {'dark' if dark else 'light'}"
                        wide, clipped, nofocus, controls, fonts = [], [], [], 0, set()
                        for name, path, wait, shots in pages:
                            go(path, wait)
                            views += 1
                            if name == "08b_ask" and width == 1366 and lang == "en" and not dark:      # one answered question, for the picture
                                chip = page.locator(".chip.suggestion").first
                                if chip.count():
                                    chip.click(); page.wait_for_selector(".bubble.answer", timeout=30000); page.wait_for_timeout(300)
                                    st = page.locator(".bubble.answer").first.evaluate("e => getComputedStyle(e).borderTopStyle")
                                    checks.append(("Ask: an answer has the dashed blue outline", st == "dashed", st))
                            sw = page.evaluate("[document.documentElement.scrollWidth, window.innerWidth]")
                            if sw[0] > sw[1]:
                                wide.append(f"{name} {sw}")
                            clipped += [f"{name}: {x}" for x in page.evaluate(CLIPPED)]
                            page.keyboard.press("Tab")
                            n, bad = page.evaluate(FOCUS)
                            controls += n
                            nofocus += [f"{name}: {x}" for x in bad]
                            fonts |= set(page.evaluate("[...document.fonts].filter(f => f.status === 'loaded').map(f => f.family.replace(/[\"']/g, ''))"))
                            take = width == 1366 and ((lang == "en" and not dark) or (shots == "all4" and ((lang == "en" and dark) or (lang == "te" and not dark))))
                            if take:
                                page.evaluate("window.scrollTo(0, 0)")
                                shot(name)
                        checks.append((f"{tag}: no sideways scrolling on {len(pages)} pages", not wide, "; ".join(wide[:3])))
                        checks.append((f"{tag}: no clipped text in pills, tabs, chips, tags or buttons", not clipped, "; ".join(clipped[:4])))
                        checks.append((f"{tag}: a 3 px focus ring in the focus colour on every control ({controls})", controls > 100 and not nofocus, "; ".join(nofocus[:4])))
                        need = "Noto Sans Telugu" if lang == "te" else "Manrope"
                        checks.append((f"{tag}: the app's own font is in use ({need})", need in fonts, str(sorted(fonts))))
                        ctx.close()

            # ---- 3. the marks, the band and the sign-in link, once (1366, English, light)
            ctx, page, go, shot = session(1366, "en")
            go(f"/cases/{CASE}?tab=sections&{hq}", ".sugg")
            checks.append(("register case, Sections: every suggestion has the dashed blue outline", page.evaluate("[...document.querySelectorAll('.sugg')].every(e => getComputedStyle(e).borderTopStyle === 'dashed')"), ""))
            go(f"/review/quantity?{hq}", ".review-line")
            checks.append(("review list: the 'for review' tag has the dashed blue outline", page.locator(".review-line").evaluate("e => getComputedStyle(e).borderTopStyle") == "dashed", ""))
            band = page.evaluate("""() => { const b = document.querySelector('.page-band').getBoundingClientRect(); const t = document.querySelector('table.t, .plot, .tiles');
                return [getComputedStyle(document.querySelector('.page-band')).backgroundImage !== 'none', t ? t.getBoundingClientRect().top >= b.bottom : true,
                        getComputedStyle(document.body).backgroundImage === 'none', getComputedStyle(document.querySelector('.main')).backgroundImage === 'none']; }""")
            checks.append(("the sky wash is behind the page header only: tables and charts start below it, the page itself is plain", all(band), str(band)))
            go(f"/registered/{rcase}?tab=lifecycle&{si}", "#rc-timeline")
            done = page.evaluate("[...document.querySelectorAll('#rc-timeline li.done')].map(e => [getComputedStyle(e).borderTopStyle, e.querySelector('.dot').textContent])")
            checks.append((f"registered case, Life cycle: steps marked done are solid green with a tick ({len(done)})", len(done) >= 2 and all(s == "solid" and "✓" in d for s, d in done), str(done)))
            go(f"/registered/{rcase}?tab=persons&{si}", "#rcd-persons")
            pers = page.evaluate("[getComputedStyle(document.querySelector('#rcd-persons .nf-cand')).borderTopStyle, getComputedStyle(document.querySelector('.rcd-decided.same')).borderTopStyle, getComputedStyle(document.querySelector('.rcd-decided.same b'), '::before').content]")
            checks.append(("registered case, Persons: the candidate is dashed blue, the 'Same person' decision solid green with a tick", pers[0] == "dashed" and pers[1] == "solid" and "✓" in pers[2], str(pers)))
            go(f"/registered/{rcase}?tab=facts&{si}", "#rcd-facts")
            checks.append(("registered case, Facts: corrected, added and accepted facts carry the officer's mark", page.locator("#rcd-facts .src-officer").count() >= 2, str(page.locator("#rcd-facts .src-officer").count())))
            ctx.close()
            ctx, page, go, shot = session(1366, "te")           # a fresh window: not signed in
            page.goto(BASE + "/app/login?lang=te"); page.wait_for_selector("#about-link")
            href = page.get_attribute("#about-link", "href")
            checks.append(("sign-in: the link 'About u-FIR' leads back to / in the same language", href == "/?lang=te", str(href)))
            page.goto(BASE + "/app/login?user=si_elr&lang=te"); page.wait_for_selector(".header"); page.wait_for_load_state("networkidle")
            checks.append(("sign-in: ?user= and ?lang= still work", page.evaluate("document.documentElement.lang") == "te" and page.locator(".profile").count() == 1, page.url))
            ctx.close()
            b.close()
        checks.append((f"page or console errors: {len(errors)} on {views} page views", not errors, "; ".join(errors[:3])))
        checks.append((f"requests to another host: {len(outside)}", not outside, "; ".join(outside[:3])))
    finally:
        srv.terminate()
    bad = [c for c in checks if not c[1]]
    for name, ok, note in checks:
        print(("PASS  " if ok else "FAIL  ") + name + (f"   [{note}]" if note and not ok else ""))
    print(f"\n{len(checks) - len(bad)} of {len(checks)} checks pass; pictures in {OUT}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
