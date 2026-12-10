"""UI v3 on the small INVENTED register of the unit tests (tests/test_p18.py) - for screenshots and click-through checks.
No Department data is read and nothing in the repository is written: the register is built in a temporary folder.

    python tools/ui_v3_test_server.py [--port 8010]        then open http://127.0.0.1:8010/app/
"""
from __future__ import annotations

import argparse
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]


def build(tmp: Path) -> Path:
    import openpyxl
    from test_p18 import HEAD3, _rows                       # the invented rows of the unit tests
    from src.ingest import jurisdiction as J
    from src.insights import build as IB
    from src.register import build as B
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["TEST DATA (invented for unit tests)"]); ws.append([None]); ws.append(HEAD3); ws.append([None] * 17)
    rows = _rows()
    for r in rows:
        ws.append(r)
    ws.append(["\xa0"] * 6 + ["Total:-"] + ["\xa0"] * 4 + [str(sum(r[11] for r in rows)), "0", "0", "0", "\xa0", "\xa0"])
    xlsx = tmp / "register.xlsx"
    wb.save(xlsx)
    J.TESTDATA_JURISDICTIONS = tmp / "jurisdictions_testdata.json"      # never the repository's file
    db = tmp / "ufir_register.db"
    B.run(xlsx, db, B.STEPS)
    IB.build(db)
    return db


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8010)
    a = ap.parse_args()
    import uvicorn
    from src.api.main import app                             # selects the default store ...
    import src.service as S
    db = build(Path(tempfile.mkdtemp(prefix="ufir_v3_")))
    S.configure(db)                                          # ... so point the service at the invented register
    print(f"invented register: {db}\nUI v3: http://127.0.0.1:{a.port}/app/")
    uvicorn.run(app, host="127.0.0.1", port=a.port, log_level="warning")


if __name__ == "__main__":
    main()
