"""P7 pipeline: evaluation → reports/legal_eval.{md,json}; sample cards → reports/sample_legal.md.

    python3 -m src.legal.run                 # everything
    python3 -m src.legal.run --case GNV_2021_004   # print one case's cards + flags (JSON)
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.extract.store import connect  # noqa: E402
from src.legal.consistency import check_case  # noqa: E402
from src.legal.evaluate import evaluate, render_markdown  # noqa: E402
from src.legal.facts import facts_to_json  # noqa: E402
from src.legal.suggest import LegalEngine, suggest_for_case  # noqa: E402

SAMPLE_CASES = ["GNV_2021_004", "PDP_2025_002"]


def render_card(c: dict) -> list[str]:
    L = [f"#### {c['citation']} — {c['title']}", "",
         f"*{c['tier']} · {c['role']} · confidence {c['confidence']:.2f}"
         + (f" · retrieval rank {c['retrieval_rank']}" if c.get("retrieval_rank") else "") + "*", "",
         f"**Why:** {c['reason_en']}", "", f"**ఎందుకు:** {c['reason_te']}", ""]
    if c.get("requires"):
        L += [f"**Needs before it can be charged:** {c['requires']}", ""]
    if c.get("quantity_band"):
        q = c["quantity_band"]
        L += [f"**Quantity band:** {q['grams']:.0f} g → *{q['band']}* (small < {q['small_quantity_grams']} g, commercial > {q['commercial_quantity_grams']} g; "
              f"[S.O. 1055(E)]({q['notification_url']}), index `{q['notification_index_id']}`)", ""]
    L.append("**Triggering facts (evidence):**")
    L.append("")
    for t in c["triggering_facts"]:
        ev = t["evidence"] or {}
        where = f"`{ev.get('doc_id')}` chars {ev.get('start')}–{ev.get('end')}: “{(ev.get('text') or '').strip()[:90]}”" if ev else "ground truth"
        L.append(f"* `{t['fact_id']}` {t['field']} — {t['summary']} (conf {t['confidence']:.2f}, {t['status']}) — {where}")
    L += ["", "**Statute passage (verified text):**", "", "> " + c["statute_passage"].replace("\n", " ")[:900], "",
          f"Source: [{c['source_type']}]({c['source_url']}) · fetched {c['fetched']} · sha256 `{c['sha256_text'][:16]}…` · index `{c['index_id']}`", ""]
    return L


def render_sample(case_id: str, cf, res: dict, chk: dict) -> list[str]:
    L = [f"## {case_id}", "",
         f"Era: **{res['era']}** (offence date {res['offence_date']}); substances: {', '.join(res['substances'])}; activities (derived from stored facts): "
         f"{', '.join(res['activities'])}; vehicle: {res['vehicle']}; accused on record: {res['n_accused']}; accused seen in other cases: {res['prior_cases']}.", "",
         "Sections cited in the documents: " + (", ".join(f"{c['act']} s.{c['section']}" for c in cf.cited) or "none"), ""]
    for tier in ("core", "conditional", "procedural"):
        cards = [c for c in res["suggestions"] if c["tier"] == tier]
        if not cards:
            continue
        L += [f"### {tier.title()} suggestions", ""]
        for c in cards:
            L += render_card(c)
    for n in res.get("notes", []):
        L += [f"> **Note:** {n['text']}", "", f"> {n['text_te']}", ""]
    L += ["### Consistency flags (for officer/prosecutor review)", ""]
    if not chk["flags"]:
        L.append("* none")
    for f in chk["flags"]:
        L.append(f"* `{f['type']}` — {f['text_en']}")
        L.append(f"  * {f['text_te']}")
    L.append("")
    return L


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", help="print suggestions + flags for one case as JSON")
    args = ap.parse_args(argv)
    con = connect()
    engine = LegalEngine()
    if args.case:
        cf, res = suggest_for_case(con, args.case, engine)
        chk = check_case(cf, res, engine.index)
        print(json.dumps({"facts": facts_to_json(cf), "suggestions": res, "consistency": chk}, ensure_ascii=False, indent=1))
        return
    rep = ROOT / "reports"
    rep.mkdir(exist_ok=True)
    ev = evaluate(con, engine)
    # P9a: store every case's suggestions and flags (read by src/service.py, the API, the UI and the audit backfill)
    from src.legal.store import save_case_legal
    for (cid,) in con.execute("SELECT case_id FROM cases ORDER BY case_id").fetchall():
        cf, res = suggest_for_case(con, cid, engine)
        save_case_legal(con, cid, res, check_case(cf, res, engine.index), facts_to_json(cf))
    con.commit()
    (rep / "legal_eval.json").write_text(json.dumps(ev, ensure_ascii=False, indent=1), encoding="utf-8")
    md = render_markdown(ev, engine)
    (rep / "legal_eval.md").write_text(md, encoding="utf-8")
    print(md)
    L = ["# P7 — sample legal suggestion cards", "",
         "Two cases: GNV_2021_004 (NDPL transport, IPC/CrPC era) and PDP_2025_002 (ganja with a vehicle, BNS/BNSS era). "
         "Every card cites a verified index entry; the sections cited in the documents are synthetic placeholders (see legal_eval.md).", ""]
    for cid in SAMPLE_CASES:
        cf, res = suggest_for_case(con, cid, engine)
        chk = check_case(cf, res, engine.index)
        L += render_sample(cid, cf, res, chk)
    (rep / "sample_legal.md").write_text("\n".join(L), encoding="utf-8")
    print("wrote reports/legal_eval.md, reports/legal_eval.json, reports/sample_legal.md")


if __name__ == "__main__":
    main()
