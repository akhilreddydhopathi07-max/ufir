"""Evaluate network recovery (N1–N5) and the stock-witness flag against persons.json / ground_truth.json (evaluation only)."""
from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.resolve.evaluate import gt_labels  # noqa: E402


def cluster_majority_labels(con, mentions, pid_of_fact) -> dict[str, str]:
    """resolved person_id -> majority ground-truth person_id."""
    labels = gt_labels(mentions)
    votes = defaultdict(Counter)
    for i, m in enumerate(mentions):
        pid = pid_of_fact.get(m.fact_id)
        if pid and i in labels:
            votes[pid][labels[i]] += 1
    return {pid: c.most_common(1)[0][0] for pid, c in votes.items()}


def evaluate_networks(nets: list[dict], maj: dict[str, str], persons_path: Path = ROOT / "data" / "persons.json") -> dict:
    data = json.loads(persons_path.read_text(encoding="utf-8"))
    persons = {p["person_id"]: p for p in data["persons"]}
    planted = {n["id"]: n for n in data["networks"]}
    comp_gt = []
    for n in nets:
        ids = {maj.get(m.replace("person:", "")) for m in n["members"]} - {None}
        comp_gt.append((n, ids))
    out = {"networks": {}, "components_ge3": sum(1 for n in nets if n["size"] >= 3)}
    matched = set()
    for nid, pn in planted.items():
        gt_members = set(pn["members"])
        best, best_j, best_ids = None, 0.0, set()
        for n, ids in comp_gt:
            j = len(ids & gt_members) / len(ids | gt_members) if (ids | gt_members) else 0.0
            if j > best_j:
                best, best_j, best_ids = n, j, ids
        if best:
            matched.add(best["network_id"])
        out["networks"][nid] = {"name": pn["name"], "gt_members": len(gt_members), "component": best["network_id"] if best else None,
                               "component_size": best["size"] if best else 0, "component_distinct_persons": len(best_ids), "overlap": len(best_ids & gt_members), "jaccard": round(best_j, 3),
                               "districts": sorted({persons[p]["home_district"] for p in (best_ids & gt_members)}) if best else []}
    spurious, under_merged = 0, 0
    for n, ids in comp_gt:
        if n["size"] < 3:
            continue
        if len(ids) < 3:
            under_merged += 1            # 3+ resolved persons that are really 1–2 people: a resolution residue, not a network
            continue
        best_j = max((len(ids & set(pn["members"])) / len(ids | set(pn["members"])) for pn in planted.values()), default=0.0)
        if best_j < 0.3:
            spurious += 1
    out["spurious_ge3"] = spurious
    out["under_merged_ge3"] = under_merged
    out["edges"] = sum(sum(n["edge_types"].values()) for n in nets)
    et = Counter()
    for n in nets:
        et.update(n["edge_types"])
    out["edge_types"] = dict(et)
    return out


def evaluate_stock_witnesses(flagged: list[dict], maj: dict[str, str], min_cases: int, gt_path: Path = ROOT / "data" / "ground_truth.json") -> dict:
    gt = json.loads(gt_path.read_text(encoding="utf-8"))["cases"]
    wit_cases = defaultdict(set)
    for c in gt:
        for p in c["persons"]:
            if p["role"] == "witness":
                wit_cases[p["person_id"]].add(c["case_id"])
    gt_reused = {pid for pid, cs in wit_cases.items() if len(cs) >= min_cases}
    strict = [f for f in flagged if f["flag"] == "stock_witness"]
    rec_gt = {maj.get(f["person_id"]) for f in flagged} - {None}
    strict_gt = {maj.get(f["person_id"]) for f in strict} - {None}
    return {"min_cases": min_cases, "flagged": strict, "recurring": flagged, "gt_reused_witnesses": len(gt_reused),
            "recurring_found": len(rec_gt & gt_reused), "recurring_precision": round(len(rec_gt & gt_reused) / len(rec_gt), 3) if rec_gt else 0.0,
            "recurring_recall": round(len(rec_gt & gt_reused) / len(gt_reused), 3) if gt_reused else 0.0,
            "flagged_in_gt": len(strict_gt & gt_reused), "precision": round(len(strict_gt & gt_reused) / len(strict_gt), 3) if strict_gt else 0.0,
            "recall": round(len(strict_gt & gt_reused) / len(gt_reused), 3) if gt_reused else 0.0}
