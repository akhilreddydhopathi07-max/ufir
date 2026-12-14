"""u-FIR showcase check: runs every feature of the demo against a running u-FIR, as the people who would use it, and writes a
report you can read before (or show during) a demo. Standard library only; nothing to install.

  python demo/showcase/run_showcase.py                                  # local: http://127.0.0.1:8000, read-only
  python demo/showcase/run_showcase.py --base https://ufir-production.up.railway.app
  python demo/showcase/run_showcase.py --write                          # also generate every document and upload the sample files

Read-only mode reads every screen's data. Ask u-FIR questions still add one 'Question' entry each to the audit log (counts
only), as they do on screen. --write also generates the Word / Excel / zip files (saved in --out, one audit entry each), reads
the sample FIRs through the New FIR upload (a draft each; the original file is not kept) and makes, fills and removes one
station form. On the hosted demo all of that is wiped at the next restart; on a laptop, the New FIR drafts go with reset.

Exit code 0 when every check passed, 1 otherwise. The report: <out>/showcase_report.md.
"""
from __future__ import annotations

import argparse
import http.client
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ROLES = {   # the demo sign-in list (/session/demo-users): one of each level
    "HQ": {"X-Role": "HQ", "X-User": "hq"},
    "DS": {"X-Role": "DS", "X-Jurisdiction": "Eluru", "X-User": "ds_eluru"},
    "SI": {"X-Role": "SI", "X-Jurisdiction": "KRK", "X-User": "si_krk"},
}


@dataclass
class Result:
    section: str
    name: str
    role: str
    ok: bool
    ms: float
    shows: str = ""
    path: str = ""


@dataclass
class Run:
    base: str
    out: Path
    results: list[Result] = field(default_factory=list)

    def call(self, method: str, path: str, role: str = "HQ", body=None, raw: bytes | None = None, headers: dict | None = None):
        h = dict(ROLES[role]) | (headers or {})
        data = None
        if raw is not None:
            data = raw
        elif body is not None:
            data = json.dumps(body).encode("utf-8")
            h["Content-Type"] = "application/json"
        req = urllib.request.Request(self.base + path, data=data, method=method, headers=h)
        for attempt in (1, 2):                                   # one retry when a hosted site drops the connection (no HTTP answer)
            t0 = time.perf_counter()
            try:
                with urllib.request.urlopen(req, timeout=120) as r:
                    status, ctype, payload = r.status, r.headers.get("content-type", ""), r.read()
                break
            except urllib.error.HTTPError as e:
                status, ctype, payload = e.code, e.headers.get("content-type", ""), e.read()
                break
            except (urllib.error.URLError, ConnectionError, http.client.RemoteDisconnected):
                if attempt == 2:
                    raise
                time.sleep(1)
        ms = (time.perf_counter() - t0) * 1000
        js = None
        if "json" in ctype:
            try:
                js = json.loads(payload)
            except ValueError:
                js = None
        return status, js, payload, ctype, ms

    def check(self, section: str, name: str, path: str, shows=None, role: str = "HQ", method: str = "GET", body=None, raw=None,
              headers=None, expect: int | tuple = 200, save: str | None = None, note404: str = ""):
        """One feature check. `shows` turns the JSON reply into the line the report prints; it may raise to fail the check."""
        try:
            status, js, payload, ctype, ms = self.call(method, path, role, body, raw, headers)
        except Exception as e:                                    # noqa: BLE001 - network errors are a failed check, not a crash
            self.results.append(Result(section, name, role, False, 0, f"no answer: {e}", path))
            return None
        ok, line = status in (expect if isinstance(expect, tuple) else (expect,)), ""
        if ok and status == 200:
            try:
                line = shows(js if js is not None else payload) if shows else ""
            except Exception as e:                                # noqa: BLE001
                ok, line = False, f"unexpected reply: {e!r}"[:160]
            if ok and save:
                (self.out / save).write_bytes(payload)
                line = (line + " · " if line else "") + f"saved {save} ({len(payload) / 1000:.0f} KB)"
        elif ok:
            line = note404 if status == 404 and note404 else f"refused with {status}, as it should be"
        else:
            detail = (js or {}).get("detail") if isinstance(js, dict) else None
            line = f"HTTP {status}" + (f": {str(detail)[:120]}" if detail else "")
        self.results.append(Result(section, name, role, ok, ms, line, path))
        print(f"  {'PASS' if ok else 'FAIL'}  {ms:7.0f} ms  [{role}] {name}" + (f" - {line}" if line else ""))
        return js if ok else None


def n(x) -> str:
    return f"{x:,}" if isinstance(x, (int, float)) else str(x)


def q(path: str, **params) -> str:
    params = {k: v for k, v in params.items() if v is not None}
    return path + ("?" + urllib.parse.urlencode(params) if params else "")


def section(title: str) -> str:
    print(f"\n{title}")
    return title


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", default="http://127.0.0.1:8000", help="u-FIR address (default http://127.0.0.1:8000)")
    ap.add_argument("--write", action="store_true", help="also generate documents, upload the sample FIRs, make and remove a station form")
    ap.add_argument("--out", default=str(ROOT / "showcase_output"), help="folder for the report and generated files")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    R = Run(a.base.rstrip("/"), out)
    print(f"u-FIR showcase check against {R.base}" + (" (with documents and uploads)" if a.write else " (read-only)"))

    # ------------------------------------------------------------------ 0. the site, the sign-in list, and what to show
    s = section("0. Site and sign-in")
    R.check(s, "Landing page", "/", lambda b: "landing page served")
    R.check(s, "App page", "/app/", lambda b: "app served")
    R.check(s, "Server health", "/health", lambda j: j.get("status", "ok"))
    users = R.check(s, "Demo sign-in list", "/session/demo-users", lambda j: f"{len(j['users'])} demo accounts · {j['store']['label']}")
    me = R.check(s, "Who am I (Commissioner)", "/me", lambda j: f"{j['jurisdiction']} · {len(j['stations'])} stations")
    status = R.check(s, "Review lists built", "/insights/status", lambda j: f"register up to {j['as_of']} · {len(j['features_on'])} features on")
    if not users or not me:
        print("\nThe site did not answer as u-FIR. Is it running at that address?")
        return write_report(R, a)
    as_of = (status or {}).get("as_of") or "2026-10-31"
    month = as_of[:7]

    cases = R.call("GET", "/case-list")[1] or {}
    case_id = next((c["case_id"] for c in cases.get("items", []) if c.get("n_accused")), None) or cases.get("items", [{}])[0].get("case_id")
    si_cases = R.call("GET", "/case-list", "SI")[1] or {}
    si_case = next((c["case_id"] for c in si_cases.get("items", []) if c.get("n_accused")), None)
    persons = R.call("GET", "/persons-in-scope?limit=1")[1] or {}
    person = (persons.get("persons") or [{}])[0]
    nets = R.call("GET", "/networks")[1] or {}
    net_id = (nets.get("networks") or [{}])[0].get("network_id")
    print(f"  using case {case_id}, station case {si_case}, person {person.get('person_id')}, group {net_id}, month {month}")

    # ------------------------------------------------------------------ 1. home and the register
    s = section("1. Home: the register at a glance, by role")
    ov = R.check(s, "Home totals (Commissioner, all 14 stations)", "/overview", lambda j: f"{n(j['total']['cases'])} cases · {n(round(j['total']['litres']))} L seized")
    ds = R.check(s, "Home totals (District officer, Eluru)", "/overview", lambda j: f"{n(j['total']['cases'])} cases", role="DS")
    si = R.check(s, "Home totals (Sub-Inspector, Korukonda)", "/overview", lambda j: f"{n(j['total']['cases'])} cases", role="SI")
    if ov and si:
        ok = si["total"]["cases"] < ov["total"]["cases"] and (not ds or ds["total"]["cases"] < ov["total"]["cases"])
        R.results.append(Result(s, "Each role sees only its own jurisdiction", "SI", ok, 0,
                                f"HQ {n(ov['total']['cases'])} > district {n((ds or {}).get('total', {}).get('cases', '-'))} > station {n(si['total']['cases'])}"))
        print(f"  {'PASS' if ok else 'FAIL'}            role scoping: HQ > district > station")
    R.check(s, "Cases by offence type", q("/register/summary", group_by="offence"), lambda j: f"{len(j['rows'])} offence types")
    R.check(s, "Cases by month", q("/register/summary", group_by="month"), lambda j: f"{len(j['rows'])} months")
    R.check(s, "Case list", "/case-list", lambda j: f"{n(j['total'])} cases, newest {j['items'][0]['cr_no']}")
    R.check(s, "Search box: station code", q("/search", q="KRK"), lambda j: f"{len(j['cases'])} cases found")
    if person.get("name"):
        R.check(s, "Search a person by spelling", q("/persons", q=person["name"].split(" · ")[0]), lambda j: f"{len(j['persons'])} match(es)")
    R.check(s, "Stations on the map", "/stations", lambda j: f"{len(j['stations'])} stations with coordinates")

    # ------------------------------------------------------------------ 2. Ask u-FIR
    s = section("2. Ask u-FIR (no language model; answers from the register)")
    qs = [l.strip() for l in (HERE / "inputs" / "ask_questions.txt").read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")]
    slow = []
    for line in qs:
        role, _, text = line.partition("|") if "|" in line else ("HQ", "", line)
        role, text = role.strip(), text.strip().replace("{case}", case_id or "").replace("{station_case}", si_case or "")
        lang = "te" if re.search(r"[ఀ-౿]", text) else "en"
        js = R.check(s, f"“{text}”", "/ask", lambda j: (j["lines"][0] if j.get("lines") else "")[:110] if j.get("recognised") else (_ for _ in ()).throw(ValueError("not understood")),
                     role=role, method="POST", body={"question": text, "lang": lang})
        if js is not None and R.results[-1].ms > 2000:
            slow.append(text)
    asks = [r for r in R.results if r.section == s]
    if asks:
        ms = sorted(r.ms for r in asks)
        print(f"  answer time: median {ms[len(ms) // 2]:.0f} ms, slowest {ms[-1]:.0f} ms" + (f"; over 2 s: {len(slow)}" if slow else ""))

    # ------------------------------------------------------------------ 3. case work
    s = section("3. Case work: one case from FIR to charge sheet")
    if case_id:
        c = f"/cases/{urllib.parse.quote(case_id)}"
        R.check(s, "Case page", c, lambda j: f"Cr. No. {j['meta']['cr_no']} · {j['meta']['station']} · {len(j['persons'])} person(s) · {len(j['timeline'])} timeline steps")
        R.check(s, "Facts read from the FIR, with evidence", c + "/facts", lambda j: f"{len(j.get('facts', j) if isinstance(j, dict) else j)} facts")
        R.check(s, "Sections of law suggested (verified index)", c + "/legal", lambda j: ", ".join(x["citation"] for x in j["suggestions"][:3]))
        R.check(s, "How cases like it were charged", c + "/charging", lambda j: f"charged {j['charged']} · {round(100 * j['share_charged'])}% of similar cases")
        R.check(s, "Charge sheet draft (English)", q(c + "/draft", kind="chargesheet"), lambda j: "draft ready")
        R.check(s, "Case diary draft (Telugu)", q(c + "/draft", kind="diary", lang="te"), lambda j: "draft ready")
        forms = R.check(s, "Department forms for this case", c + "/forms", lambda j: ", ".join(f["form"] for f in j["forms"]))
        R.check(s, "Document checklist", c + "/checklist", lambda j: f"{sum(1 for r in j['rows'] if r['applies'])} documents apply")
        if forms and forms["forms"]:
            R.check(s, f"Form preview: {forms['forms'][0]['form']}", f"{c}/forms/{forms['forms'][0]['form']}/preview", lambda j: "every field with its source")
    if person.get("person_id"):
        p = f"/persons/{person['person_id']}"
        R.check(s, "Person page (pseudonymised)", p, lambda j: person["name"])
        R.check(s, "Risk card", p + "/risk", lambda j: j.get("band_text_en") or "shown", expect=(200, 404),
                note404="not scored in this store (risk scores are built for the synthetic demo store only)")
        R.check(s, "Person's co-accused network", p + "/network", lambda j: "network shown")
    if net_id:
        R.check(s, "Co-accused group", f"/networks/{net_id}", lambda j: f"{len(j.get('members', []))} members")
    R.check(s, "Law text, word for word", q("/rules/search", q="section 34"), lambda j: f"{j['passages'][0]['doc_title']} s.{j['passages'][0]['number']}")
    R.check(s, "New FIR upload: status", "/intake/status", lambda j: f"accepts {', '.join(j['text_types'] + j['image_types'])}")

    # ------------------------------------------------------------------ 4. review lists
    s = section("4. Review lists: what needs an officer's eye")
    for name, path, f in [
        ("Arrests pending", "/review/pending-arrests", lambda j: f"{n(j.get('total', len(j.get('rows', []))))} cases"),
        ("Cases with no named accused", "/review/no-accused", lambda j: f"{n(j.get('total', len(j.get('rows', []))))} cases"),
        ("Repeat accused", "/review/repeat-accused", lambda j: f"{n(len(j.get('rows', [])))} accused"),
        ("Quantity check", "/review/quantity", lambda j: f"{n(len(j.get('rows', [])))} rows"),
        ("Substance check", "/review/substance", lambda j: f"{n(len(j.get('rows', [])))} rows"),
        ("Shared coordinates", "/review/shared-coordinates", lambda j: f"{n(len(j.get('rows', [])))} spots"),
        ("Register health", "/review/register-health", lambda j: "counts per station"),
        ("Charged differently", "/charging/unusual", lambda j: f"{n(len(j.get('rows', [])))} cases"),
        ("Identity cards (same person?)", "/review/identity-cards", lambda j: "cards shown"),
        ("Low-confidence facts", "/review/facts", lambda j: "facts shown"),
    ]:
        R.check(s, name, path, f)

    # ------------------------------------------------------------------ 5. patterns
    s = section("5. Patterns: where and who")
    hs = R.check(s, "Hotspots, ranked (map of Andhra Pradesh)", "/hotspots/ranked", lambda j: f"{n(j['total'])} hotspots; top: {j['clusters'][0]['offence']}, {j['clusters'][0]['n_cases']} cases")
    R.check(s, "Hotspots for a station (Sub-Inspector)", "/hotspots/ranked", lambda j: f"{n(len(j['clusters']))} touching Korukonda", role="SI")
    R.check(s, "Where next: villages", q("/patterns/where-next", kind="village", limit=20), lambda j: f"{j['recently_risen']} recently risen")
    R.check(s, "Where next: map cells", q("/patterns/where-next", kind="cell", limit=20), lambda j: f"{len(j['rows'])} cells")
    R.check(s, "Manufacturing belts", "/patterns/belts", lambda j: f"{len(j['belts'])} belts")
    R.check(s, "Movement of accused", "/patterns/movement", lambda j: f"{n(j.get('moved'))} moved")
    R.check(s, "Co-accused groups", "/patterns/groups", lambda j: f"{len(j['rows'])} groups")
    R.check(s, "Brand words", "/patterns/words/brand", lambda j: f"{len(j.get('names', j.get('rows', [])))} names")
    R.check(s, "Hazard words", "/patterns/words/hazard", lambda j: f"{len(j.get('names', j.get('rows', [])))} names")
    R.check(s, "Detecting-unit yield (Commissioner only)", "/patterns/unit-yield", lambda j: f"{len(j.get('rows', []))} rows")
    R.check(s, "Detecting-unit yield refused to a Sub-Inspector", "/patterns/unit-yield", role="SI", expect=403)
    sp = R.check(s, "Spike alerts", "/patterns/spikes", lambda j: f"{len(j['current'])} current alerts")
    if sp and sp["current"]:
        x = sp["current"][0]
        R.check(s, f"Cases behind the {x['station']} alert", q("/patterns/spikes/cases", station=x["station_code"], nature=x["nature"], end=x["as_of"]),
                lambda j: f"{len(j['cases'])} cases")

    # ------------------------------------------------------------------ 6. reports
    s = section("6. Reports")
    sc = R.check(s, "Scorecard: stations", "/reports/scorecard", lambda j: f"{len(j['stations'])} stations")
    st = (sc or {}).get("stations", [{}])[0].get("code", "KRK")
    R.check(s, f"Scorecard for {st}", f"/reports/scorecard/{st}", lambda j: "station counts")
    R.check(s, f"Monthly review {month}, {st}", q("/reports/monthly", month=month, station=st), lambda j: f"{len(j['offence'])} offence types")
    R.check(s, "Weekly digest", "/reports/digest", lambda j: "what changed this week")
    R.check(s, "Report builder: every section's count", "/reports/builder", lambda j: f"{len(j.get('sections', {}))} sections")
    R.check(s, "Export lists", "/export-lists", lambda j: f"{len(j['lists'])} lists can be exported")
    R.check(s, "A list as rows (arrests pending)", "/lists/pending", lambda j: "rows shown")

    # ------------------------------------------------------------------ 7. forms
    s = section("7. Department forms and the station's own forms")
    R.check(s, "Station forms list", "/forms/custom", lambda j: f"{len(j['templates'])} station forms")
    R.check(s, "FIR fields a form can use", "/forms/custom/catalog", lambda j: f"{len(j['fields'])} fields")
    start, end = month + "-01", as_of
    R.check(s, f"I.D. liquor destruction proposal ({st})", q("/forms/destruction/preview", station=st, start=start, end=end), lambda j: "preview ready")

    # ------------------------------------------------------------------ 8. trust
    s = section("8. Trust: AI components and the audit log")
    R.check(s, "AI components card", "/ai-components", lambda j: f"{len(j.get('components', j) if isinstance(j, dict) else j)} components")
    R.check(s, "Audit log (latest)", q("/audit", limit=5), lambda j: f"latest entry {j['rows'][0]['seq'] if j.get('rows') else '-'}")
    R.check(s, "Audit chain check", "/audit/verify", lambda j: f"{n(j['rows_checked'])} entries, chain intact" if j["ok"] else (_ for _ in ()).throw(ValueError("chain broken")))

    # ------------------------------------------------------------------ 9. documents and uploads (--write)
    if a.write:
        s = section("9. Documents and uploads (adds audit entries)")
        xl = "application/vnd.openxmlformats"
        R.check(s, "Export arrests pending as CSV", q("/exports/pending", format="csv"), lambda b: "masked CSV", method="POST", save="export_pending.csv")
        R.check(s, "Export arrests pending as Excel", q("/exports/pending", format="xlsx"), lambda b: "masked Excel", method="POST", save="export_pending.xlsx")
        R.check(s, f"Monthly review report {month} ({st})", q("/reports/monthly", month=month, station=st), lambda b: "Word file", method="POST", save=f"monthly_{st}_{month}.docx")
        layout = json.loads((ROOT / "demo/jury_tests/reports/report_layout_monthly_review.json").read_text(encoding="utf-8"))
        R.check(s, "Report builder with the sample layout", "/reports/builder", lambda b: "Word file", method="POST", body=layout, save="built_report.docx")
        R.check(s, f"Destruction proposal ({st})", q("/forms/destruction", station=st, start=start, end=end), lambda b: "Word file", method="POST", save=f"destruction_{st}.docx")
        if case_id and forms and forms["forms"]:
            f0 = forms["forms"][0]["form"]
            c = f"/cases/{urllib.parse.quote(case_id)}"
            R.check(s, f"Department form {f0} for {case_id}", f"{c}/forms/{f0}", lambda b: "Word file", method="POST", save=f"{case_id}_{f0}.docx")
            R.check(s, f"Whole case file for {case_id}", f"{c}/case-file", lambda b: "zip of every form", method="POST", save=f"{case_id}_case_file.zip")
        for f in ["demo/new_fir/sample_fir_en.txt", "demo/new_fir/sample_fir_te.txt", "demo/jury_tests/case_work/sample_fir_3_en.docx"]:
            p = ROOT / f
            R.check(s, f"New FIR upload: read {p.name}", "/intake/extract", lambda j: f"{len(j['facts'])} facts read ({j['language']})", role="SI", method="POST",
                    raw=p.read_bytes(), headers={"X-File-Name": urllib.parse.quote(p.name)})
        body = json.loads((ROOT / "demo/jury_tests/forms/custom_form_seizure_memo.json").read_text(encoding="utf-8"))
        body["name"] = "Showcase check - seizure memo"
        made = R.check(s, "Make a station form, field by field", "/forms/custom", lambda j: f"{len((j.get('template') or j)['fields'])} fields", method="POST", body=body)
        tid = (made.get("template") or made).get("id") if made else None
        if tid and case_id:
            R.check(s, "Fill it for a case (preview)", q(f"/forms/custom/{tid}/preview", case_id=case_id), lambda j: f"{j['counts']['filled']} of {j['counts']['fields']} filled")
            R.check(s, "Generate it as Word", q(f"/forms/custom/{tid}/generate", case_id=case_id), lambda b: "Word file", method="POST", body={}, save="station_form_filled.docx")
            R.check(s, "Remove the showcase form again", f"/forms/custom/{tid}", lambda j: "removed", method="DELETE")
        tpl = ROOT / "demo/jury_tests/forms/station_seizure_memo_template.docx"
        up = R.check(s, "Upload a station's own Word form", "/forms/custom/upload", lambda j: f"{len((j.get('template') or j)['fields'])} placeholders found", method="POST",
                     raw=tpl.read_bytes(), headers={"X-File-Name": urllib.parse.quote("Showcase check - " + tpl.name)})
        tid = (up.get("template") or up).get("id") if up else None
        if tid:
            R.check(s, "Remove the uploaded form again", f"/forms/custom/{tid}", lambda j: "removed", method="DELETE")
        R.check(s, "Audit chain still intact after writing", "/audit/verify", lambda j: f"{n(j['rows_checked'])} entries" if j["ok"] else (_ for _ in ()).throw(ValueError("chain broken")))

    return write_report(R, a)


def write_report(R: Run, a) -> int:
    ok = sum(r.ok for r in R.results)
    bad = [r for r in R.results if not r.ok]
    lines = [f"# u-FIR showcase check", "", f"Site: {R.base} · {time.strftime('%d %b %Y %H:%M')} · mode: {'read and write' if a.write else 'read-only'}",
             "", f"**{ok} of {len(R.results)} checks passed.**" + (f" Failed: {', '.join(r.name for r in bad)}." if bad else ""), ""]
    cur = None
    for r in R.results:
        if r.section != cur:
            cur = r.section
            lines += ["", f"## {cur}", "", "| | Check | As | Time | What it shows |", "|---|---|---|---:|---|"]
        lines.append(f"| {'✅' if r.ok else '❌'} | {r.name} | {r.role} | {r.ms:,.0f} ms | {r.shows.replace('|', '/')} |")
    (R.out / "showcase_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\n{ok} of {len(R.results)} checks passed. Report: {R.out / 'showcase_report.md'}")
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
