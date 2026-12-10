"""P21: re-appearance risk, as a study. Design and the bar for showing any score: reports/testdata/designs/risk_study.md.
Nothing here is shown in the interface. A row is one accused entry of a linked person at an index case; the outcome is the same
person being accused in another case within `horizon` days. Station, village, mandal, district and date are never inputs."""
from __future__ import annotations

import datetime as dt
import math
import random
from collections import defaultdict

from .data import Case

C_GRID = (0.03, 0.1, 0.3, 1.0)
HORIZON = 182
FEATURES = ("prior_cases", "prior_90", "prior_365", "days_since_last", "no_prior", "arrested", "co_accused", "litres_log", "vehicle", "prior_same_type",
            "prior_other_station")


def rows(cases: list[Case], horizon: int = HORIZON) -> list[dict]:
    """One row per (person, index case), with inputs known on the index date and the outcome within `horizon` days.
    Cases on the same day as the index case count neither as history nor as outcome."""
    by = defaultdict(list)
    for c in cases:
        for a in c.accused:
            if a.person_id:
                by[a.person_id].append((c, a))
    out = []
    for pid, items in by.items():
        seen = {}
        for c, a in items:                                    # one entry per person and case
            seen.setdefault(c.case_id, (c, a))
        hist = sorted(seen.values(), key=lambda x: (x[0].date, x[0].case_id))
        for c, a in hist:
            prior = [h for h, _ in hist if h.date < c.date]
            later = [h for h, _ in hist if 0 < (h.date - c.date).days <= horizon]
            last = max((h.date for h in prior), default=None)
            f = {"prior_cases": float(len(prior)), "prior_90": float(sum(1 for h in prior if (c.date - h.date).days <= 90)),
                 "prior_365": float(sum(1 for h in prior if (c.date - h.date).days <= 365)),
                 "days_since_last": math.log1p((c.date - last).days) if last else math.log1p(730.0), "no_prior": float(not prior),
                 "arrested": float(a.status == "arrested"), "co_accused": float(min(len(c.accused) - 1, 5)), "litres_log": math.log1p(c.litres or 0.0),
                 "vehicle": float(bool(c.vehicles)), "prior_same_type": float(any(h.nature == c.nature for h in prior)),
                 "prior_other_station": float(any(h.station_code != c.station_code for h in prior)), "nature=" + c.nature: 1.0}
            out.append({"person_id": pid, "case_id": c.case_id, "date": c.date, "district": c.district, "x": f, "y": int(bool(later)), "prior_cases": len(prior),
                        "days_since_last": (c.date - last).days if last else None})
    return out


def window(rs: list[dict], start: dt.date, end: dt.date) -> list[dict]:
    return [r for r in rs if start <= r["date"] <= end]


def make(c: float):
    from sklearn.feature_extraction import DictVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import MaxAbsScaler
    return make_pipeline(DictVectorizer(sparse=True), MaxAbsScaler(), LogisticRegression(C=c, max_iter=3000))


def count_score(r: dict) -> float:
    """The simple score: number of earlier cases, ties by how recent the last one was."""
    return r["prior_cases"] + (1.0 / (2.0 + r["days_since_last"]) if r["days_since_last"] is not None else 0.0)


def auc(scores: list[float], y: list[int]) -> float | None:
    pos = [s for s, t in zip(scores, y) if t]
    neg = [s for s, t in zip(scores, y) if not t]
    if not pos or not neg:
        return None
    order = sorted(range(len(scores)), key=lambda i: scores[i])
    rank, i = [0.0] * len(scores), 0
    while i < len(order):                                     # average ranks for ties
        j = i
        while j + 1 < len(order) and scores[order[j + 1]] == scores[order[i]]:
            j += 1
        for k in range(i, j + 1):
            rank[order[k]] = (i + j) / 2.0 + 1.0
        i = j + 1
    rp = sum(rank[i] for i, t in enumerate(y) if t)
    return (rp - len(pos) * (len(pos) + 1) / 2.0) / (len(pos) * len(neg))


def average_precision(scores: list[float], y: list[int]) -> float | None:
    order = sorted(range(len(scores)), key=lambda i: -scores[i])
    hits, total = 0, 0.0
    for n, i in enumerate(order, 1):
        if y[i]:
            hits += 1
            total += hits / n
    return total / hits if hits else None


def at_top(scores: list[float], y: list[int], share: float) -> dict:
    k = max(1, math.ceil(share * len(scores)))
    order = sorted(range(len(scores)), key=lambda i: -scores[i])[:k]
    tp, pos = sum(y[i] for i in order), sum(y)
    return {"k": k, "true_positives": tp, "precision_pct": round(100 * tp / k, 1), "recall_pct": round(100 * tp / pos, 1) if pos else None}


def auc_interval(rs: list[dict], scores: list[float], n: int = 500, seed: int = 20261210) -> tuple:
    """95% interval for the AUC, resampling persons (a person's rows stay together)."""
    by = defaultdict(list)
    for i, r in enumerate(rs):
        by[r["person_id"]].append(i)
    people, rnd, vals = sorted(by), random.Random(seed), []
    for _ in range(n):
        idx = [i for p in (rnd.choice(people) for _ in people) for i in by[p]]
        a = auc([scores[i] for i in idx], [rs[i]["y"] for i in idx])
        if a is not None:
            vals.append(a)
    vals.sort()
    return (round(vals[int(0.025 * len(vals))], 3), round(vals[int(0.975 * len(vals)) - 1], 3)) if vals else (None, None)


def calibration(scores: list[float], y: list[int], bands: int = 5) -> list[dict]:
    order = sorted(range(len(scores)), key=lambda i: scores[i])
    out = []
    for b in range(bands):
        idx = order[b * len(order) // bands:(b + 1) * len(order) // bands]
        if idx:
            out.append({"band": b + 1, "rows": len(idx), "predicted_pct": round(100 * sum(scores[i] for i in idx) / len(idx), 1),
                        "observed_pct": round(100 * sum(y[i] for i in idx) / len(idx), 1)})
    return out


def cross_validate(train: list[dict], c: float, folds: int = 5, seed: int = 20261210) -> dict:
    """Average precision and AUC from folds grouped by person."""
    people = sorted({r["person_id"] for r in train})
    random.Random(seed).shuffle(people)
    fold = {p: i % folds for i, p in enumerate(people)}
    scores = [0.0] * len(train)
    for f in range(folds):
        tr = [r for r in train if fold[r["person_id"]] != f]
        te = [i for i, r in enumerate(train) if fold[r["person_id"]] == f]
        if len({r["y"] for r in tr}) < 2:
            return {"C": c, "average_precision": None, "auc": None}
        m = make(c).fit([r["x"] for r in tr], [r["y"] for r in tr])
        for i, p in zip(te, m.predict_proba([train[i]["x"] for i in te])[:, 1]):
            scores[i] = float(p)
    y = [r["y"] for r in train]
    return {"C": c, "average_precision": round(average_precision(scores, y) or 0, 4), "auc": round(auc(scores, y) or 0, 4)}


def choose(grid: list[dict]) -> dict:
    return sorted(grid, key=lambda g: (-(g["average_precision"] or 0), g["C"]))[0]


def evaluate(test: list[dict], scores: list[float], with_interval: bool = True) -> dict:
    y = [r["y"] for r in test]
    out = {"rows": len(test), "persons": len({r["person_id"] for r in test}), "positives": sum(y), "base_rate_pct": round(100 * sum(y) / len(y), 2) if y else None,
           "auc": round(auc(scores, y), 3) if auc(scores, y) is not None else None, "average_precision": round(average_precision(scores, y) or 0, 3),
           "top5": at_top(scores, y, 0.05), "top10": at_top(scores, y, 0.10)}
    if with_interval:
        out["auc_95"] = auc_interval(test, scores)
    return out


def bar(model: dict, count: dict, cal: list[dict], by_district: dict) -> dict:
    """The six conditions of the design, each with what was measured. All must hold."""
    base = model["base_rate_pct"] or 0
    lo = (model.get("auc_95") or (None, None))[0]
    top_band = cal[-1] if cal else None
    c = {"1_at_least_30_positives": {"measured": model["positives"], "met": model["positives"] >= 30},
         "2_auc_0.70_and_lower_bound_0.65": {"measured": [model["auc"], lo], "met": bool(model["auc"] is not None and model["auc"] >= 0.70 and lo is not None and lo >= 0.65)},
         "3_top_5pct_precision_3x_base_rate": {"measured": [model["top5"]["precision_pct"], round(3 * base, 1)], "met": model["top5"]["precision_pct"] >= 3 * base},
         "4_auc_0.03_above_earlier_case_count_and_top5_not_below": {"measured": [model["auc"], count["auc"], model["top5"]["precision_pct"], count["top5"]["precision_pct"]],
                                                                    "met": bool(model["auc"] is not None and count["auc"] is not None and model["auc"] - count["auc"] >= 0.03
                                                                                and model["top5"]["precision_pct"] >= count["top5"]["precision_pct"])},
         "5_top_band_calibration_within_1.5x": {"measured": [top_band["predicted_pct"], top_band["observed_pct"]] if top_band else None,
                                                "met": bool(top_band and top_band["observed_pct"] > 0 and 1 / 1.5 <= top_band["predicted_pct"] / top_band["observed_pct"] <= 1.5)},
         "6_auc_0.60_in_each_district_with_15_positives": {"measured": by_district,
                                                           "met": all(v["auc"] is not None and v["auc"] >= 0.60 for v in by_district.values() if v["positives"] >= 15)}}
    return {"conditions": c, "all_met": all(v["met"] for v in c.values())}
