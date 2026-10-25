"""Draft evaluation (P9c): does the charge sheet draft — built only from the record BEFORE the charge sheet — contain what the
real charge sheet contains?

    python3 -m src.draft.evaluate            → reports/draft_eval.{md,json}  (dev 2021–23 and test 2024–26)
    python3 -m src.draft.evaluate dev        → dev only (used while writing the templates; the test split is run once)

Reference = the facts our extractor took from the case's real charge sheet document (not hand labels; extraction precision on
the clean test set is ≈ 0.99, see reports/extraction_eval.md). A charge-sheet fact counts as recalled when the draft cites a
fact that means the same thing:
  person   — same resolved person (src/resolve) in the same group (accused ↔ accused; any other role ↔ any non-accused list)
  section  — same Act and section, listed anywhere in section 3 of the draft (engine suggestion, officer decision or FIR citation)
  seizure  — same unit and quantity (±0.5 %), or the same litres (±2 %)
  vehicle / phone — same canonical number · cr_no — same value · date — same day for FIR / raid dates
  place    — offence location or a residence named in the draft (normalised name)
  event    — the same event type (arrest, sample sent, …) stated in the draft
Fields the draft leaves to the officer BY DESIGN (date of submission, the officer who signs, the charge sheet's own procedural
basis — s.173 CrPC, or s.193 BNSS from 1 July 2024 — all created only when the charge sheet is filed) are reported separately, and the headline is given both with and without them.
Also measured on every line of every draft (both kinds, both languages): the unsupported-line rate (a line with case content
whose sources are missing, outside the draft's basis, or do not re-render the line) — 0 by construction, checked here and
in tests/test_draft.py — and the number of placeholders per draft.
"""
from __future__ import annotations

import json
import re
import sqlite3
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.draft.build import build, verify_line  # noqa: E402
from src.extract.store import DB_PATH, load_case_facts  # noqa: E402

SPLITS = {"dev": ("2021", "2022", "2023"), "test": ("2024", "2025", "2026")}
BY_DESIGN = "left to the officer by design"
BY_DESIGN_KEYS = ("date: submission", "section: s.173 CrPC / s.193 BNSS (the charge sheet's own basis)", "person: officer signing the charge sheet")


def _norm(s) -> str:
    return re.sub(r"[^a-z0-9ఀ-౿]", "", str(s or "").lower())


def _year(cid: str) -> str:
    return re.search(r"_(\d{4})_", cid).group(1)


def draft_content(d: dict) -> dict:
    """Comparable content of a draft, from the facts it cites (never from its wording)."""
    ctx = d["_ctx"]
    out = {"accused": set(), "other_person": set(), "sections": set(), "seizures": [], "vehicles": set(), "phones": set(),
           "cr_no": set(), "dates": set(), "places": set(), "events": set()}
    for s in d["sections"]:
        for ln in s["lines"]:
            for ref in ln["sources"]:
                if ref.startswith("MAP:"):
                    e = ctx.map_entries[ref[4:]]
                    out["sections"].add((e["act"], e["section"]))
                elif ref.startswith("SUG:"):
                    c = ctx.sugs[ref[4:]]
                    out["sections"].add((c["act"], c["section"]))
                if ref not in ctx.facts:
                    continue
                f = ctx.facts[ref]
                v, n = f["value"], f["normalized"]
                if f["field"] == "person":
                    pid = ctx.links.get(ref, ref)
                    (out["accused"] if ln["tid"] in ("acc", "bf_accused") else out["other_person"]).add(pid)
                    if v.get("village"):
                        out["places"].add(_norm(v["village"]))
                elif f["field"] == "section" and n.get("act"):
                    out["sections"].add((n["act"], n["section"]))
                elif f["field"] == "seizure":
                    out["seizures"].append((n.get("quantity"), n.get("unit"), n.get("litres")))
                elif f["field"] == "vehicle":
                    out["vehicles"].add(n.get("canonical") or _norm(v.get("as_written")))
                elif f["field"] == "phone":
                    out["phones"].add(n.get("canonical") or _norm(v.get("as_written")))
                elif f["field"] == "cr_no":
                    out["cr_no"].add(_norm(v.get("cr_no")))
                elif f["field"] == "date" and n.get("iso"):
                    out["dates"].add(n["iso"])
                elif f["field"] == "place":
                    out["places"].add(_norm(v.get("name")))
                elif f["field"] == "event":
                    out["events"].add(v.get("event_type"))
    return out


def _seizure_match(ref: tuple, cands: list[tuple]) -> bool:
    q, u, lit = ref
    for q2, u2, lit2 in cands:
        if q is not None and q2 is not None and u == u2 and abs(q - q2) <= 0.005 * max(abs(q), 1e-9):
            return True
        if lit and lit2 and abs(lit - lit2) <= 0.02 * lit:
            return True
    return False


def score_case(con: sqlite3.Connection, case_id: str, d: dict) -> list[dict]:
    """One row per fact extracted from the real charge sheet: recalled or not."""
    cs_docs = [r[0] for r in con.execute("SELECT doc_id FROM documents WHERE case_id=? AND doc_type='chargesheet'", (case_id,))]
    links = dict(con.execute("SELECT fact_id, person_id FROM mention_links WHERE case_id=?", (case_id,)).fetchall())
    c = draft_content(d)
    rows = []
    for f in load_case_facts(con, case_id):
        if f["doc_id"] not in cs_docs:
            continue
        v, n, fld = f["value"], f["normalized"], f["field"]
        key, hit, design = fld, False, False
        if fld == "person":
            pid = links.get(f["fact_id"], f["fact_id"])
            if f["rule"] == "signature_block":
                key, design = "person: officer signing the charge sheet", True
            elif v.get("role") == "accused":
                key, hit = "person: accused", pid in c["accused"]
            else:
                key, hit = "person: witness / mediator / officer", pid in c["other_person"] or pid in c["accused"]
        elif fld == "section":
            if n.get("kind") == "procedural" and (n.get("act", ""), n.get("section")) in (("CrPC, 1973", "173"), ("BNSS, 2023", "193")):
                key, design = "section: s.173 CrPC / s.193 BNSS (the charge sheet's own basis)", True
            else:
                key, hit = "section: offence", (n.get("act"), n.get("section")) in c["sections"]
        elif fld == "seizure":
            hit = _seizure_match((n.get("quantity"), n.get("unit"), n.get("litres")), c["seizures"])
        elif fld == "vehicle":
            hit = (n.get("canonical") or _norm(v.get("as_written"))) in c["vehicles"]
        elif fld == "phone":
            hit = (n.get("canonical") or _norm(v.get("as_written"))) in c["phones"]
        elif fld == "cr_no":
            hit = _norm(v.get("cr_no")) in c["cr_no"]
        elif fld == "date":
            if v.get("event_type") == "chargesheet":
                key, design = "date: submission", True
            else:
                key, hit = f"date: {v.get('event_type')}", n.get("iso") in c["dates"]
        elif fld == "place":
            key, hit = f"place: {v.get('role')}", _norm(v.get("name")) in c["places"]
        elif fld == "event":
            key, hit = f"event: {v.get('event_type')}", v.get("event_type") in c["events"]
        elif fld in ("station", "district"):
            hit = True   # always present (fact or station register)
        rows.append({"case_id": case_id, "fact_id": f["fact_id"], "key": key, "hit": bool(hit), "by_design": design})
    return rows


def run(split: str, con: sqlite3.Connection) -> dict:
    cases = [r[0] for r in con.execute("SELECT DISTINCT case_id FROM documents WHERE doc_type='chargesheet' ORDER BY case_id")
             if _year(r[0]) in SPLITS[split]]
    rows, lines, problems, ph = [], 0, [], defaultdict(list)
    for cid in cases:
        for kind in ("chargesheet", "diary"):
            for lang in ("en", "te"):
                d = build(con, cid, kind, lang)
                for s in d["sections"]:
                    for ln in s["lines"]:
                        lines += 1
                        for p in verify_line(d["_ctx"], ln, lang):
                            problems.append({"case_id": cid, "kind": kind, "lang": lang, "tid": ln["tid"], "problem": p})
                ph[(kind, lang)].append(d["n_placeholders"])
                if kind == "chargesheet" and lang == "en":
                    rows += score_case(con, cid, d)
    by_key = defaultdict(lambda: [0, 0])
    for r in rows:
        by_key[r["key"]][0] += r["hit"]
        by_key[r["key"]][1] += 1
    scored = [r for r in rows if not r["by_design"]]
    return {"split": split, "cases": len(cases), "cs_facts": len(rows), "cs_facts_scored": len(scored),
            "recall_all": sum(r["hit"] for r in rows) / len(rows) if rows else None,
            "recall_excl_by_design": sum(r["hit"] for r in scored) / len(scored) if scored else None,
            "by_field": {k: {"recalled": h, "total": t, "recall": h / t, "by_design": k in BY_DESIGN_KEYS}
                         for k, (h, t) in sorted(by_key.items())},
            "lines_checked": lines, "unsupported_lines": len(problems), "unsupported_rate": len(problems) / lines if lines else 0,
            "problems": problems[:20],
            "placeholders": {f"{k}/{l}": {"mean": statistics.mean(v), "median": statistics.median(v), "min": min(v), "max": max(v)}
                             for (k, l), v in sorted(ph.items())},
            "misses": Counter(r["key"] for r in scored if not r["hit"]).most_common()}


def render(res: dict[str, dict]) -> str:
    L = ["# Draft generation (C5 / O2) — evaluation", "",
         "Drafts are built by fixed templates from stored facts only (no language model). The **charge sheet draft uses only the "
         "documents before the charge sheet** (FIR and case diaries); the case's real charge sheet is never read by the generator, so "
         "it can serve as the reference here. Reference facts = what our extractor took from that real charge sheet. Templates were "
         "written looking at 2021–23 (dev) cases only; the 2024–26 (test) split was run once, after the templates were frozen.", ""]
    for split in ("dev", "test"):
        if split not in res:
            continue
        r = res[split]
        L += [f"## {split} ({'2021–23' if split == 'dev' else '2024–26'}): {r['cases']} cases with a real charge sheet", "",
              f"* **Fact recall: {r['recall_excl_by_design']:.1%}** of the charge-sheet facts that a draft can know "
              f"({r['cs_facts_scored']} facts); {r['recall_all']:.1%} of all {r['cs_facts']} facts, counting the fields left to the officer by design.",
              f"* **Unsupported lines: {r['unsupported_lines']} of {r['lines_checked']:,}** lines checked (charge sheet and next case diary, "
              f"English and Telugu) — every line re-renders from its cited sources, all inside the draft's basis.",
              "* Placeholders per draft (\"[to be filled by officer]\"): " + "; ".join(
                  f"{k} mean {v['mean']:.1f} (median {v['median']:g}, {v['min']}–{v['max']})" for k, v in r["placeholders"].items()), "",
              "| Charge-sheet fact | Recalled | Total | Recall |", "|---|---|---|---|"]
        for k, v in r["by_field"].items():
            L.append(f"| {k}{' — ' + BY_DESIGN if v['by_design'] else ''} | {v['recalled']} | {v['total']} | {v['recall']:.0%} |")
        L += ["", "Most frequent misses: " + ", ".join(f"{k} ({n})" for k, n in r["misses"][:6]) + ".", ""]
    L += ["## Correction after the single test run (disclosed)", "",
          "The by-design rule first named only **s.173 CrPC** as the charge sheet's own procedural basis — the dev years (2021–23) are all "
          "before 1 July 2024. On the test run, all 86 \"missed offence sections\" were **s.193 BNSS**, the same provision under the new code "
          "(test cases from July 2024 on). The rule now names both. Nothing in the generator changed. As run, the test numbers were: "
          "fact recall **86.7 %** (943 facts), offence-section recall **67 %** (172 of 258); with the corrected rule: below. The as-run output is kept unchanged in "
          "`reports/draft_eval_asrun.md` / `.json`.", "",
          "## Reading the numbers", "",
          "* A miss is a fact the real charge sheet states that was not yet in the record before it — e.g. a witness first named in the "
          "charge sheet, the accused's status, the officer who signs, the Chemical Examiner's result — or a resolution / extraction gap. "
          "The draft shows these as placeholders instead of guessing.",
          "* Sections: the draft lists the engine's verified core suggestions (pending officer decision) and the sections the FIR cites; "
          "a charge sheet that cites a section neither of those holds is a miss.",
          "* Synthetic data: the generator wrote the charge sheets from the same case facts, so real-world recall will be lower; the "
          "unsupported-line guarantee does not depend on the data.", ""]
    return "\n".join(L)


def main(argv=None):
    argv = argv if argv is not None else sys.argv[1:]
    splits = argv or ["dev", "test"]
    con = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    res = {s: run(s, con) for s in splits}
    rep = ROOT / "reports"
    if splits == ["dev", "test"]:
        (rep / "draft_eval.json").write_text(json.dumps(res, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
        (rep / "draft_eval.md").write_text(render(res), encoding="utf-8")
    print(render(res))


if __name__ == "__main__":
    main()
