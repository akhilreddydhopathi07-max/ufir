"""Import the Department's test register into its own structured store (P13 items 1, 2 and 8).

    python3 -m src.register.importer --xlsx "<folder>/TESTDATA.xlsx" [--db data/testdata/ufir_register.db]

What goes into the store
  * one case per register row; station, district, crime number and date come from the register's structured columns;
  * every fact the other modules read, each with the register cell (or the part of it) as evidence:
      person   one per accused entry - pseudonymised id, village, mandal, arrested / to be arrested
      seizure  one per itemised seizure - register item, the prototype's substance class, quantity, unit
      section  one per normalised citation (src/register/sections.py) + the charge pattern of the cell
      date     the register date (event_type "fir")
      place    offence location: "village, mandal" with the register's latitude / longitude
      offence_type, vehicle_count, station, district, cr_no
  * two documents per case with the cells as written, AFTER masking (src/register/mask.py): third-party names in the place
    cell, phone numbers and vehicle numbers never enter the store, so no screen, export or log can show them.
The free-text extractor is not run on register rows: P12 showed it is not reliable on this layout, and the register's own
columns already hold the answers. It stays in use for FIR text (the synthetic store).

data/ufir.db is never opened. The workbook is read in place and is never copied.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sqlite3
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.extract.schema import CaseExtraction, EvidenceSpan, Fact  # noqa: E402
from src.extract.store import SCHEMA, save_case  # noqa: E402
from src.ingest.loader import Document  # noqa: E402
from src.register import mask as M  # noqa: E402
from src.register.sections import parse as parse_sections  # noqa: E402
from src.testdata.register import ACCUSED_ID_RE, ACCUSED_RE, CELL_COLS, HEAD, PLACEHOLDER_IDS, TEXT_COLS, _s, read_rows, xlsx_path  # noqa: E402

REGISTER_DB = ROOT / "data" / "testdata" / "ufir_register.db"
# register item -> the prototype's substance vocabulary (data/statutes/offence_section_map.json `substance_classes`)
ITEM_CLASS = {"Illicitly Distilled - Liquor": ("ID arrack", "arrack"), "Fermented Jaggery Wash": ("fermented jaggery wash", "wash"),
              "Duty Paid - Liquor": ("liquor bottles", "liquor"), "Duty Paid - Beer": ("beer", "liquor"),
              "Non-Duty Paid - Liquor": ("non-duty-paid IMFL", "liquor"), "Non-Duty Paid - Beer": ("beer", "liquor"),
              "Public Consumption": ("liquor bottles", "liquor"), "Dry Ganja": ("dry ganja", "ganja"),
              "Narcotics Drugs & Psychotropic Substances": ("dry ganja", "ganja")}
UNIT = {"lts": "L", "kgs": "kg", "no": "count"}
REGISTER_SCHEMA = """
CREATE TABLE IF NOT EXISTS register_cases (
  case_id TEXT PRIMARY KEY, s_no INTEGER, station_code TEXT, station TEXT, district TEXT, cr_no TEXT, date TEXT, split TEXT, nature TEXT,
  litres REAL, kgs REAL, count REAL, vehicles INTEGER, lat REAL, lon REAL, locality TEXT, n_arrested INTEGER, n_to_arrest INTEGER,
  n_accused_named INTEGER, has_placeholder_id INTEGER, charge_pattern TEXT, charge_base TEXT, cites_rules INTEGER, items_json TEXT);
CREATE INDEX IF NOT EXISTS idx_reg_station ON register_cases(station_code, date);
CREATE INDEX IF NOT EXISTS idx_reg_nature ON register_cases(nature, date);
CREATE TABLE IF NOT EXISTS store_meta (key TEXT PRIMARY KEY, value TEXT);
"""


def place_words(rows) -> set:
    """P24: lower-case words of every village and mandal in the register's own columns (the place cell's last two parts and the
    accused entries' village and mandal), plus station and district names. Used only so that a village name inside a narrative
    is not masked as if it were a person's name; a word next to a title or initials is masked whatever it is."""
    out = set()
    for r in rows:
        parts = [M.locality(_s(r.raw["place"])), r.station, r.district] + [f"{a['village']} {a['mandal']}" for a in r.accused]
        out.update(w.lower() for w in re.findall(r"[A-Za-z]+", " ".join(parts)) if len(w) > 2)
    return out


def masked_cells(row, places: set | None = None) -> tuple[dict, Counter]:
    cells, n = {}, Counter()
    for c in TEXT_COLS + CELL_COLS:
        raw = _s(row.raw[c])
        if c == "place":
            cells[c], k = M.mask_place(raw)
        elif c == "description":
            cells[c], k = M.mask_description(raw, places)
        elif c in ("section", "station_district", "crime_no_date", "arrested", "to_arrest", "nature", "itemised"):
            cells[c], k = raw, {}
        elif c == "detected_by":
            cells[c], k = M.mask_numbers(raw)
        else:
            cells[c], k = raw, {}
        for key, v in k.items():
            n[key] += v
            n["cells_with_" + key] += bool(v)
    return cells, n


def build_case(row, places: set | None = None) -> tuple[CaseExtraction, list[Document], dict, Counter]:
    cells, nmask = masked_cells(row, places)
    spans, docs = {}, []
    for name, cols in (("register_text.txt", TEXT_COLS), ("register_cells.txt", CELL_COLS)):
        parts, pos, doc_id = [], 0, f"{row.case_id}/{name}"
        for c in cols:
            label = HEAD[c] + ": "
            parts.append(label + cells[c] + "\n")
            spans[c] = (doc_id, pos + len(label), pos + len(label) + len(cells[c]))
            pos += len(parts[-1])
        docs.append(Document(doc_id=doc_id, case_id=row.case_id, file=name, text="".join(parts), doc_type="register", language="english", source="register"))
    text_of = {d.doc_id: d.text for d in docs}
    ce = CaseExtraction(case_id=row.case_id, station=row.station.title(), district=row.district, cr_no=row.cr_no)
    n = 0

    def fact(field, value, col, normalized=None, sub: tuple[int, int] | None = None):
        nonlocal n
        n += 1
        doc_id, s, e = spans[col]
        if sub:
            s, e = s + sub[0], s + sub[1]
        f = Fact(fact_id=f"{row.case_id}:F{n:03d}", case_id=row.case_id, field=field, value=value, normalized=normalized or {}, confidence=1.0,
                 status="auto_accepted", rule=f"register:{col}", validator_ok=True,
                 evidence=EvidenceSpan(doc_id=doc_id, start=s, end=e, text=text_of[doc_id][s:e]))
        ce.facts.append(f)
        return f
    fact("station", {"name": row.station.title()}, "station_district")
    fact("district", {"name": row.district}, "station_district")
    fact("cr_no", {"cr_no": row.cr_no}, "crime_no_date")
    fact("date", {"raw": row.date.strftime("%d-%m-%Y"), "event_type": "fir"}, "crime_no_date", {"iso": row.date.isoformat()})
    loc = M.locality(_s(row.raw["place"]))
    fact("place", {"name": loc or row.station.title(), "role": "offence_location", "lat": row.lat, "lon": row.lon}, "place")
    fact("offence_type", {"nature": row.nature, "class": ITEM_CLASS.get(row.nature, (None, None))[1]}, "nature")
    # accused: one fact per entry, evidence = that entry inside the cell
    has_placeholder = False
    for col, status in (("arrested", "arrested"), ("to_arrest", "to_be_arrested")):
        for m in ACCUSED_RE.finditer(cells[col]):
            name = " ".join(m.group(2).split())
            idm = ACCUSED_ID_RE.search(name)
            pid = idm.group(1) if idm else None
            ph = pid in PLACEHOLDER_IDS
            has_placeholder |= ph
            fact("person", {"name_as_written": name, "role": "accused", "village": " ".join(m.group(3).split()), "mandal": " ".join(m.group(4).split()),
                            "accused_index": int(m.group(1)), "arrest_status": status, "pseudonymised_id": pid, "placeholder_id": ph}, col,
                 sub=(m.start(), m.end()))
    for it in row.items:
        label, cls = ITEM_CLASS.get(it["item"], (it["item"], None))
        unit = UNIT.get(it["unit"].lower().rstrip("."), it["unit"])
        qtxt = f"{it['quantity']:g} {'litres' if unit == 'L' else unit}"
        mm = re.search(re.escape(it["item"]) + r"\s*:\s*[\d.]+\s*[A-Za-z.]+", cells["itemised"])
        fact("seizure", {"item": label, "register_item": it["item"], "class": cls, "quantity_as_written": qtxt, "quantity": it["quantity"], "unit": unit,
                         "destroyed_on_spot": False}, "itemised",
             {"quantity": it["quantity"], "unit": unit, "litres": it["quantity"] if unit == "L" else None}, sub=(mm.start(), mm.end()) if mm else None)
    fact("vehicle_count", {"n": row.vehicles}, "vehicles")
    P = parse_sections(cells["section"])
    for c in P.citations:
        if c.act:
            fact("section", {"raw": c.raw, "charge_pattern": P.pattern, "charge_base": P.pattern_base, "ambiguous": c.ambiguous},
                 "section", {"act": c.act, "section": c.section, "kind": "offence", "in_index": c.in_index})
    for r in P.rules:
        fact("rule_citation", {"raw": r["raw"], "family": r["family"], "status": r["status"], "rules": r["rules"]}, "section")
    reg = {"case_id": row.case_id, "s_no": row.s_no, "station_code": row.case_id.rsplit("_", 2)[0], "station": row.station.title(), "district": row.district,
           "cr_no": row.cr_no, "date": row.date.isoformat(), "split": row.split, "nature": row.nature, "litres": row.litres, "kgs": row.kgs,
           "count": row.count, "vehicles": row.vehicles, "lat": row.lat, "lon": row.lon, "locality": loc, "n_arrested": len(row.arrested),
           "n_to_arrest": len(row.to_arrest), "n_accused_named": len(row.accused), "has_placeholder_id": int(has_placeholder),
           "charge_pattern": P.pattern, "charge_base": P.pattern_base, "cites_rules": int(bool(P.rules)), "items_json": json.dumps(row.items)}
    return ce, docs, reg, nmask


def import_register(xlsx: Path, db: Path = REGISTER_DB, limit: int | None = None) -> dict:
    t0 = time.perf_counter()
    rows, meta = read_rows(xlsx)
    t_read = time.perf_counter() - t0
    if limit:
        rows = rows[:limit]
    db.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(db)
    con.executescript(SCHEMA + REGISTER_SCHEMA)
    con.execute("DELETE FROM register_cases")
    by_field, masks = Counter(), Counter()
    places = place_words(rows)                               # P24: village and mandal names from the register's own columns
    for r in rows:
        ce, docs, reg, nm = build_case(r, places)
        save_case(con, ce, docs, provider="register")
        con.execute("UPDATE cases SET station=?, district=?, cr_no=?, fir_date=? WHERE case_id=?", (reg["station"], reg["district"], reg["cr_no"], reg["date"], r.case_id))
        con.execute("INSERT OR REPLACE INTO register_cases VALUES (" + ",".join("?" * len(reg)) + ")", list(reg.values()))
        masks.update(nm)
        by_field.update(f.field for f in ce.facts)
    stats = {"cases": len(rows), "documents": 2 * len(rows), "facts": sum(by_field.values()), "by_field": dict(sorted(by_field.items())),
             "masking": {k: masks[k] for k in sorted(masks)}, "read_seconds": round(t_read, 2), "total_row": meta["total_row"]}
    for k, v in {"kind": "register", "label": "Department test data: accused pseudonymised, personal details masked", "sheet": meta["sheet"],
                 "imported_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "masked": "1", "cases": str(len(rows)),
                 "import_stats": json.dumps(stats)}.items():
        con.execute("INSERT OR REPLACE INTO store_meta VALUES (?,?)", (k, v))
    con.commit()
    con.close()
    stats["seconds"] = round(time.perf_counter() - t0, 2)
    return stats


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--xlsx", help="path to TESTDATA.xlsx (or set UFIR_TESTDATA_XLSX)")
    ap.add_argument("--db", default=str(REGISTER_DB))
    a = ap.parse_args(argv)
    assert Path(a.db).resolve() != (ROOT / "data" / "ufir.db").resolve(), "the register never goes into data/ufir.db"
    print(json.dumps(import_register(xlsx_path(a.xlsx), Path(a.db)), indent=1))


if __name__ == "__main__":
    main()
