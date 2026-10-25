"""Evaluate extraction against data/ground_truth.json.

This is the ONLY module in src/ that reads the ground truth. Metrics are computed per document and grouped by the
document's language mode (english / mixed / telugu) so weaknesses are visible, then rolled up.

Split: dev = cases dated 2021–2023 (rules were written on these); test = 2024–2026 (never inspected while writing
rules). Both are reported side by side.

Matching rules (deliberately strict and simple):
  persons   a GT person counts as present in a document when one of its written forms occurs in the document text;
            an extracted mention matches when its raw span or cleaned name equals a written form (case/punctuation
            folded) or is within rapidfuzz ratio >= 92. Roles: GT 'witness' == extracted 'witness'/'mediator'.
  vehicles  canonical registration equality.      phones   10-digit equality.
  places    case level (a village is named in several documents): offence location + accused residences, name
            equality; grouped by the FIR's language.
  seizures  (quantity, unit) equality after normalisation (bottles compared as bottle counts; INR ignored).
  sections  (act, section) equality, substantive sections only — the ground truth also lists a procedural arrest
            section (CrPC 41 / BNSS 35) that the documents never cite; it is excluded from scoring and said so here.
  dates     ISO date equality for fir / case_diary / chargesheet events present in the document.
"""
from __future__ import annotations

import json
import random
import re
import sys
import zlib
from collections import defaultdict
from pathlib import Path

try:
    from rapidfuzz import fuzz
except Exception:  # pragma: no cover
    fuzz = None

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.extract.validators import normalize_name_for_match as norm  # noqa: E402
from src.ingest.loader import DEV_YEARS, TEST_YEARS, RAW_DIR, iter_cases  # noqa: E402
from src.extract.rules import RuleExtractor  # noqa: E402

FIELDS = ["persons", "roles", "vehicles", "phones", "places", "seizure_quantities", "sections", "dates"]
LANG_MAP = {"en": "english", "mixed": "mixed", "te": "telugu"}


def _prf(tp, fp, fn):
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    f = 2 * p * r / (p + r) if p + r else 0.0
    return {"tp": tp, "fp": fp, "fn": fn, "precision": round(p, 3), "recall": round(r, 3), "f1": round(f, 3)}


def _name_match(cand: str, gt_forms: list[str]) -> bool:
    c = norm(cand)
    for g in gt_forms:
        gn = norm(g)
        if c == gn:
            return True
        if fuzz and fuzz.ratio(c, gn) >= 92:
            return True
    return False


PERTURBATIONS = {
    "lowercase": lambda t, rng: t.lower(),
    "no_punctuation": lambda t, rng: re.sub(r"[,;()]", " ", t),
    "typos_3pct": lambda t, rng: _typos(t, rng, 0.03),
}


def _typos(t: str, rng: random.Random, rate: float) -> str:
    out = []
    for ch in t:
        if ch.isalpha() and rng.random() < rate:
            r = rng.random()
            if r < 0.4:
                continue                      # drop
            if r < 0.7:
                out.append(ch); out.append(ch)  # double
                continue
            out.append(rng.choice("aeiou") if ch.islower() else ch)   # vowel swap
            continue
        out.append(ch)
    return "".join(out)


def evaluate_split(years: set[int], threshold: float = 0.8, gt_path: Path = ROOT / "data" / "ground_truth.json",
                   perturb: str | None = None, seed_salt: int = 0) -> dict:
    """seed_salt: dev-set tuning uses a DIFFERENT typo seed (salt) than the final test-set run (salt 0) — leakage control."""
    gt = {c["case_id"]: c for c in json.loads(gt_path.read_text(encoding="utf-8"))["cases"]}
    ex = RuleExtractor(threshold=threshold)

    def _perturbed(d):
        if not perturb:
            return d
        import copy
        d2 = copy.copy(d)
        d2.text = PERTURBATIONS[perturb](d.text, random.Random(zlib.crc32(d.doc_id.encode("utf-8")) ^ seed_salt))
        return d2

    counts = defaultdict(lambda: defaultdict(lambda: [0, 0, 0]))   # lang -> field -> [tp, fp, fn]
    conf_stats = {"total": 0, "auto": 0, "auto_correct": 0, "auto_scored": 0, "review": 0, "review_correct": 0, "review_scored": 0}
    per_field_conf = defaultdict(lambda: [0, 0, 0, 0])   # field -> [auto, auto_correct, review, review_correct]
    n_docs, n_cases = 0, 0
    lang_detect = [0, 0]
    for case_id, docs in iter_cases(RAW_DIR, years):
        g = gt.get(case_id)
        if not g:
            continue
        n_cases += 1
        gt_docs = {d["file"]: d for d in g["documents"]}
        gt_sections = {(s["act"], s["section"]) for s in g["sections"] if s.get("kind") != "procedural"}
        gt_vehicles = {v["registration"] for v in g["vehicles"]}
        gt_phones = set(g["phones"])
        gt_places = {p["name"] for p in g["places"]}
        gt_seiz = {(float(s["quantity"]), s["unit"]) for s in g["seizures"] if s["unit"] != "INR"}
        gt_dates = {"fir": {g["dates"]["fir"]}, "case_diary": set(g["dates"]["case_diaries"]),
                    "chargesheet": {g["dates"]["chargesheet"]} if g["dates"]["chargesheet"] else set()}
        case_place_facts, case_lang = [], "english"
        for d in docs:
            gd = gt_docs.get(d.file)
            if not gd:
                continue
            n_docs += 1
            lang = LANG_MAP[gd["language"]]
            lang_detect[0] += 1
            lang_detect[1] += int(lang == d.language)
            text = d.text
            facts = ex.extract_document(_perturbed(d))
            # ---- persons / roles (document-level GT: persons whose written form occurs in this document)
            gt_people = []
            for p in g["persons"]:
                forms = [f for f in p["name_as_written"] if f in text]
                if forms:
                    gt_people.append((p["person_id"], p["role"], forms))
            ext_people = [f for f in facts if f.field == "person" and f.value["role"] in ("accused", "witness", "mediator", "disclosed_associate")]
            # dedupe extracted by normalised name
            uniq = {}
            for f in ext_people:
                uniq.setdefault(norm(f.value["name_as_written"]), f)
            ext_people = list(uniq.values())
            matched_gt = set()
            for f in ext_people:
                hit = None
                for pid, role, forms in gt_people:
                    if _name_match(f.value["raw_span"], forms) or _name_match(f.value["name_as_written"], forms):
                        hit = (pid, role)
                        break
                correct = hit is not None
                _score(counts, lang, "persons", correct)
                _conf(conf_stats, per_field_conf, "person", f, correct)
                if hit:
                    matched_gt.add(hit[0])
                    r = "witness" if f.value["role"] == "mediator" else f.value["role"]
                    _score(counts, lang, "roles", r == hit[1])
            for pid, role, forms in gt_people:
                if pid not in matched_gt:
                    counts[lang]["persons"][2] += 1
                    counts[lang]["roles"][2] += 1
            # ---- vehicles
            gt_v_doc = {v for v in gt_vehicles if any(w in text for w in next(x for x in g["vehicles"] if x["registration"] == v)["as_written"])}
            _set_score(counts, lang, "vehicles", {f.normalized.get("canonical") for f in facts if f.field == "vehicle"}, gt_v_doc,
                       [f for f in facts if f.field == "vehicle"], lambda f: f.normalized.get("canonical"), conf_stats, per_field_conf)
            # ---- phones
            gt_p_doc = {p for p in gt_phones if any(p[:5] in text.replace("-", "").replace(" ", "") for _ in [0])}
            _set_score(counts, lang, "phones", {f.normalized.get("canonical") for f in facts if f.field == "phone"}, gt_p_doc,
                       [f for f in facts if f.field == "phone"], lambda f: f.normalized.get("canonical"), conf_stats, per_field_conf)
            case_place_facts.extend(f for f in facts if f.field == "place")
            if d.doc_type == "fir":
                case_lang = lang
            # ---- seizure quantities (GT quantities whose written form occurs in this document)
            gt_s_doc = {(float(s["quantity"]), s["unit"]) for s in g["seizures"] if s["unit"] != "INR" and any(w in text for w in s.get("as_written", []))}
            ext_s = [f for f in facts if f.field == "seizure" and f.normalized.get("unit") != "INR" and f.normalized.get("quantity") is not None]
            _set_score(counts, lang, "seizure_quantities", {(f.normalized["quantity"], f.normalized["unit"]) for f in ext_s}, gt_s_doc,
                       ext_s, lambda f: (f.normalized["quantity"], f.normalized["unit"]), conf_stats, per_field_conf)
            # P5c: quantity-not-stated seizure facts are scored on their item class (case ground truth) so that they still count
            # in the review-load / auto-accept precision figures; their recall is reported by seizure_breakdown().
            gt_classes = {item_class(s["item"]) for s in g["seizures"]}
            for f in facts:
                if f.field == "seizure" and f.normalized.get("quantity") is None:
                    _conf(conf_stats, per_field_conf, "seizure_items", f, item_class(f.value.get("item")) in gt_classes)
            # ---- sections (header line present in FIR and chargesheet only)
            if d.doc_type in ("fir", "chargesheet"):
                ext_sec = [f for f in facts if f.field == "section" and f.normalized.get("kind") == "offence"]
                _set_score(counts, lang, "sections", {(f.normalized["act"], f.normalized["section"]) for f in ext_sec}, gt_sections,
                           ext_sec, lambda f: (f.normalized["act"], f.normalized["section"]), conf_stats, per_field_conf)
            # ---- dates
            gt_d_doc = set()
            if d.doc_type == "fir":
                gt_d_doc = {("fir", x) for x in gt_dates["fir"]}
            elif d.doc_type == "case_diary":
                gt_d_doc = {("case_diary", gd["date"])}
            elif d.doc_type == "chargesheet":
                gt_d_doc = {("chargesheet", x) for x in gt_dates["chargesheet"]} | {("fir", x) for x in gt_dates["fir"]}
            ext_d = [f for f in facts if f.field == "date" and f.value["event_type"] in ("fir", "case_diary", "chargesheet")]
            _set_score(counts, lang, "dates", {(f.value["event_type"], f.normalized["iso"]) for f in ext_d}, gt_d_doc,
                       ext_d, lambda f: (f.value["event_type"], f.normalized["iso"]), conf_stats, per_field_conf)
        # ---- places: case level (offence location + accused residences), grouped by FIR language
        uniq = {}
        for f in case_place_facts:
            uniq.setdefault(f.value["name"], f)
        _set_score(counts, case_lang, "places", {k.lower() for k in uniq}, {p.lower() for p in gt_places}, list(uniq.values()),
                   lambda f: f.value["name"].lower(), conf_stats, per_field_conf)
    # ---- roll-up
    out = {"years": sorted(years), "cases": n_cases, "documents": n_docs, "threshold": threshold, "perturbation": perturb, "seed_salt": seed_salt,
           "language_detection_accuracy": round(lang_detect[1] / lang_detect[0], 3) if lang_detect[0] else None,
           "by_language": {}, "overall": {}}
    for lang in ("english", "mixed", "telugu"):
        out["by_language"][lang] = {fld: _prf(*counts[lang][fld]) for fld in FIELDS}
    for fld in FIELDS:
        tp = sum(counts[l][fld][0] for l in counts); fp = sum(counts[l][fld][1] for l in counts); fn = sum(counts[l][fld][2] for l in counts)
        out["overall"][fld] = _prf(tp, fp, fn)
    cs = conf_stats
    out["review_load"] = {
        "scored_facts": cs["total"],
        "auto_accepted": cs["auto"], "needs_review": cs["review"],
        "pct_below_threshold": round(100 * cs["review"] / cs["total"], 1) if cs["total"] else None,
        "precision_auto_accepted": round(cs["auto_correct"] / cs["auto_scored"], 3) if cs["auto_scored"] else None,
        "precision_needs_review": round(cs["review_correct"] / cs["review_scored"], 3) if cs["review_scored"] else None,
        "by_field": {k: {"auto": v[0], "auto_precision": round(v[1] / v[0], 3) if v[0] else None, "review": v[2],
                         "review_precision": round(v[3] / v[2], 3) if v[2] else None} for k, v in per_field_conf.items()},
    }
    return out


def item_class(item: str | None) -> str | None:
    """Seizure item → class used for case-level scoring (same classes as the legal engine's substance classes)."""
    s = (item or "").lower()
    if "currency" in s:
        return "marked_currency"
    if "wash" in s:
        return "wash"
    if "ganja" in s:
        return "ganja"
    if "arrack" in s or "saara" in s or re.search(r"\bsara\b", s):
        return "arrack"
    if any(k in s for k in ("imfl", "liquor", "beer", "ndpl")):
        return "liquor"
    return None


def seizure_breakdown(years: set[int], threshold: float = 0.8, gt_path: Path = ROOT / "data" / "ground_truth.json",
                      perturb: str | None = None, seed_salt: int = 0) -> dict:
    """P5c: case-level seizure evaluation per offence type (offence type is read from ground truth for EVALUATION grouping only).

    seizure_items      case level: set of seized item classes {arrack, liquor, ganja, wash, marked_currency} — extracted
                       from all documents of the case vs ground truth. This scores seizures whose quantity is NOT written
                       (narrative decoy FIRs), which the quantity metric cannot see.
    seizure_quantities document level, as in evaluate_split (only quantities whose written form occurs in the document).
    cases_with_seizure share of cases with at least one seizure fact."""
    gt = {c["case_id"]: c for c in json.loads(gt_path.read_text(encoding="utf-8"))["cases"]}
    ex = RuleExtractor(threshold=threshold)
    agg = defaultdict(lambda: {"cases": 0, "cases_with_seizure": 0, "items": [0, 0, 0], "qty": [0, 0, 0], "auto": 0, "auto_correct": 0})
    for case_id, docs in iter_cases(RAW_DIR, years):
        g = gt.get(case_id)
        if not g:
            continue
        off = g["offence_type"]
        ext_items, n_seiz = set(), 0
        for d in docs:
            if perturb:
                import copy
                d = copy.copy(d)
                d.text = PERTURBATIONS[perturb](d.text, random.Random(zlib.crc32(d.doc_id.encode("utf-8")) ^ seed_salt))
            facts = [f for f in ex.extract_document(d) if f.field == "seizure"]
            n_seiz += len(facts)
            gt_items = {item_class(s["item"]) for s in g["seizures"]}
            for f in facts:
                c = item_class(f.value.get("item"))
                if c:
                    ext_items.add(c)
                if f.status == "auto_accepted":
                    for a in (agg[off], agg["ALL"]):
                        a["auto"] += 1; a["auto_correct"] += int(c in gt_items)
            gt_q = {(float(s["quantity"]), s["unit"]) for s in g["seizures"] if s["unit"] != "INR" and any(w in d.text for w in s.get("as_written", []))}
            ex_q = {(f.normalized.get("quantity"), f.normalized.get("unit")) for f in facts if f.normalized.get("unit") not in ("INR", None) and f.normalized.get("quantity") is not None}
            for a in (agg[off], agg["ALL"]):
                a["qty"][0] += len(ex_q & gt_q); a["qty"][1] += len(ex_q - gt_q); a["qty"][2] += len(gt_q - ex_q)
        gt_items = {item_class(s["item"]) for s in g["seizures"]} - {None}
        for a in (agg[off], agg["ALL"]):
            a["cases"] += 1
            a["cases_with_seizure"] += int(n_seiz > 0)
            a["items"][0] += len(ext_items & gt_items); a["items"][1] += len(ext_items - gt_items); a["items"][2] += len(gt_items - ext_items)
    out = {"years": sorted(years), "perturbation": perturb, "by_offence_type": {}}
    for k, a in sorted(agg.items()):
        out["by_offence_type"][k] = {"cases": a["cases"], "cases_with_seizure_fact": a["cases_with_seizure"],
                                     "seizure_items": _prf(*a["items"]), "seizure_quantities": _prf(*a["qty"]),
                                     "auto_accepted_seizure_facts": a["auto"],
                                     "auto_item_precision": round(a["auto_correct"] / a["auto"], 3) if a["auto"] else None}
    return out


def _score(counts, lang, field, correct):
    if correct:
        counts[lang][field][0] += 1
    else:
        counts[lang][field][1] += 1


def _conf(conf_stats, per_field_conf, field, f, correct):
    conf_stats["total"] += 1
    if f.status == "auto_accepted":
        conf_stats["auto"] += 1; conf_stats["auto_scored"] += 1; conf_stats["auto_correct"] += int(correct)
        per_field_conf[field][0] += 1; per_field_conf[field][1] += int(correct)
    else:
        conf_stats["review"] += 1; conf_stats["review_scored"] += 1; conf_stats["review_correct"] += int(correct)
        per_field_conf[field][2] += 1; per_field_conf[field][3] += int(correct)


def _set_score(counts, lang, field, ext_set, gt_set, ext_facts, keyf, conf_stats, per_field_conf):
    ext_set = {x for x in ext_set if x is not None and (not isinstance(x, tuple) or None not in x)}
    tp = len(ext_set & gt_set); fp = len(ext_set - gt_set); fn = len(gt_set - ext_set)
    counts[lang][field][0] += tp; counts[lang][field][1] += fp; counts[lang][field][2] += fn
    seen = set()
    for f in ext_facts:
        k = keyf(f)
        if k in seen:
            continue
        seen.add(k)
        _conf(conf_stats, per_field_conf, field, f, k in gt_set)


def render_markdown(dev: dict, test: dict, robust: dict | None = None, baseline: dict | None = None) -> str:
    L = ["# Extraction evaluation — rules provider (no LLM)", "",
         f"Dev set: cases dated 2021–2023 ({dev['cases']} cases, {dev['documents']} documents) — rules were written on these.",
         f"Test set: cases dated 2024–2026 ({test['cases']} cases, {test['documents']} documents) — never inspected while writing rules.",
         f"Confidence threshold: {test['threshold']}. Language-mode detection accuracy: dev {dev['language_detection_accuracy']}, test {test['language_detection_accuracy']}.",
         "", "## Overall (document-level, micro-averaged)", "",
         "| Field | Dev P | Dev R | Dev F1 | **Test P** | **Test R** | **Test F1** | Test TP/FP/FN |", "|---|---|---|---|---|---|---|---|"]
    for fld in FIELDS:
        a, b = dev["overall"][fld], test["overall"][fld]
        L.append(f"| {fld} | {a['precision']:.3f} | {a['recall']:.3f} | {a['f1']:.3f} | **{b['precision']:.3f}** | **{b['recall']:.3f}** | **{b['f1']:.3f}** | {b['tp']}/{b['fp']}/{b['fn']} |")
    L += ["", "## Test set by language mode (F1, with P/R)", "", "| Field | English | Mixed (transliterated) | Telugu script |", "|---|---|---|---|"]
    for fld in FIELDS:
        row = []
        for lang in ("english", "mixed", "telugu"):
            m = test["by_language"][lang][fld]
            row.append(f"{m['f1']:.3f} ({m['precision']:.2f}/{m['recall']:.2f}, n={m['tp'] + m['fn']})")
        L.append(f"| {fld} | " + " | ".join(row) + " |")
    L += ["", "## Dev set by language mode (F1)", "", "| Field | English | Mixed | Telugu |", "|---|---|---|---|"]
    for fld in FIELDS:
        L.append(f"| {fld} | " + " | ".join(f"{dev['by_language'][l][fld]['f1']:.3f}" for l in ("english", "mixed", "telugu")) + " |")
    rl = test["review_load"]
    L += ["", "## Review load and auto-acceptance (test set)", "",
          f"- Scored facts: {rl['scored_facts']}; auto-accepted (confidence ≥ {test['threshold']}): {rl['auto_accepted']}; below threshold: {rl['needs_review']}",
          f"- **Officer review load: {rl['pct_below_threshold']} % of facts** go to the review queue",
          f"- **Precision of auto-accepted facts: {rl['precision_auto_accepted']}**; precision of facts sent to review: {rl['precision_needs_review']}",
          "", "| Field | Auto-accepted | Auto precision | Needs review | Review precision |", "|---|---|---|---|---|"]
    for k, v in rl["by_field"].items():
        L.append(f"| {k} | {v['auto']} | {v['auto_precision']} | {v['review']} | {v['review_precision']} |")
    if robust and baseline:
        b_test, b_rob = baseline["test"], baseline["robustness"]
        L += ["", "## P5 → P5b hardening: before / after (test set, 2024–2026)", "",
              "P5 anchored names and places on capitalisation and sections on punctuation; P5b anchors on cue words, structure and "
              "terminator words, tolerates missing punctuation in section references, and lowers confidence on degraded evidence "
              "(no capitalisation, typo'd cue word, cue-only name without relation/village/age, fragment or repeated-letter tokens). "
              "P6 then removed the near-duplicate-spelling penalties from extraction (identity is resolved in src/resolve, not penalised "
              "at extraction) and fixed two misapplied penalties (officer names never carry attributes; 'madhyavarthulu' is a legitimate "
              "cue, not a typo of 'mediators'). Tuned only on corrupted copies of the 2021–2023 dev set with a different typo seed; the "
              "test set is run once per task, after tuning — the P6 re-run is a re-measurement, not a re-tune.", "",
              "| Field | Clean P5 → P5b | lowercase P5 → P5b | no punctuation P5 → P5b | 3 % typos P5 → P5b |", "|---|---|---|---|---|"]
        for fld in FIELDS:
            cells = [f"{b_test['overall'][fld]['f1']:.3f} → {test['overall'][fld]['f1']:.3f}"]
            for k in ("lowercase", "no_punctuation", "typos_3pct"):
                cells.append(f"{b_rob[k]['overall'][fld]['f1']:.3f} → {robust[k]['overall'][fld]['f1']:.3f}")
            L.append(f"| {fld} F1 | " + " | ".join(cells) + " |")
        L += ["", "| Corruption | auto-accept precision P5 → P5b | review load (% facts below threshold) P5 → P5b |", "|---|---|---|",
              f"| clean | {b_test['review_load']['precision_auto_accepted']} → {rl['precision_auto_accepted']} | {b_test['review_load']['pct_below_threshold']} → {rl['pct_below_threshold']} |"]
        for k in ("lowercase", "no_punctuation", "typos_3pct"):
            L.append(f"| {k} | {b_rob[k]['review_load']['precision_auto_accepted']} → {robust[k]['review_load']['precision_auto_accepted']} | "
                     f"{b_rob[k]['review_load']['pct_below_threshold']} → {robust[k]['review_load']['pct_below_threshold']} |")
        L += ["", "Reading the table: the hardening goal was auto-accept precision ≥ 0.98 under every corruption, with the cost paid as a "
              "larger, honestly reported review queue rather than as silently wrong facts. The review load on clean text rose too, "
              "because the penalties cannot tell a legitimate spelling variant from a typo without officer feedback — that calibration "
              "is pilot work."]
    if robust:
        L += ["", "## Robustness probe (test set, synthetic perturbations)", "",
              "The synthetic records are generated from a finite set of station templates, so clean-text scores measure template coverage more than real-world robustness. "
              "The same documents were re-run after three deliberate corruptions. These numbers are the honest ceiling-breakers.", "",
              "| Field | Clean F1 | lowercase | no punctuation | 3 % typos |", "|---|---|---|---|---|"]
        for fld in FIELDS:
            L.append(f"| {fld} | {test['overall'][fld]['f1']:.3f} | " + " | ".join(f"{robust[k]['overall'][fld]['f1']:.3f}" for k in ("lowercase", "no_punctuation", "typos_3pct")) + " |")
        L += ["", "| Perturbation | % facts below threshold | precision of auto-accepted |", "|---|---|---|",
              f"| clean | {rl['pct_below_threshold']} | {rl['precision_auto_accepted']} |"]
        for k in ("lowercase", "no_punctuation", "typos_3pct"):
            r = robust[k]["review_load"]
            L.append(f"| {k} | {r['pct_below_threshold']} | {r['precision_auto_accepted']} |")
    return "\n".join(L) + "\n"


def render_seizures(after: dict, before: dict | None) -> str:
    """P5c section: case-level seizure items and quantities per offence type, before / after the narrative decoy rule."""
    L = ["", "## Seizures by offence type — P5c narrative decoy rule, before → after", "",
         "Narrative decoy FIRs say that the decoy bought liquor with marked notes but never how much; the P5 seizure rule is "
         "quantity-anchored, so those cases had no seizure fact at all. P5c records such seizures with quantity *not stated* "
         "(never a guessed number), corroborated by the diaries' \"sample of X sold to the decoy\". Rules written on the 2021–2023 "
         "decoy documents only; the 2024–2026 test set below was run once, after the rules were frozen. `seizure items` is "
         "case-level (seized item classes vs ground truth) — the only way to score a seizure whose quantity is not written; "
         "`quantities` is the document-level quantity metric (unchanged by P5c: the quantities are simply not in these documents).", ""]
    def row(name, a, b):
        def f(x, k, m):
            return f"{x[k][m]:.3f}" if x else "—"
        return (f"| {name} | {(b or a)['cases']} | {b['cases_with_seizure_fact'] if b else '—'} → {a['cases_with_seizure_fact']} | "
                f"{f(b, 'seizure_items', 'precision')} → {a['seizure_items']['precision']:.3f} | {f(b, 'seizure_items', 'recall')} → {a['seizure_items']['recall']:.3f} | "
                f"{f(b, 'seizure_quantities', 'f1')} → {a['seizure_quantities']['f1']:.3f} | {(b or {}).get('auto_item_precision', '—')} → {a['auto_item_precision']} |")
    for split in ("test", "dev"):
        L += [f"### {'Test 2024–2026' if split == 'test' else 'Dev 2021–2023'}", "",
              "| Offence type | cases | cases with a seizure fact | item precision | item recall | quantity F1 | auto-accepted item precision |",
              "|---|---|---|---|---|---|---|"]
        for k, a in after[split]["by_offence_type"].items():
            b = (before or {}).get(split, {}).get("by_offence_type", {}).get(k)
            L.append(row(k, a, b))
        L.append("")
    L += ["### Test set under corruption (decoy / all cases, item recall and auto-accepted item precision)", "",
          "| Corruption | decoy item recall | decoy auto precision | all-case item recall | all-case auto precision |", "|---|---|---|---|---|"]
    for k, r in after["test_robustness"].items():
        a, al = r["by_offence_type"]["decoy"], r["by_offence_type"]["ALL"]
        b = (before or {}).get("test_robustness", {}).get(k, {}).get("by_offence_type", {})
        bd, ba = b.get("decoy"), b.get("ALL")
        L.append(f"| {k} | {bd['seizure_items']['recall'] if bd else '—'} → {a['seizure_items']['recall']} | {bd['auto_item_precision'] if bd else '—'} → {a['auto_item_precision']} | "
                 f"{ba['seizure_items']['recall'] if ba else '—'} → {al['seizure_items']['recall']} | {ba['auto_item_precision'] if ba else '—'} → {al['auto_item_precision']} |")
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    dev = evaluate_split(DEV_YEARS)
    test = evaluate_split(TEST_YEARS)
    robust = {k: evaluate_split(TEST_YEARS, perturb=k) for k in PERTURBATIONS}
    seiz = {"dev": seizure_breakdown(DEV_YEARS), "test": seizure_breakdown(TEST_YEARS),
            "test_robustness": {k: seizure_breakdown(TEST_YEARS, perturb=k) for k in PERTURBATIONS}}
    rep = ROOT / "reports"
    rep.mkdir(exist_ok=True)
    base_path = rep / "extraction_eval_p5_baseline.json"
    baseline = json.loads(base_path.read_text(encoding="utf-8")) if base_path.exists() else None
    p5c_before_path = rep / "extraction_eval_p5c_before.json"
    p5c_before = json.loads(p5c_before_path.read_text(encoding="utf-8")) if p5c_before_path.exists() else None
    (rep / "extraction_eval.json").write_text(json.dumps({"dev": dev, "test": test, "robustness": robust, "seizures_p5c": seiz}, indent=1), encoding="utf-8")
    md = render_markdown(dev, test, robust, baseline) + render_seizures(seiz, p5c_before)
    (rep / "extraction_eval.md").write_text(md, encoding="utf-8")
    print(md)
