"""Risk features for one resolved ACCUSED person at a cutoff date — computed only from an as-of-cutoff snapshot
(src/risk/snapshot.py) of our own pipeline's store: resolved persons, facts and the network graph. Never from
ground_truth.json, persons.json or the generator's precomputed reoffence features.

Fairness by design — NOT used as features (and tested): village or residence, father's / husband's name (relation),
age, gender, caste / religion / community or any proxy for them (including name tokens), phone numbers, and the
identity of the person's home district (district is used only to slice the evaluation for a fairness check; the number of
districts a person's cases span is a behavioural feature and is used).
"""
from __future__ import annotations

import datetime as dt
import json
import math
from collections import defaultdict
from dataclasses import dataclass, field

from ..graph.build import strong_projection
from ..ingest.jurisdiction import lookup_case
from ..legal.index import StatuteIndex
from .snapshot import Snapshot

# name, kind, plain-language unit — the model sees transform(value)
FEATURES = [
    ("n_prior_cases", "count"), ("days_since_last_case", "days"), ("n_stations", "count"), ("n_districts", "count"),
    ("n_arrack_cases", "count"), ("n_liquor_cases", "count"), ("n_ganja_cases", "count"), ("n_wash_cases", "count"),
    ("n_decoy_sale_cases", "count"), ("liquor_litres", "quantity"), ("wash_litres", "quantity"), ("ganja_kg", "quantity"),
    ("max_ndps_band", "ordinal"), ("n_coaccused", "count"), ("in_network", "binary"), ("network_size", "count"),
    ("n_leads", "count"), ("n_vehicle_cases", "count"),
]
FEATURE_NAMES = [f for f, _ in FEATURES]
EXCLUDED_ATTRIBUTES = ["village", "residence", "relation_name", "father", "husband", "age", "gender", "caste", "religion", "community",
                       "name", "phone", "home_district"]
NETWORK_MIN = 3        # "member of a detected network" = strong component of 3+ resolved persons (pairs are counted as co-accused)
BAND_CODE = {"small": 1, "intermediate": 2, "commercial": 3}


def transform(name: str, v: float) -> float:
    """Model-side transform: log1p for heavy-tailed counts/quantities/days; others as is."""
    kind = dict(FEATURES)[name]
    if kind in ("days", "quantity") or name in ("n_coaccused", "network_size", "n_prior_cases"):
        return math.log1p(max(v, 0.0))
    return float(v)


@dataclass
class PersonFeatures:
    cutoff: str
    snapshot_person_id: str
    values: dict
    district: str | None                  # district of the most recent prior case — evaluation slicing only
    prior_cases: list[str]
    fact_ids: list[str] = field(default_factory=list)          # provenance: every fact the values were computed from
    mention_fact_ids: list[str] = field(default_factory=list)  # the person's accused / disclosed mentions in the snapshot


def _ganja_thresholds() -> tuple[float, float]:
    q = StatuteIndex().quantity_bands("NDPS_SO1055E_2001:ganja")     # verified notification (P7), not a typed constant
    return float(q["small_grams"]), float(q["commercial_grams"])


def _band(grams: float, small: float, commercial: float) -> str:
    return "small" if grams < small else ("commercial" if grams > commercial else "intermediate")


def _seizure_class(item: str) -> str | None:
    s = (item or "").lower()
    if "currency" in s:
        return "decoy_sale"
    if "wash" in s:
        return "wash"
    if "ganja" in s:
        return "ganja"
    if "arrack" in s:
        return "arrack"
    if "liquor" in s or "imfl" in s or "beer" in s:
        return "liquor"
    return None


def compute_features(snap: Snapshot) -> list[PersonFeatures]:
    """One feature row per resolved person who is accused in at least one case of the snapshot."""
    con, st = snap.con, snap.state
    cutoff = dt.date.fromisoformat(snap.cutoff)
    small_g, comm_g = _ganja_thresholds()
    fir = dict(con.execute("SELECT case_id, fir_date FROM cases"))
    links = con.execute("SELECT fact_id, person_id, case_id, role FROM mention_links").fetchall()
    acc_cases, disc_cases, mentions_of = defaultdict(set), defaultdict(set), defaultdict(list)
    acc_by_case = defaultdict(set)
    for fid, pid, cid, role in links:
        if role == "accused":
            acc_cases[pid].add(cid); acc_by_case[cid].add(pid); mentions_of[pid].append(fid)
        elif role == "disclosed_associate":
            disc_cases[pid].add(cid); mentions_of[pid].append(fid)
    # per-case seizure and vehicle facts (snapshot holds only documents dated before the cutoff)
    case_seiz = defaultdict(lambda: defaultdict(lambda: {"qty": 0.0, "facts": []}))
    for fid, cid, vj, nj in con.execute("SELECT fact_id, case_id, value_json, normalized_json FROM facts WHERE field='seizure'"):
        v, n = json.loads(vj), json.loads(nj)
        cls = _seizure_class(v.get("item"))
        if not cls:
            continue
        q, unit = n.get("quantity"), n.get("unit")
        amt = 0.0
        if q is not None:
            if cls in ("arrack", "wash") and unit == "L":
                amt = float(q)
            elif cls == "liquor":
                amt = float(n.get("litres") or v.get("litres") or (q if unit == "L" else 0.0))
            elif cls == "ganja":
                amt = float(q) if unit == "kg" else (float(q) / 1000.0 if unit in ("g", "gm", "gms") else 0.0)
        slot = case_seiz[cid][cls]
        slot["qty"] = max(slot["qty"], amt)        # the same seizure is restated in FIR, diaries and charge sheet: max, not sum
        slot["facts"].append(fid)
    case_vehicle = defaultdict(list)
    for fid, cid in con.execute("SELECT fact_id, case_id FROM facts WHERE field='vehicle'"):
        case_vehicle[cid].append(fid)
    # networks and leads from the snapshot graph
    S = strong_projection(st["P"])
    comp_size = {}
    for n in st["nets"]:
        for m in n["members"]:
            comp_size[m.replace("person:", "")] = n["size"]
    out = []
    for pid, cases in sorted(acc_cases.items()):
        cases = sorted(cases, key=lambda c: (fir[c], c))
        used = []
        vals = dict.fromkeys(FEATURE_NAMES, 0.0)
        vals["n_prior_cases"] = len(cases)
        last = dt.date.fromisoformat(fir[cases[-1]])
        vals["days_since_last_case"] = (cutoff - last).days
        stations = {(lookup_case(c) or {}).get("station_code") or c.rsplit("_", 2)[0] for c in cases}
        districts = {(lookup_case(c) or {}).get("district") for c in cases} - {None}
        vals["n_stations"], vals["n_districts"] = len(stations), len(districts)
        max_band = 0
        for c in cases:
            for cls, slot in case_seiz.get(c, {}).items():
                vals[f"n_{cls}_cases"] += 1
                used += slot["facts"]
                if cls in ("arrack", "liquor"):
                    vals["liquor_litres"] += slot["qty"]
                elif cls == "wash":
                    vals["wash_litres"] += slot["qty"]
                elif cls == "ganja":
                    vals["ganja_kg"] += slot["qty"]
                    if slot["qty"] > 0:
                        max_band = max(max_band, BAND_CODE[_band(slot["qty"] * 1000.0, small_g, comm_g)])
            if case_vehicle.get(c):
                vals["n_vehicle_cases"] += 1
                used += case_vehicle[c]
        vals["max_ndps_band"] = max_band
        vals["n_coaccused"] = len({q for c in cases for q in acc_by_case[c]} - {pid})
        size = comp_size.get(pid, 0)
        vals["network_size"] = size
        vals["in_network"] = 1.0 if size >= NETWORK_MIN else 0.0
        # uncorroborated disclosures naming this person (leads, never links — see src/graph/build.strong_projection)
        leads = 0
        for c in disc_cases.get(pid, ()):
            accs = acc_by_case.get(c, set()) - {pid}
            if not any(S.has_edge(f"person:{pid}", f"person:{a}") for a in accs):
                leads += 1
        vals["n_leads"] = leads
        out.append(PersonFeatures(snap.cutoff, pid, {k: float(v) for k, v in vals.items()},
                                  (lookup_case(cases[-1]) or {}).get("district"), cases, sorted(set(used)), sorted(mentions_of[pid])))
    return out
