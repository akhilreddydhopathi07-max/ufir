"""Risk-model evaluation helpers: metrics with person-clustered bootstrap CIs, per-district (fairness) metrics, agreement of
pipeline labels with data/reoffence_labels.csv, the slide chart and the markdown report.

Ground truth (data/ground_truth.json, data/reoffence_labels.csv) is read ONLY here, for the label-agreement check. Features,
labels and models never touch it.
"""
from __future__ import annotations

import csv
import json
import sqlite3
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from sklearn.metrics import roc_auc_score

ROOT = Path(__file__).resolve().parents[2]
METRICS = ["accuracy", "precision", "recall", "f1", "roc_auc"]
B_BOOT = 2000


def metrics(y: np.ndarray, pred: np.ndarray, score: np.ndarray | None) -> dict:
    tp = int(((pred == 1) & (y == 1)).sum()); fp = int(((pred == 1) & (y == 0)).sum())
    fn = int(((pred == 0) & (y == 1)).sum()); tn = int(((pred == 0) & (y == 0)).sum())
    prec = tp / (tp + fp) if tp + fp else None          # undefined when nothing is flagged
    rec = tp / (tp + fn) if tp + fn else None
    f1 = 2 * tp / (2 * tp + fp + fn) if (2 * tp + fp + fn) else None
    auc = None
    if score is not None and len(set(y.tolist())) == 2:
        auc = 0.5 if np.ptp(score) == 0 else float(roc_auc_score(y, score))
    return {"n": int(len(y)), "positives": int(y.sum()), "accuracy": (tp + tn) / len(y) if len(y) else None, "precision": prec, "recall": rec,
            "f1": f1 if f1 is not None else 0.0, "roc_auc": auc, "fpr": fp / (fp + tn) if fp + tn else None,
            "confusion": {"tp": tp, "fp": fp, "fn": fn, "tn": tn}}


def bootstrap_ci(y, pred, score, groups, B: int = B_BOOT, seed: int = 20261025) -> dict:
    """Percentile 95% CIs from a person-clustered bootstrap (a person contributes several cutoffs; resampling rows would
    understate the uncertainty)."""
    rng = np.random.default_rng(seed)
    uniq = np.array(sorted(set(groups)))
    idx_of = defaultdict(list)
    for i, g in enumerate(groups):
        idx_of[g].append(i)
    samples = {m: [] for m in METRICS}
    for _ in range(B):
        pick = rng.choice(uniq, size=len(uniq), replace=True)
        idx = np.concatenate([idx_of[g] for g in pick])
        m = metrics(y[idx], pred[idx], score[idx] if score is not None else None)
        for k in METRICS:
            if m[k] is not None:
                samples[k].append(m[k])
    return {k: ([round(float(np.percentile(v, 2.5)), 3), round(float(np.percentile(v, 97.5)), 3)] if len(v) >= 0.9 * B else None)
            for k, v in samples.items()}


def per_district(districts, y, pred, score) -> dict:
    out = {}
    for d in sorted(set(districts), key=lambda x: (x is None, x)):
        m = np.array([x == d for x in districts])
        out[d or "unknown"] = metrics(y[m], pred[m], score[m] if score is not None else None)
    return out


# ------------------------------------------------------------------------------------------------ label agreement (eval only)
def canonical_ids(rows, db_path: Path = ROOT / "data" / "ufir.db", gt_path: Path = ROOT / "data" / "ground_truth.json") -> list[str | None]:
    """Snapshot person → ground-truth person id by majority of its mentions (same name matching as P6 evaluation)."""
    from rapidfuzz import fuzz
    from ..extract.validators import normalize_name_for_match as norm
    gt = {c["case_id"]: c for c in json.loads(gt_path.read_text(encoding="utf-8"))["cases"]}
    con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    info = {fid: (cid, json.loads(vj)["name_as_written"]) for fid, cid, vj in con.execute("SELECT fact_id, case_id, value_json FROM facts WHERE field='person'")}
    con.close()
    cache = {}

    def gt_id(fid):
        if fid in cache:
            return cache[fid]
        cid, name = info[fid]
        n = norm(name)
        hit = None
        for p in gt.get(cid, {}).get("persons", []):
            if any(norm(f) == n or fuzz.ratio(norm(f), n) >= 92 for f in p["name_as_written"]):
                hit = p["person_id"]
                break
        cache[fid] = hit
        return hit
    out = []
    for r in rows:
        c = Counter(x for x in (gt_id(f) for f in r.mention_fact_ids) if x)
        out.append(c.most_common(1)[0][0] if c else None)
    return out


def label_agreement(rows, ref_path: Path = ROOT / "data" / "reoffence_labels.csv") -> dict:
    ref = {(x["person_id"], x["cutoff_date"]): int(x["reoffended_12m"]) for x in csv.DictReader(ref_path.open(encoding="utf-8"))}
    canon = canonical_ids(rows)
    out = {}
    for split in ("train", "test", "all"):
        rs = [(r, c) for r, c in zip(rows, canon) if split == "all" or r.split == split]
        cuts = {r.cutoff for r, _ in rs}
        refk = {k: v for k, v in ref.items() if k[1] in cuts}
        ours = {}
        n_split_persons = 0
        for r, c in rs:
            k = (c, r.cutoff)
            if k in ours:
                n_split_persons += 1      # one real person still split into two resolved persons at that cutoff
            ours.setdefault(k, r.label)
        matched = [k for k in refk if k in ours]
        cm = Counter((refk[k], ours[k]) for k in matched)
        n = len(matched)
        po = sum(refk[k] == ours[k] for k in matched) / n if n else None
        p_ref = sum(refk[k] for k in matched) / n if n else 0
        p_our = sum(ours[k] for k in matched) / n if n else 0
        pe = p_ref * p_our + (1 - p_ref) * (1 - p_our)
        out[split] = {"reference_rows": len(refk), "pipeline_rows": len(rs), "matched": n,
                      "reference_rows_not_found": len([k for k in refk if k not in ours]),
                      "pipeline_rows_without_reference": len([k for k in ours if k not in refk]),
                      "extra_rows_from_split_persons": n_split_persons,
                      "agreement": round(po, 4) if po is not None else None, "cohen_kappa": round((po - pe) / (1 - pe), 4) if n and pe < 1 else None,
                      "confusion_ref_vs_pipeline": {"ref1_pipe1": cm[(1, 1)], "ref0_pipe0": cm[(0, 0)], "ref0_pipe1": cm[(0, 1)], "ref1_pipe0": cm[(1, 0)]}}
    return out


# ------------------------------------------------------------------------------------------------ chart
SERIES = [("model", "Logistic regression (model)", "#2a78d6"), ("rule", "Rule: 2+ prior cases", "#eb6834"),
          ("none", "Baseline: predict no reoffence", "#1baf7a")]


def chart(results: dict, path: Path) -> None:
    """Grouped bars, one group per metric, three systems; 95% CI whiskers; value at each bar tip (relief rule: the aqua
    slot is below 3:1 on the light surface, so every bar carries a visible label)."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    surface, ink, ink2, grid = "#fcfcfb", "#0b0b0b", "#52514e", "#e4e3df"
    labels = ["Accuracy", "Precision", "Recall", "F1", "ROC-AUC"]
    fig, ax = plt.subplots(figsize=(12, 6.2), dpi=160)
    fig.patch.set_facecolor(surface); ax.set_facecolor(surface)
    x = np.arange(len(METRICS))
    w = 0.24
    for i, (key, name, color) in enumerate(SERIES):
        vals, lo, hi = [], [], []
        for m in METRICS:
            v = results[key]["test"][m]
            ci = results[key]["ci"].get(m)
            vals.append(v if v is not None else 0.0)
            lo.append((v - ci[0]) if (ci and v is not None) else 0.0); hi.append((ci[1] - v) if (ci and v is not None) else 0.0)
        pos = x + (i - 1) * (w + 0.02)
        ax.bar(pos, vals, width=w, color=color, label=name, zorder=3, edgecolor=surface, linewidth=2)
        ax.errorbar(pos, vals, yerr=[lo, hi], fmt="none", ecolor=ink2, elinewidth=1.2, capsize=3, zorder=4)
        for p_, v, m in zip(pos, vals, METRICS):
            raw = results[key]["test"][m]
            txt = "n/a" if raw is None else f"{raw:.2f}"
            ax.text(p_, (v + (hi[METRICS.index(m)] if raw is not None else 0)) + 0.02, txt, ha="center", va="bottom", fontsize=10, color=ink)
    ax.set_xticks(x); ax.set_xticklabels(labels, fontsize=13, color=ink)
    ax.set_ylim(0, 1.12); ax.set_yticks([0, 0.25, 0.5, 0.75, 1.0]); ax.tick_params(axis="y", labelsize=11, colors=ink2)
    ax.grid(axis="y", color=grid, linewidth=0.8, zorder=0)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(grid)
    n = results["model"]["test"]["n"]; pos_n = results["model"]["test"]["positives"]
    ax.set_title(f"Reoffending risk on held-out 2024–early-2025 cutoffs (n = {n} person-cutoffs, {pos_n} reoffended)",
                 fontsize=15, color=ink, loc="left", pad=56)
    ax.text(0, 1.075, "Synthetic data with a planted reoffending process — shows the method end to end, not real-world accuracy. "
            "Whiskers: 95% person-clustered bootstrap CI.", transform=ax.transAxes, fontsize=10.5, color=ink2)
    acc0 = results["none"]["test"]["accuracy"]
    ax.text(0, 1.03, f"Accuracy is ≈ {acc0:.2f} for all three because {acc0:.0%} did not reoffend — compare recall, F1 and ROC-AUC.",
            transform=ax.transAxes, fontsize=10.5, color=ink2)
    ax.legend(loc="upper left", bbox_to_anchor=(0, -0.08), ncol=3, frameon=False, fontsize=12, labelcolor=ink)
    fig.tight_layout()
    fig.savefig(path, facecolor=surface)
    plt.close(fig)


# ------------------------------------------------------------------------------------------------ report
def _f(v, d=3):
    return "n/a" if v is None else f"{v:.{d}f}"


def _ci(ci, k):
    c = ci.get(k)
    return "" if not c else f" [{c[0]:.2f}–{c[1]:.2f}]"


GUARDRAILS = [
    "The score helps officers **prioritise review and follow-up** (which files to re-read, whom to check on, which leads to "
    "corroborate). It is **never a basis for arrest, detention, bail opposition or any adverse action on its own**.",
    "Officers see **every factor** behind a score, in English and Telugu, and can **contest** any of them (a wrong merge, a "
    "stale lead, a case later closed); a contested factor is removed and the score recomputed.",
    "Every score is **logged in the audit trail** (data/ufir.db `risk_scores`: person, cutoff, score, band, factors, model "
    "version, time) together with every officer action taken on it.",
    "The model does **not** use village or residence, father's / husband's name, age, gender, caste, religion, community or "
    "any proxy for them (including name tokens), phone numbers, or the identity of the home district.",
]


def reading_notes(ev: dict) -> list[str]:
    """Plain-language reading of the test numbers (text only; nothing here feeds back into the model)."""
    m, r, n0, f = (ev["systems"][k]["test"] for k in ("model", "rule", "none", "forest"))
    d = ev["delta_vs_rule"]
    prev = m["positives"] / m["n"]
    cv_auc = next(x["cv_auc"] for x in ev["cv_table"] if x["model"] == "logistic_regression" and x["feature_set"] in ev["systems"]["model"]["config"]
                  and f"C = {x['C']}" in ev["systems"]["model"]["config"])
    f1_clear = d["f1"][1] > 0
    flagged_rf = (f["confusion"]["tp"] + f["confusion"]["fp"]) / f["n"]
    out = ["### Reading the numbers", "",
           f"1. **Accuracy cannot separate the systems.** {1 - prev:.0%} of test person-cutoffs did not reoffend, so flagging nobody already scores "
           f"{n0['accuracy']:.2f}; the model scores {m['accuracy']:.2f}. Its gain shows in recall ({m['recall']:.2f} vs {r['recall']:.2f} for the rule) and in "
           f"ranking (ROC-AUC {d['roc_auc'][0]:+.2f} over the rule; the CI {'excludes' if d['roc_auc'][1] > 0 else 'includes'} 0). The F1 gain over the rule "
           f"({d['f1'][0]:+.2f}) is {'clear' if f1_clear else 'not statistically clear on this test set (CI crosses 0)'}.",
           f"2. **Against the brief's >90 % target:** accuracy here is {m['accuracy']:.2f}, below 90 % and no better than flagging nobody. At a "
           f"{prev:.0%} base rate accuracy is the wrong yardstick for a prioritisation tool; we propose the pilot states the target as recall of "
           "reoffenders within a fixed review budget and precision of the high band, reported with accuracy — and measures it on real records.",
           f"3. **Precision {m['precision']:.2f}:** about {round(m['precision'] * 10)} in 10 high-band people were accused again within a year. "
           "Useful for deciding whose file to re-read first; not a determination about anyone.",
           f"4. **Training CV ROC-AUC ({cv_auc:.2f}) is below test ({m['roc_auc']:.2f}).** By 2024 the record holds more history per person — more "
           "repeat cases and detected networks — so the same features carry more signal than at the 2022–23 training cutoffs. The strict check below "
           f"(training only on cutoffs whose follow-up had closed by 2024-01-01) reaches ROC-AUC {ev['strict_check']['test']['roc_auc']:.2f}.",
           f"5. **The random forest** ranks reasonably (ROC-AUC {f['roc_auc']:.2f}) but its training-CV threshold ({ev['systems']['forest']['threshold']:.3f}) "
           f"flags {flagged_rf:.0%} of test person-cutoffs (precision {f['precision']:.2f}): its out-of-fold training scores carried too little signal "
           "to place an operating point. It is reported, not used.", ""]
    return out


def render(ev: dict) -> str:
    m, r0, rr = ev["systems"]["model"], ev["systems"]["none"], ev["systems"]["rule"]
    rf = ev["systems"]["forest"]
    L = ["# P8 — Reoffending risk model: evaluation", "",
         "**Read this first.** The synthetic generator planted the reoffending process, so these numbers show that the method "
         "works end to end on our own pipeline's output — extraction → resolution → graph → features → model — **not** "
         "real-world accuracy. Real accuracy is measured in the pilot, against the Department's >90 % target, on officers' "
         "records. The test set is small (see n below); the confidence intervals are wide and should be read as such.", "",
         "## Usage guardrails", ""] + [f"* {g}" for g in GUARDRAILS] + [
         "", "## Design", "",
         f"* **Unit:** a resolved person who is accused in at least one case before the cutoff. **Cutoffs:** 1 Jan / 1 Jul. "
         f"Train {', '.join(ev['cutoffs']['train'])}; test {', '.join(ev['cutoffs']['test'])} (each with a complete 12-month follow-up; data end {ev['data_end']}).",
         "* **As-of snapshots:** for every cutoff the store is cut to cases with an FIR date before the cutoff and, within them, documents "
         "dated before the cutoff; identity resolution, P6b triage merges and the network graph are re-run on that snapshot with the "
         "deployed P6 code. A later case can therefore not merge spellings, link groups or add facts to an earlier score (tested). "
         "A snapshot that includes every document reproduces the deployed resolution and networks exactly (checked).",
         "* **Features (from our pipeline only):** prior case count, days since last case, stations and districts spanned, counts by offence "
         "type (from seizure facts), litres of liquor / wash and kg of ganja seized, highest NDPS quantity band (thresholds from the verified "
         "notification in the P7 index), distinct co-accused, membership and size of a detected network, uncorroborated leads naming the "
         "person, cases with a vehicle. Never from ground_truth.json or the generator's precomputed features.",
         "* **Not used — fairness design choice:** village/residence, father's or husband's name, age, gender, caste, religion, community "
         "or proxies (incl. name tokens), phone numbers, home-district identity. District is used only to slice the evaluation below. "
         "Identity resolution (P6) does use village, relation name and age to decide whether two spellings are one person — that is "
         "identification, not scoring; the scorer never reads them (tested: scrambling them after resolution leaves every feature unchanged).",
         "* **Labels:** 1 if the deployed resolved person is accused in a case with FIR date in [cutoff, cutoff + 12 months) — from our "
         "resolved records, as a deployed system would learn it.",
         f"* **Model choice and threshold — training data only.** Person-grouped 5-fold CV on the training cutoffs chose the configuration "
         f"(logistic regression: {m['config']}; forest: {rf['config']}) and the operating threshold that maximises F1 on out-of-fold scores "
         f"(logistic regression: {m['threshold']:.3f}). The test cutoffs were then scored once.",
         "", "## Test-set results (held out: 2024-01-01, 2024-07-01, 2025-01-01)", "",
         f"n = {m['test']['n']} person-cutoffs from {ev['n_test_persons']} people; {m['test']['positives']} reoffended within 12 months "
         f"(prevalence {m['test']['positives'] / m['test']['n']:.2f}). Brackets: 95 % CI from {B_BOOT} person-clustered bootstrap resamples.", "",
         "| System | Accuracy | Precision | Recall | F1 | ROC-AUC |", "|---|---|---|---|---|---|"]
    for key, name in (("model", "**Logistic regression (model)**"), ("rule", "Rule baseline: ≥ 2 prior cases"), ("none", "Baseline: predict no reoffence"),
                      ("forest", "Random forest (comparison)")):
        s = ev["systems"][key]
        t, ci = s["test"], s["ci"]
        L.append(f"| {name} | {_f(t['accuracy'])}{_ci(ci, 'accuracy')} | {_f(t['precision'])}{_ci(ci, 'precision')} | {_f(t['recall'])}{_ci(ci, 'recall')} | "
                 f"{_f(t['f1'])}{_ci(ci, 'f1')} | {_f(t['roc_auc'])}{_ci(ci, 'roc_auc')} |")
    c = m["test"]["confusion"]
    L += ["", "Precision is undefined for the no-reoffence baseline (it flags nobody); its ROC-AUC is 0.5 by construction.", "",
          "**Confusion matrix — logistic regression on the test cutoffs**", "",
          "| | predicted: reoffend | predicted: no |", "|---|---|---|",
          f"| **actually reoffended** | {c['tp']} | {c['fn']} |", f"| **did not** | {c['fp']} | {c['tn']} |", ""]
    d = ev["delta_vs_rule"]
    L += [f"Model minus rule baseline (paired person-clustered bootstrap): ROC-AUC {d['roc_auc'][0]:+.3f} [{d['roc_auc'][1]:+.2f}, {d['roc_auc'][2]:+.2f}], "
          f"F1 {d['f1'][0]:+.3f} [{d['f1'][1]:+.2f}, {d['f1'][2]:+.2f}].", ""]
    L += reading_notes(ev)
    L += [
          "## Per-district check (fairness)", "",
          "District = district of the person's most recent case before the cutoff. Small groups — read the direction, not the decimals.", "",
          "| District | n | reoffended | Accuracy | Precision | Recall (TPR) | False-positive rate | F1 | ROC-AUC | rule-baseline F1 |", "|---|---|---|---|---|---|---|---|---|---|"]
    for dist, s in ev["per_district"]["model"].items():
        rb = ev["per_district"]["rule"][dist]
        L.append(f"| {dist} | {s['n']} | {s['positives']} | {_f(s['accuracy'])} | {_f(s['precision'])} | {_f(s['recall'])} | {_f(s['fpr'])} | {_f(s['f1'])} | {_f(s['roc_auc'])} | {_f(rb['f1'])} |")
    L += ["", ev["fairness_note"], "",
          "## Training cross-validation (the only data used to choose)", "",
          "| Model | Feature set | Setting | CV ROC-AUC | CV F1 at its threshold | threshold |", "|---|---|---|---|---|---|"]
    for r in ev["cv_table"]:
        setting = f"C = {r['C']}" if r["model"] == "logistic_regression" else f"min leaf = {r['min_samples_leaf']}"
        L.append(f"| {r['model']} | {r['feature_set']} | {setting} | {r['cv_auc']:.3f} | {r['cv_f1']:.3f} | {r['threshold']:.3f} |")
    L += ["", "The compact feature set was defined after a look at training-set signal (never test), so its CV figure is mildly optimistic; "
          "the test cutoffs are the unbiased check.", "",
          "**Logistic-regression coefficients** (standardised features; positive = raises risk): " +
          ", ".join(f"{k} {v:+.2f}" for k, v in sorted(m["coefficients"].items(), key=lambda kv: -abs(kv[1]))), "",
          "## Strict deployment check", "",
          ev["strict_note"], "",
          "## Pipeline labels vs data/reoffence_labels.csv (evaluation only)", "",
          "Resolved persons were mapped to the generator's canonical person ids by the majority of their mentions (ground truth read only here).", "",
          "| Cutoffs | reference rows | matched | agreement | Cohen's κ | ref 1 / pipeline 0 | ref 0 / pipeline 1 | extra rows from persons still split at the cutoff |", "|---|---|---|---|---|---|---|---|"]
    for split in ("train", "test", "all"):
        a = ev["label_agreement"][split]
        cm = a["confusion_ref_vs_pipeline"]
        L.append(f"| {split} | {a['reference_rows']} | {a['matched']} | {_f(a['agreement'])} | {_f(a['cohen_kappa'])} | {cm['ref1_pipe0']} | {cm['ref0_pipe1']} | {a['extra_rows_from_split_persons']} |")
    L += ["", ev["agreement_note"], "",
          "## Explanations", "",
          "Each score lists its top three risk-raising factors, computed from the model itself: coefficient × standardised value, relative "
          "to the average training person, with related features merged into one sentence (prior cases + districts + stations; network "
          "membership + size). See reports/sample_risk_cards.md.", ""]
    return "\n".join(L)
