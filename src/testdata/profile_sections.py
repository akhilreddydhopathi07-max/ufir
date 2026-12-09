"""Section-of-law profile of the test register (law citations and station names only - no personal data).

    python3 -m src.testdata.profile_sections --xlsx "<path>/TESTDATA.xlsx" [--json reports/testdata/P12_profile_sections.json]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from src.testdata.p12_run import reference_sections  # noqa: E402
from src.testdata.register import _s, read_rows, xlsx_path  # noqa: E402

RULE_FAMILIES = [("IMFL import/export/transport permit rules 2005", r"Import, Export and Transport"), ("Toddy licence rules 2007", r"Toddy"),
                 ("Shop licence rules 2024", r"by Shops? and Conditions"), ("Bar licence rules 2022", r"by Bar and Conditions"),
                 ("In-house licence rules 2005", r"In-house"), ("Gur (Regulation of Use) Order 1968", r"(?i)gur \(regulation"),
                 ("Advertisements Act 1978", r"Advertisements\) Act"), ("Rule cited without naming the rules", r"(?i)r/w rule")]


def squash(x: str) -> str:
    return re.sub(r"[\s\-().]", "", x).upper()


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--xlsx"); ap.add_argument("--json"); a = ap.parse_args(argv)
    rows, _ = read_rows(xlsx_path(a.xlsx))
    idx = json.loads((ROOT / "data" / "statutes" / "index.json").read_text(encoding="utf-8"))["entries"]
    have = {(e["act"], re.match(r"\d+", e["section"]).group(0)) for e in idx if re.match(r"\d+", e["section"])}
    P = {"cases": len(rows), "distinct_strings": len({" ".join(_s(r.raw["section"]).split()) for r in rows})}
    only_index = missing = Counter()
    only_index, missing, fam = 0, Counter(), Counter()
    for r in rows:
        cell = " ".join(_s(r.raw["section"]).split())
        ref, has_rule = reference_sections(cell)
        fams = [n for n, pat in RULE_FAMILIES if re.search(pat, cell)]
        for n in fams:
            fam[n] += 1
        miss = {p for p in ref if p not in have}
        for p in miss:
            missing[f"{p[0]} s.{p[1]}"] += 1
        only_index += bool(ref) and not miss and not fams
    P["cases_citing_only_act_sections_in_index"] = only_index
    P["pct"] = round(100 * only_index / len(rows), 1)
    P["act_sections_not_in_index_cases"] = dict(missing.most_common())
    P["cases_citing_rules_orders_other_acts"] = dict(fam.most_common())
    P["cases_citing_any_rule_order_other_act"] = sum(1 for r in rows if any(re.search(pat, " ".join(_s(r.raw["section"]).split())) for _, pat in RULE_FAMILIES))
    # spellings of one charge
    sp = defaultdict(Counter)
    for r in rows:
        cell = " ".join(_s(r.raw["section"]).split())
        for m in re.finditer(r"7\s*-?\s*\(?[ABab]\)?\s*r/w\.?\s*8\s*-?\s*\(?[A-Ea-e]\)?", cell):
            sp[squash(m.group(0))][re.sub(r"\d", "9", m.group(0))] += 1
    P["spellings_per_charge"] = {k: {"total": sum(v.values()), "ways_written": len(v)} for k, v in sorted(sp.items(), key=lambda kv: -sum(kv[1].values()))}
    P["ambiguous_8(a)_vs_8A"] = {"written_8(a)_lowercase_in_parentheses": sum(1 for r in rows if re.search(r"8\s*\(a\)", _s(r.raw["section"]))),
                                 "written_8-A_or_8A": sum(1 for r in rows if re.search(r"8\s*-?\s*A\b", _s(r.raw["section"])))}
    # Illicitly Distilled Liquor: which charge, by station (for legal-cell review; not an error list)
    idl = [r for r in rows if r.nature == "Illicitly Distilled - Liquor"]
    by = defaultdict(Counter)
    for r in idl:
        q = squash(_s(r.raw["section"]))
        a_ = bool(re.search(r"7BR/W8B|7BR/W8A,8B|7BR/W8A,7BR/W8B", q)); b_ = bool(re.search(r"7AR/W8E", q))
        by[r.station]["7B r/w 8B" if a_ and not b_ else "7A r/w 8(e)" if b_ and not a_ else "both" if a_ and b_ else "other"] += 1
    tot = Counter()
    for v in by.values():
        tot.update(v)
    P["idl_cases"] = len(idl)
    P["idl_charging"] = dict(tot)
    P["idl_stations_with_cases"] = len(by)
    P["idl_stations_mostly_7A_8e"] = sum(1 for v in by.values() if v["7A r/w 8(e)"] > sum(v.values()) / 2)
    P["idl_share_7A_8e_by_station"] = {s: f"{v['7A r/w 8(e)']} of {sum(v.values())}" for s, v in sorted(by.items())}
    print(json.dumps(P, indent=1))
    if a.json:
        Path(a.json).write_text(json.dumps(P, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
