"""Person × cutoff dataset with a time-based split.

Cutoffs are 1 January and 1 July (the same dates as data/reoffence_labels.csv, so the label-agreement check is like for
like). Train: cutoffs up to the end of 2023 (2022-01-01 … 2023-07-01). Test: cutoffs in 2024 and early 2025
(2024-01-01, 2024-07-01, 2025-01-01). Every cutoff used must have a complete 12-month follow-up window in the data.
"""
from __future__ import annotations

from dataclasses import dataclass

from .features import FEATURE_NAMES, compute_features
from .labels import LabelSource
from .snapshot import make_snapshot

TRAIN_CUTOFFS = ["2022-01-01", "2022-07-01", "2023-01-01", "2023-07-01"]
TEST_CUTOFFS = ["2024-01-01", "2024-07-01", "2025-01-01"]


@dataclass
class Row:
    split: str
    cutoff: str
    snapshot_person_id: str
    person_id: str | None          # deployed (global) resolved person id
    values: dict
    label: int
    next_case_id: str | None
    district: str | None
    prior_cases: list
    fact_ids: list
    mention_fact_ids: list


def build(cutoffs: dict[str, list[str]] | None = None, verbose: bool = True) -> tuple[list[Row], dict]:
    cutoffs = cutoffs or {"train": TRAIN_CUTOFFS, "test": TEST_CUTOFFS}
    ls = LabelSource()
    rows, meta = [], {"data_end": ls.data_end, "snapshots": {}}
    for split, cs in cutoffs.items():
        for c in cs:
            if not ls.window_complete(c):
                raise ValueError(f"cutoff {c} has no complete 12-month window (data ends {ls.data_end})")
            snap = make_snapshot(c)
            feats = compute_features(snap)
            meta["snapshots"][c] = {"split": split, "cases": snap.n_cases, "documents": snap.n_documents, "persons": len(feats),
                                    "networks_ge3": sum(1 for n in snap.state["nets"] if n["size"] >= 3)}
            for pf in feats:
                gp = ls.global_person(pf.mention_fact_ids)
                y, nxt = ls.label(gp, c)
                rows.append(Row(split, c, pf.snapshot_person_id, gp, pf.values, y, nxt, pf.district, pf.prior_cases, pf.fact_ids, pf.mention_fact_ids))
            if verbose:
                pos = sum(r.label for r in rows if r.cutoff == c)
                print(f"  {split} {c}: {snap.n_cases} cases, {snap.n_documents} docs, {len(feats)} accused persons, {pos} reoffended within 12 months")
            snap.con.close()
    return rows, meta


def matrix(rows: list[Row]):
    import numpy as np
    from .features import transform
    X = np.array([[transform(f, r.values[f]) for f in FEATURE_NAMES] for r in rows], dtype=float)
    y = np.array([r.label for r in rows], dtype=int)
    groups = np.array([r.person_id or f"snap:{r.cutoff}:{r.snapshot_person_id}" for r in rows])
    return X, y, groups
