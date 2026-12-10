"""P20 item 1: charging practice - the charge patterns officers most often used for cases like this one.
Design: reports/testdata/designs/charging_practice.md. It describes practice; it is not a legal opinion."""
from __future__ import annotations

import math
from collections import Counter, defaultdict

from .data import Case
from .substance import ITEM_CLASS, named
from .units import unit_kind

MIN_CLASS = 10
OTHER = "other"
NOTE = "charging practice, for legal-cell review; not a legal opinion"
TREE_DEPTHS, LR_CS = (3, 5, 8), (0.1, 1.0, 10.0)
LOW_SHARE = 0.05


def classes_from(cases: list[Case]) -> set:
    n = Counter(c.charge_pattern for c in cases if c.charge_pattern)
    return {k for k, v in n.items() if v >= MIN_CLASS}


def label(c: Case, classes: set) -> str:
    return c.charge_pattern if c.charge_pattern in classes else OTHER


def features(c: Case, with_station: bool) -> dict:
    f = {"nature=" + c.nature: 1.0, "litres_log": math.log1p(c.litres or 0.0), "kgs_log": math.log1p(c.kgs or 0.0), "vehicle": float(bool(c.vehicles)),
         "n_accused": float(min(len(c.accused), 4)), "any_named": float(any(not a.placeholder for a in c.accused)), "unit=" + unit_kind(c.detected_by): 1.0}
    for i in c.items:
        f["item=" + str(ITEM_CLASS.get(i.get("item"), "other"))] = 1.0
    for k in named(c.description):
        f["word=" + k] = 1.0
    if with_station:
        f["station=" + c.station_code] = 1.0
        f["district=" + c.district] = 1.0
    return f


def make(kind: str, param):
    from sklearn.feature_extraction import DictVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import MaxAbsScaler
    from sklearn.tree import DecisionTreeClassifier
    if kind == "tree":
        return make_pipeline(DictVectorizer(sparse=True), DecisionTreeClassifier(max_depth=param, min_samples_leaf=5, random_state=0))
    return make_pipeline(DictVectorizer(sparse=True), MaxAbsScaler(), LogisticRegression(C=param, max_iter=2000))


def fit(cases: list[Case], classes: set, kind: str, param, with_station: bool):
    m = make(kind, param)
    m.fit([features(c, with_station) for c in cases], [label(c, classes) for c in cases])
    return m


def top(model, cases: list[Case], with_station: bool, k: int = 3) -> list[list[tuple]]:
    P = model.predict_proba([features(c, with_station) for c in cases])
    cl = list(model.classes_)
    out = []
    for row in P:
        idx = sorted(range(len(cl)), key=lambda i: (-row[i], cl[i]))[:k]
        out.append([(cl[i], float(row[i])) for i in idx])
    return out


def accuracy(preds: list[list[tuple]], truth: list[str]) -> dict:
    n = len(truth)
    t1 = sum(1 for p, y in zip(preds, truth) if p and p[0][0] == y)
    t3 = sum(1 for p, y in zip(preds, truth) if y in [x[0] for x in p[:3]])
    return {"n": n, "top1": t1, "top3": t3, "top1_pct": round(100 * t1 / n, 1) if n else None, "top3_pct": round(100 * t3 / n, 1) if n else None}


def baseline(train: list[Case], classes: set, by_station: bool):
    """Commonest patterns for the offence type (and station): returns a function case -> [(pattern, share)] top 3."""
    by, by_nat, overall = defaultdict(Counter), defaultdict(Counter), Counter()
    for c in train:
        y = label(c, classes)
        by[(c.nature, c.station_code)][y] += 1
        by_nat[c.nature][y] += 1
        overall[y] += 1

    def f(c: Case):
        cnt = (by.get((c.nature, c.station_code)) if by_station else None) or by_nat.get(c.nature) or overall
        tot = sum(cnt.values())
        return [(k, v / tot) for k, v in sorted(cnt.items(), key=lambda kv: (-kv[1], kv[0]))[:3]]
    return f


def select(train: list[Case], valid: list[Case], classes: set, with_station: bool) -> dict:
    """Design rule: best top-1 on the validation months; ties to the simpler model."""
    truth = [label(c, classes) for c in valid]
    rows = []
    for order, (kind, params) in enumerate((("tree", TREE_DEPTHS), ("logreg", LR_CS))):
        for j, p in enumerate(params):
            a = accuracy(top(fit(train, classes, kind, p, with_station), valid, with_station), truth)
            rows.append({"kind": kind, "param": p, "with_station": with_station, "order": (order, j), **a})
    best = sorted(rows, key=lambda r: (-r["top1"], r["order"]))[0]
    return {"grid": [{k: v for k, v in r.items() if k != "order"} for r in rows], "chosen": {"kind": best["kind"], "param": best["param"]}}


def out_of_fold(cases: list[Case], classes: set, kind: str, param, with_station: bool, folds: int = 5) -> list[list[tuple]]:
    """Shares for the training year from models that did not see the case (folds by position after a fixed shuffle)."""
    import random
    idx = list(range(len(cases)))
    random.Random(20261210).shuffle(idx)
    preds = [None] * len(cases)
    for f in range(folds):
        test = [i for k, i in enumerate(idx) if k % folds == f]
        tr = [cases[i] for k, i in enumerate(idx) if k % folds != f]
        m = fit(tr, classes, kind, param, with_station)
        for i, p in zip(test, top(m, [cases[i] for i in test], with_station, k=len(classes) + 1)):
            preds[i] = p
    return preds


def share_of_charged(pred: list[tuple], charged: str) -> float:
    return next((s for k, s in pred if k == charged), 0.0)


# ---- P20b: section level. The register changed how it writes sections in June 2025 ("u/s - r/w 34 (a)" became
# "u/s 34(a) r/w 34(1)(i)"), so two patterns can be one practice. Shares are added up over patterns with the same section-level
# form (the P13 "charge_base": clauses, penalty sub-clauses and rules dropped) before anything is shown or compared.
def base_map(cases: list[Case]) -> dict:
    """pattern -> its section-level form, as the register's own normalisation gives it."""
    seen = defaultdict(Counter)
    for c in cases:
        if c.charge_pattern:
            seen[c.charge_pattern][c.charge_base or c.charge_pattern] += 1
    return {p: n.most_common(1)[0][0] for p, n in seen.items()}


def to_core(pred: list[tuple], bases: dict) -> list[tuple]:
    """[(pattern, share)] -> [(section-level form, share)], shares of patterns with the same form added, largest first."""
    agg = defaultdict(float)
    for p, s in pred:
        agg[bases.get(p, p)] += s
    return sorted(agg.items(), key=lambda kv: (-kv[1], kv[0]))


def core_accuracy(preds: list[list[tuple]], cases: list[Case], bases: dict) -> dict:
    """Agreement at section level: the case's own section-level form against the prediction's."""
    core = [to_core(p, bases) for p in preds]
    truth = [c.charge_base or c.charge_pattern for c in cases]
    return accuracy(core, truth)
