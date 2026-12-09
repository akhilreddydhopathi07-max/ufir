"""P13 evaluation on the register store: before / after, 2025 (dev) and 2026 (test). Counts and aggregates only.

    python3 -m src.register.evaluate --db <register store> --xlsx <TESTDATA.xlsx> [--before-db <P12 as-is store>] --json reports/testdata/p13_metrics/eval.json

The 2026 figures are produced by ONE run of this script after every parameter was fixed (hotspot half-life chosen on 2025 only;
consistency thresholds and offence weights fixed in advance). Nothing is re-tuned after it.
"""
from __future__ import annotations

import argparse
import json
import random
import re
import sqlite3
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))


def core_vs_charged(con, cited: dict, split_of: dict) -> dict:
    """Core charging suggestions (tier core, role prohibition / penalty) against what officers charged, section level."""
    from src.legal.index import split_section
    core = defaultdict(set)
    for cid, act, sec, tier, role in con.execute("SELECT case_id, act, section, tier, role FROM legal_suggestions"):
        if tier == "core" and role in ("prohibition", "penalty"):
            core[cid].add((act, split_section(sec)[0]))
    out = {}
    for sp in ("dev", "test"):
        tp = fp = fn = eq = n = with_core = 0
        for cid, s in split_of.items():
            if s != sp:
                continue
            a, b = core.get(cid, set()), cited.get(cid, set())
            n += 1; tp += len(a & b); fp += len(a - b); fn += len(b - a); eq += bool(b) and a == b; with_core += bool(a)
        out[sp] = {"cases": n, "cases_with_core_suggestion_pct": round(100 * with_core / n, 1), "precision": round(tp / max(1, tp + fp), 3),
                   "recall": round(tp / max(1, tp + fn), 3), "cases_equal_pct": round(100 * eq / n, 1)}
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", required=True); ap.add_argument("--xlsx", required=True); ap.add_argument("--before-db"); ap.add_argument("--json")
    a = ap.parse_args(argv)
    t0 = time.perf_counter()
    import src.service as S
    from src.chat import assistant as A
    from src.audit.log import verify_chain
    from src.hotspots import ranking_eval
    from src.register import mask as M
    from src.register.consistency import practice_predicts
    from src.register.sections import parse
    from src.testdata.p12_run import reference_sections
    from src.testdata.register import _s, read_rows
    con = sqlite3.connect(a.db)
    rows, meta = read_rows(Path(a.xlsx))
    split_of = {r.case_id: r.split for r in rows}
    R = {"store": {"cases": len(rows), "mb": round(Path(a.db).stat().st_size / 1e6, 1),
                   "build_timings_s": json.loads(dict(con.execute("SELECT key, value FROM store_meta")).get("build_timings", "{}"))}}

    # ---- A. import completeness against the workbook, per split
    stored_acc = Counter(cid for (cid,) in con.execute("SELECT case_id FROM facts WHERE field='person'"))
    stored_l = dict(con.execute("SELECT case_id, ROUND(SUM(json_extract(normalized_json,'$.litres')),3) FROM facts WHERE field='seizure' GROUP BY case_id"))
    cases = {r[0]: r[1:] for r in con.execute("SELECT case_id, station, district, cr_no, fir_date FROM cases")}
    seen_dev = {" ".join(_s(r.raw["section"]).split()) for r in rows if r.split == "dev"}
    cited = {}
    imp = {}
    for sp in ("dev", "test"):
        c = Counter(); tp = fp = fn = 0
        for r in rows:
            if r.split != sp:
                continue
            c["cases"] += 1
            st, di, cr, fd = cases[r.case_id]
            c["station_ok"] += st.lower() == r.station.lower(); c["district_ok"] += di == r.district; c["cr_no_ok"] += cr == r.cr_no; c["date_ok"] += fd == r.date.isoformat()
            n_raw = len(re.findall(r"A-\d+\s*-", _s(r.raw["arrested"]) + _s(r.raw["to_arrest"])))
            c["accused_in_register"] += n_raw; c["accused_stored"] += stored_acc.get(r.case_id, 0); c["accused_count_ok"] += n_raw == stored_acc.get(r.case_id, 0)
            c["litres_ok"] += abs((stored_l.get(r.case_id) or 0) - r.litres) <= 0.01
            cell = " ".join(_s(r.raw["section"]).split())
            P = parse(cell)
            cited[r.case_id] = {(x.act, x.base) for x in P.citations if x.act}
            ref, _ = reference_sections(cell)
            got = {(x.act if not x.act.startswith("A.P. Intox") else "OTHER_ACT", re.match(r"\d+", x.base).group(0)) for x in P.citations if x.act}
            tp += len(ref & got); fp += len(got - ref); fn += len(ref - got)
            c["cells_with_unparsed_token"] += bool(P.unparsed); c["cells_with_nothing_parsed"] += not P.charges and not P.rules
            c["cells_with_ambiguous_clause_resolved_by_partner"] += any(x.ambiguous for x in P.citations)
            if sp == "test" and cell not in seen_dev:
                c["cells_with_spelling_not_seen_in_2025"] += 1; c["of_those_fully_parsed"] += not P.unparsed and bool(P.charges or P.rules)
        n = c["cases"]
        imp[sp] = {"cases": n, **{k.replace("_ok", "_pct"): round(100 * c[k] / n, 1) for k in ("station_ok", "district_ok", "cr_no_ok", "date_ok", "accused_count_ok", "litres_ok")},
                   "accused_in_register": c["accused_in_register"], "accused_stored": c["accused_stored"],
                   "sections_vs_p12_reference_number_level": {"precision": round(tp / max(1, tp + fp), 3), "recall": round(tp / max(1, tp + fn), 3)},
                   **{k: c[k] for k in c if k.startswith("cells_") or k.startswith("of_those")}}
    imp["test"]["distinct_strings_2026_not_seen_in_2025"] = len({" ".join(_s(r.raw["section"]).split()) for r in rows if r.split == "test"} - seen_dev)
    R["import"] = imp

    # ---- B. summaries
    import src.summarise.summarise as SM
    summ = {}
    for sp in ("dev", "test"):
        n = bad = ns = nf = 0
        for cid, s in split_of.items():
            if s != sp:
                continue
            sents, _, _ = SM.build_summary(cid, con, "en")
            n += 1; ns += len(sents); nf += sum(1 for x in sents if not x.fact_ids)
            bad += any(k in x.text for x in sents for k in ("not on record", "not parsed", "not stated", "?"))
        summ[sp] = {"cases": n, "summaries_saying_date_or_sections_missing": bad, "sentences": ns, "sentences_without_a_fact": nf}
    R["summaries"] = summ

    # ---- C. legal: core charging suggestions vs what officers charged (section level, after normalisation)
    R["legal_core_vs_charged_after"] = core_vs_charged(con, cited, split_of)
    R["legal_suggestions_after"] = {"total": con.execute("SELECT COUNT(*) FROM legal_suggestions").fetchone()[0],
                                    "by_tier": dict(con.execute("SELECT tier, COUNT(*) FROM legal_suggestions GROUP BY tier")),
                                    "by_role": dict(con.execute("SELECT role, COUNT(*) FROM legal_suggestions GROUP BY role"))}
    if a.before_db and Path(a.before_db).exists():
        b = sqlite3.connect(a.before_db)
        R["legal_core_vs_charged_before"] = core_vs_charged(b, cited, split_of)
        top = b.execute("SELECT tier, role, citation, COUNT(*) FROM legal_suggestions GROUP BY 1,2,3 ORDER BY 4 DESC LIMIT 14").fetchall()
        R["legal_suggestions_before"] = {"total": b.execute("SELECT COUNT(*) FROM legal_suggestions").fetchone()[0],
                                         "by_tier": dict(b.execute("SELECT tier, COUNT(*) FROM legal_suggestions GROUP BY tier")),
                                         "by_role": dict(b.execute("SELECT role, COUNT(*) FROM legal_suggestions GROUP BY role")),
                                         "most_frequent": [{"tier": t, "role": r, "citation": c, "cases": n} for t, r, c, n in top]}
    R["charging_practice_2025_describes_2026"] = {"by_offence_type": practice_predicts(con), "by_offence_type_and_station": practice_predicts(con, True)}
    R["consistency"] = {"stations_differing": con.execute("SELECT COUNT(*) FROM station_practice WHERE differs=1").fetchone()[0],
                        "station_rows_compared": con.execute("SELECT COUNT(*) FROM station_practice").fetchone()[0],
                        "cases_flagged": {sp: sum(1 for (cid,) in con.execute("SELECT case_id FROM consistency_flags") if split_of[cid] == sp) for sp in ("dev", "test")}}

    # ---- D. hotspots: 2025 clusters ranked, scored on where 2026 cases fell (the single test run)
    R["hotspots_tune_2025"] = ranking_eval.evaluate(con, ("2025-01-01", "2025-06-30"), ("2025-07-01", "2025-12-31"), half_lives=(90, 180, 365))
    R["hotspots_test_2026"] = ranking_eval.evaluate(con, ("2025-01-01", "2025-12-31"), ("2026-01-01", "2026-12-31"))
    R["hotspots_store"] = {"clusters": con.execute("SELECT COUNT(*) FROM hotspot_clusters").fetchone()[0],
                           "wide_area": con.execute("SELECT COUNT(*) FROM hotspot_clusters WHERE wide_area=1").fetchone()[0]}

    # ---- E. roles, leaks, Ask u-FIR (the P12 question set, plus the register questions)
    S.configure(a.db)
    random.seed(20261209)
    all_ids = sorted(split_of)
    users = [u for u in S.DEMO_USERS]
    scope_ok = checks = leaks = 0
    p12 = Counter(); regq = Counter(); lat = []
    audit_before = con.execute("SELECT COUNT(*) FROM audit_log").fetchone()[0]
    for uid in users:
        u = S.demo_user(uid)
        own = [c for c in all_ids if u.sees(c)]; outside = [c for c in all_ids if not u.sees(c)]
        scope_ok += S.list_cases(u)["total"] == len(own) == S.overview(u)["total"]["cases"]
        for cid in random.sample(outside, min(40, len(outside))):
            checks += 1
            for fn in (S.get_case, S.get_facts, S.get_legal):
                r = fn(u, cid)
                leaks += not (r.get("restricted") and set(r) <= {"restricted", "district", "message", "message_te"})
        if u.role == "SI":
            other = next(c for c in S._jur() if c not in u.stations)
            checks += 1; leaks += not S.register_summary(u, "offence", station=other).get("restricted")
            blob = json.dumps(S.overview(u))
            leaks += any(c in blob for c in random.sample(outside, 200))
        name = S._jur()[u.station]["station"] if u.role == "SI" else (u.district or "Eluru")
        qs_p12 = ["repeat offenders in my jurisdiction", "my pending review items", f"sections suggested for {random.choice(own)}",
                  f"cases in {name} between 2025 and 2026", "cases against Test Accused-4", "network of Test Accused-4",
                  "how many litres were seized by station in 2025"] + ([f"sections suggested for {random.choice(outside)}"] if outside else [])
        qs_reg = ["how many cases in my jurisdiction in 2026", "cases by offence type in 2025", "how many litres were seized in 2025", "ID liquor seized in 2026 by month",
                  "top hotspots in my jurisdiction", "how is illicitly distilled liquor charged"]
        for bucket, qs in ((p12, qs_p12), (regq, qs_reg)):
            for q in qs:
                t = time.perf_counter()
                try:
                    ans = A.answer(u, q, "en", log=True)
                except AssertionError:
                    leaks += 1; continue
                lat.append(time.perf_counter() - t)
                bucket["asked"] += 1; bucket["recognised"] += ans["recognised"]; bucket["with_content"] += bool(ans["items"]); bucket["restricted_stub_only"] += bool(ans["restricted"]) and not ans["items"]
                leaks += any(not u.sees(c) for c in ans["sources"]["cases"])
    lat.sort()
    R["roles"] = {"users": len(users), "scope_sizes_correct": scope_ok, "out_of_scope_checks": checks, "leaks": leaks,
                  "ask_p12_question_set": dict(p12), "ask_register_questions": dict(regq),
                  "ask_median_s": round(lat[len(lat) // 2], 3), "ask_slowest_s": round(lat[-1], 3),
                  "audit_rows_added": con.execute("SELECT COUNT(*) FROM audit_log").fetchone()[0] - audit_before, "audit_chain": verify_chain(con)}

    # ---- F. masking: what is left in the store (documents, evidence, facts, audit log)
    left = Counter(); masked = Counter()
    wide_vehicle = re.compile(r"\b[A-Z]{2}[\s-]?\d{1,2}[\s-]?[A-Z]{1,3}[\s-]?\d{3,4}\b")
    for table, col in (("documents", "text"), ("evidence_spans", "text"), ("facts", "value_json"), ("audit_log", "after_json"), ("audit_log", "before_json")):
        for (t,) in con.execute(f"SELECT {col} FROM {table}"):
            if not t:
                continue
            left["ten_digit_numbers"] += len(re.findall(r"(?<![0-9a-fA-F.])\d{10}(?![0-9a-fA-F])", t))     # not inside a hash or a decimal; left["vehicle_number_patterns"] += len(wide_vehicle.findall(t))
            if table == "documents":
                masked["name"] += t.count(M.NAME); masked["phone"] += t.count(M.PHONE); masked["vehicle"] += t.count(M.VEHICLE)
                m = re.search(r"Place of Offence: (.*)\n", t)
                left["relation_markers_in_place_cells"] += bool(m and M.RELATION_RE.search(m.group(1)))
    raw_cue = sum(1 for r in rows if M.PERSON_CUE_RE.search(",".join(_s(r.raw["place"]).split(",")[:-2])) or M.RELATION_RE.search(_s(r.raw["place"])))
    R["masking"] = {"masks_in_documents": dict(masked), "left_in_store": dict(left), "place_cells_with_a_person_cue_in_the_workbook": raw_cue,
                    "import_stats": json.loads(dict(con.execute("SELECT key, value FROM store_meta"))["import_stats"])["masking"]}
    R["persons"] = json.loads(dict(con.execute("SELECT key, value FROM store_meta")).get("base_rate", "{}"))
    R["persons"]["in_2plus_cases"] = con.execute("SELECT COUNT(*) FROM resolved_persons WHERE n_cases >= 2").fetchone()[0]
    R["seconds"] = round(time.perf_counter() - t0, 1)
    print(json.dumps(R, indent=1, default=str))
    if a.json:
        Path(a.json).parent.mkdir(parents=True, exist_ok=True)
        Path(a.json).write_text(json.dumps(R, indent=1, default=str), encoding="utf-8")


if __name__ == "__main__":
    main()
