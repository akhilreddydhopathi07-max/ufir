"""Evaluate entity resolution against persons.json / ground_truth.json (the ONLY place these files are read for P6).

Mentions are mapped to canonical person ids through ground_truth.json (per case, each person's written forms).
Pairwise precision / recall / F1 are computed over mention pairs that both have a label:
  overall, and the honest test slice = pairs with at least one mention from a 2024–2026 case.
Breakdown by variant type is RECALL on true pairs of each type (Telugu script, initials, name order, alias,
transliteration spelling, exact).
"""
from __future__ import annotations

import itertools
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.extract.store import DB_PATH, connect  # noqa: E402
from src.extract.validators import normalize_name_for_match as norm  # noqa: E402
from src.ingest.loader import TEST_YEARS  # noqa: E402
from src.ingest.translit import has_telugu  # noqa: E402
from src.resolve.normalise import normalise_name  # noqa: E402
from src.resolve.resolver import Mention, Resolution, load_mentions, resolve  # noqa: E402

try:
    from rapidfuzz import fuzz
except Exception:  # pragma: no cover
    fuzz = None


def gt_labels(mentions: list[Mention], gt_path: Path = ROOT / "data" / "ground_truth.json") -> dict[int, str]:
    gt = {c["case_id"]: c for c in json.loads(gt_path.read_text(encoding="utf-8"))["cases"]}
    labels = {}
    for i, m in enumerate(mentions):
        g = gt.get(m.case_id)
        if not g:
            continue
        for p in g["persons"]:
            forms = p["name_as_written"]
            n = norm(m.name)
            if any(norm(f) == n or (fuzz and fuzz.ratio(norm(f), n) >= 92) for f in forms):
                labels[i] = p["person_id"]
                break
    return labels


def _c2(n: int) -> int:
    return n * (n - 1) // 2


def pairwise(res: Resolution, labels: dict[int, str]) -> dict:
    """Pairwise P/R/F1 via counting (clusters × labels), overall and for the test slice."""
    is_test = {i: (res.mentions[i].year in TEST_YEARS) for i in labels}
    cell = Counter(); cell_dev = Counter()           # (cluster, label) -> n, n_dev
    csize = Counter(); csize_dev = Counter()
    lsize = Counter(); lsize_dev = Counter()
    for i, lab in labels.items():
        c = res.mention_cluster[i]
        cell[(c, lab)] += 1; csize[c] += 1; lsize[lab] += 1
        if not is_test[i]:
            cell_dev[(c, lab)] += 1; csize_dev[c] += 1; lsize_dev[lab] += 1
    tp = sum(_c2(n) for n in cell.values()); pred = sum(_c2(n) for n in csize.values()); true = sum(_c2(n) for n in lsize.values())
    tp_t = tp - sum(_c2(n) for n in cell_dev.values()); pred_t = pred - sum(_c2(n) for n in csize_dev.values()); true_t = true - sum(_c2(n) for n in lsize_dev.values())

    def prf(tp, pred, true):
        p = tp / pred if pred else 0.0; r = tp / true if true else 0.0
        return {"tp": tp, "predicted_pairs": pred, "true_pairs": true, "precision": round(p, 4), "recall": round(r, 4), "f1": round(2 * p * r / (p + r), 4) if p + r else 0.0}
    return {"overall": prf(tp, pred, true), "test_slice": prf(tp_t, pred_t, true_t), "labelled_mentions": len(labels)}


def variant_type(a: Mention, b: Mention) -> str:
    if has_telugu(a.name) != has_telugu(b.name) or (has_telugu(a.name) and has_telugu(b.name)):
        return "telugu_script"
    pa, pb = a.parts, b.parts
    if a.alias or b.alias or pa.alias or pb.alias:
        return "alias"
    if pa.initials or pb.initials:
        return "initials"
    if norm(a.name) == norm(b.name):
        return "exact"
    if set(pa.tokens) == set(pb.tokens):
        return "name_order"
    if len(pa.tokens) != len(pb.tokens):
        return "partial_name"              # 'Ramu' vs 'Kotha Ramu'
    return "transliteration_spelling"


def by_variant(res: Resolution, labels: dict[int, str]) -> dict:
    by_label = defaultdict(list)
    for i, lab in labels.items():
        by_label[lab].append(i)
    found = Counter(); total = Counter(); found_t = Counter(); total_t = Counter()
    for lab, idx in by_label.items():
        for i, j in itertools.combinations(idx, 2):
            vt = variant_type(res.mentions[i], res.mentions[j])
            same = res.mention_cluster[i] == res.mention_cluster[j]
            total[vt] += 1; found[vt] += int(same)
            if res.mentions[i].year in TEST_YEARS or res.mentions[j].year in TEST_YEARS:
                total_t[vt] += 1; found_t[vt] += int(same)
    return {vt: {"true_pairs": total[vt], "recall": round(found[vt] / total[vt], 4) if total[vt] else None,
                 "test_true_pairs": total_t[vt], "test_recall": round(found_t[vt] / total_t[vt], 4) if total_t[vt] else None}
            for vt in sorted(total)}


def role_merge_audit(res: Resolution, labels: dict[int, str]) -> dict:
    """Auto-merged pairs where one side is a witness/mediator/officer mention and the other an accused mention."""
    wrong, cross_role_in_cluster = 0, 0
    for root, members in res.clusters.items():
        roles = {res.mentions[i].role for i in members}
        if roles & {"witness", "mediator", "complainant", "officer"} and roles & {"accused", "disclosed_associate"}:
            cross_role_in_cluster += 1
            labs = {labels[i] for i in members if i in labels}
            if len(labs) > 1:
                wrong += 1
    queue_cross = sum(1 for q in res.review_queue if q["reason"].startswith("role_gate"))
    return {"clusters_mixing_witness_and_accused": cross_role_in_cluster, "wrong_witness_accused_merges": wrong,
            "review_queue_total": len(res.review_queue), "review_queue_role_gated": queue_cross}


def repeat_offenders(res: Resolution, labels: dict[int, str], persons_path: Path = ROOT / "data" / "persons.json") -> dict:
    persons = {p["person_id"]: p for p in json.loads(persons_path.read_text(encoding="utf-8"))["persons"]}
    gt_rep = {pid for pid, p in persons.items() if p["n_cases_as_accused"] >= 2}
    pred = []
    for root, members in res.clusters.items():
        acc_cases = {res.mentions[i].case_id for i in members if res.mentions[i].role == "accused"}
        if len(acc_cases) >= 2:
            labs = Counter(labels[i] for i in members if i in labels)
            maj = labs.most_common(1)[0][0] if labs else None
            stations = {res.mentions[i].station for i in members if res.mentions[i].role == "accused"}
            districts = {res.mentions[i].district for i in members if res.mentions[i].role == "accused"}
            pred.append({"cluster": root, "majority_gt": maj, "n_cases_as_accused": len(acc_cases), "stations": sorted(stations), "districts": sorted(districts),
                         "correct": maj in gt_rep})
    found = {p["majority_gt"] for p in pred if p["correct"]}
    prec = sum(p["correct"] for p in pred) / len(pred) if pred else 0.0
    rec = len(found) / len(gt_rep) if gt_rep else 0.0
    return {"gt_repeat_offenders": len(gt_rep), "predicted": len(pred), "correct": sum(p["correct"] for p in pred), "precision": round(prec, 4),
            "recall": round(rec, 4), "found_cross_station": sum(1 for p in pred if p["correct"] and len(p["stations"]) >= 2),
            "found_cross_district": sum(1 for p in pred if p["correct"] and len(p["districts"]) >= 2), "rows": pred}


def band_precision(res: Resolution, labels: dict[int, str]) -> dict:
    """Precision of review-band pairs (0.80 <= score < auto) against ground truth, dev vs test slice — evaluation only."""
    idx = {m.fact_id: i for i, m in enumerate(res.mentions)}
    out = {}
    for name, keep in (("score_in_review_band", lambda q: q["reason"] == "score_in_review_band"),
                       ("role_gated", lambda q: q["reason"].startswith("role_gate")),
                       ("context_strong_but_name_weak", lambda q: q["reason"] == "context_strong_but_name_weak")):
        dev = [0, 0]; test = [0, 0]
        for q in res.review_queue:
            if not keep(q):
                continue
            i, j = idx.get(q["mention_a"]), idx.get(q["mention_b"])
            if i is None or j is None or i not in labels or j not in labels:
                continue
            same = labels[i] == labels[j]
            tgt = test if (res.mentions[i].year in TEST_YEARS or res.mentions[j].year in TEST_YEARS) else dev
            tgt[0] += int(same); tgt[1] += 1
        out[name] = {"dev_pairs": dev[1], "dev_precision": round(dev[0] / dev[1], 3) if dev[1] else None,
                     "test_pairs": test[1], "test_precision": round(test[0] / test[1], 3) if test[1] else None}
    return out


def evaluate(res: Resolution) -> dict:
    labels = gt_labels(res.mentions)
    out = {"stats": res.stats, "pairwise": pairwise(res, labels), "by_variant": by_variant(res, labels),
           "roles": role_merge_audit(res, labels), "repeat_offenders": repeat_offenders(res, labels), "band_precision": band_precision(res, labels)}
    return out


def render_markdown(ev: dict, net: dict | None = None, stock: dict | None = None, tri: dict | None = None) -> str:
    pw, st = ev["pairwise"], ev["stats"]
    L = ["# Entity-resolution evaluation (rules resolver, no LLM)", "",
         f"Mentions: {st['mentions']} (labelled {pw['labelled_mentions']}) · candidate pairs {st['candidate_pairs']} · cannot-link pairs {st['cannot_link_pairs']} · "
         f"auto-merge pairs {st['auto_merge_pairs']} · clusters {st['clusters']} ({st['clusters_multi']} with >1 mention) · thresholds auto ≥ {st['t_auto']}, review ≥ {st['t_review']}.",
         "", "Weights and thresholds were tuned only on mentions from 2021–2023 cases. The test slice counts every pair with at least one mention from a 2024–2026 case.", "",
         "## Pairwise resolution quality", "", "| Slice | True pairs | Predicted pairs | TP | Precision | Recall | F1 |", "|---|---|---|---|---|---|---|"]
    for k, lab in (("overall", "All mentions"), ("test_slice", "**Test slice (≥1 mention from 2024–26)**")):
        m = pw[k]
        L.append(f"| {lab} | {m['true_pairs']} | {m['predicted_pairs']} | {m['tp']} | {m['precision']:.3f} | {m['recall']:.3f} | **{m['f1']:.3f}** |")
    L += ["", "## Recall by variant type (true pairs)", "", "| Variant type | True pairs | Recall | Test-slice pairs | Test-slice recall |", "|---|---|---|---|---|"]
    for vt, m in ev["by_variant"].items():
        L.append(f"| {vt} | {m['true_pairs']} | {m['recall']} | {m['test_true_pairs']} | {m['test_recall']} |")
    r = ev["roles"]
    L += ["", "## Role-aware gate", "", f"- Wrong witness→accused auto-merges (different ground-truth persons in one cluster): **{r['wrong_witness_accused_merges']}**",
          f"- Clusters that mix a witness/officer mention with an accused mention: {r['clusters_mixing_witness_and_accused']} (only possible when the same canonical person genuinely appears in both roles)",
          f"- Identity review queue: **{r['review_queue_total']} cluster pairs**, of which {r['review_queue_role_gated']} are role-gated (witness/officer vs accused) and the rest fall in the review score band"]
    if tri:
        st_ = tri["stats"]
        L += ["", "## Identity review queue — triage (P6b)", "",
              "A pair is ACTIVE only when the decision changes something: repeat-offender status, network membership, or a recent (2026) case. "
              "Everything else is DEFERRED and reconsidered automatically when pooled evidence (phones, vehicles, relation names across the two clusters) "
              "crosses the auto-merge threshold.", "",
              f"- Queue pairs: {st_['queue_pairs']} → **active {st_['active_pairs']}**, deferred {st_['deferred_pairs']}, auto-merged by pooled evidence {st_['auto_merged_by_pooled_evidence']}",
              f"- Active pairs grouped into **{st_['cards']} review cards** (\"are these N spellings one person?\"): cards by number of persons {st_['cards_by_size']}",
              f"- Why active: {st_['active_reasons']}"]
        bp = ev["band_precision"]
        L += ["", "| Queue reason | Dev pairs | Dev precision | Test pairs | Test precision |", "|---|---|---|---|---|"]
        for k, v in bp.items():
            L.append(f"| {k} | {v['dev_pairs']} | {v['dev_precision']} | {v['test_pairs']} | {v['test_precision']} |")
        L += ["", "Band precision is reported for calibration only; thresholds are set on dev data."]
    ro = ev["repeat_offenders"]
    L += ["", "## Repeat offenders (≥ 2 cases as accused)", "",
          f"- Ground truth: {ro['gt_repeat_offenders']} · predicted: {ro['predicted']} · correct: {ro['correct']} · **precision {ro['precision']:.3f} · recall {ro['recall']:.3f}**",
          f"- Correctly found repeaters spanning ≥ 2 stations: {ro['found_cross_station']}; spanning ≥ 2 districts: {ro['found_cross_district']}"]
    if net:
        L += ["", "## Planted-network recovery (person projection: co-accused · shared vehicle · shared phone · disclosed associate)", "",
              "| Network | GT members | Best component (resolved persons → distinct people) | GT members recovered | Jaccard | Districts |", "|---|---|---|---|---|---|"]
        for nid, m in net["networks"].items():
            L.append(f"| {nid} {m['name']} | {m['gt_members']} | {m['component']}: {m['component_size']} → {m['component_distinct_persons']} | {m['overlap']}/{m['gt_members']} | **{m['jaccard']:.2f}** | {', '.join(m['districts'])} |")
        L += ["", f"- Components of size ≥ 3: {net['components_ge3']}; spurious networks (≥ 3 distinct people, Jaccard < 0.3 with every planted network): **{net['spurious_ge3']}**; "
                  f"under-merge residues (≥ 3 resolved persons that are really 1–2 people): {net['under_merged_ge3']}",
              "- Jaccard below 1.0 is mostly extra members: single-case co-accused of a network member are linked by evidence even though the planted list omits them.",
              f"- Person-projection edges: {net['edges']} (co-accused {net['edge_types'].get('co_accused', 0)}, shared vehicle {net['edge_types'].get('shared_vehicle', 0)}, "
              f"shared phone {net['edge_types'].get('shared_phone', 0)}, disclosed associate {net['edge_types'].get('disclosed_associate', 0)})"]
    if stock:
        L += ["", "## Stock-witness flag (mediators recurring across unrelated cases)", "",
              f"- Recurring mediators (≥ {stock['min_cases']} cases as mediator): {len(stock['recurring'])} resolved persons; ground truth has {stock['gt_reused_witnesses']} reused panch witnesses — "
              f"recurring-mediator precision {stock['recurring_precision']:.2f}, recall {stock['recurring_recall']:.2f}",
              f"- **Stock-witness flag** (strict: recurring AND no accused shared between any two of their cases): {len(stock['flagged'])} persons; "
              f"all {stock['flagged_in_gt']} map to ground-truth reused witnesses (precision {stock['precision']:.2f}). Recall against the plain reuse list is {stock['recall']:.2f} by design: "
              "a mediator who keeps appearing in the same gang's cases shares accused across cases and is a recurring mediator, not a stock witness.",
              "", "| Person | Flag | Cases | Case pairs sharing an accused | Stations | Districts |", "|---|---|---|---|---|---|"]
        for f in stock["recurring"][:20]:
            L.append(f"| {f['name']} | {f['flag']} | {f['n_cases']} | {f['case_pairs_sharing_accused']} | {len(f['stations'])} | {', '.join(f['districts'])} |")
    return "\n".join(L) + "\n"
