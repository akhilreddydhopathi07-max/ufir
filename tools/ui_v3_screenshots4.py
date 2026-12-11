"""UI v3 stage 4: screenshots and browser checks of Department forms, Reports and Ask u-FIR (and the stage-3 fixes), on INVENTED rows
only (the unit tests' register plus tools/ui_v3_test_server.py --rich). Never Department data.

    python tools/ui_v3_screenshots4.py           -> reports/ui/v3/stage4/*.png and a printed PASS / FAIL list
    (set UFIR_CHROME to chrome.exe or msedge.exe to use an installed browser instead)

Checks: the scorecard, monthly preview, digest and destruction figures on screen equal the API for HQ, a district officer and an SI;
viewing every page writes no audit entry; one generated form, one report, one export and one question each write exactly one;
?ask=<question> asks once, leaves the address, and neither a reload nor the back button asks again; a question about another
station's case shows the red box and no content; the page says no language model is used; zero external requests."""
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
OUT = ROOT / "reports" / "ui" / "v3" / "stage4"
PORT = 8012
BASE = f"http://127.0.0.1:{PORT}"
HEAD: dict = {}
Q_COUNTS, Q_RULE = "how many cases by offence type in 2026", "what does section 8 of the Prohibition Act say"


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
    OUT.mkdir(parents=True, exist_ok=True)
    srv = subprocess.Popen([sys.executable, str(ROOT / "tools" / "ui_v3_test_server.py"), "--port", str(PORT), "--rich"], cwd=ROOT)
    checks: list[tuple[str, bool, str]] = []
    try:
        wait_up()
        for u in json.load(urllib.request.urlopen(BASE + "/session/demo-users"))["users"]:
            HEAD[u["user_id"]] = {"X-Role": u["role"], "X-User": u["user_id"], **({"X-Jurisdiction": u["jurisdiction"]} if u["jurisdiction"] else {})}
        theirs = next(x["case_id"] for x in api("/case-list", "si_nzd")["items"])
        q_restricted = f"sections suggested for {theirs}"
        requests, errors = [], []
        with sync_playwright() as p:
            exe = os.environ.get("UFIR_CHROME")
            b = p.chromium.launch(executable_path=exe, args=["--no-sandbox"]) if exe else p.chromium.launch()

            def session(width, lang, dark=False):
                ctx = b.new_context(viewport={"width": width, "height": 1080}, accept_downloads=True)
                page = ctx.new_page()
                page.on("request", lambda r: requests.append(r.url))
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.on("console", lambda m: errors.append(m.text) if m.type == "error" and "403" not in m.text else None)

                def go(path, wait):
                    page.goto(BASE + "/app" + path + ("&" if "?" in path else "?") + f"lang={lang}")
                    page.wait_for_selector(wait, timeout=20000)
                    page.wait_for_load_state("networkidle")
                    if dark and page.evaluate("document.documentElement.dataset.theme") != "dark":
                        page.click(".header-tools .iconbtn")
                    page.wait_for_timeout(150)
                return ctx, page, go

            # ---- 1. viewing writes nothing; screen equals the API (1920, English)
            head0 = audit_head()
            ctx, page, go = session(1920, "en")
            for uid in ("hq", "ds_eluru", "si_elr"):
                sts = api("/reports/scorecard", uid)["stations"]
                for s in sts[:2]:
                    sc = api(f"/reports/scorecard/{s['code']}", uid)
                    go(f"/reports/scorecard?user={uid}&station={s['code']}", "#sc-head")
                    want = [n(sc["cases"]["total"]), n(round(sc["seizures"]["litres"])), f"{sc['seizures']['kgs']:,.1f}", n(sc["seizures"]["vehicles"]),
                            f"{n(sc['arrests']['arrested'])} / {n(sc['arrests']['to_be_arrested'])}"]
                    got = [x.inner_text() for x in page.query_selector_all(".tile .v")]
                    checks.append((f"{uid} scorecard {s['code']}: five tiles as the API", got == want, f"{got} vs {want}"))
                    checks.append((f"{uid} scorecard {s['code']}: belts and where-next blocks only when the API has them",
                                   (page.locator("#sc-belts").count() == 1) == (sc["belts"] is not None) and (page.locator("#sc-next").count() == 1) == (sc["where_next"] is not None), ""))
                months = sorted(r["key"] for r in api("/register/summary", uid, group_by="month")["rows"])
                mr = api("/reports/monthly", uid, month=months[-1], station=sts[0]["code"])
                go(f"/reports/monthly?user={uid}", "#mr-head")
                rc = page.locator("table.t tbody tr").count()      # the count line is hidden when a table fits on one page (stage 5)
                checks.append((f"{uid} monthly preview, latest month: {len(mr['offence'])} offence rows + total", rc == len(mr['offence']) + 1, str(rc)))
                dg = api("/reports/digest", uid)
                go(f"/reports/digest?user={uid}", "#dg-week")
                c = dg["counts"]
                want = [n(c["spikes"]), n(c["entered"]), n(c["repeat_cases"]), n(c["pending_crossed"])]
                got = [x.inner_text() for x in page.query_selector_all(".tile .v")]
                checks.append((f"{uid} digest: four tiles as the API", got == want, f"{got} vs {want}"))
                checks.append((f"{uid} digest: v2's 'A description … Nothing here is a forecast.' visible", "Nothing here is a forecast" in page.inner_text(".review-line"), page.inner_text(".review-line")))
                code = sts[0]["code"]
                pv = api("/forms/destruction/preview", uid, station=code, start=f"{months[-1]}-01", end=f"{months[-1]}-28")
                go(f"/forms?user={uid}&station={code}&from={months[-1]}-01&to={months[-1]}-28", "#des-card, #des-none")
                if pv.get("n_rows"):
                    tot = next(f["value"] for f in pv["fields"] if f["key"] == "total.litres")
                    ok = f"{pv['n_rows']} I.D. liquor cases · {tot} litres" in page.inner_text("#des-rows") and \
                        page.inner_text("#des-fill") == f"{pv['counts']['filled']} of {pv['counts']['fields']} fields pre-filled"
                else:
                    ok = page.locator("#des-none").count() == 1
                checks.append((f"{uid} destruction proposal summary as the API", ok, ""))
            go("/reports/scorecard?user=si_elr&station=NZD", "#sc-head")
            checks.append(("SI with another station in the address: the own station's scorecard", "Nuzvid" not in page.inner_text("#content"), ""))
            go("/ask?user=si_elr", "#ask-intro")
            checks.append(("Ask says no language model is used", "No language model is used" in page.inner_text("#ask-intro"), ""))
            checks.append(("viewing forms, reports and Ask writes no audit entry", audit_head() == head0, f"{audit_head()} vs {head0}"))

            # ---- 2. each logged action writes exactly one entry
            h = audit_head()
            months = sorted(r["key"] for r in api("/register/summary", "si_elr", group_by="month")["rows"])
            go(f"/forms?user=si_elr&from={months[-1]}-01&to={months[-1]}-28", "#des-card")
            page.click("#des-open"); page.wait_for_selector("#btn-generate"); page.click("#btn-generate"); page.wait_for_selector("#gen-line")
            checks.append(("generating the destruction proposal writes exactly one entry", audit_head() == h + 1 and f"{h + 1:,}" in page.inner_text("#gen-line"), page.inner_text("#gen-line")))
            page.screenshot(path=str(OUT / "40_destruction_generated_1920_en.png"))
            go("/reports/monthly?user=si_elr", "#mr-head")
            page.click("#btn-report"); page.wait_for_selector("#mr-line")
            checks.append(("generating the monthly report writes exactly one entry", audit_head() == h + 2 and f"{h + 2:,}" in page.inner_text("#mr-line"), page.inner_text("#mr-line")))
            go("/reports/digest?user=si_elr", "#dg-week")
            page.click(".exportpanel summary"); page.click("#btn-export"); page.wait_for_selector("#ex-line")
            checks.append(("one digest export writes exactly one entry", audit_head() == h + 3, page.inner_text("#ex-line")))
            go("/ask?user=si_elr", "#ask-intro")
            page.fill("#ask-in", Q_COUNTS); page.press("#ask-in", "Enter"); page.wait_for_selector(".audit-line")
            checks.append(("one question writes exactly one entry, named under the answer", audit_head() == h + 4 and f"{h + 4:,}" in page.inner_text(".audit-line"), page.inner_text(".audit-line")))
            want = api("/register/summary", "si_elr", group_by="offence", start="2026-01-01", end="2026-12-31")["rows"]
            got = [x.inner_text() for x in page.query_selector_all(".ask-counts tbody td.num:nth-child(2)")]
            checks.append(("the counts answer equals the register summary for 2026", sorted(got) == sorted(n(r["cases"]) for r in want), f"{got}"))

            # ---- 3. ?ask= asks once and leaves the address; reload and back ask nothing more
            h = audit_head()
            page.goto(BASE + "/app/reports/digest?user=si_elr")
            page.wait_for_selector("#dg-week")
            page.goto(BASE + "/app/?user=si_elr&page=ask&ask=" + urllib.parse.quote(Q_RULE))
            page.wait_for_selector(".audit-line")
            page.wait_for_load_state("networkidle")
            url1 = page.url
            checks.append(("?ask= asks once: one entry, the question gone from the address", audit_head() == h + 1 and "ask=" not in url1, url1))
            checks.append(("the rules answer: the passage word for word with its reference, and the rules audit wording",
                           page.locator(".doc.passage").count() >= 1 and "Act and rule texts" in page.inner_text(".audit-line"), ""))
            page.reload(); page.wait_for_selector("#ask-intro"); page.wait_for_load_state("networkidle"); page.wait_for_timeout(800)
            checks.append(("reload after ?ask= asks nothing", audit_head() == h + 1, f"{audit_head()}"))
            page.go_back(); page.wait_for_load_state("networkidle"); page.wait_for_timeout(800)
            page.go_forward(); page.wait_for_load_state("networkidle"); page.wait_for_timeout(800)
            checks.append(("back and forward after ?ask= ask nothing", audit_head() == h + 1, f"{audit_head()} {page.url}"))
            go("/ask?user=si_elr", "#ask-intro")
            page.fill("#ask-in", q_restricted); page.press("#ask-in", "Enter"); page.wait_for_selector(".bubble.answer .restricted")
            last = page.locator(".bubble.answer").last
            checks.append(("a question about another station's case: the red box and no case content",
                           last.locator(".restricted").count() == 1 and last.locator("table").count() == 0 and last.locator(".caselink").count() == 0, last.inner_text()[:200]))
            # an answer's case link opens the case; Back returns to Ask with the conversation
            page.fill("#ask-in", "pending arrests"); page.press("#ask-in", "Enter"); page.wait_for_selector(".bubble.answer >> nth=-1 >> .caselink")
            before = page.locator(".turn").count()
            page.locator(".caselink").last.click(); page.wait_for_selector(".sumcard")
            page.click("a.backlink"); page.wait_for_selector(".turn")
            checks.append(("case link from an answer, then Back: Ask with the conversation kept", page.locator(".turn").count() == before and "/app/ask" in page.url, ""))
            ctx.close()

            # ---- 4. screenshots
            for width in (1920, 1366):
                for lang in ("en", "te"):
                    for dark in ((False, True) if (width, lang) == (1920, "en") else (False,)):
                        ctx, page, go = session(width, lang, dark)
                        tag = f"{width}_{lang}" + ("_dark" if dark else "")

                        def shot(name, full=True):
                            page.evaluate("window.scrollTo(0, 0)")
                            if full:  # a full-length capture draws fixed bars at the scroll position; pin them to the top for the picture only
                                page.evaluate("""() => { const s = document.createElement('style'); s.id = 'shot-pin';
                                  s.textContent = '.header,.sidebar{position:absolute !important}'; document.head.appendChild(s); window.scrollTo(0, 0); }""")
                                page.wait_for_timeout(200)
                            page.screenshot(path=str(OUT / f"{name}_{tag}.png"), full_page=full)
                            page.evaluate("() => document.getElementById('shot-pin')?.remove()")
                        go("/forms?user=hq&station=ELR", "#des-card, #des-none")
                        shot("01_forms_destruction")
                        if page.locator("#des-open").count():
                            page.click("#des-open"); page.wait_for_selector("dialog[open] table.t")
                            shot("02_forms_preview", full=False)
                        go("/reports/scorecard?user=hq&station=KVU", "#sc-head")
                        shot("03_scorecard")
                        go("/reports/monthly?user=hq", "#mr-head")
                        shot("04_monthly")
                        go("/reports/digest?user=hq", "#dg-week")
                        shot("05_digest")
                        go("/ask?user=si_elr", "#ask-intro")
                        for qq in (Q_COUNTS, Q_RULE, q_restricted):
                            page.fill("#ask-in", qq); page.press("#ask-in", "Enter")
                            page.wait_for_function(f"document.querySelectorAll('.bubble.answer .audit-line, .bubble.answer .alert').length >= {['x', Q_COUNTS, Q_RULE, q_restricted].index(qq)}")
                        page.wait_for_load_state("networkidle")
                        shot("06_ask")
                        # the stage-3 fixes
                        go("/patterns/where-next?user=hq", ".testline")
                        page.click("table[aria-label='village'] tbody tr >> nth=0"); page.wait_for_timeout(200)
                        shot("07_where_next_villages")
                        go("/patterns/where-next?user=hq&kind=cell", ".testline")
                        shot("08_where_next_cells", full=False)
                        go("/patterns/hotspots?user=hq", ".plot svg")
                        shot("09_hotspots", full=False)
                        go("/review/pending-arrests?user=hq&ph=1", ".tile")
                        page.click("table[aria-label] tbody tr >> nth=0"); page.wait_for_timeout(200)
                        shot("10_pending_chip_under_crno", full=False)
                        go("/review/no-named-accused?user=hq", ".tile")
                        page.click("table[aria-label] tbody tr >> nth=0"); page.wait_for_selector("#leads"); page.click("#leads tbody tr >> nth=0"); page.wait_for_timeout(300)
                        shot("11_leads_panel")
                        ctx.close()
            b.close()
        external = sorted({u for u in requests if not u.startswith(BASE) and not u.startswith(("data:", "blob:"))})
        checks.append((f"external requests: {len(external)} of {len(requests)}", not external, " ".join(external[:5])))
        checks.append((f"page or console errors: {len(errors)}", not errors, " | ".join(errors[:3])))
        print(f"screenshots: {len(list(OUT.glob('*.png')))} in {OUT.relative_to(ROOT)}")
        for name, ok, note in checks:
            print(("PASS  " if ok else "FAIL  ") + name + (f"   [{note}]" if note and not ok else ""))
        print(f"{sum(ok for _, ok, _ in checks)} of {len(checks)} checks pass")
        return 0 if all(ok for _, ok, _ in checks) else 1
    finally:
        srv.terminate()


if __name__ == "__main__":
    raise SystemExit(main())
