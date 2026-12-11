"""UI v3 "New FIR" flow (switch new_fir): the whole flow in a browser, on INVENTED data only: the invented register of the unit
tests (tools/ui_v3_test_server.py --rich), the invented sample FIRs in demo/new_fir/ and a second invented FIR written here.

    python tools/ui_v3_newfir_check.py        -> reports/ui/v3/newfir/*.png and a printed PASS / FAIL list
    (set UFIR_CHROME to chrome.exe or msedge.exe to use an installed browser instead)

The intake store is a temporary file (UFIR_INTAKE_DB); the repository's data/intake/ is not touched."""
from __future__ import annotations

import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "ui" / "v3" / "newfir"
DEMO = ROOT / "demo" / "new_fir"
PORT = 8014
SCRATCH = OUT
BASE = f"http://127.0.0.1:{PORT}"
SECOND = """ANDHRA PRADESH PROHIBITION & EXCISE DEPARTMENT
Eluru Excise Station, Eluru Circle, Eluru District
FIRST INFORMATION REPORT
Cr. No. 77/2026      Date of report: 05/12/2026
Sections of law: Sec. 34(a) of A.P. Excise Act, 1968
Complainant: Invented Officer, Sub-Inspector of Excise, Eluru

1. On 05/12/2026 at about 1900 hrs, on receipt of credible information, the complainant along with Invented Staff proceeded to Sampleveedhi and conducted a raid.
2. On the spot (A1) Chilaka Demo Rao s/o Namoona (44), resident of Sampleveedhi was found in possession of 12 bottles of IMFL of 180 ml.
3. The property was seized under cover of a panchanama in the presence of mediators Second Witness (33), resident of Sampleveedhi and Third Witness (51), resident of Sampleveedhi.
4. The accused was arrested and produced before the station.

Sd/- Invented Officer
Sub-Inspector of Excise, Eluru
"""


def wait_up() -> None:
    for _ in range(200):
        try:
            urllib.request.urlopen(BASE + "/health", timeout=1)
            return
        except Exception:
            time.sleep(0.5)
    raise SystemExit("the test server did not start")


def main() -> int:
    from playwright.sync_api import sync_playwright
    OUT.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="ufir_nf_"))
    global SCRATCH
    SCRATCH = tmp / "shots"
    SCRATCH.mkdir()
    intake = tmp / "intake.db"
    env = {**os.environ, "UFIR_FEATURES_ON": "new_fir", "UFIR_INTAKE_DB": str(intake)}
    srv = subprocess.Popen([sys.executable, str(ROOT / "tools" / "ui_v3_test_server.py"), "--port", str(PORT), "--rich"], cwd=ROOT, env=env)
    checks: list[tuple[str, bool, str]] = []

    def head() -> int:
        if not intake.exists():
            return 0
        con = sqlite3.connect(f"file:{intake}?mode=ro", uri=True)
        n = con.execute("SELECT COALESCE(MAX(seq), 0) FROM audit_log").fetchone()[0]
        con.close()
        return n

    def reg_head() -> int:
        req = urllib.request.Request(BASE + "/audit?limit=1", headers={"X-Role": "HQ", "X-User": "hq"})
        return json.load(urllib.request.urlopen(req))["rows"][0]["seq"]

    try:
        wait_up()
        status = json.load(urllib.request.urlopen(urllib.request.Request(BASE + "/intake/status", headers={"X-Role": "HQ", "X-User": "hq"})))
        ocr = status["ocr"]
        (tmp / "second_fir.txt").write_text(SECOND, encoding="utf-8")
        import docx
        w = docx.Document()
        for line in SECOND.splitlines():
            w.add_paragraph(line)
        w.save(tmp / "second_fir.docx")
        pdf_ok = False
        try:
            from reportlab.lib.pagesizes import A4
            from reportlab.pdfgen import canvas
            import textwrap
            cv = canvas.Canvas(str(tmp / "sample_fir_en.pdf"), pagesize=A4)
            y = 800
            for line in (DEMO / "sample_fir_en.txt").read_text(encoding="utf-8").splitlines():
                for part in textwrap.wrap(line, 95) or [""]:
                    cv.setFont("Helvetica", 10); cv.drawString(40, y, part); y -= 14
            cv.save()
            pdf_ok = True
        except Exception:
            pass
        reg0 = reg_head()
        requests, errors = [], []
        with sync_playwright() as p:
            exe = os.environ.get("UFIR_CHROME")
            b = p.chromium.launch(executable_path=exe, args=["--no-sandbox"]) if exe else p.chromium.launch()

            def session(width, lang, dark=False):
                ctx = b.new_context(viewport={"width": width, "height": 1080})
                page = ctx.new_page()
                page.on("request", lambda r: requests.append(r.url))
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.on("console", lambda m: errors.append(page.url + " " + m.text) if m.type == "error" and "403" not in m.text and "400" not in m.text else None)

                def go(path, wait="#content h1"):
                    page.goto(BASE + "/app" + path + ("&" if "?" in path else "?") + f"lang={lang}")
                    page.wait_for_selector(wait, timeout=20000)
                    page.wait_for_load_state("networkidle")
                    if dark and page.evaluate("document.documentElement.dataset.theme") != "dark":
                        page.click(".header-tools .iconbtn")
                    page.wait_for_timeout(120)

                def shot(name, full=True):
                    page.evaluate("""() => { const s = document.createElement('style'); s.id = 'shot-pin';
                      s.textContent = '.header,.sidebar{position:absolute !important}'; document.head.appendChild(s); window.scrollTo(0, 0); }""")
                    page.wait_for_timeout(150)
                    dest = OUT if name.startswith("e_") else SCRATCH                     # earlier rounds' pictures are not overwritten
                    page.screenshot(path=str(dest / f"{name}_{width}_{lang}{'_dark' if dark else ''}.png"), full_page=full)
                    page.evaluate("() => document.getElementById('shot-pin')?.remove()")
                return ctx, page, go, shot

            def upload(page, path):
                page.set_input_files("#nf-file", str(path))
                page.wait_for_selector("#nf-facts, #nf-err", timeout=60000)

            def accused(page):
                return [r.inner_text() for r in page.query_selector_all('#nf-facts tbody tr[data-field="person"]') if "Accused" in r.inner_text() or "నిందితులు" in r.inner_text()]

            # ---- A. the English sample, start to finish (SI Eluru on the invented register), 1366 px
            ctx, page, go, shot = session(1366, "en")
            go("/new-fir?user=si_elr", "#nf-step1")
            checks.append(("step 1: the badge 'Sample FIR: invented for the demo' and the five steps", "Sample FIR: invented for the demo" in page.inner_text(".nf-badge") and page.locator(".stepper li").count() == 5, ""))
            checks.append((f"step 1: OCR {'found: image types offered' if ocr else 'not found: the note Scanned pages: pilot work'}",
                           (page.locator("#nf-ocr-on").count() == 1) if ocr else ("Scanned pages: pilot work" in page.inner_text("#nf-ocr-off") and ".png" not in page.get_attribute("#nf-file", "accept")), ""))
            checks.append(("sidebar: New FIR and Registered through u-FIR under Case work", page.locator('.sidebar a[href$="/new-fir"]').count() == 1 and page.locator('.sidebar a[href$="/registered"]').count() == 1, ""))
            shot("01_upload")
            checks.append(("viewing the New FIR and Registered pages creates no intake store and writes nothing", head() == 0 and not intake.exists(), ""))
            upload(page, DEMO / "sample_fir_en.txt")
            h = head()
            acc = accused(page)
            checks.append(("step 2 (English sample): extraction wrote exactly one entry", h == 1, str(h)))
            checks.append(("step 2: both accused read, A-1 with the father's name", len(acc) == 2 and "Maddala Anjaneyulu" in acc[0] and "Adinarayana" in acc[0] and "Yerra Simhachalam" in acc[1], str(acc)))
            checks.append(("step 2: facts highlighted in the text; table has value, where read, confidence", page.locator("#nf-text mark").count() >= 15 and "Where it was read" in page.inner_text("#nf-facts thead"), str(page.locator("#nf-text mark").count())))
            body = page.inner_text("#nf-facts tbody")
            checks.append(("step 2: place of offence, two sections, the seizure, vehicle and phone are in the table", all(x in body for x in ("Place of offence", "Gadarada", "7(b)", "8(b)", "20", "ID arrack", "AP-05-ZZ-0412", "90000 41207")), ""))
            shot("02_facts")
            # the officer removes the misread 'along' and corrects one value; nothing is written
            row = page.locator('#nf-facts tbody tr', has_text="along").first
            if row.count():
                row.locator("button", has_text="Remove").click()
            r2 = page.locator('#nf-facts tbody tr[data-field="seizure"]').first
            r2.locator("button", has_text="Correct").click(); r2.locator("input").nth(1).fill("21"); r2.locator("button", has_text="Done").click()
            checks.append(("step 2: a correction shows as corrected and writes nothing (no case is saved yet)", "corrected" in r2.inner_text() and "21" in r2.inner_text() and head() == 1, r2.inner_text()[:80]))
            page.click("#nf-add-btn"); page.fill('.nf-add-in[data-k="name_as_written"]', "Added Person"); page.fill('.nf-add-in[data-k="village"]', "Gadarada"); page.click("#nf-add-ok")
            arow = page.locator('#nf-facts tbody tr', has_text="Added Person").first
            checks.append(("step 2: 'Add a fact' adds a person the reader missed, marked 'added by the officer'; nothing is written yet", arow.count() == 1 and "added by the officer" in arow.inner_text() and "A-3" in arow.inner_text() and head() == 1, ""))
            shot("02b_fact_added")
            page.click("#nf-next2"); page.wait_for_selector("#nf-step3")
            cards = page.query_selector_all("#nf-step3 .nfcard[data-person]")
            checks.append(("step 3: the added person is looked up too (three people)", len(cards) == 3, str(len(cards))))
            import re as _re
            checks.append(("step 3: no numeric score beside the strength words; the scale is under 'How to read this'",
                           not _re.search(r"match\s*·\s*\d", page.inner_text("#nf-step3")) and "strong from 0.95" in (page.text_content("details.read") or ""), (page.text_content("details.read") or "")[:200]))
            c0 = cards[0].inner_text()
            checks.append(("step 3: the names note is on the screen", "Names in the Department's test register are pseudonymised, so they cannot be matched by name." in page.inner_text("#nf-names-note"), ""))
            checks.append(("step 3: A-1 has a strong candidate from the synthetic case set, with reasons in plain words",
                           "Strong match" in c0 and "synthetic case set" in c0 and "same father's / husband's name" in c0 and "name alike" in c0, c0[:300]))
            checks.append(("step 3: A-2 (new) has no candidate", "No one like this was found" in cards[1].inner_text(), cards[1].inner_text()[:120]))
            checks.append(("step 3: looking for matches wrote nothing", head() == 1, ""))
            cards[0].query_selector('.nf-cand .seg button').click(); page.wait_for_selector(".nf-logged")
            checks.append(("step 3: one decision (same person) wrote exactly one entry, named on the screen", head() == 2 and "audit entry 2" in page.inner_text(".nf-logged"), page.inner_text(".nf-logged")))
            shot("03_already_known")
            page.click("#nf-next3"); page.wait_for_selector("#nf-step4")
            sug = page.inner_text("#nf-suggest")
            checks.append(("step 4 (English sample on the invented register): the place is not in this store, so no station is suggested and the own station is offered",
                           "No earlier case at this place in the selected data, so no station is suggested. Your own station is offered." in sug and page.input_value("#nf-station") == "ELR" and head() == 2, sug))
            page.click("#nf-assign"); page.wait_for_selector("#nf-assigned")
            checks.append(("step 4: the assignment wrote exactly one entry and shows who assigned and when", head() == 3 and "Assigned to" in page.inner_text("#nf-assigned") and "IST" in page.inner_text("#nf-assigned") and "UTC" not in page.inner_text("#nf-assigned"), page.inner_text("#nf-assigned")))
            shot("04_station_officer")
            page.click("#nf-next4"); page.wait_for_selector("#nf-step5")
            checks.append(("step 5: the summary carries the corrected value", "21 L" in page.inner_text("#nf-step5"), ""))
            shot("05_review")
            page.click("#nf-register"); page.wait_for_selector("#rc-sum")
            checks.append(("step 5: registering wrote exactly one entry and gave a provisional number", head() == 4 and "P-ELR-" in page.inner_text("#rc-sum"), ""))
            _c = sqlite3.connect(f"file:{intake}?mode=ro", uri=True)
            _a = json.loads(_c.execute("SELECT after_json FROM audit_log WHERE seq=4").fetchone()[0]); _c.close()
            checks.append(("step 5: the registration entry counts the officer's edits: 1 added, 1 corrected, 1 removed", (_a.get("added"), _a.get("corrected"), _a.get("removed")) == (1, 1, 1) and "Added Person" not in json.dumps(_a), str(_a)))
            tl = page.inner_text("#rc-timeline")
            checks.append(("life cycle: seven stages, registered and assigned done with who and when, the next pending stage marked",
                           page.locator("#rc-timeline li").count() == 7 and page.locator("#rc-timeline li.done").count() == 2 and page.get_attribute("#rc-timeline li.next", "data-stage") == "sample_sent" and "IST" in tl and "UTC" not in tl, ""))
            checks.append(("life cycle: the stage-list note is on the screen", "Stage list drawn from the Department's forms; to be confirmed." in page.inner_text("#rc-stage-note"), ""))
            shot("06_life_cycle")
            page.wait_for_timeout(1500)
            checks.append(("life cycle: nothing advances by itself", head() == 4 and page.locator("#rc-timeline li.done").count() == 2, ""))
            page.click("#rc-mark"); page.wait_for_selector("#rc-logged")
            page.wait_for_function("document.querySelectorAll('#rc-timeline li.done').length === 3")
            checks.append(("life cycle: marking a stage wrote exactly one entry and moved the marker", head() == 5 and page.get_attribute("#rc-timeline li.next", "data-stage") == "report_received", ""))
            shot("07_life_cycle_stage_marked")
            case_url = page.url.split("?")[0]
            go("/registered?user=si_elr", "#rg-table")
            checks.append(("Registered through u-FIR: the case is listed for its station; viewing wrote nothing", page.locator("#rg-table tbody tr").count() == 1 and head() == 5, ""))
            shot("08_registered_list")
            go("/registered?user=si_nzd", "#rg-none")
            ok_list = page.locator("#rg-table").count() == 0
            page.goto(case_url + "?user=si_nzd"); page.wait_for_selector(".restricted, #rc-timeline")
            checks.append(("an officer of another station: the list is empty and the case address shows the red box, no content",
                           ok_list and page.locator(".restricted").count() == 1 and page.locator("#rc-timeline").count() == 0 and "Anjaneyulu" not in page.inner_text("#content") and head() == 5, ""))
            shot("09_other_station_refused", full=False)

            # ---- A2. the Cases page block and the header search (fix round c)
            def api_get(path, hdr):
                return json.load(urllib.request.urlopen(urllib.request.Request(BASE + path, headers=hdr)))
            ELRH = {"X-Role": "SI", "X-Jurisdiction": "ELR", "X-User": "si_elr"}
            total = api_get("/case-list", ELRH)["total"]
            go("/cases?user=si_elr", "#case-count")
            page.wait_for_selector("#cases-entered")
            blk = page.inner_text("#cases-entered")
            checks.append(("Cases page: the block 'Registered through u-FIR (1)' above the register list, with the provisional number, date, station, offence and the badge",
                           "Registered through u-FIR (1)" in blk and "P-ELR-" in blk and "Eluru" in blk and "ID arrack" in blk and "entered in u-FIR" in blk, blk[:200]))
            checks.append(("Cases page: the register count line is register-only (same total as the API's case list)", f"of {total:,}," in page.inner_text("#case-count") and head() == 5, page.inner_text("#case-count")))
            shot("14_cases_block")
            go("/?user=si_elr")
            page.wait_for_selector(".tile .v")
            ov = api_get("/overview", ELRH)["total"]["cases"]
            checks.append(("Home: the cases tile is register-only", page.inner_text(".tile .v >> nth=0") == f"{ov:,}" and ov == total, f"{ov} {total}"))
            go("/cases?user=si_elr", "#cases-entered")
            page.click("#cases-entered tbody tr >> nth=0"); page.wait_for_selector("#rc-sum")
            checks.append(("Cases page: a block row opens that case's life-cycle page", "/registered/ELR_" in page.url, page.url))
            go("/patterns/hotspots?user=si_elr")
            page.fill("#q", "p-elr-2026-0001"); page.press("#q", "Enter"); page.wait_for_selector("#rc-sum")
            checks.append(("header search: a provisional number opens its life-cycle page; nothing written", "/registered/ELR_" in page.url and head() == 5, page.url))
            page.fill("#q", "1009"); page.press("#q", "Enter"); page.wait_for_selector("#case-count")
            checks.append(("header search: anything else still searches the register list", "/cases?q=1009" in page.url, page.url))
            go("/cases?user=si_nzd", "#case-count")
            page.wait_for_load_state("networkidle")
            a_ok = page.locator("#cases-entered").count() == 0
            page.fill("#q", "P-ELR-2026-0001"); page.press("#q", "Enter"); page.wait_for_selector("#case-count"); page.wait_for_load_state("networkidle")
            checks.append(("another station's officer: no block on Cases, and the search does not open the case", a_ok and "/registered/" not in page.url and page.locator("#cases-entered").count() == 0, page.url))
            st0 = api_get("/insights/status", ELRH)
            import re as _re2
            seen_intake = []
            page.on("request", lambda r: seen_intake.append(r.url) if "/intake/" in r.url else None)
            page.route(_re2.compile(r"/insights/status"), lambda r, _rq=None: r.fulfill(status=200, content_type="application/json", body=json.dumps({**st0, "features_on": [f for f in st0["features_on"] if f != "new_fir"]})))
            seen_intake.clear()
            go("/cases?user=si_elr", "#case-count"); page.wait_for_load_state("networkidle")
            checks.append(("switch off: no block on Cases, no New FIR items in the sidebar, no intake request made",
                           page.locator("#cases-entered").count() == 0 and page.locator('.sidebar a[href$="/new-fir"]').count() == 0 and not seen_intake, str(seen_intake[:2])))
            page.unroute(_re2.compile(r"/insights/status"))

            # ---- D. round d: a registered case opens as a full case page (every tab), then a second sample in the same store
            import re as _re3
            cid1 = case_url.rsplit("/", 1)[1]
            r0, hD = len(requests), head()
            go(f"/registered/{cid1}?user=si_elr", "#rcd-facts")
            card = page.inner_text("#rc-sum")
            checks.append(("d top card: provisional number with the Cr. No. as written, station, FIR date as read, place, accused, seizure, sections, officer, stage; no offence chip",
                           all(x in card for x in ("P-ELR-2026-0001", "Cr. No. as written in the FIR: 512/2026", "Eluru", "11 Dec 2026", "Gadarada", "21 L ID arrack", "Sec. 7(B) of A.P. Prohibition Act, 1995", "Sub-Inspector", "Next:")) and page.inner_text("#sc-accused") == "3" and page.locator("#rc-sum .ochip").count() == 0 and "Register up to" not in page.inner_text("#content") and "in the register" not in page.inner_text("#rcd-facts"), card[:300]))
            checks.append(("d: the default tab is Facts; six tabs, the last is Life cycle", page.locator('.tabs [role="tab"]').count() == 6 and page.get_attribute('.tabs [role="tab"] >> nth=0', "aria-selected") == "true" and "Life cycle" in page.inner_text('.tabs [role="tab"] >> nth=5'), ""))
            ft = page.inner_text("#rcd-facts table")
            rows = {k: page.locator("#rcd-facts table tbody tr", has_text=k) for k in ("Corrected by officer", "Added by officer", "Read from the FIR")}
            checks.append(("d Facts: the saved text with facts marked beside the table; Source says read / corrected / added",
                           page.locator("#rcd-facts .doc mark").count() >= 15 and all(r.count() >= 1 for r in rows.values()) and "Maddala Anjaneyulu" in page.inner_text("#rcd-facts .doc"), str({k: r.count() for k, r in rows.items()})))
            conf = lambda r: r.locator("td").nth(3).inner_text().strip()  # noqa: E731
            checks.append(("d Facts: the reader's own confidence for read facts; '—' for corrected and added, never 1.00",
                           conf(rows["Corrected by officer"].first) == "—" and conf(rows["Added by officer"].first) == "—" and _re3.fullmatch(r"0\.\d\d", conf(rows["Read from the FIR"].first)) is not None and "1.00" not in ft, ""))
            checks.append(("d Facts: 'value as read' on hover for the corrected fact; the rule name on hover for a read fact; the removed-facts line",
                           "20" in (rows["Corrected by officer"].first.locator(".stored").get_attribute("title") or "") and "rule" in (rows["Read from the FIR"].first.locator(".stored").get_attribute("title") or "") and page.inner_text("#rcd-removed").strip() == "1 fact removed by the officer at registration", ""))
            page.hover("#rcd-facts .doc mark >> nth=3")
            a_hot = page.locator("#rcd-facts table tbody tr.hot").count()
            page.hover("#rcd-facts table tbody tr >> nth=1")
            checks.append(("d Facts: hover links the text and the table both ways", a_hot == 1 and page.locator("#rcd-facts .doc mark.hot").count() >= 1, str(a_hot)))
            shot("d_01_facts"); shot("e_01_facts")
            FOOT_REG, FOOT_NEW = "Entered through u-FIR on this laptop. Not part of the Department test data.", "What you upload here is entered through u-FIR on this laptop. It is not part of the Department test data."
            foots = {"case": page.inner_text("#page-footer").strip()}
            page.click('.tabs [role="tab"] >> nth=1'); page.wait_for_selector("#rcd-summary")
            sm = page.inner_text("#rcd-summary")
            checks.append(("d Summary: sentences each with their 'n facts' tag, then the timeline of dates read from the FIR only",
                           page.locator("#rcd-summary .sentence").count() >= 5 and page.locator("#rcd-summary .sentence .tag").count() == page.locator("#rcd-summary .sentence").count() and "11 Dec 2026" in sm and "Sample sent" not in sm and "Assigned" not in sm and "tab=summary" in page.url, sm[:200]))
            shot("d_02_summary"); shot("e_02_summary")
            tags = [x.inner_text().strip() for x in page.query_selector_all("#rcd-summary .sentence .tag")]
            checks.append(("e3: the tag reads '1 fact' for one and 'n facts' for more", "1 fact" in tags and "1 facts" not in tags and any(x.endswith(" facts") for x in tags), str(tags)))
            page.click('.tabs [role="tab"] >> nth=2'); page.wait_for_selector("#rcd-sections")
            sc = page.inner_text("#rcd-sections")
            checks.append(("d Legal sections: the heading, one card per cited section (2, as the tab label says), no suggestions and no decision buttons",
                           "Sections written in the FIR (what the officer cited)" in sc and page.locator("#rcd-sections .sugg").count() == 2 and "(2)" in page.inner_text('.tabs [role="tab"] >> nth=2') and not any(x in sc for x in ("Accept", "Reject", "Why:")) , sc[:200]))
            page.click("#rcd-sections .sugg >> nth=0 >> button"); page.wait_for_selector("dialog[open]")
            dl = page.inner_text("dialog[open]")
            checks.append(("d Legal sections: the verified passage opens with its source link, fetch date and hash", "Boot Legging" in dl and "indiacode.gov.in" in dl and "2026-10-24" in dl and "d04e3dd8d449" in dl, dl[-200:]))
            page.keyboard.press("Escape")
            checks.append(("d Legal sections: a citation with two readings in the verified index shows both and says so", "can be read two ways" in page.inner_text("#rcd-sections .sugg >> nth=1") and page.locator("#rcd-sections .sugg >> nth=1 >> .rcd-entry").count() == 2, ""))
            shot("d_03_sections")
            page.click('.tabs [role="tab"] >> nth=3'); page.wait_for_selector("#rcd-persons")
            p0 = page.inner_text("#rcd-persons .card >> nth=0")
            roles = [c.get_attribute("data-role") for c in page.query_selector_all("#rcd-persons .card")]
            checks.append(("d Persons: accused first; A-1 with relation, age and village as accepted",
                           roles[:3] == ["accused"] * 3 and "A-1 · Maddala Anjaneyulu" in p0 and "s/o Adinarayana" in p0 and "36 years" in p0 and "Chintalapudi" in p0, str(roles)))
            checks.append(("d Persons: the decision as shown at the time (candidate, source, cases, strength, reasons), the decision, who and when; others shown but not decided",
                           all(x in p0 for x in ("Madala Anjaneyalu", "synthetic case set", "Strong match", "same father's / husband's name", "Same person", "Sub-Inspector", "IST", "2 other candidates were shown; no decision recorded.")) and "accused in 5 cases in the synthetic case set" in p0 and "case(s)" not in page.inner_text("#rcd-persons"), p0[:400]))
            checks.append(("d Persons: the pseudonymised-names note stays; no link into the synthetic case set", "pseudonymised" in page.inner_text("#nf-names-note") and page.locator("#rcd-persons .card >> nth=0 >> a").count() == 0, ""))
            shot("d_04_persons"); shot("e_03_persons")
            names = [c.query_selector(".h3").inner_text() for c in page.query_selector_all("#rcd-persons .card")]
            one = page.locator("#rcd-persons .card", has_text="Pedada Ravi Teja")
            checks.append(("e2: one person, one card: the complainant who also signs as officer has one card with both roles; accused cards are not merged",
                           names.count("Pedada Ravi Teja") == 1 and "Complainant, Officer" in one.first.inner_text() and len(names) == len(set(names)) and roles[:3] == ["accused"] * 3, str(names)))
            al = page.evaluate("() => { const d = document.querySelector('#rcd-persons .rcd-decided'); const b = d.querySelector('b').getBoundingClientRect(), n = d.querySelector('.note').getBoundingClientRect(); return [getComputedStyle(d).textAlign, Math.round(b.left), Math.round(n.left)]; }")
            checks.append(("e4: the decision sits left-aligned with the who-and-when line", al[0] in ("left", "start") and al[1] == al[2], str(al)))
            go("/registered?user=si_elr", "#rg-table"); foots["list"] = page.inner_text("#page-footer").strip()
            go("/new-fir?user=si_elr", "#nf-step1"); foots["new"] = page.inner_text("#page-footer").strip()
            go("/cases?user=si_elr", "#case-count"); foots["cases"] = page.inner_text("#page-footer").strip()
            go("/?user=si_elr"); foots["home"] = page.inner_text("#page-footer").strip()
            checks.append(("e1: the footer on /new-fir, /registered and /registered/<id> says entered through u-FIR; every other page keeps the store's footer; the header chip stays",
                           foots["case"] == FOOT_REG and foots["list"] == FOOT_REG and foots["new"] == FOOT_NEW and foots["cases"].startswith("Department test data") and foots["home"] == foots["cases"] and "Department test data" in page.inner_text(".header"), str(foots)))
            go(f"/registered/{cid1}?user=si_elr&tab=forms", "#rcd-forms")
            checks.append(("d Forms: the note only, no buttons", "Department forms are not yet pre-filled for cases registered through u-FIR. Pilot work." in page.inner_text("#rcd-forms") and page.locator('[role="tabpanel"] button').count() == 0, ""))
            shot("d_05_forms", full=False)
            page.click('.tabs [role="tab"] >> nth=5'); page.wait_for_selector("#rc-timeline")
            checks.append(("d Life cycle: the seven steps, the note and the mark-done button, as before", page.locator("#rc-timeline li").count() == 7 and page.locator("#rc-mark").count() == 1 and "to be confirmed" in page.inner_text("#rc-stage-note"), ""))
            shot("d_06_lifecycle")
            mine = [u for u in requests[r0:] if _re3.search(r"/(cases|documents|legal|persons)/", u.replace("/intake/cases/", "/intake-x/")) and "/app/" not in u]
            checks.append(("d: all six tabs asked the selected store's /cases, /documents and /legal for nothing, and wrote nothing", not mine and head() == hD, str(mine[:2])))
            page.click("#rc-mark"); page.wait_for_selector("#rc-logged"); page.wait_for_function("document.querySelectorAll('#rc-timeline li.done').length === 4")
            checks.append(("d Life cycle: marking a stage still writes exactly one entry; the top card's stage follows", head() == hD + 1 and "Chemical Examiner's report received" in page.inner_text("#sc-stage"), page.inner_text("#sc-stage")))
            # the second sample, in the same store
            go("/new-fir?user=si_elr", "#nf-step1")
            checks.append(("upload step: the short line that the original file is not kept and the text read is saved and wiped by reset", "The original file is not kept. The text read from it is saved in the New FIR store on this laptop, and is wiped by reset." in page.inner_text("#nf-step1"), ""))
            upload(page, DEMO / "sample_fir_2_en.txt")
            page.click("#nf-next2"); page.wait_for_selector("#nf-step3")
            ic = page.locator("#nf-step3 .nfcard[data-person] >> nth=0 >> .nf-cand", has_text="entered in u-FIR").first
            had_intake = ic.count() == 1
            if had_intake:
                ic.locator(".seg button").first.click(); page.wait_for_selector(".nf-logged")
            page.click("#nf-next3"); page.wait_for_selector("#nf-step4"); page.click("#nf-assign"); page.wait_for_selector("#nf-assigned")
            page.click("#nf-next4"); page.wait_for_selector("#nf-step5"); page.click("#nf-register"); page.wait_for_selector("#rc-sum")
            url2 = page.url.split("?")[0]
            checks.append(("second sample in the same store: its own provisional number, P-ELR-2026-0002, and the life-cycle tab after registering", "P-ELR-2026-0002" in page.inner_text("#rc-sum") and page.locator("#rc-timeline").count() == 1, page.inner_text("#rc-sum")[:80]))
            page.click('.tabs [role="tab"] >> nth=3'); page.wait_for_selector("#rcd-persons")
            p0 = page.locator("#rcd-persons .card >> nth=0")
            checks.append(("second sample, Persons: A-1's decision names the first case 'registered through u-FIR' and links to its page", had_intake and "registered through u-FIR" in p0.inner_text() and p0.locator("a.caselink").count() == 1 and "P-ELR-2026-0001" in p0.locator("a.caselink").inner_text(), p0.inner_text()[:300]))
            shot("d_07_second_sample_persons")
            p0.locator("a.caselink").click(); page.wait_for_function("document.querySelector('#rc-sum') && document.querySelector('#rc-sum').innerText.includes('P-ELR-2026-0001')")
            checks.append(("second sample: the link opens the first case's own page", cid1 in page.url, page.url))
            go("/cases?user=si_elr", "#cases-entered")
            blk = page.inner_text("#cases-entered")
            checks.append(("Cases block: both cases, 'Registered through u-FIR (2)'", "Registered through u-FIR (2)" in blk and "P-ELR-2026-0001" in blk and "P-ELR-2026-0002" in blk, blk[:160]))
            shot("d_08_cases_block_two")
            opened = []
            for i in (0, 1):
                go("/cases?user=si_elr", "#cases-entered")
                want = page.inner_text(f"#cases-entered tbody tr >> nth={i} >> a")
                page.click(f"#cases-entered tbody tr >> nth={i}"); page.wait_for_selector("#rcd-facts")
                opened.append(want in page.inner_text("#rc-sum") and want in page.inner_text("h1"))
            checks.append(("Cases block: each row opens its own case page, on the Facts tab", opened == [True, True], str(opened)))
            page.goto(url2 + "?user=si_nzd&tab=persons"); page.wait_for_selector(".restricted, #rc-sum")
            checks.append(("a login outside the case's station: the restricted box on the new page too, no tabs, no content",
                           page.locator(".restricted").count() == 1 and page.locator(".tabs").count() == 0 and "Anjaneyulu" not in page.inner_text("#content"), ""))
            shot("d_09_other_station_refused", full=False)

            # ---- B. a second FIR of the same kind (.docx), and the transfer flag
            hB = head()
            go("/new-fir?user=si_elr", "#nf-step1")
            upload(page, tmp / "second_fir.docx")
            acc = accused(page)
            checks.append(("a second invented FIR (.docx): read live, its own accused found", len(acc) == 1 and "Chilaka Demo Rao" in acc[0] and head() == hB + 1, str(acc)))
            page.click("#nf-next2"); page.wait_for_selector("#nf-step3"); page.click("#nf-next3"); page.wait_for_selector("#nf-step4")
            sug = page.inner_text("#nf-suggest")
            checks.append(("second FIR: station suggested from the store's own counts, with the count shown", "suggested station Eluru" in sug and "cases at this place" in sug and page.locator("#nf-transfer").count() == 0, sug))
            shot("10_second_fir_station")
            go("/new-fir?user=si_nzd", "#nf-step1")
            upload(page, tmp / "second_fir.txt")
            page.click("#nf-next2"); page.wait_for_selector("#nf-step3"); page.click("#nf-next3"); page.wait_for_selector("#nf-step4")
            checks.append(("second FIR as an officer of another station: 'transfer on point of jurisdiction' is flagged", "transfer on point of jurisdiction" in page.inner_text("#nf-transfer"), ""))
            shot("11_transfer_flag")
            first = (DEMO / "sample_fir_en.txt").read_text(encoding="utf-8").replace("Sec. 7(B) of A.P. Prohibition Act, 1995, Sec. 8(B) of A.P. Prohibition Act, 1995", "Sec. 7-B r/w 8-B of A.P. Prohibition Act, 1995")
            (tmp / "first_draft.txt").write_text(first, encoding="utf-8")
            go("/new-fir?user=si_elr", "#nf-step1")
            upload(page, tmp / "first_draft.txt")
            rows = [r.inner_text() for r in page.query_selector_all('#nf-facts tbody tr[data-field="section"]')]
            checks.append(("sections written '7-B r/w 8-B' (the register's form): read in this flow by the register's section reader", len(rows) == 2 and "7B" in rows[0] and "8B" in rows[1] and "register's section reader" in rows[0], str(rows)[:200]))
            shot("13_register_section_reader")
            if (DEMO / "sample_fir_2_en.txt").exists():
                go("/new-fir?user=si_elr", "#nf-step1")
                upload(page, DEMO / "sample_fir_2_en.txt")
                acc = accused(page)
                page.click("#nf-next2"); page.wait_for_selector("#nf-step3")
                c0 = page.query_selector("#nf-step3 .nfcard[data-person]").inner_text()
                checks.append(("the second committed sample (sample_fir_2_en.txt): both accused read; A-1 has a strong candidate", len(acc) == 2 and "Madala Anjaneyulu" in acc[0] and "Strong match" in c0, str(acc)[:160]))
            if pdf_ok:
                go("/new-fir?user=si_elr", "#nf-step1")
                upload(page, tmp / "sample_fir_en.pdf")
                acc = accused(page) if page.locator("#nf-facts").count() else []
                checks.append(("a text PDF of the English sample is read (pdfplumber)", len(acc) == 2 and page.locator("#nf-ocr-label").count() == 0, str(acc) + (page.inner_text("#nf-err") if page.locator("#nf-err").count() else "")))
            go("/new-fir?user=si_elr", "#nf-step1")
            (tmp / "x.xlsx").write_bytes(b"not a FIR")
            page.set_input_files("#nf-file", str(tmp / "x.xlsx")); page.wait_for_selector("#nf-err")
            checks.append(("a file of another type: a short message, nothing logged", "Use a .txt, .docx or .pdf file" in page.inner_text("#nf-err"), page.inner_text("#nf-err")))
            ctx.close()

            # ---- C. the Telugu sample (Telugu screen)
            ctx, page, go, shot = session(1366, "te")
            go("/new-fir?user=si_elr", "#nf-step1")
            shot("01_upload")
            upload(page, DEMO / "sample_fir_te.txt")
            acc = accused(page)
            checks.append(("Telugu sample: both accused read, with the father's name", len(acc) == 2 and "మద్దాల ఆంజనేయులు" in acc[0] and "ఆదినారాయణ" in acc[0], str(acc)[:200]))
            shot("02_facts")
            page.click("#nf-next2"); page.wait_for_selector("#nf-step3")
            c0 = page.query_selector("#nf-step3 .nfcard[data-person]").inner_text()
            checks.append(("Telugu sample: A-1 written in Telugu still finds the same strong candidate in the synthetic case set", "బలమైన పోలిక" in c0 and "సింథటిక్ కేసుల సమితి" in c0, c0[:200]))
            shot("03_already_known")
            page.click("#nf-next3"); page.wait_for_selector("#nf-step4"); page.click("#nf-assign"); page.wait_for_selector("#nf-assigned"); shot("04_station_officer")
            page.click("#nf-next4"); page.wait_for_selector("#nf-step5"); page.click("#nf-register"); page.wait_for_selector("#rc-sum"); shot("06_life_cycle")
            te_ok = []
            for i, sel, name in ((0, "#rcd-facts", "d_10_facts"), (1, "#rcd-summary", "d_11_summary"), (2, "#rcd-sections", "d_12_sections"), (3, "#rcd-persons", "d_13_persons"), (4, "#rcd-forms", "d_14_forms")):
                page.click(f'.tabs [role="tab"] >> nth={i}'); page.wait_for_selector(sel); shot(name)
                if name in ("d_10_facts", "d_11_summary", "d_13_persons"):
                    shot(name.replace("d_10", "e_04").replace("d_11", "e_05").replace("d_13", "e_06"))
                te_ok.append(len(page.inner_text(sel)) > 20 and page.evaluate("() => document.documentElement.scrollWidth <= window.innerWidth + 2"))
            page.click('.tabs [role="tab"] >> nth=0'); page.wait_for_selector("#rcd-facts")
            checks.append(("Telugu sample: every tab of its case page draws in Telugu at 1366 px without sideways scroll; the Telugu text is the saved text",
                           all(te_ok) and "మద్దాల ఆంజనేయులు" in page.inner_text("#rcd-facts .doc") and "FIR నుండి చదివింది" in page.inner_text("#rcd-facts table"), str(te_ok)))
            clipped = page.evaluate("() => document.documentElement.scrollWidth > window.innerWidth + 2")
            checks.append(("Telugu screen at 1366 px: no sideways scroll on the flow", not clipped, ""))
            ctx.close()

            # ---- D. the scan (only when an OCR engine is present)
            if ocr:
                ctx, page, go, shot = session(1920, "en")
                go("/new-fir?user=si_elr", "#nf-step1")
                upload(page, DEMO / "sample_fir_scan.png")
                acc = accused(page) if page.locator("#nf-facts").count() else []
                checks.append(("scan (OCR present on this machine): labelled 'OCR preview: printed English only', the image beside the recognised text",
                               page.locator("#nf-ocr-label").count() == 1 and "OCR preview: printed English only" in page.inner_text("#nf-ocr-label") and page.locator("img.nf-scan").count() == 1, ""))
                nums = [r.inner_text() for f in ("cr_no", "date", "seizure", "vehicle", "phone") for r in page.query_selector_all(f'#nf-facts tbody tr[data-field="{f}"]')]
                checks.append(("scan: 'Read by OCR: check numbers against the page' above the facts; every number row says 'check this one'",
                               "Read by OCR: check numbers against the page" in page.inner_text("#nf-ocr-check") and len(nums) >= 6 and all("check this one" in x for x in nums), str(len(nums))))
                checks.append(("scan: both accused read from the recognised text", len(acc) == 2 and "Maddala Anjaneyulu" in acc[0], str(acc)[:200]))
                shot("12_ocr_preview")
                ctx.close()
            # ---- E. 1920 and dark screenshots of the main steps
            for width, dark in ((1920, False), (1920, True)):
                ctx, page, go, shot = session(width, "en", dark)
                go("/new-fir?user=si_elr", "#nf-step1"); upload(page, DEMO / "sample_fir_en.txt"); shot("02_facts")
                page.click("#nf-next2"); page.wait_for_selector("#nf-step3"); shot("03_already_known")
                go("/registered?user=si_elr", "#rg-table"); page.click("#rg-table a.caselink >> nth=0"); page.wait_for_selector("#rc-sum"); shot("d_20_facts")
                for i, sel, name in ((1, "#rcd-summary", "d_21_summary"), (2, "#rcd-sections", "d_22_sections"), (3, "#rcd-persons", "d_23_persons"), (5, "#rc-timeline", "06_life_cycle")):
                    page.click(f'.tabs [role="tab"] >> nth={i}'); page.wait_for_selector(sel); shot(name)
                ctx.close()
            b.close()
        checks.append(("the selected store's own audit log did not move during the whole run", reg_head() == reg0, f"{reg_head()} vs {reg0}"))
        con = sqlite3.connect(f"file:{intake}?mode=ro", uri=True)
        sys.path.insert(0, str(ROOT))
        from src.audit import log as AL
        v = AL.verify_chain(con)
        text = " ".join(str(x) for r in con.execute("SELECT after_json, object_id FROM audit_log") for x in r)
        con.close()
        checks.append((f"the intake store's own chain verifies ({v.get('rows_checked')} entries); no file name or FIR text in it", v["ok"] and "sample_fir" not in text and "Anjaneyulu" not in text, ""))
        ext = [u for u in requests if not u.startswith(BASE) and not u.startswith("data:") and not u.startswith("blob:")]
        checks.append((f"external requests: {len(ext)} of {len(requests)}", not ext, str(ext[:3])))
        checks.append((f"page or console errors: {len(errors)}", not errors, str(errors[:3])))
    finally:
        srv.terminate()
    for name, ok, why in checks:
        print(("PASS  " if ok else "FAIL  ") + name + ("" if ok or not why else f"   [{why}]"))
    print(f"OCR engine on this machine: {'found' if ocr else 'not found'} | text PDF made for the test: {pdf_ok}")
    print(f"screenshots: {len(list(OUT.glob('e_*.png')))} new (e_*) in {OUT.relative_to(ROOT)}; earlier rounds' pictures left as they were")
    print(f"{sum(1 for c in checks if c[1])} of {len(checks)} checks pass")
    return 0 if all(c[1] for c in checks) else 1


if __name__ == "__main__":
    sys.exit(main())
