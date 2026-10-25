"""P8 pipeline: as-of snapshots → features → labels → model choice on TRAIN only → one test application → CIs,
per-district check, label agreement → chart, report, risk cards, scores logged to data/ufir.db.

    python3 -m src.risk.run
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import math
import sqlite3
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.extract.store import DB_PATH  # noqa: E402
from src.risk.dataset import TEST_CUTOFFS, TRAIN_CUTOFFS, build, matrix  # noqa: E402
from src.risk.evaluate import (B_BOOT, GUARDRAILS, METRICS, bootstrap_ci, chart, label_agreement, metrics, per_district,  # noqa: E402
                               render)
from src.risk.features import FEATURE_NAMES, compute_features, transform  # noqa: E402
from src.risk.labels import LabelSource  # noqa: E402
from src.risk.model import FEATURE_SETS, RULE_MIN_PRIORS, coefficients, fit_config, select_config, top_factors  # noqa: E402
from src.risk.snapshot import make_snapshot  # noqa: E402

SCORING_DATE = "2026-10-25"           # "today" for the current risk cards (documents dated later are not yet in the record)
CARD_PERSONS = ["Kakarla Siva", "Chintala Bhaskar", "Gopi Madala"]   # top members of the detected N5 network (P6 hero)
GUARDRAIL_LINE = ("For prioritising review and follow-up only — never a basis for arrest, bail or any adverse action on its own. "
                  "Every factor can be contested; this score and every action on it are logged in the audit trail.")
GUARDRAIL_LINE_TE = ("సమీక్ష, ఫాలో-అప్ ప్రాధాన్యత కోసం మాత్రమే — అరెస్టు, బెయిల్ లేదా ఏ ప్రతికూల చర్యకూ ఇది ఒక్కటే ఆధారం కాదు. "
                     "ప్రతి అంశాన్ని సవాలు చేయవచ్చు; ఈ స్కోరు, దానిపై ప్రతి చర్య ఆడిట్ ట్రయిల్‌లో నమోదవుతాయి.")
RISK_SCHEMA = """
CREATE TABLE IF NOT EXISTS risk_scores (
  score_id INTEGER PRIMARY KEY AUTOINCREMENT, person_id TEXT, snapshot_person_id TEXT, cutoff TEXT, purpose TEXT,
  model TEXT, model_version TEXT, score REAL, band TEXT, threshold REAL, factors_json TEXT, features_json TEXT,
  label INTEGER, guardrail TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE INDEX IF NOT EXISTS idx_risk_person ON risk_scores(person_id, cutoff);
"""


def recall_threshold(oof: np.ndarray, y: np.ndarray, target: float = 0.9) -> float:
    pos = np.sort(oof[y == 1])[::-1]
    k = max(1, math.ceil(target * len(pos)))
    return float(pos[k - 1])


def band_of(p: float, t_high: float, t_med: float) -> str:
    return "high" if p >= t_high else ("medium" if p >= t_med else "low")


def paired_delta(y, s_a, p_a, s_b, p_b, groups, B=B_BOOT, seed=20261026) -> dict:
    from sklearn.metrics import roc_auc_score
    rng = np.random.default_rng(seed)
    uniq = np.array(sorted(set(groups)))
    idx_of = {}
    for i, g in enumerate(groups):
        idx_of.setdefault(g, []).append(i)
    d_auc, d_f1 = [], []

    def f1(y_, p_):
        tp = ((p_ == 1) & (y_ == 1)).sum(); fp = ((p_ == 1) & (y_ == 0)).sum(); fn = ((p_ == 0) & (y_ == 1)).sum()
        return 2 * tp / (2 * tp + fp + fn) if (2 * tp + fp + fn) else 0.0
    for _ in range(B):
        idx = np.concatenate([idx_of[g] for g in rng.choice(uniq, size=len(uniq), replace=True)])
        if len(set(y[idx].tolist())) < 2:
            continue
        d_auc.append(roc_auc_score(y[idx], s_a[idx]) - roc_auc_score(y[idx], s_b[idx]))
        d_f1.append(f1(y[idx], p_a[idx]) - f1(y[idx], p_b[idx]))
    point_auc = roc_auc_score(y, s_a) - roc_auc_score(y, s_b)
    return {"roc_auc": [round(float(point_auc), 4), round(float(np.percentile(d_auc, 2.5)), 3), round(float(np.percentile(d_auc, 97.5)), 3)],
            "f1": [round(float(f1(y, p_a) - f1(y, p_b)), 4), round(float(np.percentile(d_f1, 2.5)), 3), round(float(np.percentile(d_f1, 97.5)), 3)]}


def r3(m: dict) -> dict:
    return {k: (round(v, 4) if isinstance(v, float) else v) for k, v in m.items()}


def main():
    print("building as-of-cutoff snapshots …")
    rows, meta = build()
    tr = [r for r in rows if r.split == "train"]
    te = [r for r in rows if r.split == "test"]
    Xtr, ytr, gtr = matrix(tr)
    Xte, yte, gte = matrix(te)

    # ---- choose on TRAIN only
    sel = select_config(Xtr, ytr, gtr)
    lr_cfg, rf_cfg = sel["chosen"]["logistic_regression"], sel["chosen"]["random_forest"]
    lr, idx_lr = fit_config(lr_cfg, Xtr, ytr)
    rf, idx_rf = fit_config(rf_cfg, Xtr, ytr)
    t_lr, t_rf = lr_cfg["threshold"], rf_cfg["threshold"]
    t_med = min(recall_threshold(lr_cfg["_oof"], ytr, 0.9), t_lr)
    feats_lr = FEATURE_SETS[lr_cfg["feature_set"]]
    coefs = coefficients(lr, feats_lr)
    version_src = json.dumps({"cfg": {k: v for k, v in lr_cfg.items() if not k.startswith("_")}, "coef": coefs,
                              "intercept": float(lr.named_steps["logisticregression"].intercept_[0]), "t": t_lr}, sort_keys=True)
    model_version = "risk-lr-" + hashlib.sha1(version_src.encode()).hexdigest()[:10]
    print(f"chosen on training CV: LR {lr_cfg['feature_set']} C={lr_cfg['C']} (CV AUC {lr_cfg['cv_auc']}), threshold {t_lr:.3f}; "
          f"RF leaf={rf_cfg['min_samples_leaf']} (CV AUC {rf_cfg['cv_auc']}); model version {model_version}")

    # ---- the single application to the test cutoffs
    s_lr = lr.predict_proba(Xte[:, idx_lr])[:, 1]; p_lr = (s_lr >= t_lr).astype(int)
    s_rf = rf.predict_proba(Xte[:, idx_rf])[:, 1]; p_rf = (s_rf >= t_rf).astype(int)
    prior = np.array([r.values["n_prior_cases"] for r in te]); p_rule = (prior >= RULE_MIN_PRIORS).astype(int)
    p_none = np.zeros(len(yte), dtype=int); s_none = np.zeros(len(yte))
    systems = {}
    for key, pred, score, extra in (("model", p_lr, s_lr, {"threshold": t_lr, "config": f"{lr_cfg['feature_set']} features, L2 C = {lr_cfg['C']}"}),
                                    ("rule", p_rule, prior.astype(float), {"threshold": RULE_MIN_PRIORS, "config": "n_prior_cases ≥ 2"}),
                                    ("none", p_none, s_none, {"threshold": None, "config": "everyone predicted 0"}),
                                    ("forest", p_rf, s_rf, {"threshold": t_rf, "config": f"500 trees, min leaf {rf_cfg['min_samples_leaf']}, full features"})):
        systems[key] = {"test": r3(metrics(yte, pred, score)), "ci": bootstrap_ci(yte, pred, score, gte), **extra}
    systems["model"]["coefficients"] = coefs
    systems["model"]["intercept"] = round(float(lr.named_steps["logisticregression"].intercept_[0]), 4)
    delta = paired_delta(yte, s_lr, p_lr, prior.astype(float), p_rule, gte)
    dists = [r.district for r in te]
    pdist = {"model": {k: r3(v) for k, v in per_district(dists, yte, p_lr, s_lr).items()},
             "rule": {k: r3(v) for k, v in per_district(dists, yte, p_rule, prior.astype(float)).items()}}
    fprs = {d: v["fpr"] for d, v in pdist["model"].items() if v["fpr"] is not None}
    tprs = {d: v["recall"] for d, v in pdist["model"].items() if v["recall"] is not None}
    fairness_note = (f"False-positive rate ranges {min(fprs.values()):.2f}–{max(fprs.values()):.2f} and recall {min(tprs.values()):.2f}–{max(tprs.values()):.2f} "
                     f"across districts (gaps of {max(fprs.values()) - min(fprs.values()):.2f} and {max(tprs.values()) - min(tprs.values()):.2f}). "
                     f"With only {min(v['positives'] for v in pdist['model'].values())}–{max(v['positives'] for v in pdist['model'].values())} reoffenders per district, "
                     "differences of this size cannot be separated from sampling noise on this test set; the pilot should monitor the same two "
                     "rates per district and station, with a pre-agreed tolerance, before any wider use.")

    # ---- strict deployment check: train only on cutoffs whose 12-month window closed before the first test cutoff
    strict_cut = [c for c in TRAIN_CUTOFFS if c <= "2023-01-01"]
    trs = [r for r in tr if r.cutoff in strict_cut]
    Xs, ys, gs = matrix(trs)
    sel_s = select_config(Xs, ys, gs)
    cfg_s = sel_s["chosen"]["logistic_regression"]
    lr_s, idx_s = fit_config(cfg_s, Xs, ys)
    ss = lr_s.predict_proba(Xte[:, idx_s])[:, 1]
    ms = r3(metrics(yte, (ss >= cfg_s["threshold"]).astype(int), ss))
    strict_note = (f"Labels of the late-2023 training cutoffs look 12 months ahead into 2024, which overlaps the test period. A system deployed on "
                   f"2024-01-01 could only have trained on cutoffs up to 2023-01-01 ({len(trs)} rows). Re-running the same training-only selection on those "
                   f"rows ({cfg_s['feature_set']} features, C = {cfg_s['C']}, threshold {cfg_s['threshold']:.3f}) gives on the same test cutoffs: "
                   f"ROC-AUC {ms['roc_auc']:.3f}, F1 {ms['f1']:.3f}, precision {('n/a' if ms['precision'] is None else format(ms['precision'], '.3f'))}, "
                   f"recall {ms['recall']:.3f} — compare with the headline model above.")

    # ---- labels vs reference (evaluation only)
    agree = label_agreement(rows)
    a = agree["all"]
    agreement_note = (f"Agreement {a['agreement']:.3f} (κ {a['cohen_kappa']:.2f}) over {a['matched']} matched person-cutoffs. The disagreements are inherited "
                      "from identity resolution, not from the label rule: a resolved person that wrongly absorbs a namesake picks up that person's "
                      f"later case (reference 0, pipeline 1: {a['confusion_ref_vs_pipeline']['ref0_pipe1']}), and a later case resolved to a different "
                      f"person is missed (reference 1, pipeline 0: {a['confusion_ref_vs_pipeline']['ref1_pipe0']}). The model was trained and tested on "
                      "pipeline labels — the labels a deployed system would actually have.")

    # ---- current scores (as of SCORING_DATE) for every accused person; cards for the N5 members
    snap = make_snapshot(SCORING_DATE)
    cur = compute_features(snap)
    snap.con.close()
    ls = LabelSource()
    con = sqlite3.connect(DB_PATH)
    con.executescript(RISK_SCHEMA)
    con.execute("DELETE FROM risk_scores WHERE model LIKE 'logistic_regression%'")
    names = dict(con.execute("SELECT person_id, canonical_name FROM resolved_persons"))
    current = []
    for pf in cur:
        x = np.array([transform(f, pf.values[f]) for f in FEATURE_NAMES])[idx_lr]
        p = float(lr.predict_proba(x.reshape(1, -1))[0, 1])
        gp = ls.global_person(pf.mention_fact_ids)
        facs = top_factors(lr, x, pf.values, feats_lr)
        current.append({"person_id": gp, "snapshot_person_id": pf.snapshot_person_id, "name": names.get(gp), "score": round(p, 4),
                        "band": band_of(p, t_lr, t_med), "factors": facs, "values": pf.values, "prior_cases": pf.prior_cases,
                        "n_mentions": len(pf.mention_fact_ids)})
    test_rows = []
    for r, p, y in zip(te, s_lr, yte):
        x = np.array([transform(f, r.values[f]) for f in FEATURE_NAMES])[idx_lr]
        test_rows.append((r.person_id, r.snapshot_person_id, r.cutoff, "test_evaluation", "logistic_regression", model_version, round(float(p), 4),
                          band_of(float(p), t_lr, t_med), t_lr, json.dumps(top_factors(lr, x, r.values, feats_lr), ensure_ascii=False),
                          json.dumps(r.values), int(y), GUARDRAIL_LINE))
    con.executemany("INSERT INTO risk_scores(person_id, snapshot_person_id, cutoff, purpose, model, model_version, score, band, threshold, factors_json, "
                    "features_json, label, guardrail) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", test_rows)
    score_id = {}
    for c in current:
        cur_ = con.execute("INSERT INTO risk_scores(person_id, snapshot_person_id, cutoff, purpose, model, model_version, score, band, threshold, factors_json, "
                           "features_json, label, guardrail) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                           (c["person_id"], c["snapshot_person_id"], SCORING_DATE, "current", "logistic_regression", model_version, c["score"], c["band"], t_lr,
                            json.dumps(c["factors"], ensure_ascii=False), json.dumps(c["values"]), None, GUARDRAIL_LINE))
        score_id[(c["person_id"], c["snapshot_person_id"])] = cur_.lastrowid
    con.commit()
    bands_count = {b: sum(1 for c in current if c["band"] == b) for b in ("high", "medium", "low")}

    # ---- outputs
    rep = ROOT / "reports"; rep.mkdir(exist_ok=True)
    assets = ROOT / "proposal" / "assets"; assets.mkdir(parents=True, exist_ok=True)
    ev = {"built": dt.date.today().isoformat(), "model_version": model_version, "data_end": meta["data_end"],
          "cutoffs": {"train": TRAIN_CUTOFFS, "test": TEST_CUTOFFS}, "snapshots": meta["snapshots"],
          "n_train_rows": len(tr), "n_train_positives": int(ytr.sum()), "n_test_rows": len(te), "n_test_persons": len(set(gte)),
          "features": FEATURE_NAMES, "model_features": feats_lr, "systems": systems, "delta_vs_rule": delta,
          "per_district": pdist, "fairness_note": fairness_note, "strict_check": {"train_cutoffs": strict_cut, "config": {k: v for k, v in cfg_s.items() if not k.startswith("_")}, "test": ms},
          "strict_note": strict_note, "label_agreement": agree, "agreement_note": agreement_note,
          "cv_table": [{k: v for k, v in r.items() if not k.startswith("_")} for r in sel["table"]],
          "bands": {"high_at_or_above": round(t_lr, 4), "medium_at_or_above": round(t_med, 4), "definition": "high = flagged at the F1-optimal training threshold; medium = within the score range that catches 90 % of training reoffenders (out-of-fold); low = below"},
          "current_scoring": {"date": SCORING_DATE, "persons": len(current), "bands": bands_count}, "guardrails": GUARDRAILS}
    (rep / "risk_eval.json").write_text(json.dumps(ev, indent=1, ensure_ascii=False), encoding="utf-8")
    md = render(ev)
    md += (f"\n## Current scores\n\nAs of {SCORING_DATE}: {len(current)} accused persons scored with model {model_version} — "
           f"{bands_count['high']} high, {bands_count['medium']} medium, {bands_count['low']} low (high ≥ {t_lr:.3f}; medium ≥ {t_med:.3f}, the range that "
           "catches 90 % of training reoffenders). Stored with their factors in data/ufir.db `risk_scores` (purpose = 'current'); the "
           f"{len(test_rows)} test-cutoff scores are stored with purpose = 'test_evaluation'.\n")
    (rep / "risk_eval.md").write_text(md, encoding="utf-8")
    chart(systems, assets / "risk_metrics.png")

    cards = ["# P8 — Sample risk cards (N5 network)", "",
             f"Scored as of {SCORING_DATE} with model `{model_version}` (logistic regression chosen on 2022–2023 training cutoffs; held-out test ROC-AUC "
             f"{systems['model']['test']['roc_auc']:.2f} [{systems['model']['ci']['roc_auc'][0]:.2f}–{systems['model']['ci']['roc_auc'][1]:.2f}], "
             f"on synthetic data). Band: high ≥ {t_lr:.2f}; medium ≥ {t_med:.2f}; low below.", ""]
    for nm in CARD_PERSONS:
        cs = sorted([c for c in current if c["name"] == nm], key=lambda c: -c["n_mentions"])
        if not cs:
            cards += [f"## {nm}", "", "_not found among accused persons at the scoring date_", ""]
            continue
        c = cs[0]
        v = c["values"]
        cards += [f"## {nm} — {c['person_id']}", "",
                  f"**Risk score {c['score']:.2f} · band: {c['band'].upper()}** (as of {SCORING_DATE}; audit log `risk_scores.score_id = {score_id[(c['person_id'], c['snapshot_person_id'])]}`)", "",
                  "**Top factors**", ""]
        for i, f in enumerate(c["factors"], 1):
            cards.append(f"{i}. {f['text_en']} — *{f['text_te']}*  (adds {f['contribution_logodds']:+.2f} to the log-odds)")
        if not c["factors"]:
            cards.append("_no factor raises this score above the average person_")
        cards += ["", f"Record used: {int(v['n_prior_cases'])} cases as accused ({', '.join(c['prior_cases'])}); "
                      f"last case {int(v['days_since_last_case'])} days before the scoring date; network size {int(v['network_size'])}; "
                      f"{int(v['n_leads'])} uncorroborated lead(s); vehicle in {int(v['n_vehicle_cases'])} case(s).", ""]
        if len(cs) > 1:
            cards += [f"_Note: at the scoring date this person's record is still split across {len(cs)} resolved identities (open identity review); "
                      f"the card shows the larger one._", ""]
        cards += [f"> {GUARDRAIL_LINE}", ">", f"> {GUARDRAIL_LINE_TE}", "",
                  "Contest a factor: mark it wrong (wrong merge, stale lead, closed case) — it is removed, the score recomputed and both versions logged.", ""]
    (rep / "sample_risk_cards.md").write_text("\n".join(cards), encoding="utf-8")
    print(md)
    print("wrote reports/risk_eval.{md,json}, reports/sample_risk_cards.md, proposal/assets/risk_metrics.png; risk_scores rows:",
          len(test_rows) + len(current))


if __name__ == "__main__":
    main()
