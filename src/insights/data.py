"""Read the register store (read-only) into plain rows for the insight modules. Nothing here writes to the store."""
from __future__ import annotations

import datetime as dt
import json
import math
import sqlite3
from dataclasses import dataclass, field
from pathlib import Path

DESC_LABEL = "Contraband seized - Description"
PLACEHOLDER_METHOD = "placeholder_id_not_linked"


def derived_path(store_path) -> Path:
    """The derived file sits beside the store: ufir_demo.db -> ufir_demo.insights.db."""
    p = Path(store_path)
    return p.with_name(p.stem + ".insights.db")


def connect_ro(path) -> sqlite3.Connection:
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(p)
    uri = p.resolve().as_uri()
    try:
        con = sqlite3.connect(uri + "?mode=ro", uri=True)
        con.execute("SELECT 1 FROM sqlite_master LIMIT 1").fetchall()
        return con
    except sqlite3.OperationalError:                         # a folder that does not allow locks: read the file as it is
        return sqlite3.connect(uri + "?mode=ro&immutable=1", uri=True)


@dataclass
class Case:
    case_id: str
    station_code: str
    station: str
    district: str
    cr_no: str
    date: dt.date
    nature: str
    litres: float | None = None
    kgs: float | None = None
    count: float | None = None
    lat: float | None = None
    lon: float | None = None
    locality: str = ""
    items: list = field(default_factory=list)
    description: str = ""          # as stored: after the P13 masking step
    place: str = ""                # as stored: masked
    accused: list = field(default_factory=list)   # Accused entries
    detected_by: str = ""          # as stored (numbers masked)
    vehicles: int = 0
    charge_pattern: str = ""       # the normalised charge pattern (P13): what the officer charged
    charge_base: str = ""          # the same at section level (P13): clauses, penalty sub-clauses and rules dropped

    @property
    def year(self) -> int:
        return self.date.year


@dataclass
class Accused:
    case_id: str
    person_id: str | None          # P13 person (pseudonymised ID + village + mandal); None for a placeholder ID
    status: str                    # arrested | to_be_arrested
    placeholder: bool
    name: str = ""                 # pseudonymised name as written in the register
    village: str = ""              # the accused's village and mandal (R/o), as written
    mandal: str = ""


def _labelled(text: str, labels: list[str]) -> dict:
    """Split a stored register document ("Label: value" lines, in a known order) back into its cells."""
    out, pos = {}, []
    for lab in labels:
        i = text.find(lab + ": ")
        if i >= 0 and (i == 0 or text[i - 1] == "\n"):
            pos.append((i, lab))
    pos.sort()
    for k, (i, lab) in enumerate(pos):
        end = pos[k + 1][0] if k + 1 < len(pos) else len(text)
        out[lab] = text[i + len(lab) + 2:end].rstrip("\n")
    return out


def place_words(cases) -> set:
    """Lower-case words of the village, mandal, station and district names in the register: never treated as a person's name."""
    import re
    out = set()
    for c in cases:
        out.update(w.lower() for w in re.findall(r"[A-Za-z]+", f"{c.locality} {c.station} {c.district}"))
    return out


def load(store_path, remask: bool = True) -> list[Case]:
    """`remask` applies the current masking rules (src/register/mask.py) again to the stored description, so that a rule added after
    the store was built (P18b) takes effect in everything derived from it. The store itself is not changed."""
    from ..testdata.register import HEAD, TEXT_COLS
    con = connect_ro(store_path)
    cases = {}
    for r in con.execute("SELECT case_id, station_code, station, district, cr_no, date, nature, litres, kgs, count, lat, lon, locality, items_json "
                         "FROM register_cases ORDER BY date, case_id"):
        cases[r[0]] = Case(r[0], r[1], r[2], r[3], r[4], dt.date.fromisoformat(r[5]), r[6], r[7], r[8], r[9], r[10], r[11], r[12] or "",
                           json.loads(r[13] or "[]"))
    labels = [HEAD[c] for c in TEXT_COLS]
    for cid, text in con.execute("SELECT case_id, text FROM documents WHERE file = 'register_text.txt'"):
        if cid in cases:
            cells = _labelled(text, labels)
            cases[cid].description = cells.get(HEAD["description"], "")
            cases[cid].place = cells.get(HEAD["place"], "")
            cases[cid].detected_by = cells.get(HEAD["detected_by"], "")
    for cid, veh, cp, cb in con.execute("SELECT case_id, vehicles, charge_pattern, charge_base FROM register_cases"):
        cases[cid].vehicles = int(veh or 0)
        cases[cid].charge_pattern = cp or ""
        cases[cid].charge_base = cb or ""
    link = {fid: (pid, method) for fid, pid, method in con.execute("SELECT fact_id, person_id, method FROM mention_links")}
    for fid, cid, vj in con.execute("SELECT fact_id, case_id, value_json FROM facts WHERE field = 'person' ORDER BY fact_id"):
        v = json.loads(vj)
        if v.get("role") != "accused" or cid not in cases:
            continue
        pid, method = link.get(fid, (None, PLACEHOLDER_METHOD))
        ph = bool(v.get("placeholder_id")) or not v.get("pseudonymised_id") or method == PLACEHOLDER_METHOD
        cases[cid].accused.append(Accused(cid, None if ph else pid, v.get("arrest_status") or "", ph, v.get("name_as_written") or "",
                                          v.get("village") or "", v.get("mandal") or ""))
    con.close()
    if remask:
        from ..register.mask import mask_description
        places = place_words(cases.values())
        for c in cases.values():
            c.description = mask_description(c.description, places)[0]
    return list(cases.values())


def km(lat1, lon1, lat2, lon2) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    return 2 * 6371.0088 * math.asin(math.sqrt(a))
