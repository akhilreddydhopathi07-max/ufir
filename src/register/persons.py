"""Persons for the register store (P13 items 2 and 7): identity = pseudonymised id + village + mandal.

The Department replaced names with "Test Accused-N". Nothing can be matched across spellings, so the statistical resolver is
not used here. Two accused entries are the same person only when the id, the village and the mandal are all equal.
Ids 4, 7 and 23 are placeholders (hundreds of cases across hundreds of villages): each such entry stays a separate,
single-case record and is never counted as a repeat. Every result is labelled "pseudonymised records".

Writes the same tables the resolver writes (resolved_persons, mention_links, empty review queues) and then the graph
(co-accused links only - the register has no shared vehicles or phones), so the service, the API and the dashboard work unchanged.
"""
from __future__ import annotations

import json
import sqlite3
from collections import defaultdict

from ..graph.build import build_graph, detect_networks, person_projection, save_graph
from ..resolve.resolver import STORE_SCHEMA
from ..resolve.triage import TRIAGE_SCHEMA

METHOD = "pseudonymised_id+village+mandal"
LABEL = "pseudonymised records"


def build_persons(con: sqlite3.Connection) -> dict:
    con.executescript(STORE_SCHEMA + TRIAGE_SCHEMA)
    for t in ("resolved_persons", "mention_links", "identity_review_queue", "identity_review_cards"):
        con.execute(f"DELETE FROM {t}")
    station = dict(con.execute("SELECT case_id, station_code FROM register_cases"))
    district = dict(con.execute("SELECT case_id, district FROM register_cases"))
    groups = defaultdict(list)
    for fid, cid, vj in con.execute("SELECT fact_id, case_id, value_json FROM facts WHERE field='person' ORDER BY fact_id"):
        v = json.loads(vj)
        if v.get("role") != "accused":
            continue
        pid = v.get("pseudonymised_id")
        key = ("placeholder", fid) if (v.get("placeholder_id") or not pid) else (pid, (v.get("village") or "").lower(), (v.get("mandal") or "").lower())
        groups[key].append((fid, cid, v))
    rows, links, n_ph = [], [], 0
    order = sorted(groups.items(), key=lambda kv: (-len({c for _, c, _ in kv[1]}), str(kv[0])))
    for i, (key, ms) in enumerate(order, 1):
        person_id = f"RP{i:05d}"
        cases = sorted({c for _, c, _ in ms})
        v0 = ms[0][2]
        placeholder = key[0] == "placeholder"
        n_ph += placeholder
        name = v0["name_as_written"] + (" · placeholder ID, not a person" if placeholder else f" · {v0.get('village')}")
        rows.append((person_id, name, json.dumps([]), len(ms), len(cases), len(cases), json.dumps(["accused"]),
                     json.dumps(sorted({station[c] for c in cases})), json.dumps(sorted({district[c] for c in cases})), "[]", "[]",
                     json.dumps(sorted({(v.get("village") or "").lower() for _, _, v in ms} - {""})), "[]", "[]"))
        links += [(fid, person_id, cid, "accused", v["name_as_written"], "placeholder_id_not_linked" if placeholder else METHOD) for fid, cid, v in ms]
    con.executemany("INSERT INTO resolved_persons VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)
    con.executemany("INSERT INTO mention_links VALUES (?,?,?,?,?,?)", links)
    con.commit()
    G = build_graph(con)
    # drop offence-place nodes: in the register a place is a locality shared by unrelated cases, not a link between people
    G.remove_nodes_from([n for n, d in G.nodes(data=True) if d.get("type") == "place"])
    # placeholder entries are not people: they must not join anyone into a co-accused group
    G.remove_nodes_from([f"person:{r[0]}" for r in rows if "placeholder ID" in r[1]])
    P = person_projection(G)
    nets = detect_networks(P)
    save_graph(con, G, nets, [])
    rep = [r for r in rows if r[4] >= 2]
    # 12-month base rate (P13 item 7): persons whose first case leaves 12 full months of follow-up in the register
    import datetime as dt
    date_of = {c: dt.date.fromisoformat(d) for c, d in con.execute("SELECT case_id, date FROM register_cases")}
    end = max(date_of.values()); last_full = end - dt.timedelta(days=365)
    elig = pos = 0
    for key, ms in order:
        if key[0] == "placeholder":
            continue
        ds = sorted({(date_of[c], c) for _, c, _ in ms})
        if ds[0][0] <= last_full:
            elig += 1
            pos += any(d <= ds[0][0] + dt.timedelta(days=365) for d, _ in ds[1:])
    base = {"persons_first_seen_with_12_months_follow_up": elig, "in_another_case_within_12_months": pos,
            "base_rate_pct": round(100 * pos / elig, 1) if elig else None, "flag_no_one_accuracy_pct": round(100 * (1 - pos / elig), 1) if elig else None,
            "last_first_case_date_counted": str(last_full), "data_end": str(end), "identity": METHOD, "label": LABEL}
    con.execute("CREATE TABLE IF NOT EXISTS store_meta (key TEXT PRIMARY KEY, value TEXT)")
    con.execute("INSERT OR REPLACE INTO store_meta VALUES ('base_rate', ?)", (json.dumps(base),))
    con.commit()
    return {"accused_entries": len(links), "persons": len(rows) - n_ph, "placeholder_entries_kept_separate": n_ph,
            "persons_in_2plus_cases": len(rep), "across_stations": sum(1 for r in rep if len(json.loads(r[7])) > 1),
            "across_districts": sum(1 for r in rep if len(json.loads(r[8])) > 1),
            "co_accused_groups_2plus": len(nets), "co_accused_groups_3plus": sum(1 for x in nets if x["size"] >= 3),
            "largest_group": max((x["size"] for x in nets), default=0), "base_rate": base, "label": LABEL, "method": METHOD}
