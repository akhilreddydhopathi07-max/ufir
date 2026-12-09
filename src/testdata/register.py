"""Read the Department's test register (one row per case) and turn each row into pipeline input.

The workbook is confidential: it is read in place (path from --xlsx or the UFIR_TESTDATA_XLSX environment variable),
never copied into the repository, and nothing in this module prints a cell value. Row layout (sheet 1): title in row 1,
two header rows (3-4), data from row 5, last row "Total:-" (excluded, used only as a checksum).

Each row becomes two documents in the test store:
  <case_id>/register_text.txt    the free-text cells exactly as written, under the register's own column headings.
                                 This is the ONLY text the existing extractor reads (the C1 test).
  <case_id>/register_cells.txt   the structured cells (offence type, itemised seizures, volumes, vehicles, lat/long).
                                 Never read by the extractor; each becomes a `reg_*` fact with the cell as evidence.
"""
from __future__ import annotations

import datetime as dt
import os
import re
from dataclasses import dataclass, field
from pathlib import Path

COLS = ["s_no", "station_district", "crime_no_date", "place", "nature", "section", "detected_by", "arrested", "to_arrest",
        "description", "itemised", "litres", "kgs", "count", "vehicles", "lat", "lon"]
HEAD = {"station_district": "Name of the Proh. & Excise Station, District", "crime_no_date": "Crime No, Date & Time",
        "place": "Place of Offence", "nature": "Nature of the Crime", "section": "Section of Law", "detected_by": "Detected by",
        "arrested": "Name & Address of the Persons - Arrested", "to_arrest": "Name & Address of the Persons - To be arrested",
        "description": "Contraband seized - Description", "itemised": "Contraband seized - Itemized seizures",
        "litres": "Contraband volume seized (in Ltrs)", "kgs": "Contraband volume seized (in Kgs)",
        "count": "Contraband volume seized (in No.)", "vehicles": "No.of vehicles", "lat": "Latitude", "lon": "Longitude"}
TEXT_COLS = ["station_district", "crime_no_date", "place", "section", "detected_by", "arrested", "to_arrest", "description"]
CELL_COLS = ["nature", "itemised", "litres", "kgs", "count", "vehicles", "lat", "lon"]

# 14 stations of the two test districts -> short codes in the STATION_YEAR_NNN case-id convention of the prototype.
# Codes must not collide with the synthetic register in data/jurisdictions.json (KVR is taken there, so Kovvuru is KVU).
STATION_CODES = {"DEVARAPALLI": "DVP", "KORUKONDA": "KRK", "KOVVURU": "KVU", "NIDADAVOLU": "NDD",
                 "RAJAMAHENDRAVARAM (NORTH)": "RJYN", "RAJAMAHENDRAVARAM (SOUTH)": "RJYS", "RANGAMPETA": "RGP",
                 "BHIMADOLE": "BMD", "CHINTALAPUDI": "CTP", "ELURU": "ELR", "JANGAREDDY GUDEM": "JRG", "KAIKALURU": "KKL",
                 "NUZVID": "NZD", "POLAVARAM": "PLV"}
ACCUSED_RE = re.compile(r"A-(\d+)\s*-\s*(.+?),\s*R/o\s+(.+?)\s*\(V\),\s*(.+?)\s*\(M\)", re.S)
ACCUSED_ID_RE = re.compile(r"Test Accused-(\d+)")
PLACEHOLDER_IDS = {"4", "7", "23"}       # from the 1 Dec check; re-verified by `profile`
ITEM_RE = re.compile(r"\s*(.+?)\s*:\s*([\d.]+)\s*([A-Za-z.]+)\s*(?:,|$)")


def xlsx_path(arg: str | None = None) -> Path:
    p = arg or os.environ.get("UFIR_TESTDATA_XLSX")
    if not p:
        raise SystemExit("give --xlsx or set UFIR_TESTDATA_XLSX (the register is read in place, never copied)")
    return Path(p)


def _s(v) -> str:
    return "" if v is None else str(v).replace("\xa0", " ").strip("\r")


@dataclass
class Row:
    raw: dict
    s_no: int
    station: str
    district: str
    cr_no: str
    cr_num: int
    cr_year: int
    date: dt.date
    nature: str
    litres: float
    kgs: float
    count: float
    vehicles: int
    lat: float
    lon: float
    arrested: list = field(default_factory=list)     # dicts: idx, name, village, mandal
    to_arrest: list = field(default_factory=list)
    items: list = field(default_factory=list)        # dicts: item, quantity, unit
    case_id: str = ""

    @property
    def accused(self) -> list:
        return self.arrested + self.to_arrest

    @property
    def split(self) -> str:
        return "dev" if self.date.year == 2025 else "test" if self.date.year == 2026 else "other"


def parse_accused(cell: str) -> list[dict]:
    return [{"idx": int(m.group(1)), "name": " ".join(m.group(2).split()), "village": " ".join(m.group(3).split()),
             "mandal": " ".join(m.group(4).split())} for m in ACCUSED_RE.finditer(cell)]


def parse_items(cell: str) -> list[dict]:
    out = []
    for part in cell.split(","):
        m = re.match(r"\s*(.+?)\s*:\s*([\d.]+)\s*([A-Za-z.]+)\s*$", part)
        if m:
            out.append({"item": m.group(1), "quantity": float(m.group(2)), "unit": m.group(3)})
    return out


def read_rows(path: Path) -> tuple[list[Row], dict]:
    import openpyxl
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    ws = wb[wb.sheetnames[0]]
    allrows = list(ws.iter_rows(values_only=True))
    meta = {"sheet": wb.sheetnames[0], "title": _s(allrows[0][0]), "n_rows_in_sheet": len(allrows), "n_cols": max(len(r) for r in allrows),
            "total_row": None}
    data = allrows[4:]
    if data and "Total" in " ".join(_s(c) for c in data[-1]):
        t = data.pop()
        meta["total_row"] = {"litres": float(_s(t[11])), "kgs": float(_s(t[12])), "count": float(_s(t[13])), "vehicles": float(_s(t[14]))}
    rows, seen = [], {}
    for r in data:
        raw = {c: (r[i] if i < len(r) else None) for i, c in enumerate(COLS)}
        st, _, di = _s(raw["station_district"]).partition("\n")
        cr, _, d = _s(raw["crime_no_date"]).partition("\n")
        num, _, yr = cr.partition("/")
        station = " ".join(st.split())
        row = Row(raw=raw, s_no=int(raw["s_no"]), station=station, district=re.sub(r"\s+District\s*$", "", " ".join(di.split())),
                  cr_no=cr.strip(), cr_num=int(num), cr_year=int(yr), date=dt.datetime.strptime(d.strip(), "%d-%m-%Y").date(),
                  nature=" ".join(_s(raw["nature"]).split()), litres=float(raw["litres"] or 0), kgs=float(raw["kgs"] or 0),
                  count=float(raw["count"] or 0), vehicles=int(raw["vehicles"] or 0), lat=float(raw["lat"]), lon=float(raw["lon"]),
                  arrested=parse_accused(_s(raw["arrested"])), to_arrest=parse_accused(_s(raw["to_arrest"])),
                  items=parse_items(_s(raw["itemised"])))
        code = STATION_CODES.get(station.upper(), re.sub(r"[^A-Z]", "", station.upper())[:5])
        cid = f"{code}_{row.cr_year}_{row.cr_num:03d}"
        seen[cid] = seen.get(cid, 0) + 1
        if seen[cid] > 1:                       # same station + crime no/year twice in the register: keep both, suffix the id
            cid = f"{cid}{chr(96 + seen[cid])}"
        row.case_id = cid
        rows.append(row)
    meta["duplicate_case_keys"] = sum(1 for v in seen.values() if v > 1)
    return rows, meta


def build_documents(row: Row):
    """(text_doc, cells_doc, spans): spans[col] = (doc_id, start, end) of each cell inside its document."""
    from ..ingest.language import detect_language
    from ..ingest.loader import Document
    spans = {}

    def make(name, cols):
        parts, pos = [], 0
        doc_id = f"{row.case_id}/{name}"
        for c in cols:
            label = HEAD[c] + ": "
            cell = _s(row.raw[c])
            parts.append(label + cell + "\n")
            spans[c] = (doc_id, pos + len(label), pos + len(label) + len(cell))
            pos += len(parts[-1])
        text = "".join(parts)
        return Document(doc_id=doc_id, case_id=row.case_id, file=name, text=text, doc_type="register",
                        language=detect_language(text), source="register")
    return make("register_text.txt", TEXT_COLS), make("register_cells.txt", CELL_COLS), spans
