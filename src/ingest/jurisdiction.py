"""Authoritative station / circle / district for a case, from the case folder name + data/jurisdictions.json.

Case folders are named <STATION_CODE>_<YEAR>_<NNN>. Header text in the documents is kept only as evidence
(station_header / district_header facts); role-based access control and summaries use this lookup.
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
JURISDICTIONS = ROOT / "data" / "jurisdictions.json"


TESTDATA_JURISDICTIONS = ROOT / "data" / "jurisdictions_testdata.json"   # P13: the 14 stations of the Department's test register
_ACTIVE = {"path": JURISDICTIONS}


def set_active(path: Path | str | None) -> None:
    """P13: point every jurisdiction lookup at another register (the service layer does this when it selects a store)."""
    _ACTIVE["path"] = Path(path) if path else JURISDICTIONS
    _load.cache_clear()
    station_names.cache_clear()


def load_jurisdictions(path: Path | None = None) -> dict:
    return _load(Path(path) if path else _ACTIVE["path"])


@lru_cache(maxsize=4)
def _load(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    by_code = {}
    for d in data["districts"]:
        for c in d["circles"]:
            for s in c["stations"]:
                by_code[s["code"]] = {"station_code": s["code"], "station": s["station"], "station_te": s.get("station_te"),
                                      "circle": c["circle"], "district": d["district"], "district_te": d.get("district_te"),
                                      "lat": s["lat"], "lon": s["lon"]}
    return {"by_code": by_code, "roles": data.get("roles", {}), "meta": {k: data.get(k) for k in ("kind", "label", "circle_status", "demo_users")}}


def station_code_from_case_id(case_id: str) -> str | None:
    m = re.match(r"^(.+?)_(\d{4})_\d+$", case_id)
    return m.group(1) if m else None


def lookup_case(case_id: str) -> dict | None:
    code = station_code_from_case_id(case_id)
    return load_jurisdictions()["by_code"].get(code) if code else None


def scope_for(role: str, station_code: str) -> dict:
    """Jurisdiction scope object used by the API / chatbot filter: which station codes a role at `station_code` may see."""
    j = load_jurisdictions()
    me = j["by_code"].get(station_code)
    if not me:
        return {"role": role, "stations": []}
    scope = j["roles"].get(role, {}).get("scope", "station")
    if scope == "state":
        codes = list(j["by_code"])
    elif scope == "district":
        codes = [c for c, s in j["by_code"].items() if s["district"] == me["district"]]
    elif scope == "circle":
        codes = [c for c, s in j["by_code"].items() if s["circle"] == me["circle"] and s["district"] == me["district"]]
    else:
        codes = [station_code]
    return {"role": role, "scope": scope, "station": station_code, "stations": codes}


@lru_cache(maxsize=1)
def station_names() -> tuple[str, ...]:
    """Station (mandal-level) names, longest first. Used by the extractor only to strip the '<station> mandal' suffix
    from residence addresses in chargesheets — an administrative lookup, not a gazetteer of villages or persons."""
    names = {s["station"] for s in load_jurisdictions()["by_code"].values()}
    return tuple(sorted(names, key=len, reverse=True))
