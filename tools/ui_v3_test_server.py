"""UI v3 on the small INVENTED register of the unit tests (tests/test_p18.py) - for screenshots and click-through checks.
No Department data is read and nothing in the repository is written: the register is built in a temporary folder.

    python tools/ui_v3_test_server.py [--port 8010] [--rich]        then open http://127.0.0.1:8010/app/

--rich appends about 70 more INVENTED rows in the same format (a third station in a second district, wash cases in four villages
of one mandal, accused living in another mandal, accused named together, a run of cases at one station in the last 28 days), so
that the pattern pages have something to show. Every name and place in them is invented ("Test Accused-<n>", made-up villages).
"""
from __future__ import annotations

import argparse
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]


def rich_rows(start: int) -> list:
    """Invented rows in the unit tests' layout (tests/test_p18.py _rows), for screenshots of the pattern pages only."""
    from test_forms import EA_34, PA_7B8B
    from test_p18 import DPL, IDL, WASH
    rows: list = []

    def add(station, district, date, nature, accused="", to_arrest="", desc="seized", litres=5.0, lat=16.71, lon=81.10, village="Sampleveedhi", mandal="Samplemandal"):
        n = start + len(rows)
        y, m, d = date
        rows.append([n, f"{station}\n{district} District", f"{1000 + n}/{y}\n{d:02d}-{m:02d}-{y}", f"-, -, -, {village}, {mandal}", nature,
                     EA_34 if nature == DPL else PA_7B8B, f"SHO, {station}", accused, to_arrest, desc, f"{nature} : {litres:.3f} Lts", litres, 0, 0, 0, lat, lon])

    def acc(*people):                                      # (id, village, mandal) for A-1, A-2, ...
        return "".join(f"A-{k} -  Test Accused-{i}, R/o {v} (V), {m} (M).\n\n" for k, (i, v, m) in enumerate(people, 1))

    # wash in four villages of one mandal over the last 12 months: a manufacturing belt, a hotspot, hazard words
    villages = [("Kondapeta", 16.950, 81.250), ("Northpalli", 16.953, 81.254), ("Rayavaram", 16.947, 81.256), ("Tadipudi", 16.951, 81.247)]
    for vi, (v, la, lo) in enumerate(villages):
        for k in range(4):
            who = acc((960 + (vi * 4 + k) % 7, "Hillpeta", "Othermandal")) if k < 3 else ""
            add("KOVVURU", "East Godavari", (2025 + (k > 1), [10, 12, 3, 6][k], 3 + vi * 5 + k), WASH, accused=who, to_arrest="" if who else "Un-Known",
                desc="Destroyed 400 lts of FJ wash" + (" mixed with urea" if k == 0 else ""), litres=400.0, lat=la, lon=lo, village=v, mandal="Northmandal")
    # accused from another mandal at Eluru (a second flow); two of them named together, a third with each of them (a group of four)
    for k in range(6):
        add("ELURU", "Eluru", (2026, 2 + k, 8), IDL, accused=acc((980 + k % 3, "Riverpalli", "Eastmandal")), lat=16.76, lon=81.12, village="Testpuram")
    for k, people in enumerate([((970, "Testpuram", "Samplemandal"), (971, "Testpuram", "Samplemandal"), (972, "Demopeta", "Samplemandal")),
                                ((970, "Testpuram", "Samplemandal"), (971, "Testpuram", "Samplemandal"), (972, "Demopeta", "Samplemandal")),
                                ((972, "Demopeta", "Samplemandal"), (973, "Demopeta", "Samplemandal"))]):
        add("ELURU", "Eluru", (2026, 4 + k, 20), DPL, accused=acc(*people), desc=f"Classic Blue 180 ml - {10 + k} bottles", litres=1.8 + 0.18 * k, lat=16.79, lon=81.13, village="Demopeta")
    # Nuzvid: one case a month, then eight in the last 28 days of the register: a spike alert and a hotspot
    for m in range(2, 8):
        add("NUZVID", "Eluru", (2026, m, 12), IDL, to_arrest="Un-Known", lat=16.901, lon=81.10, village="Otherpalli")
    for d in (8, 11, 14, 17, 20, 24, 27, 31):
        add("NUZVID", "Eluru", (2026, 8, d), IDL, accused=acc((990 + d % 4, "Otherpalli", "Samplemandal")), desc="Seized 10 lts of ID liquor in Silver Stripes bottles",
            litres=10.0, lat=16.902, lon=81.101, village="Otherpalli")
    # a few duty-paid cases at Kovvuru so the second district has more than one offence type
    for k in range(5):
        add("KOVVURU", "East Godavari", (2026, 3 + k, 2), DPL, accused=acc((995 + k, "Kovvurpeta", "Southmandal")), desc=f"Good Friends 90 ml - {20 + k} bottles",
            litres=1.8, lat=17.01, lon=81.73, village="Kovvurpeta", mandal="Southmandal")
    return rows


def build(tmp: Path, rich: bool = False) -> Path:
    import openpyxl
    from test_p18 import HEAD3, _rows                       # the invented rows of the unit tests
    from src.ingest import jurisdiction as J
    from src.insights import build as IB
    from src.register import build as B
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["TEST DATA (invented for unit tests)"]); ws.append([None]); ws.append(HEAD3); ws.append([None] * 17)
    rows = _rows()
    if rich:
        rows += rich_rows(len(rows) + 1)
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
    ap.add_argument("--rich", action="store_true", help="append the invented rows of rich_rows() (for screenshots of the pattern pages)")
    a = ap.parse_args()
    import uvicorn
    from src.api.main import app                             # selects the default store ...
    import src.service as S
    db = build(Path(tempfile.mkdtemp(prefix="ufir_v3_")), a.rich)
    S.configure(db)                                          # ... so point the service at the invented register
    print(f"invented register: {db}\nUI v3: http://127.0.0.1:{a.port}/app/")
    uvicorn.run(app, host="127.0.0.1", port=a.port, log_level="warning")


if __name__ == "__main__":
    main()
