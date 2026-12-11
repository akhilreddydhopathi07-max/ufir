"""UI v3 stage 5: the final browser pass, on INVENTED rows only (the unit tests' register plus tools/ui_v3_test_server.py --rich).
Never Department data.

    python tools/ui_v3_screenshots5.py           -> reports/ui/v3/stage5/*.png, stage5/telugu/*.png, stage5/axe_results.json
    (set UFIR_CHROME to chrome.exe or msedge.exe to use an installed browser instead)

Needs web/node_modules/axe-core (npm install in web/); axe is read from that file and injected, nothing is fetched.

Checks: AI components (every card equals the endpoint, counts per status, tiles and the chip filter, hidden when switched off);
audit log (count and newest rows equal the API per role, plain words with the stored value on hover, filters, paging, "Verify chain",
nothing written by viewing, filtering or verifying); the three layout fixes at 1366 px; unknown address, lists-not-built, stale and
load-failed messages; keyboard reach, focus ring, dialog focus trap and Escape; then every page for three roles, two languages and
two themes at 1366 px: it renders, no error box, no console error, no external request, no clipped label, and an axe run."""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "ui" / "v3" / "stage5"
AXE = ROOT / "web" / "node_modules" / "axe-core" / "axe.min.js"
PORT = 8013
BASE = f"http://127.0.0.1:{PORT}"
HEAD: dict = {}
ROLES = ("hq", "ds_eluru", "si_elr")
PAGES = ["/", "/cases", "/cases/{case}", "/forms", "/ask",
         "/review/pending-arrests", "/review/no-named-accused", "/review/repeat-accused", "/review/quantity", "/review/substance",
         "/review/shared-coordinates", "/review/charging", "/review/register-health",
         "/patterns/hotspots", "/patterns/where-next", "/patterns/belts", "/patterns/movement", "/patterns/groups", "/patterns/words",
         "/patterns/units", "/patterns/spikes", "/reports/scorecard", "/reports/monthly", "/reports/digest",
         "/trust/ai-components", "/trust/audit", "/no-such-page"]
CLIPPED = """() => { const out = [];
  for (const el of document.querySelectorAll('.tile .k, .tile .v, .chip, table.t th, .sidebar a, .sidebar button, .seg button, .btn, .crumbs span, .scopechip, h1')) {
    if (!el.offsetParent) continue;
    const cs = getComputedStyle(el);
    if (el.scrollWidth > el.clientWidth + 2 && cs.overflow !== 'visible' || (cs.textOverflow === 'ellipsis' && el.scrollWidth > el.clientWidth + 1))
      out.push((el.className || el.tagName) + ': ' + el.textContent.trim().slice(0, 50)); }
  const m = document.querySelector('#content') || document.body;
  if (document.documentElement.scrollWidth > window.innerWidth + 2) out.push('page scrolls sideways: ' + document.documentElement.scrollWidth);
  return out; }"""
ONE_ROW = """() => [...document.querySelectorAll('.tiles')].filter(t => t.children.length === 5 || t.children.length === 6)
  .map(t => new Set([...t.children].map(c => Math.round(c.getBoundingClientRect().top))).size)"""


def api(path: str, user: str = "hq", **params):
    q = "?" + urllib.parse.urlencode({k: v for k, v in params.items() if v is not None}) if params else ""
    try:
        return json.load(urllib.request.urlopen(urllib.request.Request(BASE + path + q, headers=HEAD[user])))
    except urllib.error.HTTPError as e:
        return {"_status": e.code}


def audit_head() -> int:
    return max(r["seq"] for r in api("/audit", limit=5)["rows"])


def n(x) -> str:
    return f"{x:,}"


def wait_up() -> None:
    for _ in range(160):
        try:
            urllib.request.urlopen(BASE + "/health", timeout=1)
            return
        except Exception:
            time.sleep(0.5)
    raise SystemExit("the test server did not start")


def main() -> int:
    from playwright.sync_api import sync_playwright
    if not AXE.exists():
        raise SystemExit("web/node_modules/axe-core is missing: run npm install in web/")
    (OUT / "telugu").mkdir(parents=True, exist_ok=True)
    srv = subprocess.Popen([sys.executable, str(ROOT / "tools" / "ui_v3_test_server.py"), "--port", str(PORT), "--rich"], cwd=ROOT)
    checks: list[tuple[str, bool, str]] = []
    axe_out: list[dict] = []
    try:
        wait_up()
        for u in json.load(urllib.request.urlopen(BASE + "/session/demo-users"))["users"]:
            HEAD[u["user_id"]] = {"X-Role": u["role"], "X-User": u["user_id"], **({"X-Jurisdiction": u["jurisdiction"]} if u["jurisdiction"] else {})}
        case = api("/case-list", "si_elr")["items"][0]["case_id"]
        for uid in ("si_elr", "hq"):                       # a few entries by officers, so the audit list has more than the build's own
            req = urllib.request.Request(BASE + "/ask", data=json.dumps({"question": "how many cases by offence type in 2026", "lang": "en"}).encode(),
                                         headers={**HEAD[uid], "Content-Type": "application/json"})
            urllib.request.urlopen(req).read()
        requests, errors = [], []
        with sync_playwright() as p:
            exe = os.environ.get("UFIR_CHROME")
            b = p.chromium.launch(executable_path=exe, args=["--no-sandbox"]) if exe else p.chromium.launch()

            def session(width, lang, dark=False):
                ctx = b.new_context(viewport={"width": width, "height": 1080}, accept_downloads=True)
                page = ctx.new_page()
                page.on("request", lambda r: requests.append(r.url))
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.on("console", lambda m: errors.append(page.url + " " + m.text) if m.type == "error" and "403" not in m.text and "404" not in m.text and "ERR_FAILED" not in m.text else None)

                def go(path, wait="#content h1"):
                    page.goto(BASE + "/app" + path + ("&" if "?" in path else "?") + f"lang={lang}")
                    page.wait_for_selector(wait, timeout=20000)
                    page.wait_for_load_state("networkidle")
                    if dark and page.evaluate("document.documentElement.dataset.theme") != "dark":
                        page.click(".header-tools .iconbtn")
                    page.wait_for_timeout(120)
                return ctx, page, go

            head0 = audit_head()
            # ---- 1. AI components
            comps = api("/ai-components")
            for lang in ("en", "te"):
                ctx, page, go = session(1366, lang)
                go("/trust/ai-components?user=hq", ".comp")
                cards = page.query_selector_all(".comp")
                bad = []
                for c, el in zip(comps["components"], cards):
                    got = [el.query_selector("h2").inner_text(), el.query_selector(".sl").inner_text()] + [el.query_selector(f'dd[data-f="{f}"]').inner_text() for f in ("method", "inputs", "result_2025", "result_2026", "limits", "never_uses")]
                    want = [c[f][lang] for f in ("name", "status_label", "method", "inputs", "result_2025", "result_2026", "limits", "never_uses")]
                    if [" ".join(x.split()) for x in got] != [" ".join(x.split()) for x in want]:
                        bad.append(c["key"])
                checks.append((f"AI components ({lang}): {len(cards)} cards, every text equal to the endpoint", len(cards) == len(comps["components"]) and not bad, str(bad)))
                checks.append((f"AI components ({lang}): the statement word for word", page.inner_text("#ai-statement").strip() == comps["statement"][lang], ""))
                cnt = lambda s: sum(1 for c in comps["components"] if c["status"] == s)  # noqa: E731
                want = [n(len(comps["components"]))] + [n(cnt(s)) for s in ("shown", "plain_count", "not_passed", "off", "study_only")]
                got = [x.inner_text() for x in page.query_selector_all(".tile .v")]
                checks.append((f"AI components ({lang}): tiles equal the counts per status", got == want, f"{got} vs {want}"))
                if lang == "en":
                    checks.append(("AI components: every status chip has a mark and words", all(el.query_selector(".stchip .ic").inner_text().strip() and el.query_selector(".sl").inner_text().strip() for el in cards), ""))
                    page.click(".tile >> nth=3"); page.wait_for_timeout(200)
                    st = [el.get_attribute("data-status") for el in page.query_selector_all(".comp")]
                    checks.append(("AI components: the 'Did not pass' tile filters the cards", st == ["not_passed"] * cnt("not_passed") and len(st) > 0, str(st)))
                    page.click(".filters .chip"); page.wait_for_timeout(200)
                    keys = [el.get_attribute("data-key") for el in page.query_selector_all(".comp")]
                    checks.append(("AI components: the chip shows exactly the components v2 lists as not shown", sorted(keys) == sorted(comps["not_shown"]), str(keys)))
                    st0 = api("/insights/status")
                    page.route(re.compile(r"/insights/status"), lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps({**st0, "features_on": [f for f in st0["features_on"] if f != "ai_components"]})))
                    go("/trust/ai-components?user=hq")
                    checks.append(("AI components switched off: no item in the sidebar, no card, no statement",
                                   page.locator(".comp").count() == 0 and page.locator("#ai-statement").count() == 0 and page.locator('.sidebar a[href$="/trust/ai-components"]').count() == 0, ""))
                ctx.close()

            # ---- 2. audit log
            ctx, page, go = session(1366, "en")
            for uid in ROLES:
                log = api("/audit", uid, limit=50)
                go(f"/trust/audit?user={uid}", "#au-count")
                page.wait_for_selector("#au-table, .rows-none")
                checks.append((f"{uid} audit log: the count equals the API ({n(log['total_visible'])})", page.inner_text("#au-count").startswith(f"{n(log['total_visible'])} entries visible to you"), page.inner_text("#au-count")))
                got = [int(r.get_attribute("data-seq")) for r in page.query_selector_all("#au-table tbody tr")][:10]
                checks.append((f"{uid} audit log: the newest ten rows are the API's", got == [r["seq"] for r in log["rows"]][:10], str(got)))
            go("/trust/audit?user=hq", "#au-table")
            body = page.inner_text("#au-table tbody")
            checks.append(("audit log: plain words, no stored codes in the cells", not re.search(r"ai_output|officer_action|legal_suggestion|auto_accepted|derived_output|insights_build", body), ""))
            checks.append(("audit log: the stored value is on hover", page.locator('#au-table .stored[title="ai_output"], #au-table .stored[title="query"]').count() > 0, ""))
            tcell = page.inner_text("#au-table tbody tr >> nth=0 >> td >> nth=1")
            checks.append(("audit log: time as '11 Dec 2026, 10:48', UTC in the header", bool(re.fullmatch(r"\d{1,2} [A-Z][a-z]{2} \d{4}, \d\d:\d\d", tcell)) and "UTC" in page.inner_text("#au-table thead"), tcell))
            checks.append(("audit log: v2's append-only note is visible", "Append-only" in page.inner_text("#au-note"), ""))
            page.click(".filters .chip >> nth=3"); page.wait_for_function("document.querySelector('#au-count')"); page.wait_for_load_state("networkidle")
            qn = api("/audit", "hq", event_type="query", limit=1)["total_visible"]
            checks.append(("audit log: the Questions chip lists the questions only", page.inner_text("#au-count").startswith(n(qn) + " ") and qn > 0, page.inner_text("#au-count")))
            page.click(".filters .chip >> nth=0"); page.select_option("#f-object", "fact"); page.wait_for_load_state("networkidle"); page.wait_for_timeout(200)
            fn = api("/audit", "hq", object_type="fact", limit=1)["total_visible"]
            checks.append(("audit log: the object select filters", page.inner_text("#au-count").startswith(n(fn) + " "), page.inner_text("#au-count")))
            page.select_option("#f-object", ""); page.wait_for_load_state("networkidle")
            page.click(".pager .btn >> nth=1"); page.wait_for_load_state("networkidle"); page.wait_for_timeout(200)
            p2 = [int(r.get_attribute("data-seq")) for r in page.query_selector_all("#au-table tbody tr")]
            checks.append(("audit log: page 2 is the API's second fifty", p2 == [r["seq"] for r in api("/audit", "hq", limit=50, offset=50)["rows"]], ""))
            page.click("#btn-verify"); page.wait_for_selector("#chain-line")
            line = page.inner_text("#chain-line")
            v = api("/audit/verify")
            checks.append(("Verify chain: 'Chain intact · N entries checked · <hash start>…'", f"Chain intact · {n(v['rows_checked'])} entries checked · {v['head_hash'][:16]}…" in line, line))
            checks.append(("viewing, filtering, paging and verifying wrote no audit entry", audit_head() == head0, f"{audit_head()} vs {head0}"))
            ctx.close()

            # ---- 3. the three fixes at 1366 px
            ctx, page, go = session(1366, "en")
            go("/reports/scorecard?user=hq&station=KVU", "#sc-head")
            checks.append(("scorecard at 1366 px: five tiles on one row", page.evaluate(ONE_ROW) == [1], str(page.evaluate(ONE_ROW))))
            tops = page.evaluate("() => ['#sc-pair1', '#sc-pair3'].map(s => [...document.querySelector(s).children].map(c => Math.round(c.getBoundingClientRect().top)))")
            checks.append(("scorecard at 1366 px: by year beside by offence type; belts beside where-next", all(len(t) == 2 and t[0] == t[1] for t in tops), str(tops)))
            checks.append(("scorecard: no 'Showing 1 to N of N' above tables that fit on one page", page.locator(".rowcount").count() == 0, ""))
            go("/review/pending-arrests?user=hq", "table.t")
            a = page.locator(".rowcount").count()
            go("/review/pending-arrests?user=hq&station=ELR", "table.t, .rows-none")
            checks.append(("the count line is hidden on an unfiltered one-page table and shown on a filtered one", a == 0 and (page.locator(".rowcount").count() == 1 or page.locator(".rows-none").count() == 1), f"{a}"))

            # ---- 4. states
            go("/no-such-page?user=hq", "#not-found")
            checks.append(("an unknown address: a page that says so, with a link to Home", page.locator("#not-found a").count() == 1, ""))
            for reason, words in (("missing", "have not been built"), ("stale", "built from a different register")):
                page.route(re.compile(r"/insights/status"), lambda r, _rq=None, reason=reason: r.fulfill(status=200, content_type="application/json", body=json.dumps({**api("/insights/status"), "ok": False, "reason": reason})))
                go("/review/pending-arrests?user=hq", ".alert")
                checks.append((f"review lists {reason}: v2's message, not a blank page", words in page.inner_text(".alert"), page.inner_text(".alert")[:90]))
                if reason == "missing":
                    page.screenshot(path=str(OUT / "07_lists_not_built_1366_en.png"))
                page.unroute(re.compile(r"/insights/status"))
            page.route(re.compile(r"/case-list"), lambda r: r.abort())
            go("/cases?user=hq", ".alert")
            checks.append(("a failed read: a short message, not a blank page or a raw error", "could not be loaded" in page.inner_text(".alert"), ""))
            page.unroute(re.compile(r"/case-list"))

            # ---- 5. keyboard
            go("/cases?user=hq", "table.t")
            seen, noring = set(), []
            for _ in range(45):
                page.keyboard.press("Tab")
                info = page.evaluate("""() => { const e = document.activeElement; const cs = getComputedStyle(e);
                    return [e.tagName + '.' + (e.className || '') + '#' + (e.id || '') + ':' + (e.textContent || '').trim().slice(0, 20), cs.outlineStyle !== 'none' && parseFloat(cs.outlineWidth) >= 2]; }""")
                seen.add(info[0])
                if not info[1]:
                    noring.append(info[0])
            checks.append((f"keyboard: Tab reaches the controls ({len(seen)} in 45 presses), each with a visible focus ring", len(seen) >= 30 and not noring, str(noring[:5])))
            months = sorted(r["key"] for r in api("/register/summary", "hq", group_by="month")["rows"])
            go(f"/forms?user=hq&station=ELR&from={months[-1]}-01&to={months[-1]}-28", "#des-open")
            page.focus("#des-open"); page.keyboard.press("Enter"); page.wait_for_selector("dialog[open]")
            inside = []
            for _ in range(25):
                page.keyboard.press("Tab")
                inside.append(page.evaluate("() => !!document.activeElement.closest('dialog[open]') || document.activeElement === document.body"))
            page.keyboard.press("Escape"); page.wait_for_timeout(200)
            checks.append(("dialog: Tab stays inside it and Escape closes it", all(inside) and page.locator("dialog[open]").count() == 0, ""))
            ctx.close()
            checks.append(("stage 5 checks so far wrote no audit entry", audit_head() == head0, f"{audit_head()} vs {head0}"))

            # ---- 6. every page, three roles, two languages, two themes, 1366 px
            axe_src = AXE.read_text(encoding="utf-8")
            broken, clipped, rows5, stage = [], [], [], []
            n_pages = 0
            for lang in ("en", "te"):
                for dark in (False, True):
                    ctx, page, go = session(1366, lang, dark)
                    for uid in ROLES:
                        for path in PAGES:
                            if path == "/patterns/units" and uid != "hq":
                                continue
                            go(path.replace("{case}", case) + "?user=" + uid)
                            n_pages += 1
                            text = page.inner_text("#content")
                            tagp = f"{uid} {path} {lang}{' dark' if dark else ''}"
                            if page.locator("#content h1").count() != 1 or len(text) < 40 or (page.locator('.alert[role="alert"]').count() and path != "/no-such-page"):
                                broken.append(tagp)
                            if "built in stage" in text or "దశ" in text and "UI v3" in text:
                                stage.append(tagp)
                            if any(x != 1 for x in page.evaluate(ONE_ROW)):
                                rows5.append(tagp)
                            if lang == "te":
                                c = page.evaluate(CLIPPED)
                                if c:
                                    clipped.append(f"{tagp}: {c[:3]}")
                                if uid == "hq" and not dark:
                                    name = "home" if path == "/" else path.strip("/").replace("/", "_").replace("{case}", "case")
                                    page.evaluate("""() => { const s = document.createElement('style'); s.id = 'shot-pin';
                                      s.textContent = '.header,.sidebar{position:absolute !important}'; document.head.appendChild(s); window.scrollTo(0, 0); }""")
                                    page.screenshot(path=str(OUT / "telugu" / f"{name}_1366_te.png"), full_page=True)
                                    page.evaluate("() => document.getElementById('shot-pin')?.remove()")
                            page.evaluate(axe_src)
                            res = page.evaluate("() => axe.run(document, { resultTypes: ['violations'] }).then(r => r.violations.map(v => ({ id: v.id, impact: v.impact, help: v.help, nodes: v.nodes.slice(0, 4).map(x => x.target.join(' ') + ' | ' + (x.any[0]?.message || x.failureSummary || '').slice(0, 160)), n: v.nodes.length })))")
                            for v in res:
                                axe_out.append({"page": path, "user": uid, "lang": lang, "theme": "dark" if dark else "light", **v})
                    ctx.close()
            checks.append((f"every page renders for three roles, two languages, two themes ({n_pages} page views)", not broken, str(broken[:6])))
            checks.append(("no page still shows a 'built in stage N' notice", not stage, str(stage[:3])))
            checks.append(("five or six tiles always sit on one row at 1366 px", not rows5, str(rows5[:4])))
            checks.append(("Telugu at 1366 px: no clipped label in tiles, chips, table headers, buttons or the sidebar; no sideways scroll", not clipped, " || ".join(clipped[:6])))
            kinds: dict = {}
            for v in axe_out:
                k = kinds.setdefault(v["id"], {"impact": v["impact"], "help": v["help"], "pages": set(), "themes": set(), "example": v["nodes"][0] if v["nodes"] else ""})
                k["pages"].add(v["page"]); k["themes"].add(v["theme"])
            (OUT / "axe_results.json").write_text(json.dumps({"page_views": n_pages, "violations": {i: {**k, "pages": sorted(k["pages"]), "themes": sorted(k["themes"])} for i, k in kinds.items()}}, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
            checks.append((f"axe on {n_pages} page views (light and dark): no colour-contrast failure", "color-contrast" not in kinds, str(kinds.get("color-contrast", {}).get("example", ""))))
            checks.append(("axe: no violation of any kind", not kinds, ", ".join(f"{i} ({k['impact']}, {len(k['pages'])} pages)" for i, k in kinds.items())))
            checks.append(("the whole pass wrote no audit entry", audit_head() == head0, f"{audit_head()} vs {head0}"))

            # ---- 7. screenshots
            for width in (1920, 1366):
                for lang in ("en", "te"):
                    for dark in ((False, True) if (width, lang) == (1920, "en") else (False,)):
                        ctx, page, go = session(width, lang, dark)
                        tag = f"{width}_{lang}" + ("_dark" if dark else "")

                        def shot(name, full=True):
                            page.evaluate("window.scrollTo(0, 0)")
                            if full:
                                page.evaluate("""() => { const s = document.createElement('style'); s.id = 'shot-pin';
                                  s.textContent = '.header,.sidebar{position:absolute !important}'; document.head.appendChild(s); window.scrollTo(0, 0); }""")
                                page.wait_for_timeout(200)
                            page.screenshot(path=str(OUT / f"{name}_{tag}.png"), full_page=full)
                            page.evaluate("() => document.getElementById('shot-pin')?.remove()")
                        go("/trust/ai-components?user=hq", ".comp")
                        shot("01_ai_components")
                        page.click(".filters .chip"); page.wait_for_timeout(200)
                        shot("02_ai_components_not_passed_or_off")
                        go("/trust/audit?user=hq", "#au-table")
                        page.click("#btn-verify"); page.wait_for_selector("#chain-line")
                        shot("03_audit_log_verified")
                        go("/trust/audit?user=si_elr&ev=query", "#au-count")
                        shot("04_audit_log_si_questions")
                        go("/reports/scorecard?user=hq&station=KVU", "#sc-head")
                        shot("05_scorecard")
                        go("/no-such-page?user=hq", "#not-found")
                        shot("06_unknown_address", full=False)
                        go("/?user=hq")
                        shot("08_home")
                        ctx.close()
            b.close()
        ext = [u for u in requests if not u.startswith(BASE) and not u.startswith("data:") and not u.startswith("blob:")]
        checks.append((f"external requests: {len(ext)} of {len(requests)}", not ext, str(ext[:3])))
        checks.append((f"page or console errors: {len(errors)}", not errors, str(errors[:3])))
    finally:
        srv.terminate()
    for name, ok, why in checks:
        print(("PASS  " if ok else "FAIL  ") + name + ("" if ok or not why else f"   [{why}]"))
    print(f"screenshots: {len(list(OUT.glob('*.png')))} in {OUT.relative_to(ROOT)}, {len(list((OUT / 'telugu').glob('*.png')))} in telugu/")
    print(f"{sum(1 for c in checks if c[1])} of {len(checks)} checks pass")
    return 0 if all(c[1] for c in checks) else 1


if __name__ == "__main__":
    sys.exit(main())
