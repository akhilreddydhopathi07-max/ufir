"""Page-load and API timings on a register store (P13 report, efficiency table).

    UFIR_STORE=<store path or "testdata"> python3 -m src.register.timing [--json reports/testdata/p13_metrics/timing.json]

Every dashboard page is rendered headless (streamlit AppTest) in a fresh session through the app's own deep links, as HQ and as
one SI; each is run twice (first load, then a repeat in a new session with warm caches). API calls go through FastAPI's test client.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--json"); ap.add_argument("--si", default="si_elr"); a = ap.parse_args(argv)
    import src.service as S
    info = S.select_store()
    assert S.is_register(), "set UFIR_STORE to a register store"
    from streamlit.testing.v1 import AppTest
    app = str(ROOT / "src" / "ui" / "app.py")
    si = S.demo_user(a.si)
    own = S.list_cases(si, limit=1)["items"][0]["case_id"]
    rep = [p for p in S.repeat_offenders(si)["persons"] if p["repeat_in_scope"]]
    out = {"store": str(info["path"]), "store_mb": round(Path(info["path"]).stat().st_size / 1e6, 1), "pages": {}, "api": {}}
    pages = [("overview", {}), ("hotspots", {}), ("search", {"q": "Eluru"}), ("ask", {"ask": "how many litres were seized by station in 2025"}),
             ("case", {"case": own}), ("case", {"case": own, "tab": "legal"}), ("person", {"person": rep[0]["person_id"]} if rep else {}),
             ("networks", {}), ("review", {}), ("audit", {})]
    for uid in ("hq", a.si):
        res = {}
        for page, qp in pages:
            name = page + ("" if not qp else " (" + ", ".join(k for k in qp) + ")")
            runs = []
            exc = 0
            for _ in range(2):
                at = AppTest.from_file(app, default_timeout=170)
                at.query_params["user"] = uid; at.query_params["page"] = page
                for k, v in qp.items():
                    at.query_params[k] = v
                t = time.perf_counter(); at.run(); runs.append(round(time.perf_counter() - t, 2))
                exc += len(at.exception)
            res[name] = {"first_s": runs[0], "repeat_s": runs[1], "exceptions": exc, "rendered": at.session_state["nav"]}
        out["pages"][uid] = res
    from fastapi.testclient import TestClient
    import src.api.main as M
    cl = TestClient(M.app)
    for name, hdr in (("HQ", {"X-Role": "HQ", "X-User": "timing"}), ("SI", {"X-Role": "SI", "X-Jurisdiction": si.station, "X-User": "timing"})):
        calls = {}
        for url in ("/cases?limit=20", f"/cases/{own}", f"/cases/{own}/facts", f"/cases/{own}/legal", "/hotspots", "/search?q=Eluru", "/audit?limit=20", "/audit/verify"):
            t = time.perf_counter(); r = cl.get(url, headers=hdr)
            calls[url.replace(own, "<case>")] = {"status": r.status_code, "seconds": round(time.perf_counter() - t, 2)}
        t = time.perf_counter(); r = cl.post("/ask", headers=hdr, json={"question": "how many cases by offence type in 2025"})
        calls["POST /ask"] = {"status": r.status_code, "seconds": round(time.perf_counter() - t, 2)}
        out["api"][name] = calls
    print(json.dumps(out, indent=1))
    if a.json:
        Path(a.json).parent.mkdir(parents=True, exist_ok=True)
        Path(a.json).write_text(json.dumps(out, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
