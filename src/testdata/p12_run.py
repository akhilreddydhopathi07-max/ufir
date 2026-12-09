"""P12 harness: run the prototype AS-IS on the Department's test register, one stage per call (each stage < 3 minutes).

    python3 -m src.testdata.p12_run ingest --xlsx "<path>/TESTDATA.xlsx"
    python3 -m src.testdata.p12_run <stage>          # see STAGES

Store: data/testdata/ufir_testdata.db (git-ignored by *.db). data/ufir.db is never opened. No module source is changed:
where a module hard-codes the synthetic store, the harness points that module at the test store for this process only.
Each stage writes reports/testdata/p12_metrics/<stage>.json - counts, timings and aggregates only, no personal details.
"""
from __future__ import annotations

import json
import resource
import sqlite3
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import os
PUBLISHED_DB = ROOT / "data" / "testdata" / "ufir_testdata.db"
# SQLite needs to delete its journal files; where the repository folder forbids deletes (the device VM mount) set
# UFIR_P12_WORKDB to a local working path and run the `publish` stage to copy the finished store into data/testdata/.
TEST_DB = Path(os.environ.get("UFIR_P12_WORKDB") or PUBLISHED_DB)
METRICS = ROOT / "reports" / "testdata" / "p12_metrics"


def guard():
    import src.extract.store as st
    assert TEST_DB.resolve() != Path(st.DB_PATH).resolve()
    st.DB_PATH = TEST_DB                      # late importers and `connect()` callers that read the attribute
    return st


def finish(stage: str, t0: float, out: dict):
    out = {"stage": stage, "seconds": round(time.perf_counter() - t0, 2),
           "peak_rss_mb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1), **out}
    METRICS.mkdir(parents=True, exist_ok=True)
    (METRICS / f"{stage}.json").write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")
    print(json.dumps(out, indent=1, default=str))


def stage_ingest(argv):
    """Register rows -> documents -> existing RuleExtractor on the free-text document -> reg_* facts from structured cells."""
    import argparse
    ap = argparse.ArgumentParser(); ap.add_argument("--xlsx"); a = ap.parse_args(argv)
    st = guard()
    from src.extract.rules import RuleExtractor
    from src.extract.schema import EvidenceSpan, Fact
    from src.testdata.register import build_documents, read_rows, xlsx_path
    t0 = time.perf_counter()
    rows, meta = read_rows(xlsx_path(a.xlsx))
    TEST_DB.parent.mkdir(parents=True, exist_ok=True)
    con = st.connect(TEST_DB)
    con.execute("CREATE TABLE IF NOT EXISTS register_cases (case_id TEXT PRIMARY KEY, s_no INTEGER, station TEXT, district TEXT, cr_no TEXT, "
                "date TEXT, split TEXT, nature TEXT, litres REAL, kgs REAL, count REAL, vehicles INTEGER, lat REAL, lon REAL, "
                "n_arrested INTEGER, n_to_arrest INTEGER, items_json TEXT)")
    ex = RuleExtractor(threshold=0.8)
    by_field, by_status, lang, errors = Counter(), Counter(), Counter(), Counter()
    for r in rows:
        text_doc, cells_doc, spans = build_documents(r)
        lang[text_doc.language] += 1
        try:
            ce = ex.extract_case(r.case_id, [text_doc])
        except Exception as e:                                   # a crash is a finding, not a reason to stop
            errors[type(e).__name__] += 1
            from src.extract.schema import CaseExtraction
            ce = CaseExtraction(case_id=r.case_id)
        for f in ce.facts:
            by_field[f.field] += 1; by_status[f.status] += 1
        n = 0

        def reg(field, value, col, normalized=None):
            nonlocal n
            n += 1
            doc_id, s, e = spans[col]
            doc = text_doc if doc_id == text_doc.doc_id else cells_doc
            ce.facts.append(Fact(fact_id=f"{r.case_id}:R{n:02d}", case_id=r.case_id, field=field, value=value, normalized=normalized or {},
                                 confidence=1.0, status="auto_accepted", rule=f"register:{col}", validator_ok=True,
                                 evidence=EvidenceSpan(doc_id=doc_id, start=s, end=e, text=doc.text[s:e])))
        reg("reg_station", {"name": r.station}, "station_district")
        reg("reg_district", {"name": r.district}, "station_district")
        reg("reg_cr_no", {"cr_no": r.cr_no}, "crime_no_date")
        reg("reg_date", {"raw": r.date.strftime("%d-%m-%Y"), "event_type": "fir"}, "crime_no_date", {"iso": r.date.isoformat()})
        reg("reg_offence_type", {"nature": r.nature}, "nature")
        for it in r.items:
            reg("reg_seizure", it, "itemised")
        reg("reg_volume", {"litres": r.litres, "kgs": r.kgs, "count": r.count}, "litres")
        reg("reg_vehicles", {"n": r.vehicles}, "vehicles")
        reg("reg_location", {"lat": r.lat, "lon": r.lon}, "lat")
        st.save_case(con, ce, [text_doc, cells_doc], provider="rules+register")
        # the register is authoritative for station / district / crime no / date (structured columns)
        con.execute("UPDATE cases SET station=?, district=?, cr_no=?, fir_date=? WHERE case_id=?",
                    (r.station.title(), r.district, r.cr_no, r.date.isoformat(), r.case_id))
        con.execute("INSERT OR REPLACE INTO register_cases VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (r.case_id, r.s_no, r.station, r.district, r.cr_no, r.date.isoformat(), r.split, r.nature, r.litres, r.kgs, r.count,
                     r.vehicles, r.lat, r.lon, len(r.arrested), len(r.to_arrest), json.dumps(r.items)))
    con.commit()
    nf = sum(by_status.values())
    finish("ingest", t0, {"cases": len(rows), "documents": 2 * len(rows), "extractor_facts": nf, "by_field": dict(sorted(by_field.items())),
                          "by_status": dict(by_status), "needs_review_pct": round(100 * by_status["needs_review"] / nf, 1) if nf else None,
                          "language_detected": dict(lang), "extractor_errors": dict(errors),
                          "register_facts": con.execute("SELECT COUNT(*) FROM facts WHERE rule LIKE 'register:%'").fetchone()[0]})


# ---------------------------------------------------------------------------------------------- C1 accuracy vs the register
ACT_RES = [("A.P. Prohibition Act, 1995", r"AP Prohibition Act,? 1995"), ("A.P. Excise Act, 1968", r"AP Excise Act,? 1968"),
           ("NDPS Act, 1985", r"NDPS Act,? 1985"), ("OTHER_ACT", r"AP Intoxicating Liquors \(Prohibition of Advertisements\) Act,? 1978")]
RULE_RE = (r"(?:Rule\s+[\d(),\sA-Za-z]*?(?:of|,)\s*)+[Tt]he Andhra Pradesh Excise \(.+?\) Rules,? \d{4}|Clause \d+ of The Gur \(Regulation of Use\) Order,? 1968"
           r"|\d+ GUR \(Regulation of use\) order,? 1968|r/w [Rr]ule [\d\sand,()a-z]+")


def reference_sections(cell: str) -> tuple[set, bool]:
    """(act, leading section number) pairs cited in a register cell, and whether the cell also cites rules / orders.
    A deliberately coarse answer key for P12 (number level only): the clause-level normaliser is P13 work."""
    import re
    text = " ".join(cell.split())
    has_rule = bool(re.search(r"\bRule\b|\brule\b|Order,|order,", text))
    text = re.sub(RULE_RE, " ", text)
    out, pos = set(), 0
    hits = sorted((m.start(), m.end(), act) for act, pat in ACT_RES for m in re.finditer(pat, text))
    for s, e, act in hits:
        for m in re.finditer(r"(?<![\d(])(\d{1,2})(?!\d)", re.sub(r"\([^)]*\)", " ", text[pos:s])):
            out.add((act, m.group(1)))
        pos = e
    return out, has_rule


NATURE_CLASS = {"Illicitly Distilled - Liquor": "arrack", "Fermented Jaggery Wash": "wash", "Duty Paid - Liquor": "liquor",
                "Non-Duty Paid - Liquor": "liquor", "Duty Paid - Beer": "liquor", "Non-Duty Paid - Beer": "liquor", "Dry Ganja": "ganja"}


def stage_c1(argv):
    """Existing extractor output (free-text cells only) scored against the register's structured columns. Dev = 2025, test = 2026.
    Failure breakdowns are computed on DEV ONLY; the 2026 slice gets headline aggregates."""
    import re
    guard()
    from src.hotspots.hotspots import _offence_class
    from src.testdata.register import ACCUSED_RE
    t0 = time.perf_counter()
    con = sqlite3.connect(TEST_DB)
    reg = {r[0]: dict(zip(["case_id", "station", "district", "cr_no", "date", "split", "nature", "litres", "kgs", "count", "vehicles", "n_arr", "n_to"], r))
           for r in con.execute("SELECT case_id, station, district, cr_no, date, split, nature, litres, kgs, count, vehicles, n_arrested, n_to_arrest FROM register_cases")}
    facts = {cid: [] for cid in reg}
    for cid, field, vj, nj, status, rule in con.execute("SELECT case_id, field, value_json, normalized_json, status, rule FROM facts WHERE rule NOT LIKE 'register:%'"):
        facts[cid].append((field, json.loads(vj), json.loads(nj), status, rule))
    seccell = {cid: text for cid, text in con.execute("SELECT case_id, text FROM evidence_spans e JOIN facts f USING(fact_id) WHERE 1=0")}
    doc = dict(con.execute("SELECT case_id, text FROM documents WHERE file='register_text.txt'"))

    def cell(cid, head):
        m = re.search(re.escape(head) + r": (.*?)(?=\n[A-Z][^\n:]{3,60}: |\Z)", doc[cid], re.S)
        return m.group(1) if m else ""
    out = {}
    for split in ("dev", "test"):
        ids = [c for c in reg if reg[c]["split"] == split]
        M = Counter(); n = len(ids)
        sec_tp = sec_fp = sec_fn = 0
        lit_ref = lit_ext = 0.0
        by_nat = {}
        for cid in ids:
            r, fs = reg[cid], facts[cid]
            get = lambda f: [x for x in fs if x[0] == f]  # noqa: E731
            M["station_ok"] += any(v.get("name", "").lower() == r["station"].lower() for _, v, *_ in get("station"))
            M["district_ok"] += any(v.get("name", "").lower() == r["district"].lower() for _, v, *_ in get("district"))
            M["date_ok"] += any(nz.get("iso") == r["date"] for _, v, nz, *_ in get("date"))
            M["cr_no_ok"] += any(re.sub(r"\s", "", v.get("cr_no", "")) == r["cr_no"] for _, v, *_ in get("cr_no"))
            # offence type
            ref_cls = NATURE_CLASS.get(r["nature"])
            cls = _offence_class([v.get("item") or "" for _, v, *_ in get("seizure")])
            M["offence_in_prototype_classes"] += ref_cls is not None
            M["offence_ok"] += ref_cls is not None and cls == ref_cls
            M["offence_ok_all"] += cls == ref_cls
            # quantities
            sz = get("seizure")
            L = sum(v.get("quantity") or 0 for _, v, *_ in sz if v.get("unit") == "L")
            K = sum(v.get("quantity") or 0 for _, v, *_ in sz if v.get("unit") == "kg")
            okL = abs(L - r["litres"]) <= max(0.01, 0.01 * r["litres"])
            M["litres_ok"] += okL
            M["kgs_ok"] += abs(K - r["kgs"]) <= max(0.01, 0.01 * r["kgs"])
            M["kgs_cases"] += r["kgs"] > 0
            M["kgs_ok_when_present"] += r["kgs"] > 0 and abs(K - r["kgs"]) <= 0.01 * r["kgs"]
            lit_ref += r["litres"]; lit_ext += L
            if split == "dev":
                b = by_nat.setdefault(r["nature"], Counter()); b["n"] += 1; b["litres_ok"] += okL; b["offence_ok"] += cls == ref_cls
                b["no_seizure_fact"] += not sz; b["only_bottle_units"] += bool(sz) and all(v.get("unit") == "bottles" for _, v, *_ in sz)
            # vehicles
            nv = len({nz.get("canonical") or v.get("as_written") for _, v, nz, *_ in get("vehicle")})
            M["vehicles_ok"] += nv == r["vehicles"]
            M["vehicle_cases"] += r["vehicles"] > 0
            M["vehicles_ok_when_present"] += r["vehicles"] > 0 and nv == r["vehicles"]
            M["vehicle_fact_but_register_zero"] += nv > 0 and r["vehicles"] == 0
            # accused
            acc = [v for _, v, *_ in get("person") if v.get("role") == "accused"]
            n_ref = r["n_arr"] + r["n_to"]
            M["accused_count_ok"] += len(acc) == n_ref
            M["accused_cases"] += n_ref > 0
            M["accused_count_ok_when_present"] += n_ref > 0 and len(acc) == n_ref
            M["accused_ref_mentions"] += n_ref
            M["accused_extracted_matching_register_name"] += sum(1 for v in acc if re.fullmatch(r"Test Accused-\d+", v.get("name_as_written", "")))
            M["accused_extracted_other"] += sum(1 for v in acc if not re.fullmatch(r"Test Accused-\d+", v.get("name_as_written", "")))
            M["non_accused_persons_extracted"] += sum(1 for _, v, *_ in get("person") if v.get("role") != "accused")
            M["arrest_event_facts"] += sum(1 for _, v, *_ in get("event") if v.get("event_type") == "arrest")
            M["cases_with_arrested_cell_filled"] += r["n_arr"] > 0
            # sections (act + number level)
            ref, has_rule = reference_sections(cell(cid, "Section of Law"))
            ext = set()
            for _, v, nz, *_ in get("section"):
                mnum = re.match(r"\d+", nz.get("section") or "")
                if nz.get("act") and mnum:
                    ext.add((nz["act"], mnum.group(0)))
            sec_tp += len(ref & ext); sec_fp += len(ext - ref); sec_fn += len(ref - ext)
            M["sections_all_found"] += bool(ref) and ref <= ext
            M["sections_exact_set"] += ref == ext
            M["cases_citing_rules_or_orders"] += has_rule
            M["cases_with_no_section_fact"] += not get("section")
            M["section_facts"] += len(get("section")); M["section_facts_act_unresolved"] += sum(1 for _, v, nz, *_ in get("section") if not nz.get("act"))
            # review load
            M["facts"] += len(fs); M["facts_needs_review"] += sum(1 for x in fs if x[3] == "needs_review")
        pct = lambda k, d=n: round(100 * M[k] / d, 1) if d else None  # noqa: E731
        res = {"cases": n,
               "station_pct": pct("station_ok"), "district_pct": pct("district_ok"), "date_pct": pct("date_ok"), "cr_no_pct": pct("cr_no_ok"),
               "offence_type_pct_all_26_types": pct("offence_ok_all"),
               "offence_type_cases_in_prototype_classes_pct": pct("offence_in_prototype_classes"),
               "offence_type_pct_within_prototype_classes": pct("offence_ok", M["offence_in_prototype_classes"]),
               "litres_case_match_pct": pct("litres_ok"), "litres_total_register": round(lit_ref, 1), "litres_total_extracted": round(lit_ext, 1),
               "kgs_cases": M["kgs_cases"], "kgs_match_pct_when_present": pct("kgs_ok_when_present", M["kgs_cases"]),
               "vehicles_case_match_pct": pct("vehicles_ok"), "vehicle_cases": M["vehicle_cases"],
               "vehicles_match_pct_when_present": pct("vehicles_ok_when_present", M["vehicle_cases"]),
               "vehicle_fact_but_register_zero": M["vehicle_fact_but_register_zero"],
               "accused_count_match_pct": pct("accused_count_ok"), "accused_cases": M["accused_cases"],
               "accused_count_match_pct_when_present": pct("accused_count_ok_when_present", M["accused_cases"]),
               "accused_mentions_in_register": M["accused_ref_mentions"], "accused_extracted_as_written_in_register": M["accused_extracted_matching_register_name"],
               "accused_extracted_other_strings": M["accused_extracted_other"], "non_accused_persons_extracted": M["non_accused_persons_extracted"],
               "arrest_event_facts": M["arrest_event_facts"], "cases_with_arrested_cell_filled": M["cases_with_arrested_cell_filled"],
               "sections_number_level": {"precision": round(sec_tp / (sec_tp + sec_fp), 3) if sec_tp + sec_fp else None,
                                         "recall": round(sec_tp / (sec_tp + sec_fn), 3) if sec_tp + sec_fn else None,
                                         "cases_all_cited_numbers_found_pct": pct("sections_all_found"), "cases_exact_set_pct": pct("sections_exact_set"),
                                         "cases_with_no_section_fact_pct": pct("cases_with_no_section_fact"),
                                         "section_facts": M["section_facts"], "act_unresolved": M["section_facts_act_unresolved"],
                                         "cases_citing_rules_or_orders": M["cases_citing_rules_or_orders"]},
               "facts": M["facts"], "needs_review_pct": pct("facts_needs_review", M["facts"])}
        if split == "dev":
            res["dev_only_by_offence_type"] = {k: {"n": v["n"], "litres_match_pct": round(100 * v["litres_ok"] / v["n"], 1),
                                                   "offence_type_pct": round(100 * v["offence_ok"] / v["n"], 1),
                                                   "no_seizure_fact": v["no_seizure_fact"], "only_bottle_units": v["only_bottle_units"]}
                                               for k, v in sorted(by_nat.items(), key=lambda kv: -kv[1]["n"])}
            # dev-only: which rules produced person facts, and how the extractor normalised the commonest section spellings
            rules = Counter((x[0], x[4]) for cid in ids for x in facts[cid] if x[0] in ("person", "event", "place", "vehicle", "phone"))
            res["dev_only_rule_counts"] = {f"{a}:{b}": c for (a, b), c in rules.most_common()}
            secn = Counter((nz.get("act"), nz.get("section")) for cid in ids for x in facts[cid] if x[0] == "section" for nz in [x[2]])
            res["dev_only_extracted_sections"] = {f"{a} s.{b}": c for (a, b), c in secn.most_common(15)}
            refn = Counter(p for cid in ids for p in reference_sections(cell(cid, "Section of Law"))[0])
            res["dev_only_reference_sections"] = {f"{a} s.{b}": c for (a, b), c in refn.most_common(15)}
        out[split] = res
    finish("c1", t0, out)


# ---------------------------------------------------------------------------------------------- resolution, graph, networks
def stage_resolve(argv):
    st = guard()
    t0 = time.perf_counter()
    import src.resolve.resolver as R
    from src.graph.build import repeat_offender_table, save_graph, stock_witnesses
    from src.resolve.run import STOCK_MIN_CASES, resolve_pipeline
    con = st.connect(TEST_DB)
    mentions = R.load_mentions(con)
    roles = Counter(m.role for m in mentions)
    t1 = time.perf_counter()
    pairs = R.candidate_pairs(mentions)
    t_pairs = time.perf_counter() - t1
    s = resolve_pipeline(con)
    G, P, nets = s["G"], s["P"], s["nets"]
    stock = stock_witnesses(G, con, STOCK_MIN_CASES)
    save_graph(con, G, nets, stock)
    con.commit()
    rep = repeat_offender_table(con)
    npers = con.execute("SELECT COUNT(*) FROM resolved_persons").fetchone()[0]
    reg_mentions = con.execute("SELECT SUM(n_arrested + n_to_arrest) FROM register_cases").fetchone()[0]
    finish("resolve", t0, {"person_mentions_loaded": len(mentions), "mention_roles": dict(roles), "accused_mentions_in_register": reg_mentions,
                           "candidate_pairs": len(pairs), "candidate_pair_seconds": round(t_pairs, 2), "resolution_stats": s["resolution_stats"],
                           "triage_stats": s["tri"]["stats"], "resolved_persons": npers,
                           "graph_nodes": G.number_of_nodes(), "graph_edges": G.number_of_edges(),
                           "projection_persons": P.number_of_nodes(), "projection_edges": P.number_of_edges(),
                           "networks_size_2plus": len(nets), "networks_size_3plus": sum(1 for x in nets if x["size"] >= 3),
                           "largest_network": max((x["size"] for x in nets), default=0), "stock_witness_flags": len(stock),
                           "repeat_offender_rows": len(rep),
                           "identity_review_cards": con.execute("SELECT COUNT(*) FROM identity_review_cards").fetchone()[0]})



# ---------------------------------------------------------------------------------------------- shared helpers
def test_jurisdictions(con) -> dict:
    """Harness-only jurisdiction map for the 14 test stations (station -> district; circle unknown), merged with the synthetic
    register so the existing demo users still resolve. P13 item 2 makes this a proper data file."""
    import src.ingest.jurisdiction as J
    base = J.load_jurisdictions.__wrapped__(J.JURISDICTIONS) if hasattr(J.load_jurisdictions, "__wrapped__") else J.load_jurisdictions()
    by_code = dict(base["by_code"])
    for cid, station, district, lat, lon in con.execute("SELECT case_id, station, district, AVG(lat), AVG(lon) FROM register_cases GROUP BY station"):
        code = J.station_code_from_case_id(cid)
        by_code[code] = {"station_code": code, "station": station.title(), "station_te": None, "circle": f"{station.title()} (circle pending)",
                         "district": district, "district_te": None, "lat": lat, "lon": lon}
    return {"by_code": by_code, "roles": base["roles"]}


def inject_jurisdictions(con):
    import src.ingest.jurisdiction as J
    import src.service as S
    data = test_jurisdictions(con)
    fn = lambda path=None: data  # noqa: E731
    J.load_jurisdictions = fn
    S.load_jurisdictions = fn
    return data


def resumable(stage: str, argv) -> tuple[dict, Path]:
    """Counters carried across calls so a long stage can run in < 3-minute chunks (state file in the metrics folder)."""
    import tempfile
    path = Path(tempfile.gettempdir()) / f"ufir_p12_{stage}.partial.json"
    if "--restart" in argv or not path.exists():
        return {"done": 0, "seconds": 0.0, "c": {}}, path
    return json.loads(path.read_text()), path


def add(c: dict, k: str, v=1):
    c[k] = c.get(k, 0) + v


# ---------------------------------------------------------------------------------------------- hotspots
def stage_hotspots(argv):
    st = guard()
    t0 = time.perf_counter()
    import numpy as np
    import src.hotspots.hotspots as H
    con = st.connect(TEST_DB)
    out = {"rule": {"eps_km": H.EPS_KM, "min_cases": H.MIN_CASES}}
    # (a) exactly as built: offence place fact -> village register -> DBSCAN
    pts = H.geocode_cases(con)
    cl = H.detect_all(pts)
    out["as_is"] = {"cases": len(pts), "geocode": dict(Counter(p["geocode"] for p in pts)), "with_coordinates": sum(1 for p in pts if p["lat"] is not None),
                    "offence_class": dict(Counter(str(p["offence"]) for p in pts)), "clusters": {k: len(v) for k, v in cl.items()}}
    # (b) the same fixed rule and the same DBSCAN code on the register's latitude / longitude, one offence type at a time
    rows = con.execute("SELECT case_id, date, station, district, nature, lat, lon, split FROM register_cases").fetchall()
    for label, keep in (("all_cases", lambda sp: True), ("dev_2025", lambda sp: sp == "dev"), ("test_2026", lambda sp: sp == "test")):
        P = [{"case_id": c, "date": d, "station": s, "district": di, "offence": n, "place": None, "lat": la, "lon": lo, "geocode": "register"}
             for c, d, s, di, n, la, lo, sp in rows if keep(sp)]
        clusters = [x for n in sorted({p["offence"] for p in P}) for x in H.detect(P, n)]
        sizes = sorted((x["n_cases"] for x in clusters), reverse=True)
        res = {"cases": len(P), "clusters": len(clusters), "cases_inside_a_cluster": sum(sizes),
               "share_of_cases_in_clusters_pct": round(100 * sum(sizes) / len(P), 1) if P else None}
        if label != "test_2026":           # the 2026 slice gets headline aggregates only
            res.update({"largest": sizes[0] if sizes else 0, "median_size": float(np.median(sizes)) if sizes else None,
                        "clusters_by_offence_type": dict(Counter(x["offence"] for x in clusters).most_common()),
                        "clusters_spanning_2plus_stations": sum(1 for x in clusters if len(x["stations"]) > 1),
                        "max_radius_km": max((x["radius_km"] for x in clusters), default=None),
                        "size_bands": {"5-9": sum(1 for z in sizes if z < 10), "10-24": sum(1 for z in sizes if 10 <= z < 25),
                                       "25-49": sum(1 for z in sizes if 25 <= z < 50), "50+": sum(1 for z in sizes if z >= 50)}})
        out["register_coordinates_" + label] = res
    finish("hotspots", t0, out)


# ---------------------------------------------------------------------------------------------- legal
def stage_legal(argv):
    st = guard()
    import re
    from src.legal.consistency import check_case
    from src.legal.facts import facts_to_json
    from src.legal.store import save_case_legal
    from src.legal.suggest import LegalEngine, charging, suggest_for_case
    state, path = resumable("legal", argv)
    c = state["c"]
    t0 = time.perf_counter()
    con = st.connect(TEST_DB)
    engine = LegalEngine()
    reg = {r[0]: r[1:] for r in con.execute("SELECT case_id, split, nature FROM register_cases")}
    doc = dict(con.execute("SELECT case_id, text FROM documents WHERE file='register_text.txt'"))
    ids = sorted(reg)
    i = state["done"]
    while i < len(ids) and time.perf_counter() - t0 < 140:
        cid = ids[i]; i += 1
        split, nature = reg[cid]
        try:
            cf, res = suggest_for_case(con, cid, engine)
            chk = check_case(cf, res, engine.index)
            save_case_legal(con, cid, res, chk, facts_to_json(cf))
        except Exception as e:
            add(c, f"{split}|error|{type(e).__name__}"); continue
        cards = res["suggestions"]
        add(c, f"{split}|cases"); add(c, f"{split}|suggestions", len(cards))
        add(c, f"{split}|outside_index", sum(1 for x in cards if engine.index.get(x["index_id"]) is None))
        for x in cards:
            add(c, f"{split}|tier|{x['tier']}")
        core = {(a, re.match(r"\d+", s_).group(0)) for a, s_ in charging(cards) if re.match(r"\d+", s_)}
        add(c, f"{split}|cases_with_core_suggestion", bool(core))
        m = re.search(r"Section of Law: (.*?)\nDetected by: ", doc[cid], re.S)
        ref, _ = reference_sections(m.group(1) if m else "")
        add(c, f"{split}|tp", len(core & ref)); add(c, f"{split}|fp", len(core - ref)); add(c, f"{split}|fn", len(ref - core))
        add(c, f"{split}|core_equals_cited", core == ref and bool(ref))
        add(c, f"{split}|flags", len(chk["flags"]))
        for f in chk["flags"]:
            add(c, f"{split}|flag|{f['type']}")
        add(c, f"{split}|cases_with_flag", bool(chk["flags"]))
        if split == "dev":
            add(c, f"devtype|{nature}|n"); add(c, f"devtype|{nature}|core", bool(core)); add(c, f"devtype|{nature}|agree", core == ref and bool(ref))
            for a, s_ in sorted(core):
                add(c, f"devcore|{a} s.{s_}")
    con.commit()
    state["done"] = i; state["seconds"] += time.perf_counter() - t0
    path.write_text(json.dumps(state))
    if i < len(ids):
        print(f"legal: {i} of {len(ids)} cases done - run the stage again to continue"); return
    out = {"cases": len(ids), "total_seconds": round(state["seconds"], 1), "index_entries": len(engine.index.entries) if hasattr(engine.index, "entries") else None}
    for split in ("dev", "test"):
        g = lambda k: c.get(f"{split}|{k}", 0)  # noqa: E731
        out[split] = {"cases": g("cases"), "errors": {k.split("|")[2]: v for k, v in c.items() if k.startswith(f"{split}|error|")},
                      "suggestions": g("suggestions"), "outside_verified_index": g("outside_index"),
                      "by_tier": {k.split("|")[2]: v for k, v in c.items() if k.startswith(f"{split}|tier|")},
                      "cases_with_core_suggestion_pct": round(100 * g("cases_with_core_suggestion") / max(1, g("cases")), 1),
                      "core_vs_cited_number_level": {"precision": round(g("tp") / max(1, g("tp") + g("fp")), 3), "recall": round(g("tp") / max(1, g("tp") + g("fn")), 3),
                                                     "cases_core_equals_cited_pct": round(100 * g("core_equals_cited") / max(1, g("cases")), 1)},
                      "consistency_flags": g("flags"), "cases_with_flag_pct": round(100 * g("cases_with_flag") / max(1, g("cases")), 1)}
        if split == "dev":
            out[split]["flag_types"] = {k.split("|")[2]: v for k, v in c.items() if k.startswith("dev|flag|")}
    types = sorted({k.split("|")[1] for k in c if k.startswith("devtype|")}, key=lambda n: -c[f"devtype|{n}|n"])
    out["dev_only_by_offence_type"] = {n: {"n": c[f"devtype|{n}|n"], "with_core_suggestion": c.get(f"devtype|{n}|core", 0),
                                           "core_equals_cited": c.get(f"devtype|{n}|agree", 0)} for n in types[:8]}
    out["dev_only_core_sections_suggested"] = dict(sorted(((k.split("|")[1], v) for k, v in c.items() if k.startswith("devcore|")), key=lambda kv: -kv[1]))
    out["rows_stored"] = {t: con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in ("legal_suggestions", "consistency_flags")}
    finish("legal", t0, out)


# ---------------------------------------------------------------------------------------------- risk
def stage_risk(argv):
    st = guard()
    t0 = time.perf_counter()
    import datetime as dt
    out = {}
    try:                                      # exactly as built: as-of-cutoff snapshots at the cutoffs fixed for the synthetic data
        from src.risk import dataset as D
        out["as_is_cutoffs"] = {"train": D.TRAIN_CUTOFFS, "test": D.TEST_CUTOFFS}
        rows, meta = D.build(verbose=False)
        out["as_is"] = {"runs": True, "rows": len(rows), "positives": sum(r.label for r in rows), "snapshots": meta["snapshots"]}
    except Exception as e:
        out["as_is"] = {"runs": False, "error": type(e).__name__, "message": str(e)[:200]}
    # base rate from the register itself: person = pseudonymised id + village + mandal (a proxy, not a verified identity)
    from src.testdata.register import ACCUSED_ID_RE, PLACEHOLDER_IDS, read_rows, xlsx_path
    import argparse
    ap = argparse.ArgumentParser(); ap.add_argument("--xlsx"); a, _ = ap.parse_known_args(argv)
    rows, _ = read_rows(xlsx_path(a.xlsx))
    end = max(r.date for r in rows)
    last_full = end - dt.timedelta(days=365)
    for label, excl in (("excluding_placeholder_ids", PLACEHOLDER_IDS), ("all_ids", set())):
        hist = {}
        for r in rows:
            for x in r.accused:
                m = ACCUSED_ID_RE.search(x["name"])
                if m and m.group(1) not in excl:
                    hist.setdefault((m.group(1), x["village"].lower(), x["mandal"].lower()), set()).add((r.date, r.case_id))
        elig = pos = 0
        for h in hist.values():
            first = min(d for d, _ in h)
            if first <= last_full:
                elig += 1
                pos += any(first < d <= first + dt.timedelta(days=365) or (d == first and False) for d, _ in h) or \
                    sum(1 for d, _ in h if d == first) > 1
        # person-case level: every (person, case) up to the last date with 12 full months of follow-up
        e2 = p2 = 0
        for h in hist.values():
            ds = sorted(h)
            for i, (d, cid) in enumerate(ds):
                if d <= last_full:
                    e2 += 1; p2 += any(d2 <= d + dt.timedelta(days=365) for d2, _ in ds[i + 1:])
        out["register_base_rate_" + label] = {"data_end": str(end), "last_index_date_with_full_12_months": str(last_full),
                                              "persons_first_seen_in_window": elig, "of_them_in_another_case_within_12_months": pos,
                                              "base_rate_pct": round(100 * pos / elig, 1) if elig else None,
                                              "flag_no_one_accuracy_pct": round(100 * (1 - pos / elig), 1) if elig else None,
                                              "person_case_rows": e2, "person_case_followed_within_12_months": p2,
                                              "person_case_rate_pct": round(100 * p2 / e2, 1) if e2 else None}
    con = st.connect(TEST_DB)
    out["risk_scores_in_test_store"] = con.execute("SELECT COUNT(*) FROM sqlite_master WHERE name='risk_scores'").fetchone()[0]
    finish("risk", t0, out)


# ---------------------------------------------------------------------------------------------- summaries and drafts
def stage_text(argv):
    st = guard()
    import src.summarise.summarise as SM
    from src.draft import build as DB
    state, path = resumable("text", argv)
    c = state["c"]
    t0 = time.perf_counter()
    con = st.connect(TEST_DB)
    split_of = dict(con.execute("SELECT case_id, split FROM register_cases"))
    ids = sorted(split_of)
    i = state["done"]
    while i < len(ids) and time.perf_counter() - t0 < 140:
        cid = ids[i]; i += 1
        sp = split_of[cid]
        for lang in ("en", "te"):
            try:
                sents, timeline, meta = SM.build_summary(cid, con, lang)
                add(c, f"{sp}|sum_{lang}|ok"); add(c, f"{sp}|sum_{lang}|sentences", len(sents))
                add(c, f"{sp}|sum_{lang}|sentences_without_fact", sum(1 for x in sents if not x.fact_ids))
                add(c, f"{sp}|sum_{lang}|timeline_events", len(timeline))
            except Exception as e:
                add(c, f"{sp}|sum_{lang}|error|{type(e).__name__}")
        for kind in DB.KINDS:
            try:
                d = DB.build(con, cid, kind, "en")
                lines = [ln for s_ in d["sections"] for ln in s_["lines"]]
                add(c, f"{sp}|draft_{kind}|ok"); add(c, f"{sp}|draft_{kind}|lines", d["n_lines"]); add(c, f"{sp}|draft_{kind}|fact_lines", d["n_fact_lines"])
                add(c, f"{sp}|draft_{kind}|placeholders", d["n_placeholders"])
                add(c, f"{sp}|draft_{kind}|unsupported_lines", sum(1 for ln in lines if DB.verify_line(d["_ctx"], ln, "en")))
            except Exception as e:
                add(c, f"{sp}|draft_{kind}|error|{type(e).__name__}")
    state["done"] = i; state["seconds"] += time.perf_counter() - t0
    path.write_text(json.dumps(state))
    if i < len(ids):
        print(f"text: {i} of {len(ids)} cases done - run the stage again to continue"); return
    out = {"cases": len(ids), "total_seconds": round(state["seconds"], 1)}
    for sp in ("dev", "test"):
        n = sum(1 for v in split_of.values() if v == sp)
        o = {"cases": n}
        for key in ("sum_en", "sum_te", "draft_chargesheet", "draft_diary"):
            g = {k.split("|", 2)[2]: v for k, v in c.items() if k.startswith(f"{sp}|{key}|")}
            ok = g.get("ok", 0)
            o[key] = {**g, **({"sentences_per_case": round(g.get("sentences", 0) / ok, 1)} if key.startswith("sum") and ok else {}),
                      **({"lines_per_draft": round(g.get("lines", 0) / ok, 1), "fact_lines_per_draft": round(g.get("fact_lines", 0) / ok, 1),
                          "placeholders_per_draft": round(g.get("placeholders", 0) / ok, 1)} if key.startswith("draft") and ok else {})}
        out[sp] = o
    finish("text", t0, out)


# ---------------------------------------------------------------------------------------------- audit log
def stage_audit(argv):
    st = guard()
    t0 = time.perf_counter()
    from src.audit.backfill import backfill
    from src.audit.log import verify_chain
    con = st.connect(TEST_DB)
    r = backfill(con)
    t1 = time.perf_counter()
    v = verify_chain(con)
    again = backfill(con)
    finish("audit", t0, {"backfill": r, "rows": con.execute("SELECT COUNT(*) FROM audit_log").fetchone()[0], "verify": v,
                         "verify_seconds": round(time.perf_counter() - t1, 2), "second_backfill_appended": again["appended"]})


# ---------------------------------------------------------------------------------------------- roles, Ask u-FIR
def stage_service(argv):
    st = guard()
    t0 = time.perf_counter()
    import random
    import src.service as S
    from src.chat import assistant as A
    from src.audit.log import verify_chain
    S.configure(TEST_DB)
    con = st.connect(TEST_DB)
    out = {}
    # (a) exactly as built: the jurisdiction register only knows the synthetic stations
    hq = S.make_user("HQ")
    as_is = {"hq_cases_visible": S.list_cases(hq)["total"], "cases_in_store": con.execute("SELECT COUNT(*) FROM cases").fetchone()[0]}
    try:
        S.make_user("SI", "ELR"); as_is["si_for_test_station"] = "created"
    except Exception as e:
        as_is["si_for_test_station"] = f"{type(e).__name__}: {str(e)[:80]}"
    out["as_is"] = as_is
    # (b) with a harness-level jurisdiction map for the 14 test stations
    data = inject_jurisdictions(con)
    S._cache_key.cache_clear()
    codes = sorted({r[0].rsplit("_", 2)[0] for r in con.execute("SELECT case_id FROM register_cases")})
    n_by = Counter(r[0].rsplit("_", 2)[0] for r in con.execute("SELECT case_id FROM register_cases"))
    d_by = Counter(r[0] for r in con.execute("SELECT district FROM register_cases"))
    all_ids = [r[0] for r in con.execute("SELECT case_id FROM register_cases ORDER BY case_id")]
    random.seed(20261209)
    users = [("HQ", None)] + [("DS", d) for d in sorted(d_by)] + [("SI", c) for c in codes]
    audit_before = con.execute("SELECT COUNT(*) FROM audit_log").fetchone()[0]
    scope_ok = leak_checks = leaks = answers = recognised = with_items = 0
    per_role = {}
    lat = []
    for role, jur in users:
        u = S.make_user(role, jur)
        total = S.list_cases(u)["total"]
        expect = len(all_ids) if role == "HQ" else d_by[jur] if role == "DS" else n_by[jur]
        scope_ok += total == expect
        outside = [c for c in all_ids if not u.sees(c)]
        for cid in random.sample(outside, min(40, len(outside))):
            leak_checks += 1
            for fn in (S.get_case, S.get_facts, S.get_legal):
                r = fn(u, cid)
                leaks += not (isinstance(r, dict) and r.get("restricted") and set(r) <= {"restricted", "district", "message", "message_te", "case_id"})
        own = [c for c in all_ids if u.sees(c)]
        st_name = data["by_code"][jur]["station"] if role == "SI" else None
        qs = ["repeat offenders in my jurisdiction", "my pending review items", f"sections suggested for {random.choice(own)}",
              f"cases in {st_name or (jur if role == 'DS' else 'Eluru')} between 2025 and 2026", "cases against Test Accused-4",
              "network of Test Accused-4", "how many litres were seized by station in 2025"]
        if outside:
            qs.append(f"sections suggested for {random.choice(outside)}")
        pr = per_role.setdefault(role, Counter())
        for q in qs:
            t1 = time.perf_counter()
            try:
                a_ = A.answer(u, q, "en", log=True)
            except AssertionError:
                leaks += 1; pr["assertion_leak"] += 1; continue
            except Exception as e:
                pr[f"error_{type(e).__name__}"] += 1; continue
            lat.append(time.perf_counter() - t1)
            answers += 1; recognised += a_["recognised"]; with_items += bool(a_["items"])
            pr["answers"] += 1; pr[f"intent_{a_['intent']}"] += 1; pr["with_items"] += bool(a_["items"]); pr["restricted_stub"] += bool(a_["restricted"])
            leaks += any(not u.sees(c) for c in a_["sources"]["cases"])
    con2 = st.connect(TEST_DB)
    lat.sort()
    out["with_test_jurisdiction_map"] = {
        "users": len(users), "scope_size_correct": scope_ok, "out_of_scope_case_checks": leak_checks, "leaks": leaks,
        "ask_answers": answers, "ask_recognised": recognised, "ask_with_items": with_items, "per_role": {k: dict(v) for k, v in per_role.items()},
        "ask_median_seconds": round(lat[len(lat) // 2], 3) if lat else None, "ask_max_seconds": round(lat[-1], 3) if lat else None,
        "audit_rows_added": con2.execute("SELECT COUNT(*) FROM audit_log").fetchone()[0] - audit_before,
        "audit_chain_after": verify_chain(con2)}
    finish("service", t0, out)


# ---------------------------------------------------------------------------------------------- API and dashboard
def stage_apiui(argv):
    st = guard()
    t0 = time.perf_counter()
    import src.service as S
    con = st.connect(TEST_DB)
    out = {"store_selection_as_built": "select_store() knows data/ufir.db or the demo store only - no way to choose the test store without a change"}
    inject_jurisdictions(con)

    def pick():
        S.configure(TEST_DB)
        return {"mode": "local", "path": TEST_DB}
    S.select_store = pick                       # harness-level store selection (P13 item 1 makes this an environment variable)
    from fastapi.testclient import TestClient
    import src.api.main as M
    cl = TestClient(M.app)
    cid = con.execute("SELECT case_id FROM register_cases WHERE station='ELURU' ORDER BY case_id LIMIT 1").fetchone()[0]
    other = con.execute("SELECT case_id FROM register_cases WHERE station='NUZVID' ORDER BY case_id LIMIT 1").fetchone()[0]
    calls = [("GET", "/health", None), ("GET", "/me", None), ("GET", "/cases?limit=20", None), ("GET", f"/cases/{cid}", None),
             ("GET", f"/cases/{cid}/facts", None), ("GET", f"/cases/{cid}/legal", None), ("GET", f"/cases/{cid}/draft?kind=chargesheet", None),
             ("GET", f"/cases/{other}", None), ("GET", "/search?q=Eluru", None), ("GET", "/networks", None), ("GET", "/review/facts", None),
             ("GET", "/review/identity-cards", None), ("GET", "/hotspots", None), ("GET", "/audit?limit=5", None), ("GET", "/audit/verify", None),
             ("POST", "/ask", {"question": "repeat offenders in my jurisdiction"}), ("GET", "/docs", None)]
    res = {}
    for name, hdr in (("HQ", {"X-Role": "HQ", "X-User": "p12"}), ("SI_ELR", {"X-Role": "SI", "X-Jurisdiction": "ELR", "X-User": "p12"})):
        rr = []
        for method, url, body in calls:
            t1 = time.perf_counter()
            try:
                r = cl.get(url, headers=hdr) if method == "GET" else cl.post(url, headers=hdr, json=body)
                restricted = r.headers.get("content-type", "").startswith("application/json") and isinstance(r.json(), dict) and bool(r.json().get("restricted"))
                rr.append({"call": f"{method} {url.replace(cid, '<own case>').replace(other, '<other-station case>')}", "status": r.status_code,
                           "restricted_stub": restricted, "seconds": round(time.perf_counter() - t1, 2)})
            except Exception as e:
                rr.append({"call": f"{method} {url.replace(cid, '<own case>').replace(other, '<other-station case>')}", "error": type(e).__name__})
        res[name] = rr
    out["api"] = res
    out["api_summary"] = {k: {"calls": len(v), "http_200": sum(1 for x in v if x.get("status") == 200), "errors": sum(1 for x in v if "error" in x or x.get("status", 0) >= 500),
                              "slowest_seconds": max((x.get("seconds", 0) for x in v), default=None)} for k, v in res.items()}
    # dashboard: run the Streamlit script headless on the test store
    try:
        from streamlit.testing.v1 import AppTest
        ui = {}
        at = AppTest.from_file(str(ROOT / "src" / "ui" / "app.py"), default_timeout=150)
        t1 = time.perf_counter(); at.run()
        ui["first_load"] = {"exceptions": len(at.exception), "exception_types": sorted({type(e).__name__ for e in at.exception} | {str(getattr(e, 'type', '')) for e in at.exception}),
                            "seconds": round(time.perf_counter() - t1, 1), "default_user": at.session_state["user_id"] if "user_id" in at.session_state else None}
        # one fresh headless session per page, signed in as HQ through the app's own ?user= query parameter
        import ast
        import re as _re
        src_ui = (ROOT / "src" / "ui" / "app.py").read_text(encoding="utf-8")
        pages = ast.literal_eval(_re.search(r"^PAGES = (\[.*?\])", src_ui, _re.M | _re.S).group(1))
        pr = {}
        for pg in pages:
            if time.perf_counter() - t0 > 140:
                pr[pg] = "not reached in the time box"; continue
            try:
                a2 = AppTest.from_file(str(ROOT / "src" / "ui" / "app.py"), default_timeout=150)
                a2.query_params["user"] = "hq"; a2.query_params["page"] = pg
                if pg == "case":
                    a2.query_params["case"] = cid
                t1 = time.perf_counter(); a2.run()
                pr[pg] = {"rendered_page": a2.session_state["nav"], "exceptions": len(a2.exception),
                          "exception_messages": sorted({str(e.value)[:90] for e in a2.exception}),
                          "tables": len(a2.dataframe) + len(a2.table), "seconds": round(time.perf_counter() - t1, 1),
                          "user": a2.session_state["user_id"]}
            except Exception as e:
                pr[pg] = {"error": type(e).__name__, "message": str(e)[:100]}
        ui["pages_as_hq"] = pr
        out["dashboard"] = ui
    except Exception as e:
        out["dashboard"] = {"error": type(e).__name__, "message": str(e)[:200]}
    finish("apiui", t0, out)



def stage_publish(argv):
    import shutil
    t0 = time.perf_counter()
    con = sqlite3.connect(TEST_DB); con.execute("PRAGMA wal_checkpoint"); ok = con.execute("PRAGMA integrity_check").fetchone()[0]; con.close()
    if TEST_DB.resolve() != PUBLISHED_DB.resolve():
        shutil.copyfile(TEST_DB, PUBLISHED_DB)
    finish("publish", t0, {"integrity_check": ok, "bytes": PUBLISHED_DB.stat().st_size, "path": str(PUBLISHED_DB.relative_to(ROOT))})


STAGES = {"ingest": stage_ingest, "c1": stage_c1, "resolve": stage_resolve, "hotspots": stage_hotspots, "legal": stage_legal,
          "risk": stage_risk, "text": stage_text, "audit": stage_audit, "service": stage_service, "apiui": stage_apiui, "publish": stage_publish}

if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in STAGES:
        raise SystemExit("stages: " + ", ".join(STAGES))
    STAGES[sys.argv[1]](sys.argv[2:])
