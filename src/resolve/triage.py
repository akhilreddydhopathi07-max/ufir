"""Identity review-queue triage (P6b).

A pair of resolved persons in the review band is shown to officers only when the decision changes something:
  * repeat-offender status (merging would make a person a repeat offender, or add cases to one),
  * network membership (the two sit in different network components, or one is in a network and the other not),
  * recency (either side has a case opened/edited recently — for the prototype: a 2026 case).
Everything else is DEFERRED: kept silently and reconsidered whenever new evidence arrives — pooled phones, vehicles
and relation names across the two clusters are re-scored and the pair is merged automatically if it crosses the
auto-merge threshold.

The active queue is grouped into review CARDS: one card = "are these N spellings one person?", built from the
connected components of active pairs, with the evidence of every spelling side by side.
"""
from __future__ import annotations

import json
import sqlite3
from collections import defaultdict

import networkx as nx

from .resolver import (Mention, Resolution, T_AUTO, UnionFind, cannot_link, features, score, role_gated)

RECENT_YEAR = 2026

TRIAGE_SCHEMA = """
CREATE TABLE IF NOT EXISTS identity_review_cards (
  card_id TEXT PRIMARY KEY, n_persons INTEGER, persons_json TEXT, spellings_json TEXT, reasons_json TEXT, evidence_json TEXT,
  n_pairs INTEGER, max_score REAL, status TEXT DEFAULT 'open');
"""


def _cluster_profile(res: Resolution, root: int) -> dict:
    ms = [res.mentions[i] for i in res.clusters[root]]
    acc_cases = {m.case_id for m in ms if m.role == "accused"}
    return {"root": root, "mentions": ms, "acc_cases": acc_cases, "cases": {m.case_id for m in ms}, "years": {m.year for m in ms},
            "phones": set().union(*[m.phones for m in ms]), "vehicles": set().union(*[m.vehicles for m in ms]),
            "relations": {m.relation_parts.joined_key for m in ms if m.relation_parts and m.relation_parts.keys},
            "villages": {m.village for m in ms if m.village}, "ages": {(m.year, m.age) for m in ms if m.age},
            "roles": {m.role for m in ms}, "names": sorted({m.name for m in ms})}


def _pooled_score(res: Resolution, q: dict, prof_a: dict, prof_b: dict) -> float:
    """Re-score the representative pair with evidence POOLED across both clusters (deferred-pair reconsideration)."""
    ia = next(i for i, m in enumerate(res.mentions) if m.fact_id == q["mention_a"])
    ib = next(i for i, m in enumerate(res.mentions) if m.fact_id == q["mention_b"])
    a, b = res.mentions[ia], res.mentions[ib]
    f = features(a, b)
    if prof_a["phones"] & prof_b["phones"] and prof_a["cases"] != prof_b["cases"]:
        f["phone"] = True
    if prof_a["vehicles"] & prof_b["vehicles"] and prof_a["cases"] != prof_b["cases"]:
        f["vehicle"] = True
    if f["relation"] is None and prof_a["relations"] & prof_b["relations"]:
        f["relation"] = 1.0
    if f["village"] is None and prof_a["villages"] & prof_b["villages"]:
        f["village"] = 1.0
    return score(f)


def triage(res: Resolution, network_of: dict[int, str], pid_of_root: dict[int, str]) -> dict:
    """Assign tiers, reconsider deferred pairs with pooled evidence, build cards. Returns everything needed for storage."""
    profiles = {}
    tiers = []
    merges = []
    for q in res.review_queue:
        ra, rb = q["cluster_a"], q["cluster_b"]
        pa = profiles.setdefault(ra, _cluster_profile(res, ra))
        pb = profiles.setdefault(rb, _cluster_profile(res, rb))
        reasons = []
        combined = len(pa["acc_cases"] | pb["acc_cases"])
        if combined >= 2 and (len(pa["acc_cases"]) < 2 or len(pb["acc_cases"]) < 2):
            reasons.append("changes repeat-offender status")
        elif combined > max(len(pa["acc_cases"]), len(pb["acc_cases"])) and max(len(pa["acc_cases"]), len(pb["acc_cases"])) >= 2:
            reasons.append("adds cases to a repeat offender")
        na, nb = network_of.get(ra), network_of.get(rb)
        if (na or nb) and na != nb:
            reasons.append("changes network membership")
        if RECENT_YEAR in pa["years"] or RECENT_YEAR in pb["years"]:
            reasons.append(f"recent case ({RECENT_YEAR})")
        tier = "active" if reasons else "deferred"
        entry = {**q, "tier": tier, "active_reasons": reasons}
        if tier == "deferred" and not q["reason"].startswith("role_gate"):
            pooled = _pooled_score(res, q, pa, pb)
            entry["pooled_score"] = pooled
            if pooled >= T_AUTO:
                # cannot-link across all member pairs must still hold
                ok = all(cannot_link(x, y) is None for x in pa["mentions"] for y in pb["mentions"])
                if ok:
                    entry["tier"] = "auto_merged_by_pooled_evidence"
                    merges.append((ra, rb, pooled))
        tiers.append(entry)
    # ---- cards: one card per ANCHOR cluster (the larger cluster of each active pair) listing its candidates with
    # evidence side by side. Anchoring keeps cards small; components of the active-pair graph would chain hundreds of
    # same-name persons into one unreviewable card.
    by_anchor = defaultdict(list)
    for e in tiers:
        if e["tier"] != "active":
            continue
        ra, rb = e["cluster_a"], e["cluster_b"]
        pa, pb = profiles[ra], profiles[rb]
        anchor, cand = (ra, rb) if (len(pa["mentions"]), -ra) >= (len(pb["mentions"]), -rb) else (rb, ra)
        by_anchor[anchor].append((cand, e))
    cards = []
    for k, (anchor, items) in enumerate(sorted(by_anchor.items(), key=lambda kv: (-len(kv[1]), kv[0])), 1):
        roots = [anchor] + [c for c, _ in sorted(items, key=lambda x: -x[1]["score"])]
        reasons = sorted({r for _, e in items for r in e["active_reasons"]})
        why = sorted({e["reason"] for _, e in items})
        evidence = []
        for r in roots:
            p = profiles.setdefault(r, _cluster_profile(res, r))
            evidence.append({"person_id": pid_of_root[r], "root": r, "is_anchor": r == anchor, "spellings": p["names"], "roles": sorted(p["roles"]), "cases": sorted(p["cases"]),
                             "relation_names": sorted({m.relation_name for m in p["mentions"] if m.relation_name}),
                             "villages": sorted(p["villages"]), "ages": sorted({f"{a} ({y})" for y, a in p["ages"]}),
                             "phones": sorted(p["phones"]), "vehicles": sorted(p["vehicles"]),
                             "score_vs_anchor": next((e["score"] for c, e in items if c == r), None)})
        spellings = sorted({s for e in evidence for s in e["spellings"]})
        cards.append({"card_id": f"CARD{k:04d}", "n_persons": len(roots), "roots": roots, "persons": [pid_of_root[r] for r in roots], "spellings": spellings,
                      "reasons": reasons + [f"queue: {w}" for w in why], "evidence": evidence, "n_pairs": len(items),
                      "max_score": max(e["score"] for _, e in items)})
    stats = {"queue_pairs": len(tiers), "active_pairs": sum(1 for e in tiers if e["tier"] == "active"),
             "deferred_pairs": sum(1 for e in tiers if e["tier"] == "deferred"),
             "auto_merged_by_pooled_evidence": len(merges), "cards": len(cards),
             "cards_by_size": dict(sorted(defaultdict(int, {}).items())),
             "active_reasons": dict(sorted(defaultdict(int).items()))}
    by_size, by_reason = defaultdict(int), defaultdict(int)
    for c in cards:
        by_size[c["n_persons"]] += 1
    for e in tiers:
        for r in e.get("active_reasons", []):
            by_reason[r] += 1
    stats["cards_by_size"] = dict(sorted(by_size.items()))
    stats["active_reasons"] = dict(sorted(by_reason.items()))
    return {"tiers": tiers, "cards": cards, "merges": merges, "stats": stats}


def apply_pooled_merges(res: Resolution, merges: list[tuple]) -> Resolution:
    """Merge clusters that crossed the auto threshold with pooled evidence (constrained closure already checked)."""
    if not merges:
        return res
    n = len(res.mentions)
    uf = UnionFind(n)
    for root, members in res.clusters.items():
        for m in members:
            uf.union(root, m)
    for ra, rb, _ in merges:
        uf.union(ra, rb)
    res.mention_cluster = {i: uf.find(i) for i in range(n)}
    res.clusters = {r: sorted(ms) for r, ms in uf.members.items()}
    # remap the remaining queue onto the new roots; drop pairs that became one cluster; dedupe by pair
    queue = {}
    for q in res.review_queue:
        a, b = uf.find(q["cluster_a"]), uf.find(q["cluster_b"])
        if a == b:
            continue
        key = (min(a, b), max(a, b))
        q = {**q, "cluster_a": key[0], "cluster_b": key[1]}
        if key not in queue or q["score"] > queue[key]["score"]:
            queue[key] = q
    res.review_queue = sorted(queue.values(), key=lambda q: -q["score"])
    res.stats["review_queue"] = len(res.review_queue)
    res.stats["clusters"] = len(res.clusters)
    res.stats["clusters_multi"] = sum(1 for ms in res.clusters.values() if len(ms) > 1)
    return res


def remap_cards(cards: list[dict], pid_of_root: dict[int, str]) -> list[dict]:
    """Cards are built from pre-merge cluster roots; person ids are re-numbered after the pooled-evidence merges, so map every
    root to its CURRENT person id (P9a fix: cards used to keep the pre-merge ids). Roots that a pooled merge put into one person
    become one evidence entry; a card left with fewer than two persons is dropped."""
    out = []
    for c in cards:
        ev = {}
        for e in c["evidence"]:
            pid = pid_of_root[e["root"]]
            e = {k: v for k, v in e.items() if k != "root"} | {"person_id": pid}
            if pid in ev:
                d = ev[pid]
                for k in ("spellings", "roles", "cases", "relation_names", "villages", "ages", "phones", "vehicles"):
                    d[k] = sorted(set(d[k]) | set(e[k]))
                d["is_anchor"] = d["is_anchor"] or e["is_anchor"]
            else:
                ev[pid] = e
        persons = list(dict.fromkeys(pid_of_root[r] for r in c["roots"]))
        if len(persons) < 2:
            continue
        out.append({k: v for k, v in c.items() if k != "roots"} | {"persons": persons, "n_persons": len(persons), "evidence": [ev[p] for p in persons]})
    return out


def save_triage(con: sqlite3.Connection, tri: dict, pid_of_root: dict[int, str]) -> None:
    con.executescript(TRIAGE_SCHEMA)
    con.execute("DELETE FROM identity_review_cards")
    tri["cards"] = remap_cards(tri["cards"], pid_of_root)
    tri["stats"]["cards_stored"] = len(tri["cards"])
    cols = [r[1] for r in con.execute("PRAGMA table_info(identity_review_queue)")]
    for col, typ in (("tier", "TEXT"), ("active_reasons_json", "TEXT"), ("card_id", "TEXT"), ("pooled_score", "REAL")):
        if col not in cols:
            con.execute(f"ALTER TABLE identity_review_queue ADD COLUMN {col} {typ}")
    card_of = {}
    for c in tri["cards"]:
        for p in c["persons"]:
            card_of[p] = c["card_id"]
    for e in tri["tiers"]:
        pa, pb = pid_of_root[e["cluster_a"]], pid_of_root[e["cluster_b"]]
        con.execute("UPDATE identity_review_queue SET tier=?, active_reasons_json=?, card_id=?, pooled_score=? WHERE person_a=? AND person_b=?",
                    (e["tier"], json.dumps(e.get("active_reasons", [])), card_of.get(pa) if e["tier"] == "active" else None, e.get("pooled_score"), pa, pb))
    con.executemany("INSERT INTO identity_review_cards VALUES (?,?,?,?,?,?,?,?,'open')",
                    [(c["card_id"], c["n_persons"], json.dumps(c["persons"]), json.dumps(c["spellings"], ensure_ascii=False), json.dumps(c["reasons"]),
                      json.dumps(c["evidence"], ensure_ascii=False), c["n_pairs"], c["max_score"]) for c in tri["cards"]])
    con.commit()
