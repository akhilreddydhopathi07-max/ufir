"""UI v3 stage 3: screenshots and browser checks of the review lists and pattern pages, on INVENTED rows only (the unit tests'
register plus tools/ui_v3_test_server.py --rich). Never Department data.

    pip install playwright && python -m playwright install chromium
    python tools/ui_v3_screenshots3.py           -> reports/ui/v3/stage3/*.png and a printed PASS / FAIL list
    (set UFIR_CHROME to chrome.exe or msedge.exe to use an installed browser instead)

Checks: every tile on all sixteen pages equals the figure computed from the API for HQ, a district officer and an SI; the main
table's row count likewise; no page writes an audit entry; one export writes exactly one; an SI asking for another station's
rows by address gets none; a case opened from a list comes back to the same list with its filters; zero external requests."""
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
OUT = ROOT / "reports" / "ui" / "v3" / "stage3"
PORT = 8011
BASE = f"http://127.0.0.1:{PORT}"
HEAD: dict = {}

PAGES = [  # path, wait-for, what to click before the screenshot
    ("/review/pending-arrests", "#bands", ["table[aria-label] tbody tr >> nth=0"]),
    ("/review/no-named-accused", ".tile", ["table[aria-label] tbody tr >> nth=0", "#leads tbody tr >> nth=0"]),
    ("/review/repeat-accused", ".tile", ["table[aria-label] tbody tr >> nth=0"]),
    ("/review/quantity", ".tile", ["table[aria-label] tbody tr >> nth=0"]),
    ("/review/substance", ".tile", ["table[aria-label] tbody tr >> nth=0"]),
    ("/review/shared-coordinates", ".tile", ["table[aria-label] tbody tr >> nth=0"]),
    ("/review/charging", ".pageline", []),
    ("/review/register-health", "table.health", []),
    ("/patterns/hotspots", ".plot svg", ["table[aria-label] tbody tr >> nth=0"]),
    ("/patterns/where-next", ".nexttable", [".nexttable[data-kind=village] tbody tr >> nth=0"]),
    ("/patterns/belts", ".tile", ["table[aria-label='" + "{belts}" + "'] tbody tr >> nth=0"]),
    ("/patterns/movement", ".tile", ["table[aria-label] tbody tr >> nth=0"]),
    ("/patterns/groups", ".tile", ["table[aria-label] tbody tr >> nth=0"]),
    ("/patterns/words", ".tile", ["table[aria-label] tbody tr >> nth=0", ".detail tbody tr >> nth=0"]),
    ("/patterns/units", ".pageline", []),
    ("/patterns/spikes", ".tile", ["table[aria-label] tbody tr >> nth=0"]),
]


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


def pyf(v) -> str:
    return f"{v:.1f}" if float(v).is_integer() else str(v)


def expected(user: str, page: str, **scope) -> tuple[list[str], int | None]:
    """The tile values and the main table's row count the page should show, computed from the API the way the page computes them."""
    S = {k: v for k, v in scope.items() if v}
    if page == "pending-arrests":
        d = api("/review/pending-arrests", user, **S); r = d["rows"]; ph = sum(x["placeholder_only"] for x in r)
        old = d["bands"].get("over 365", {"named": 0, "placeholder_only": 0})
        return [n(len(r)), n(ph), n(len(r) - ph), n(old["named"] + old["placeholder_only"])], len(r) - ph
    if page == "no-named-accused":
        d = api("/review/no-accused", user, **S); return [n(len(d["rows"])), n(d["with_lead"])], sum(1 for x in d["rows"] if x["n_leads"])
    if page == "repeat-accused":
        d = api("/review/repeat-accused", user, **S); return [n(len(d["rows"]))], len(d["rows"])
    if page == "quantity":
        d = api("/review/quantity", user, **S); return [n(len(d["rows"])), n(sum(x["count_as_litres"] for x in d["rows"]))], len(d["rows"])
    if page == "substance":
        d = api("/review/substance", user, **S); return [n(len(d["rows"]))], len(d["rows"])
    if page == "shared-coordinates":
        d = api("/review/shared-coordinates", user, heavy_only="true", **S); return [n(len(d["rows"])), n(d["cases"])], len(d["rows"])
    if page == "charging":
        d = api("/charging/unusual", user, **S)
        return ([n(len(d["rows"])), n(d["scored"])], len(d["rows"])) if d["scores"].get("shown") else ([], None)
    if page == "register-health":
        d = api("/review/register-health", user, **S); tt = d["total"]
        return [n(tt["cases"]), n(tt["pending_named"]), n(tt["no_accused"]), n(tt["quantity"])], None
    if page == "hotspots":
        cl = api("/hotspots/ranked", user)["clusters"]
        if HEAD[user]["X-Role"] != "SI":
            cl = [c for c in cl if (S.get("station") in c["stations"]) if S.get("station")] if S.get("station") else [c for c in cl if not S.get("district") or S["district"] in c["districts"]]
        return [n(len(cl)), n(min(50, len(cl)))], min(50, len(cl))
    if page == "where-next":
        v, c = api("/patterns/where-next", user, kind="village", limit=200, **S), api("/patterns/where-next", user, kind="cell", limit=200, **S)
        return [n(v["areas"]), n(c["areas"]), n(v["recently_risen"]), n(c["recently_risen"])], min(100, len(v["rows"]))
    if page == "belts":
        d = api("/patterns/belts", user, **S); p = d["persistence"]
        return [n(len(d["belts"])), n(len(d["villages"]))] + ([pyf(p["cases_2026"]) + "%", pyf(p["litres_2026"]) + "%"] if p["cases_2026"] is not None else []), len(d["belts"]) or len(d["villages"])
    if page == "movement":
        d = api("/patterns/movement", user, **S)
        return [n(d["entries"]), f"{n(d['moved'])} ({pyf(d['moved_pct']) if d['moved_pct'] is not None else '—'}%)", n(len(d["flows"]))], len(d["flows"])
    if page == "groups":
        d = api("/patterns/groups", user); return [n(len(d["rows"]))], len(d["rows"])
    if page == "words":
        b, h = api("/patterns/words/brand", user, **S), api("/patterns/words/hazard", user, **S); return [n(b["cases"]), n(h["cases"])], len(b["names"])
    if page == "units":
        if HEAD[user]["X-Role"] != "HQ":
            return [], None
        d = api("/patterns/unit-yield", user, **S); return [], sum(1 for x in d["rows"] if x["nature"] == "All offence types")
    if page == "spikes":
        d = api("/patterns/spikes", user, **S); return [n(len(d["current"])), n(len(d["starts"]))], len(d["current"])
    raise KeyError(page)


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
        ds = "ds_eluru"
        head0 = audit_head()
        requests, errors = [], []
        with sync_playwright() as p:
            exe = os.environ.get("UFIR_CHROME")
            b = p.chromium.launch(executable_path=exe, args=["--no-sandbox"]) if exe else p.chromium.launch()

            def session(width, lang, dark=False):
                ctx = b.new_context(viewport={"width": width, "height": 1080})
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

            belts_label = None
            for width in (1920, 1366):
                for lang in ("en", "te"):
                    for dark in ((False, True) if (width, lang) == (1920, "en") else (False,)):
                        ctx, page, go = session(width, lang, dark)
                        tag = f"{width}_{lang}" + ("_dark" if dark else "")
                        for i, (path, wait, clicks) in enumerate(PAGES, 1):
                            go(path + "?user=hq", wait)
                            for c in clicks:
                                if "{belts}" in c:
                                    belts_label = page.locator("table[aria-label]").nth(1).get_attribute("aria-label")
                                    c = f"table[aria-label] >> nth=1 >> tbody tr >> nth=0"
                                try:
                                    page.click(c, timeout=5000)
                                    page.wait_for_load_state("networkidle")
                                    page.wait_for_timeout(150)
                                except Exception:
                                    pass
                            page.evaluate("window.scrollTo(0, 0)")
                            page.screenshot(path=str(OUT / f"{i:02d}_{path.strip('/').replace('/', '_')}_{tag}.png"), full_page=True)
                        # the fixes from stage 2
                        refs = api("/case-list", "si_elr")["items"]
                        cid = next(x["case_id"] for x in refs if x["n_accused"])
                        go("/?user=si_elr", ".rcard .v")
                        page.screenshot(path=str(OUT / f"20_sidebar_groups_{tag}.png"), full_page=False)
                        go(f"/cases/{cid}?user=si_elr&tab=facts", ".doc mark")
                        page.hover("table.t tbody tr >> nth=3")
                        page.screenshot(path=str(OUT / f"21_case_facts_{tag}.png"), full_page=True)
                        go(f"/cases/{cid}?user=si_elr&tab=forms", "#checklist")
                        page.wait_for_selector(".formcard .btn:not([disabled])")
                        page.screenshot(path=str(OUT / f"22_case_forms_{tag}.png"), full_page=True)
                        ctx.close()

            # ---- checks (1920, English)
            ctx, page, go = session(1920, "en")
            for uid in ("hq", ds, "si_elr"):
                for path, wait, _ in PAGES:
                    key = path.split("/")[-1]
                    want, rows = expected(uid, key)
                    go(f"{path}?user={uid}", wait if key not in ("units",) else ".pageline")
                    got = [x.inner_text() for x in page.query_selector_all(".tile .v")]
                    ok = got == want
                    if rows is not None and key not in ("where-next",):
                        rc = page.query_selector(".rowcount")
                        if rows:                                           # with no rows the table says so instead of counting
                            # since stage 5 the line "Showing 1 to N of N" is hidden unless the list is paged or filtered; then the rows themselves are counted
                            ok = ok and (rc.inner_text().endswith(f"of {n(rows)}") if rc is not None else rows in page.evaluate("[...document.querySelectorAll('table.t')].map(t => t.tBodies[0] ? t.tBodies[0].rows.length : 0)"))
                    checks.append((f"{uid} {key}: tiles {want} and table rows {rows} as the API gives", ok, f"screen {got}"))
                if uid != "si_elr":                                         # one station picked: the same, narrowed
                    st = "NZD"
                    for path, wait, _ in PAGES:
                        key = path.split("/")[-1]
                        if key in ("groups", "units"):
                            continue
                        want, _r = expected(uid, key, station=st)
                        go(f"{path}?user={uid}&station={st}", wait if key not in ("units", "charging") else ".pageline")
                        got = [x.inner_text() for x in page.query_selector_all(".tile .v")]
                        checks.append((f"{uid} {key} with station {st}: tiles as the API gives", got == want, f"screen {got} api {want}"))
            # v2's own sentences, word for word: the where-next test lines, the belts persistence line, the leads line, the charging note
            sys.path.insert(0, str(ROOT))
            from src.ui.i18n import V2
            tr = lambda key_, **kw: V2[key_][0].format(**kw)                 # noqa: E731
            go("/patterns/where-next?user=hq", ".testline")
            lines = [x.inner_text() for x in page.query_selector_all(".testline")]
            want = []
            for kind in ("village", "cell"):
                d = api("/patterns/where-next", "hq", kind=kind, limit=200)
                sc, m = d["scores"], d["method"]
                shown = sc[{"decay": "score", "last3": "last3", "all": "all"}[m]]
                other = max(sc["last3"]["hit"], sc["all"]["hit"]) if m == "decay" else sc["score"]["hit"]
                want.append(tr("nx_test" if m == "decay" else "nx_test_count", u=V2["nx_u_" + kind][0], a=shown["hit"], x=round(shown["hit"] / sc["random"]) if sc["random"] else "—", b=other, s=shown["sd"]))
            # since stage 4 the page shows one view at a time (villages or map cells), so one of the two lines is on screen
            checks.append(("where next: the test line on screen is exactly one of the two as v2 words them", len(lines) >= 1 and all(x in want for x in lines), f"{lines} vs {want}"))
            checks.append(("where next: 'a plain count does nearly as well' kept", all("plain count" in x for x in lines), ""))
            go("/patterns/belts?user=hq", "#persist")
            p_ = api("/patterns/belts", "hq")["persistence"]
            checks.append(("belts: persistence line exactly as v2", page.inner_text("#persist") == tr("bl_persist", a=p_["cases_2025"], b=p_["cases_2026"], c=p_["litres_2025"], d=p_["litres_2026"]), page.inner_text("#persist")))
            go("/review/no-named-accused?user=hq", ".infonote")
            sc = api("/review/notes", "hq")["leads"]
            checks.append(("no named accused: the leads line exactly as v2", page.inner_text(".infonote") == tr("ld_reach", a=sc["overall"], b=sc["overall_regulars"], c=sc["reachable"], d=sc["reachable_regulars"]), page.inner_text(".infonote")))
            go("/review/charging?user=hq", ".pageline")
            d = api("/charging/unusual", "hq")
            sc = d["scores"]
            if sc.get("shown"):
                note = tr("cp_list_note2", k=d["threshold_pct"], a=sc["core_model"], b=sc["core_baseline"], r=sc["core_recent_station"], c=sc["outside_dp_model"], d=sc["outside_dp_baseline"])
                checks.append(("charging: the full note under 'How to read this', word for word", note in (page.text_content("details.read") or ""), ""))
            for path, wait, _ in PAGES:
                go(path + "?user=hq", wait if "units" not in path else ".pageline")
                if page.locator(".review-line").count() != 1:
                    checks.append((f"{path}: one visible review line", False, ""))
            checks.append(("every page shows one visible review line", not any(c[0].endswith("one visible review line") and not c[1] for c in checks), ""))
            # an SI who types another station into the address gets the own station's rows (the filter is ignored for an SI) and no others
            go("/review/pending-arrests?user=si_elr&station=NZD", ".tile")
            body = page.inner_text("#content")
            checks.append(("SI with ?station=NZD in the address: no Nuzvid row on the page", "Nuzvid" not in body and "NZD_" not in body, ""))
            go("/patterns/units?user=si_elr", "#un-hq")
            checks.append(("SI on Detecting units: v2's HQ-only message, no table", page.locator("table.t").count() == 0, ""))
            # back link from a case returns to the same list, filters kept
            go("/review/pending-arrests?user=hq&ph=1&station=ELR", ".tile")
            page.click("table[aria-label] tbody tr >> nth=0")
            page.click(".detail .btn.primary")
            page.wait_for_selector(".sumcard")
            page.click("a.backlink")
            page.wait_for_selector(".tile")
            url = page.url
            checks.append(("Open case from a list, then Back: same page, filters and selection kept", "/review/pending-arrests" in url and "ph=1" in url and "station=ELR" in url and "sel=" in url, url))
            checks.append(("no audit entry written by any page, tile, filter, selection or drawing", audit_head() == head0, f"head {audit_head()} vs {head0}"))
            # one export, on this invented register only
            go("/review/pending-arrests?user=si_elr", ".tile")
            page.click(".exportpanel summary")
            page.click("#btn-export")
            page.wait_for_selector("#ex-line")
            line = page.inner_text("#ex-line")
            checks.append(("one export writes exactly one entry, and the screen names it", audit_head() == head0 + 1 and f"{head0 + 1:,}" in line, line))
            page.screenshot(path=str(OUT / "30_export_done_1920_en.png"), full_page=False)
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
