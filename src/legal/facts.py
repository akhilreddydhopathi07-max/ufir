"""Case facts for the legal engine — read from the structured store (data/ufir.db), never from raw text.

Every derived value carries the fact ids (and so the evidence spans) it came from, so a suggestion can show
"triggered by: seizure F011 (480 btls liquor, doc 01_fir.txt chars 410–430) + vehicle F009".
"""
from __future__ import annotations

import datetime as dt
import json
import sqlite3
from dataclasses import dataclass, field

from ..extract.store import load_case_facts, load_case_meta
from .index import load_map

ERA_SWITCH = dt.date(2024, 7, 1)   # BNS/BNSS commencement as stated on India Code (index entries BNS_2023:1, BNSS_2023:1)


@dataclass
class Trigger:
    fact_id: str
    field: str
    summary: str
    confidence: float
    status: str
    evidence: dict


@dataclass
class CaseFacts:
    case_id: str
    station: str | None
    district: str | None
    fir_date: str | None
    offence_date: str | None
    offence_date_trigger: Trigger | None
    era: str                                   # 'old' (< 2024-07-01) | 'new'
    seizures: list[dict] = field(default_factory=list)      # {cls, item, quantity, unit, grams, litres, trigger}
    vehicles: list[Trigger] = field(default_factory=list)
    accused: list[dict] = field(default_factory=list)       # {person_id|None, name, trigger}
    n_accused: int = 0
    prior_cases: bool = False
    prior_case_triggers: list[dict] = field(default_factory=list)
    activities: dict[str, list[Trigger]] = field(default_factory=dict)
    cited: list[dict] = field(default_factory=list)         # {act, section, kind, triggers: [Trigger]}

    @property
    def substances(self) -> set[str]:
        return {s["cls"] for s in self.seizures}

    def has_vehicle(self) -> bool:
        return bool(self.vehicles)

    def ganja_grams(self) -> float | None:
        g = [s for s in self.seizures if s["cls"] == "ganja" and s.get("grams") is not None]
        if not g:
            return None
        # prefer auto-accepted, then the highest-confidence value; ties → the largest quantity (conservative for the band)
        g.sort(key=lambda s: (s["trigger"].status != "auto_accepted", -s["trigger"].confidence, -s["grams"]))
        return g[0]["grams"]

    def ganja_trigger(self) -> Trigger | None:
        g = [s for s in self.seizures if s["cls"] == "ganja" and s.get("grams") is not None]
        if not g:
            return None
        g.sort(key=lambda s: (s["trigger"].status != "auto_accepted", -s["trigger"].confidence, -s["grams"]))
        return g[0]["trigger"]


def _trigger(f: dict, summary: str) -> Trigger:
    return Trigger(f["fact_id"], f["field"], summary, float(f["confidence"]), f["status"], f["evidence"])


def classify_item(item: str | None, classes: dict) -> str | None:
    s = (item or "").lower().strip()
    best, best_len = None, 0
    for cls, cfg in classes.items():
        for key in cfg["items"]:
            if key in s and len(key) > best_len:
                best, best_len = cls, len(key)
    return best


def _grams(q, unit) -> float | None:
    if q is None:
        return None
    u = (unit or "").lower()
    if u in ("kg", "kgs", "kilogram", "kilograms"):
        return float(q) * 1000.0
    if u in ("g", "gm", "gms", "gram", "grams"):
        return float(q)
    return None


def _name_key(name: str) -> str:
    return " ".join(sorted(t for t in (name or "").lower().replace(".", " ").split() if t))


def build_case_facts(con: sqlite3.Connection, case_id: str, offence_map: dict | None = None, facts: list[dict] | None = None) -> CaseFacts:
    """`facts` (P9c): an explicit subset of the case's stored facts — e.g. the chargesheet draft uses only the facts known
    before a chargesheet exists. Default: every stored fact of the case."""
    offence_map = offence_map or load_map()
    classes = offence_map["substance_classes"]
    meta = load_case_meta(con, case_id) or {}
    facts = load_case_facts(con, case_id) if facts is None else facts

    # ---- dates: offence date = best raid date, else FIR date fact, else case FIR date
    date_facts = [f for f in facts if f["field"] == "date" and f["normalized"].get("iso")]
    raid = sorted([f for f in date_facts if f["value"].get("event_type") == "raid"], key=lambda f: (f["status"] != "auto_accepted", -f["confidence"]))
    fir = sorted([f for f in date_facts if f["value"].get("event_type") == "fir"], key=lambda f: (f["status"] != "auto_accepted", -f["confidence"]))
    pick = (raid or fir or [None])[0]
    offence_date = pick["normalized"]["iso"] if pick else meta.get("fir_date")
    od_trig = _trigger(pick, f"{pick['value'].get('event_type')} date {pick['normalized']['iso']}") if pick else None
    era = "new" if (offence_date and dt.date.fromisoformat(offence_date) >= ERA_SWITCH) else "old"

    cf = CaseFacts(case_id, meta.get("station"), meta.get("district"), meta.get("fir_date"), offence_date, od_trig, era)

    # ---- seizures
    for f in facts:
        if f["field"] != "seizure":
            continue
        v, n = f["value"], f["normalized"]
        cls = classify_item(v.get("item"), classes)
        if not cls:
            continue
        q, unit = n.get("quantity", v.get("quantity")), n.get("unit", v.get("unit"))
        # P9b: the unit is added only to a bare number — "20 ltrs" already carries it (was shown as "20 ltrs L", "96 bottles bottles")
        if v.get("quantity_as_written"):
            qtxt = v["quantity_as_written"]
        elif q is not None:
            qtxt = f"{q:g} {unit or ''}".strip()
        else:
            qtxt = "quantity not stated"
        summ = f"{v.get('item')}: {qtxt}"
        cf.seizures.append({"cls": cls, "item": v.get("item"), "quantity": q, "unit": unit, "grams": _grams(q, unit),
                            "litres": n.get("litres", v.get("litres")), "trigger": _trigger(f, summ)})

    # ---- vehicles (auto-accepted first)
    vf = sorted([f for f in facts if f["field"] == "vehicle"], key=lambda f: (f["status"] != "auto_accepted", -f["confidence"]))
    seen = set()
    for f in vf:
        canon = f["normalized"].get("canonical") or f["value"].get("as_written")
        if canon in seen:
            continue
        seen.add(canon)
        cf.vehicles.append(_trigger(f, f"vehicle {canon}"))

    # ---- accused: distinct resolved persons (P6 mention_links) else distinct name keys
    links = {}
    try:
        links = {r[0]: r[1] for r in con.execute("SELECT fact_id, person_id FROM mention_links WHERE case_id=?", (case_id,))}
    except sqlite3.OperationalError:
        pass
    acc_keys = {}
    for f in facts:
        if f["field"] == "person" and f["value"].get("role") == "accused":
            pid = links.get(f["fact_id"])
            key = pid or ("name:" + _name_key(f["value"].get("name_as_written", "")))
            if key not in acc_keys or f["confidence"] > acc_keys[key]["trigger"].confidence:
                acc_keys[key] = {"person_id": pid, "name": f["value"].get("name_as_written"), "trigger": _trigger(f, f"accused {f['value'].get('name_as_written')}")}
    cf.accused = list(acc_keys.values())
    cf.n_accused = len(cf.accused)

    # ---- prior cases (identity resolution output): same resolved person accused in another case
    for a in cf.accused:
        if not a["person_id"]:
            continue
        try:
            rows = con.execute("SELECT DISTINCT case_id FROM mention_links WHERE person_id=? AND role='accused' AND case_id<>?",
                               (a["person_id"], case_id)).fetchall()
        except sqlite3.OperationalError:
            rows = []
        if rows:
            cf.prior_cases = True
            cf.prior_case_triggers.append({"person_id": a["person_id"], "name": a["name"], "other_cases": sorted(r[0] for r in rows), "trigger": a["trigger"]})

    # ---- activities derived from stored facts only
    acts: dict[str, list[Trigger]] = {}
    goods = [s for s in cf.seizures if s["cls"] in ("arrack", "liquor", "ganja", "wash")]
    if goods:
        acts["possession"] = [s["trigger"] for s in goods]
    carried = [s for s in cf.seizures if s["cls"] in ("arrack", "liquor", "ganja")]
    if cf.vehicles and carried:
        acts["transport"] = [cf.vehicles[0]] + [s["trigger"] for s in carried]
    marked = [s for s in cf.seizures if s["cls"] == "marked_currency"]
    if marked:
        acts["sale"] = [s["trigger"] for s in marked]
    wash = [s for s in cf.seizures if s["cls"] == "wash"]
    if wash:
        acts["manufacture_materials"] = [s["trigger"] for s in wash]
    cf.activities = acts

    # ---- cited sections (what the documents say), grouped by (act, section)
    grouped: dict[tuple[str, str], dict] = {}
    for f in facts:
        if f["field"] != "section":
            continue
        n = f["normalized"]
        if not n.get("act") or not n.get("section"):
            continue
        key = (n["act"], n["section"])
        g = grouped.setdefault(key, {"act": n["act"], "section": n["section"], "kind": n.get("kind", "offence"), "triggers": []})
        g["triggers"].append(_trigger(f, f["value"].get("raw", "")))
    cf.cited = sorted(grouped.values(), key=lambda g: (g["act"], g["section"]))
    return cf


def facts_to_json(cf: CaseFacts) -> dict:
    def t(x: Trigger | None):
        return None if x is None else {"fact_id": x.fact_id, "field": x.field, "summary": x.summary, "confidence": x.confidence, "status": x.status, "evidence": x.evidence}
    return {"case_id": cf.case_id, "station": cf.station, "district": cf.district, "fir_date": cf.fir_date, "offence_date": cf.offence_date,
            "offence_date_trigger": t(cf.offence_date_trigger), "era": cf.era,
            "seizures": [{k: v for k, v in s.items() if k != "trigger"} | {"trigger": t(s["trigger"])} for s in cf.seizures],
            "vehicles": [t(v) for v in cf.vehicles], "accused": [{"person_id": a["person_id"], "name": a["name"], "trigger": t(a["trigger"])} for a in cf.accused],
            "n_accused": cf.n_accused, "prior_cases": cf.prior_cases,
            "prior_case_triggers": [{"person_id": p["person_id"], "name": p["name"], "other_cases": p["other_cases"]} for p in cf.prior_case_triggers],
            "activities": {k: [t(x) for x in v] for k, v in cf.activities.items()},
            "cited": [{"act": c["act"], "section": c["section"], "kind": c["kind"], "triggers": [t(x) for x in c["triggers"]]} for c in cf.cited]}
