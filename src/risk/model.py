"""Models, threshold selection on TRAINING data only, and plain-language factor explanations.

* "no reoffence" baseline — predicts 0 for everyone (its accuracy is the share who did not reoffend).
* rule baseline — "2 or more prior cases" (score = prior case count, for ROC-AUC).
* logistic regression — the deployed model by design: each factor's contribution is exact (coefficient × standardised
  value), so an officer can see and contest every factor.
* random forest — tree-ensemble comparison only.

The operating threshold is the one that maximises F1 on out-of-fold predictions of a person-grouped 5-fold
cross-validation over the TRAINING cutoffs; it is then applied once to the test cutoffs.
"""
from __future__ import annotations

import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .features import FEATURE_NAMES

SEED = 20261025
RULE_MIN_PRIORS = 2


# Candidate configurations, all selected by person-grouped 5-fold CV ROC-AUC on the TRAINING cutoffs only.
# "compact" = one feature per question an officer would ask (how much history, how recent, how widespread, network,
# leads, vehicle use, seriousness); "full" = every computed feature. The test set plays no part in the choice.
FEATURE_SETS = {
    "full": list(FEATURE_NAMES),
    "compact": ["n_prior_cases", "days_since_last_case", "n_districts", "in_network", "n_leads", "n_vehicle_cases", "max_ndps_band", "liquor_litres"],
}
LR_C_GRID = [0.03, 0.1, 0.3, 1.0]
RF_LEAF_GRID = [3, 5, 10, 20]


def make_lr(C: float = 1.0):
    return make_pipeline(StandardScaler(), LogisticRegression(C=C, max_iter=2000))


def make_rf(min_samples_leaf: int = 5):
    return RandomForestClassifier(n_estimators=500, min_samples_leaf=min_samples_leaf, max_features="sqrt", random_state=SEED, n_jobs=1)


def select_config(X, y, groups) -> dict:
    """Grid search on training data only. Returns the chosen LR and RF configs and the full CV table."""
    from sklearn.metrics import roc_auc_score
    table = []
    for fs, feats in FEATURE_SETS.items():
        idx = [FEATURE_NAMES.index(f) for f in feats]
        for C in LR_C_GRID:
            oof = oof_scores(lambda: make_lr(C), X[:, idx], y, groups)
            t, f1 = best_threshold(oof, y)
            table.append({"model": "logistic_regression", "feature_set": fs, "C": C, "cv_auc": round(float(roc_auc_score(y, oof)), 4),
                          "threshold": round(t, 4), "cv_f1": round(f1, 4), "_oof": oof})
    for leaf in RF_LEAF_GRID:
        oof = oof_scores(lambda: make_rf(leaf), X, y, groups)
        t, f1 = best_threshold(oof, y)
        table.append({"model": "random_forest", "feature_set": "full", "min_samples_leaf": leaf, "cv_auc": round(float(roc_auc_score(y, oof)), 4),
                      "threshold": round(t, 4), "cv_f1": round(f1, 4), "_oof": oof})
    pick = {}
    for name in ("logistic_regression", "random_forest"):
        cands = [r for r in table if r["model"] == name]
        pick[name] = max(cands, key=lambda r: (r["cv_auc"], r["cv_f1"]))
    return {"chosen": pick, "table": table}


def fit_config(cfg: dict, X, y):
    idx = [FEATURE_NAMES.index(f) for f in FEATURE_SETS[cfg["feature_set"]]]
    m = make_lr(cfg["C"]) if cfg["model"] == "logistic_regression" else make_rf(cfg["min_samples_leaf"])
    return m.fit(X[:, idx], y), idx


def oof_scores(factory, X, y, groups, n_splits: int = 5) -> np.ndarray:
    oof = np.zeros(len(y))
    for tr, va in GroupKFold(n_splits=n_splits).split(X, y, groups):
        m = factory().fit(X[tr], y[tr])
        oof[va] = m.predict_proba(X[va])[:, 1]
    return oof


def best_threshold(scores: np.ndarray, y: np.ndarray) -> tuple[float, float]:
    """Threshold maximising F1 (ties → higher accuracy, then higher threshold). Returns (threshold, cv_f1)."""
    best = (-1.0, -1.0, 0.0)
    for t in np.unique(np.round(scores, 6)):
        p = scores >= t
        tp = int((p & (y == 1)).sum()); fp = int((p & (y == 0)).sum()); fn = int((~p & (y == 1)).sum())
        f1 = 2 * tp / (2 * tp + fp + fn) if tp else 0.0
        acc = float((p == (y == 1)).mean())
        if (f1, acc, t) > best:
            best = (f1, acc, float(t))
    return best[2], best[0]


def lr_contributions(model, x_row: np.ndarray) -> np.ndarray:
    """Per-feature contribution to the log-odds relative to the average training person (z = 0); x_row holds the model's
    own (subset) features, in order."""
    scaler, lr = model.named_steps["standardscaler"], model.named_steps["logisticregression"]
    z = (x_row - scaler.mean_) / scaler.scale_
    return lr.coef_[0] * z


def coefficients(model, feature_names: list[str]) -> dict[str, float]:
    lr = model.named_steps["logisticregression"]
    return {f: round(float(c), 4) for f, c in zip(feature_names, lr.coef_[0])}


# ------------------------------------------------------------------------------------------- plain-language factors
def _months(days: float) -> str:
    m = max(1, round(days / 30.44))
    return f"{m} month{'s' if m != 1 else ''}"


def factor_text(name: str, v: dict) -> tuple[str, str]:
    """English and Telugu wording for one factor, from the person's raw feature values."""
    n = int(v["n_prior_cases"]); d = int(v["n_districts"]); s = int(v["n_stations"])
    if name in ("n_prior_cases", "n_districts", "n_stations"):
        en = f"{n} earlier case{'s' if n != 1 else ''}" + (f" across {d} districts" if d > 1 else (f" at {s} stations" if s > 1 else ""))
        te = f"గతంలో {n} కేసులు" + (f" — {d} జిల్లాల్లో" if d > 1 else (f" — {s} స్టేషన్లలో" if s > 1 else ""))
        return en, te
    if name == "days_since_last_case":
        days = v["days_since_last_case"]
        mo = max(1, round(days / 30.44))
        return f"last case {_months(days)} ago", f"చివరి కేసు {mo} నెలల క్రితం"
    if name in ("in_network", "network_size"):
        k = int(v["network_size"])
        if v["in_network"]:
            return f"member of a detected network of {k} people", f"{k} మంది ఉన్న గుర్తించిన నెట్‌వర్క్‌లో సభ్యుడు"
        return ("not part of a detected network", "గుర్తించిన నెట్‌వర్క్‌లో లేరు") if k == 0 else \
               (f"co-accused pair (network of {k})", f"సహ నిందితుల జంట ({k} మంది)")
    if name == "n_coaccused":
        k = int(v["n_coaccused"])
        return f"{k} different co-accused in earlier cases", f"గత కేసుల్లో {k} మంది వేర్వేరు సహ నిందితులు"
    if name == "n_leads":
        k = int(v["n_leads"])
        return (f"named by other accused in {k} uncorroborated statement{'s' if k != 1 else ''} (lead{'s' if k != 1 else ''}, not proof)",
                f"ఇతర నిందితుల {k} ధృవీకరించని వాంగ్మూలాల్లో పేరు (ఆధారం కాదు, సూచన మాత్రమే)")
    if name == "n_vehicle_cases":
        k = int(v["n_vehicle_cases"])
        return f"vehicle used in {k} earlier case{'s' if k != 1 else ''}", f"{k} గత కేసుల్లో వాహనం వినియోగం"
    if name == "liquor_litres":
        return f"{v['liquor_litres']:.0f} L of liquor seized in earlier cases", f"గత కేసుల్లో {v['liquor_litres']:.0f} లీటర్ల మద్యం స్వాధీనం"
    if name == "wash_litres":
        return f"{v['wash_litres']:.0f} L of fermented wash seized in earlier cases", f"గత కేసుల్లో {v['wash_litres']:.0f} లీటర్ల ఊట స్వాధీనం"
    if name == "ganja_kg":
        return f"{v['ganja_kg']:.1f} kg of ganja seized in earlier cases", f"గత కేసుల్లో {v['ganja_kg']:.1f} కిలోల గంజాయి స్వాధీనం"
    if name == "max_ndps_band":
        band = {0: "none", 1: "small", 2: "intermediate", 3: "commercial"}[int(v["max_ndps_band"])]
        te = {0: "లేదు", 1: "చిన్న", 2: "మధ్యస్థ", 3: "వాణిజ్య"}[int(v["max_ndps_band"])]
        return f"largest earlier ganja seizure in the {band} NDPS quantity band", f"గత అతిపెద్ద గంజాయి స్వాధీనం: {te} పరిమాణ శ్రేణి"
    labels = {"n_arrack_cases": ("earlier ID arrack case", "గత నాటుసారా కేసులు"), "n_liquor_cases": ("earlier liquor (IMFL/NDPL) case", "గత మద్యం కేసులు"),
              "n_ganja_cases": ("earlier ganja case", "గత గంజాయి కేసులు"), "n_wash_cases": ("earlier fermented-wash case", "గత ఊట కేసులు"),
              "n_decoy_sale_cases": ("earlier sale to a decoy", "గతంలో డికాయ్‌కు అమ్మిన సందర్భాలు")}
    if name in labels:
        k = int(v[name]); en, te = labels[name]
        return f"{k} {en}{'s' if k != 1 else ''}", f"{te}: {k}"
    return name, name


GROUP = {"n_prior_cases": "history", "n_districts": "history", "n_stations": "history", "in_network": "network", "network_size": "network"}


def top_factors(model, x_row: np.ndarray, raw: dict, feature_names: list[str], k: int = 3) -> list[dict]:
    """Top-k risk-RAISING factors (positive contributions). Features that render the same sentence (prior cases /
    districts / stations; network membership / size) are merged so each line is a different reason."""
    contrib = lr_contributions(model, x_row)
    merged: dict[str, dict] = {}
    for f, c in zip(feature_names, contrib):
        key = GROUP.get(f, f)
        if key not in merged:
            merged[key] = {"feature": f, "contribution": 0.0}
        merged[key]["contribution"] += float(c)
        if abs(c) > abs(merged[key].get("_max", 0.0)):
            merged[key]["feature"], merged[key]["_max"] = f, float(c)
    items = sorted((m for m in merged.values() if m["contribution"] > 0.05), key=lambda m: -m["contribution"])[:k]
    out = []
    for m in items:
        en, te = factor_text(m["feature"], raw)
        out.append({"feature": m["feature"], "contribution_logodds": round(m["contribution"], 3), "text_en": en, "text_te": te,
                    "value": raw[m["feature"]]})
    return out
