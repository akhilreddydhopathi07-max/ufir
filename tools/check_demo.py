"""P24: self-check for the presentation build. Prints PASS or FAIL per line and exits 1 if any line fails.

    python tools/check_demo.py                 (tools\\check_demo.ps1 runs exactly this; nothing to type or edit)

It checks: the packages; the Department's forms folder; the demo2 store (both copies, audit chain, clean working copy, review
lists, rules index); every page of proposal/demo-script-v3.md renders with no exception and shows no name pattern; both forms
of the script generate on the Department's layout; and nothing reaches outside this computer.
Page views write nothing. The two forms are generated on a temporary copy of the store, so the demo's entry numbers do not move.
"""
from __future__ import annotations

import importlib
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
os.chdir(ROOT)
warnings.filterwarnings("ignore")
os.environ.setdefault("STREAMLIT_LOGGER_LEVEL", "error")
import logging  # noqa: E402

logging.disable(logging.WARNING)                                  # only this script's own PASS / FAIL lines are printed
FAILS: list[str] = []
PACKAGES = ["streamlit", "pandas", "altair", "docx", "openpyxl", "fastapi", "uvicorn", "sklearn", "rapidfuzz", "indic_transliteration", "networkx", "matplotlib"]
STATION, MONTH = "KRK", ("2026-10-01", "2026-10-31")
URL = re.compile(r"""(?:src|href)\s*=\s*["']?(https?://(?!localhost|127\.0\.0\.1)[^"'\s>]+)|url\(\s*["']?(https?://(?!localhost|127\.0\.0\.1)[^"')\s]+)|@import\s+["']?(https?://[^"'\s;]+)""", re.I)


def line(ok: bool, text: str) -> bool:
    print(("PASS  " if ok else "FAIL  ") + text, flush=True)
    if not ok:
        FAILS.append(text)
    return ok


def pages(case: str, si: str) -> list[tuple]:
    """(label, user, page, extra query, session state) for every app page of demo-script-v3.md, in script order."""
    return [("HQ overview", "hq", "overview", {}, {}), ("HQ manufacturing belts", "hq", "patterns", {"sec": "belts"}, {}), ("HQ where next", "hq", "patterns", {"sec": "next"}, {}),
            ("HQ section consistency", "hq", "overview", {}, {"v2_ov_sec": "cons"}), ("HQ weekly digest", "hq", "reports", {"sec": "digest"}, {}),
            ("SI overview", si, "overview", {}, {}), ("SI pending arrests", si, "checks", {"sec": "pending"}, {}), ("SI quantity check", si, "checks", {"sec": "quantity"}, {}),
            ("SI case, sections", si, "case", {"case": case, "tab": "legal"}, {}), ("SI destruction proposal", si, "overview", {}, {"v2_ov_sec": "des"}),
            ("SI case, Department forms", si, "case", {"case": case, "tab": "draft"}, {}), ("SI Ask u-FIR", si, "ask", {}, {}),
            ("HQ audit log", "hq", "audit", {}, {}), ("HQ AI components", "hq", "components", {}, {})]


def rendered(at) -> str:
    parts = []
    for kind in ("markdown", "caption", "info", "success", "warning", "error", "text", "title", "header", "subheader"):
        parts += [str(getattr(e, "value", "")) for e in getattr(at, kind, [])]
    for d in getattr(at, "dataframe", []):
        try:
            parts.append(d.value.to_csv(index=False))
        except Exception:
            pass
    return "\n".join(parts)


def name_hits(text: str, places: set) -> int:
    """Name patterns left in rendered text. A village name written with an initial, an office word after a title and trade wording are not names."""
    from src.register.demo2 import SCAN, _TRADE
    from src.register.mask import SAFE
    plain = re.sub(r"<[^>]+>", " ", text)
    n = 0
    for k, rx in SCAN.items():
        for m in rx.finditer(plain):
            s = m.group(0)
            last = re.findall(r"[A-Za-z]+", s)[-1].lower() if re.findall(r"[A-Za-z]+", s) else ""
            if k == "initials_then_a_name" and (_TRADE.match(s) or last in places or last in SAFE):
                continue
            if k in ("title_then_a_capitalised_word", "house_of_then_a_capitalised_word") and (last in SAFE or last in places):
                continue
            if k == "vehicle_number":
                continue                                           # crime numbers and form references match this shape; the store scan covers vehicles
            n += 1
    return n


def synthetic_page() -> int:
    """Run in a child process: the v1 synthetic case page of the script (Telugu FIR, highlighted facts, summary)."""
    os.environ.pop("UFIR_STORE", None)
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(str(ROOT / "src" / "ui" / "app.py"), default_timeout=180)
    for k, v in dict(user="si_mtm", page="case", case="MTM_2021_002", lang="te").items():
        at.query_params[k] = v
    at.run()
    text = rendered(at)
    ok = not at.exception and ("synthetic" in text.lower() or "కృత్రిమ" in text)
    print(json.dumps({"ok": bool(ok), "exceptions": len(at.exception), "external": len(URL.findall(text))}))
    return 0 if ok else 1


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if "--synthetic" in a:
        return synthetic_page()
    store_arg = Path(a[a.index("--store") + 1]) if "--store" in a else None
    print("u-FIR presentation build: self-check\n")

    # 1. packages
    missing = []
    for p in PACKAGES:
        try:
            importlib.import_module(p)
        except Exception:
            missing.append(p)
    line(not missing, "packages present" + (f" - missing: {', '.join(missing)} (pip install -r requirements.txt)" if missing else f" ({len(PACKAGES)} checked)"))
    if missing:
        return finish()

    # 2. the Department's forms folder
    from src.forms import docx_fill as DF
    maps = {f: json.loads((DF.MAPS / f"{f}.json").read_text(encoding="utf-8")).get("template") for f in ("fir", "destruction")}
    found = {f: DF.find_template(t) for f, t in maps.items() if t}
    line(DF.forms_dir() is not None and all(found.values()) and len(found) == 2,
         "Department forms folder found, with the FIR and the destruction proposal" if DF.forms_dir() and all(found.values())
         else "Department forms folder NOT found (forms would be rebuilt, not filled in place): put \"Datasets for u-FIR\\formats\" on the Desktop or set UFIR_FORMS_DIR")

    # 3. the store
    from src.register import demo2 as D2
    working = store_arg or D2.WORKING
    if not (D2.FROZEN.exists() and working.exists()):
        line(False, "demo2 store present - missing: run  python -m src.register.demo2 build --xlsx <TESTDATA.xlsx>  once, then tools\\run_demo.ps1")
        return finish()
    fz, wk = D2.head2(D2.FROZEN), D2.head2(working)
    line(fz["chain_ok"] and wk["chain_ok"], f"audit chain intact in both copies ({wk['audit_rows']:,} entries checked in the working copy)")
    line(wk["head_seq"] == fz["head_seq"], f"working copy is clean: audit head {wk['head_seq']:,}, so the first logged action is entry {wk['head_seq'] + 1:,}"
         if wk["head_seq"] == fz["head_seq"] else f"working copy is {wk['head_seq'] - fz['head_seq']} entries ahead of the frozen copy: run tools\\run_demo.ps1 (it resets the store)")
    line(wk["cases"] == fz["cases"] and wk["derived_rows"] > 0, f"store holds {wk['cases']:,} cases and the derived outputs' log ({wk['derived_rows']} entries) in the audit trail")
    os.environ["UFIR_STORE"] = str(working)
    os.environ.setdefault("UFIR_FEATURES_OFF", "form_intimation48,form_advice")
    from src import service as S
    S.select_store()
    from src.insights import views as V
    st_ = V.status()
    line(bool(st_.get("ok")), "review lists built for this store" if st_.get("ok") else f"review lists not usable ({st_.get('reason')}): run  python -m src.insights.build")
    line(S.store_info().get("practice_level") == "section", "2025 practice line is at section level in this store")
    from src.rules import search as RS
    line(RS.has_department_index(), "rules index built from the Department's Acts and orders" if RS.has_department_index()
         else "rules index NOT built: run  python -m src.rules.build  (the look-up would use the verified index only)")
    sc = D2.scan(working)
    left = sum(v for c in sc["lines_still_matching"].values() for v in c.values())
    line(left == 0, f"store scan: {left} cells still match a name, phone or vehicle pattern ({sc['lines_with_a_mask'].get('description', 0)} description lines and "
                    f"{sc['lines_with_a_mask'].get('place', 0)} place cells carry a mask)")

    # 4. every script page; 6. nothing leaves this computer
    ids = D2.demo_ids(working)
    case = (ids["case"] or {}).get("case_id")
    line(bool(case and ids["other"]), "demo case and the restricted-question case chosen by rule" if case else "no demo case found by the rule")
    con = S._con()
    places = set()
    for loc, stn, dist in con.execute("SELECT DISTINCT locality, station, district FROM register_cases"):
        places.update(w.lower() for w in re.findall(r"[A-Za-z]+", f"{loc} {stn} {dist}"))
    con.close()
    outside: list = []
    real_connect = socket.socket.connect

    def guarded(self, address):
        host = address[0] if isinstance(address, tuple) else str(address)
        if isinstance(address, tuple) and host not in ("127.0.0.1", "::1", "localhost"):
            outside.append(host)
        return real_connect(self, address)
    socket.socket.connect = guarded
    from streamlit.testing.v1 import AppTest
    si = "si_" + STATION.lower()
    bad_pages, names, urls, slow = 0, 0, 0, []
    for label, user, page, extra, state in pages(case or "", si):
        at = AppTest.from_file(str(ROOT / "src" / "ui" / "app_v2.py"), default_timeout=180)
        for k, v in dict(user=user, page=page, **extra).items():
            at.query_params[k] = v
        for k, v in state.items():
            at.session_state[k] = v
        t0 = time.time()
        at.run()
        secs = time.time() - t0
        text = rendered(at)
        n_names, n_urls = name_hits(text, places), len(URL.findall(text))
        ok = not at.exception and len(text) > 200 and n_names == 0 and n_urls == 0
        bad_pages += not ok
        names += n_names
        urls += n_urls
        slow.append(secs)
        line(ok, f"page renders: {label} ({secs:.1f} s)" + ("" if ok else f" - exceptions {len(at.exception)}, name patterns {n_names}, outside addresses {n_urls}"))
    r = subprocess.run([sys.executable, str(Path(__file__).resolve()), "--synthetic"], capture_output=True, text=True, cwd=ROOT,
                       env={k: v for k, v in os.environ.items() if k not in ("UFIR_STORE", "UFIR_FEATURES_OFF")})
    line(r.returncode == 0, "page renders: synthetic Telugu FIR and summary (the port 8502 window)" + ("" if r.returncode == 0 else " - " + (r.stdout + r.stderr).strip()[-200:]))
    after = D2.head2(working)
    line(after["head_seq"] == wk["head_seq"], f"page views wrote nothing (audit head still {after['head_seq']:,})")

    # 5. both forms of the script, on a temporary copy
    tmp = Path(tempfile.mkdtemp(prefix="ufir_check_"))
    try:
        copy = tmp / "ufir_demo2_check.db"
        shutil.copyfile(working, copy)
        S.configure(copy)
        u = S.make_user("SI", STATION)
        d = S.generate_form(u, "destruction", station=STATION, start=MONTH[0], end=MONTH[1])
        f = S.generate_form(u, "fir", case_id=case)
        for name, g in (("destruction proposal", d), ("FIR", f)):
            ok = bool(g.get("docx")) and g.get("layout") == "department" and len(DF.docx_text(g["docx"])) > 200
            line(ok, f"form generates on the Department's layout: {name} ({g.get('counts', {}).get('filled', 0)} of {g.get('counts', {}).get('fields', 0)} fields pre-filled, audit entry on the copy {g.get('audit_seq')})"
                 if ok else f"form: {name} - " + (g.get("error") or g.get("message") or f"layout is '{g.get('layout')}', not the Department's"))
    finally:
        S.configure(working)
        shutil.rmtree(tmp, ignore_errors=True)
    socket.socket.connect = real_connect

    # 6. zero external requests
    cfg = (ROOT / ".streamlit" / "config.toml").read_text(encoding="utf-8") if (ROOT / ".streamlit" / "config.toml").exists() else ""
    from src.ui import style as UI
    css = "\n".join(str(v) for v in vars(UI).values() if isinstance(v, str))
    line(not outside, f"zero outgoing connections while rendering and generating ({len(outside)} attempted)")
    line(urls == 0 and not URL.search(css), "zero outside addresses in the rendered pages and the style sheet (map, fonts and scripts are local)")
    line(bool(re.search(r"gatherUsageStats\s*=\s*false", cfg)), "browser usage statistics are switched off (.streamlit/config.toml)")
    print(f"\nslowest first render: {max(slow):.1f} s - open every page once before the jury arrives (rehearsal checklist)")
    return finish()


def finish() -> int:
    print("\n" + ("ALL CHECKS PASSED" if not FAILS else f"{len(FAILS)} CHECK(S) FAILED - see the FAIL lines above"))
    return 1 if FAILS else 0


if __name__ == "__main__":
    raise SystemExit(main())
