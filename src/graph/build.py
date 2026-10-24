"""Knowledge graph over resolved entities (networkx), network detection, repeat offenders and the stock-witness flag.

Reads data/ufir.db only (facts, resolved_persons, mention_links). Nodes: person, case, vehicle, phone, place.
Edges: accused_in, witness_in, co_accused, used_vehicle, phone_of, found_at, disclosed_associate.

Networks are detected on a PERSON PROJECTION linked only by co-accused, shared vehicle, shared phone and
corroborated disclosed-associate edges (an uncorroborated single statement is kept as a lead, not a link). Being
caught at the same place is deliberately NOT a link (that is the hotspot layer; it would merge everything caught at
a hotspot into one giant component).
"""
from __future__ import annotations

import json
import sqlite3
from collections import defaultdict
from itertools import combinations

import networkx as nx

from ..extract.store import DB_PATH, connect
from ..ingest.jurisdiction import lookup_case

EDGE_SCHEMA = """
CREATE TABLE IF NOT EXISTS graph_edges (
  edge_id INTEGER PRIMARY KEY AUTOINCREMENT, src TEXT, dst TEXT, edge_type TEXT, case_id TEXT, evidence_fact_id TEXT);
CREATE TABLE IF NOT EXISTS networks (
  network_id TEXT PRIMARY KEY, size INTEGER, members_json TEXT, districts_json TEXT, stations_json TEXT, cases_json TEXT, edge_types_json TEXT);
CREATE TABLE IF NOT EXISTS stock_witness_flags (
  person_id TEXT PRIMARY KEY, canonical_name TEXT, n_cases INTEGER, stations_json TEXT, districts_json TEXT, note TEXT);
CREATE INDEX IF NOT EXISTS idx_edges_src ON graph_edges(src);
CREATE INDEX IF NOT EXISTS idx_edges_dst ON graph_edges(dst);
"""


def build_graph(con: sqlite3.Connection) -> nx.MultiGraph:
    G = nx.MultiGraph()
    persons = {r[0]: r for r in con.execute("SELECT person_id, canonical_name, other_spellings_json, roles_json, n_cases_as_accused FROM resolved_persons")}
    for pid, name, others, roles, nacc in persons.values():
        G.add_node(f"person:{pid}", type="person", label=name, n_other_spellings=len(json.loads(others)), roles=json.loads(roles), n_cases_as_accused=nacc)
    cases = {}
    for cid, fir in con.execute("SELECT case_id, fir_date FROM cases"):
        j = lookup_case(cid) or {}
        cases[cid] = {"district": j.get("district"), "station": j.get("station"), "fir_date": fir}
        G.add_node(f"case:{cid}", type="case", label=cid, district=j.get("district"), station=j.get("station"), fir_date=fir)
    # per-case facts
    vehicles, phones, places = defaultdict(set), defaultdict(set), defaultdict(set)
    for cid, nj, fid in con.execute("SELECT case_id, normalized_json, fact_id FROM facts WHERE field='vehicle'"):
        c = json.loads(nj).get("canonical")
        if c:
            vehicles[cid].add((c, fid))
    for cid, nj, fid in con.execute("SELECT case_id, normalized_json, fact_id FROM facts WHERE field='phone' AND status='auto_accepted'"):
        c = json.loads(nj).get("canonical")
        if c:
            phones[cid].add((c, fid))
    for cid, vj, fid in con.execute("SELECT case_id, value_json, fact_id FROM facts WHERE field='place'"):
        v = json.loads(vj)
        if v.get("role") == "offence_location":
            places[cid].add((v["name"], fid))
    # mention links
    links = con.execute("SELECT fact_id, person_id, case_id, role FROM mention_links").fetchall()
    by_case_role = defaultdict(lambda: defaultdict(set))
    for fid, pid, cid, role in links:
        by_case_role[cid][role].add(pid)
        if role == "accused":
            G.add_edge(f"person:{pid}", f"case:{cid}", key=f"accused_in:{fid}", type="accused_in", case_id=cid, evidence=fid)
        elif role in ("witness", "mediator"):
            G.add_edge(f"person:{pid}", f"case:{cid}", key=f"witness_in:{fid}", type="witness_in", case_id=cid, evidence=fid)
    for cid, roles in by_case_role.items():
        acc = roles.get("accused", set())
        for a, b in combinations(sorted(acc), 2):
            G.add_edge(f"person:{a}", f"person:{b}", key=f"co_accused:{cid}", type="co_accused", case_id=cid)
        for pid in acc:
            for reg, fid in vehicles.get(cid, ()):
                G.add_node(f"vehicle:{reg}", type="vehicle", label=reg)
                G.add_edge(f"person:{pid}", f"vehicle:{reg}", key=f"used_vehicle:{cid}:{reg}", type="used_vehicle", case_id=cid, evidence=fid)
            for ph, fid in phones.get(cid, ()):
                G.add_node(f"phone:{ph}", type="phone", label=ph)
                G.add_edge(f"person:{pid}", f"phone:{ph}", key=f"phone_of:{cid}:{ph}", type="phone_of", case_id=cid, evidence=fid)
            for pl, fid in places.get(cid, ()):
                d = cases[cid]["district"]
                G.add_node(f"place:{pl}|{d}", type="place", label=pl, district=d)
                G.add_edge(f"person:{pid}", f"place:{pl}|{d}", key=f"found_at:{cid}:{pl}", type="found_at", case_id=cid, evidence=fid)
            for dp in roles.get("disclosed_associate", set()):
                if dp != pid:
                    G.add_edge(f"person:{pid}", f"person:{dp}", key=f"disclosed_associate:{cid}", type="disclosed_associate", case_id=cid)
        # a disclosed associate also 'used' the vehicle he was said to own? no — keep evidence literal
    return G


def person_projection(G: nx.MultiGraph) -> nx.Graph:
    """Persons linked by co-accused / shared vehicle / shared phone / disclosed-associate. Never by shared place."""
    P = nx.Graph()
    for n, d in G.nodes(data=True):
        if d.get("type") == "person" and ("accused" in d.get("roles", []) or "disclosed_associate" in d.get("roles", [])):
            P.add_node(n, **d)
    for u, v, d in G.edges(data=True):
        if d["type"] in ("co_accused", "disclosed_associate") and u in P and v in P:
            P.add_edge(u, v, **_merge(P.get_edge_data(u, v), d["type"], d["case_id"]))
    for n, d in G.nodes(data=True):
        if d.get("type") in ("vehicle", "phone"):
            owners = sorted({nb for nb in G.neighbors(n) if nb in P})
            for a, b in combinations(owners, 2):
                P.add_edge(a, b, **_merge(P.get_edge_data(a, b), "shared_" + d["type"], n))
    return P


def _merge(existing, etype, ref):
    types = set((existing or {}).get("types", [])) | {etype}
    refs = set((existing or {}).get("refs", [])) | {str(ref)}
    return {"types": sorted(types), "refs": sorted(refs), "weight": len(refs)}


def strong_projection(P: nx.Graph) -> nx.Graph:
    """Links that define a network. A disclosed-associate statement is a LEAD, not a link, unless corroborated:
    named in two or more cases, or backed by a co-accused / shared-vehicle / shared-phone edge for the same pair.
    One uncorroborated statement by one accused would otherwise chain unrelated groups together."""
    S = nx.Graph()
    S.add_nodes_from(P.nodes(data=True))
    for u, v, d in P.edges(data=True):
        hard = {t for t in d["types"] if t != "disclosed_associate"}
        corroborated = bool(hard) or d["weight"] >= 2
        if corroborated:
            S.add_edge(u, v, **d)
    return S


def detect_networks(P: nx.Graph, min_size: int = 2) -> list[dict]:
    S = strong_projection(P)
    out = []
    for i, comp in enumerate(sorted(nx.connected_components(S), key=lambda c: (-len(c), sorted(c)[0])), 1):
        if len(comp) < min_size:
            continue
        sub = S.subgraph(comp)
        types = defaultdict(int)
        for _, _, d in sub.edges(data=True):
            for t in d["types"]:
                types[t] += 1
        out.append({"network_id": f"NET{i:03d}", "size": len(comp), "members": sorted(comp), "edge_types": dict(types)})
    return out


def stock_witnesses(G: nx.MultiGraph, con: sqlite3.Connection, min_cases: int = 5) -> list[dict]:
    """Mediators who appear in many cases whose accused sets share nobody — a prosecution-quality signal, not an accusation."""
    wit_cases = defaultdict(set)
    acc_in_case = defaultdict(set)
    for fid, pid, cid, role in con.execute("SELECT fact_id, person_id, case_id, role FROM mention_links"):
        if role in ("witness", "mediator"):
            wit_cases[pid].add(cid)
        elif role == "accused":
            acc_in_case[cid].add(pid)
    names = {r[0]: r[1] for r in con.execute("SELECT person_id, canonical_name FROM resolved_persons")}
    out = []
    for pid, cs in wit_cases.items():
        if len(cs) < min_cases:
            continue
        n_shared = sum(1 for a, b in combinations(sorted(cs), 2) if acc_in_case[a] & acc_in_case[b])
        js = [lookup_case(c) or {} for c in cs]
        out.append({"person_id": pid, "name": names.get(pid, pid), "n_cases": len(cs), "cases": sorted(cs), "case_pairs_sharing_accused": n_shared,
                    "flag": "stock_witness" if n_shared == 0 else "recurring_mediator",
                    "stations": sorted({j.get("station") for j in js if j}), "districts": sorted({j.get("district") for j in js if j})})
    return sorted(out, key=lambda x: (x["flag"] != "stock_witness", -x["n_cases"]))


def repeat_offender_table(con: sqlite3.Connection) -> list[dict]:
    rows = con.execute("""SELECT person_id, canonical_name, other_spellings_json, n_cases_as_accused, stations_json, districts_json, vehicles_json, phones_json
                          FROM resolved_persons WHERE n_cases_as_accused >= 2 ORDER BY n_cases_as_accused DESC, canonical_name""").fetchall()
    out = []
    for pid, name, others, n, st, di, veh, ph in rows:
        cases = sorted({r[0] for r in con.execute("SELECT case_id FROM mention_links WHERE person_id=? AND role='accused'", (pid,))})
        out.append({"person_id": pid, "canonical_name": name, "n_other_spellings": len(json.loads(others)), "n_cases_as_accused": n,
                    "stations": "; ".join(json.loads(st)), "districts": "; ".join(json.loads(di)), "cases": "; ".join(cases),
                    "vehicles": "; ".join(json.loads(veh)), "phones": "; ".join(json.loads(ph))})
    return out


def save_graph(con: sqlite3.Connection, G: nx.MultiGraph, nets: list[dict], stock: list[dict]) -> None:
    con.executescript(EDGE_SCHEMA)
    con.execute("DELETE FROM graph_edges"); con.execute("DELETE FROM networks"); con.execute("DELETE FROM stock_witness_flags")
    con.executemany("INSERT INTO graph_edges(src, dst, edge_type, case_id, evidence_fact_id) VALUES (?,?,?,?,?)",
                    [(u, v, d["type"], d.get("case_id"), d.get("evidence")) for u, v, d in G.edges(data=True)])
    for n in nets:
        cases = set()
        districts, stations = set(), set()
        for m in n["members"]:
            for _, c, d in G.edges(m, data=True):
                if d["type"] == "accused_in":
                    cases.add(d["case_id"])
                    j = lookup_case(d["case_id"]) or {}
                    districts.add(j.get("district")); stations.add(j.get("station"))
        con.execute("INSERT INTO networks VALUES (?,?,?,?,?,?,?)", (n["network_id"], n["size"], json.dumps(n["members"]), json.dumps(sorted(d for d in districts if d)),
                                                                   json.dumps(sorted(s for s in stations if s)), json.dumps(sorted(cases)), json.dumps(n["edge_types"])))
    con.executemany("INSERT INTO stock_witness_flags VALUES (?,?,?,?,?,?)",
                    [(s["person_id"], s["name"], s["n_cases"], json.dumps(s["stations"]), json.dumps(s["districts"]),
                      "mediator recurring across unrelated cases" if s["flag"] == "stock_witness" else f"recurring mediator ({s['case_pairs_sharing_accused']} case pairs share an accused)") for s in stock])
    con.commit()
