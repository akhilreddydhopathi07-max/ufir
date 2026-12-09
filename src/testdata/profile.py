"""Re-verify the read-only numbers about the test register. Prints counts and aggregates only - never a cell value
from a personal-data column (place, accused, description, detected by).

    python3 -m src.testdata.profile --xlsx "<path>/TESTDATA.xlsx" [--json reports/testdata/P12_profile.json]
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
from src.testdata.register import ACCUSED_ID_RE, PLACEHOLDER_IDS, _s, read_rows, xlsx_path  # noqa: E402

VEH_RE = re.compile(r"\b[A-Z]{2}[\s-]?\d{1,2}[\s-]?[A-Z]{1,3}[\s-]?\d{3,4}\b")
PHONE_RE = re.compile(r"(?<!\d)[6-9]\d{9}(?!\d)")
THIRD_RE = re.compile(r"\b(?:house of|shop of|field of|land of|s/o|w/o|d/o)\b", re.I)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--xlsx")
    ap.add_argument("--json")
    a = ap.parse_args(argv)
    rows, meta = read_rows(xlsx_path(a.xlsx))
    P = {"meta": meta, "n_cases": len(rows)}
    P["sums"] = {"litres": round(sum(r.litres for r in rows), 3), "kgs": round(sum(r.kgs for r in rows), 3),
                 "count": round(sum(r.count for r in rows), 3), "vehicles": sum(r.vehicles for r in rows)}
    P["date_min"], P["date_max"] = str(min(r.date for r in rows)), str(max(r.date for r in rows))
    P["by_year"] = dict(Counter(r.date.year for r in rows))
    P["crime_year_differs_from_date_year"] = sum(1 for r in rows if r.cr_year != r.date.year)
    P["by_district"] = dict(Counter(r.district for r in rows))
    P["by_station"] = {f"{d} / {s}": n for (d, s), n in sorted(Counter((r.district, r.station) for r in rows).items())}
    nat = Counter(r.nature for r in rows)
    P["n_offence_types"] = len(nat)
    P["offence_types"] = dict(nat.most_common())
    # language / scripts
    alltext = lambda r: " ".join(_s(v) for v in r.raw.values())  # noqa: E731
    P["rows_with_telugu_script"] = sum(1 for r in rows if re.search(r"[ఀ-౿]", alltext(r)))
    # accused
    other = Counter()
    for r in rows:
        for c in ("arrested", "to_arrest"):
            cell = _s(r.raw[c]).strip()
            if cell and not r.__dict__[c]:
                other[re.sub(r"[a-z]+", "a", re.sub(r"\d+", "9", cell))[:20]] += 1
    P["accused_cells_not_parsed_by_shape"] = dict(other.most_common(8))
    P["cases_with_named_accused"] = sum(1 for r in rows if r.accused)
    P["accused_mentions"] = sum(len(r.accused) for r in rows)
    P["accused_names_not_test_accused_pattern"] = sum(1 for r in rows for x in r.accused if not ACCUSED_ID_RE.fullmatch(x["name"]))
    P["max_accused_in_one_case"] = max(len(r.accused) for r in rows)
    by_id = defaultdict(lambda: {"cases": set(), "villages": set()})
    for r in rows:
        for x in r.accused:
            m = ACCUSED_ID_RE.search(x["name"])
            if m:
                by_id[m.group(1)]["cases"].add(r.case_id); by_id[m.group(1)]["villages"].add((x["village"].lower(), x["mandal"].lower()))
    # only ids that behave like placeholders are listed by number (100+ cases); every other id stays unnamed
    top = [kv for kv in sorted(by_id.items(), key=lambda kv: -len(kv[1]["cases"])) if len(kv[1]["cases"]) >= 100]
    P["ids_in_100plus_cases"] = [{"id": k, "cases": len(v["cases"]), "villages": len(v["villages"])} for k, v in top]
    rest = sorted((len(v["cases"]) for k, v in by_id.items() if len(v["cases"]) < 100), reverse=True)
    P["largest_case_count_of_any_other_id"] = rest[0] if rest else 0
    P["distinct_ids"] = len(by_id)
    P["cases_with_placeholder_id"] = sum(1 for r in rows if any((ACCUSED_ID_RE.search(x["name"]) or [None, None])[1] in PLACEHOLDER_IDS for x in r.accused))
    # proxy person = id + village + mandal
    pp = defaultdict(list)
    for r in rows:
        for x in r.accused:
            m = ACCUSED_ID_RE.search(x["name"])
            if m:
                pp[(m.group(1), x["village"].lower(), x["mandal"].lower())].append(r)
    for label, excl in (("all_ids", set()), ("excluding_placeholders", PLACEHOLDER_IDS)):
        ppl = {k: v for k, v in pp.items() if k[0] not in excl}
        rep = {k: v for k, v in ppl.items() if len({r.case_id for r in v}) >= 2}
        P[f"proxy_persons_{label}"] = {"persons": len(ppl), "in_2plus_cases": len(rep),
                                       "across_stations": sum(1 for v in rep.values() if len({r.station for r in v}) > 1),
                                       "across_districts": sum(1 for v in rep.values() if len({r.district for r in v}) > 1)}
    # co-accused components (proxy persons linked by sharing a case), placeholders excluded
    parent = {}
    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]; x = parent[x]
        return x
    for r in rows:
        ks = [k for x in r.accused for m in [ACCUSED_ID_RE.search(x["name"])] if m and m.group(1) not in PLACEHOLDER_IDS
              for k in [(m.group(1), x["village"].lower(), x["mandal"].lower())]]
        for k in ks:
            find(k)
        for k in ks[1:]:
            parent[find(k)] = find(ks[0])
    comp = Counter(find(k) for k in parent)
    P["co_accused_groups"] = {"largest": max(comp.values()), "groups_of_2plus": sum(1 for v in comp.values() if v >= 2),
                              "groups_of_3plus": sum(1 for v in comp.values() if v >= 3)}
    # crime number order vs date order, per station-year
    inv = tot = 0
    g = defaultdict(list)
    for r in rows:
        g[(r.station, r.cr_year)].append((r.cr_num, r.date))
    for v in g.values():
        v.sort()
        for (n1, d1), (n2, d2) in zip(v, v[1:]):
            tot += 1; inv += d2 < d1
    P["crime_no_order"] = {"adjacent_pairs": tot, "date_goes_backwards": inv}
    # personal details left in free text (counts only)
    P["place_cells_naming_third_party"] = sum(1 for r in rows if THIRD_RE.search(_s(r.raw["place"])))
    P["descriptions_with_vehicle_number"] = sum(1 for r in rows if VEH_RE.search(_s(r.raw["description"])))
    P["descriptions_with_phone_number"] = sum(1 for r in rows if PHONE_RE.search(_s(r.raw["description"])))
    # coordinates
    P["coords_inside_ap_bbox"] = sum(1 for r in rows if 12.5 <= r.lat <= 19.2 and 76.7 <= r.lon <= 84.8)
    P["coords_zero_or_missing"] = sum(1 for r in rows if not r.lat or not r.lon)
    # sections: raw strings are law citations, not personal data
    P["distinct_section_strings"] = len({_s(r.raw["section"]) for r in rows})
    # itemised vs volume columns
    bad = 0
    for r in rows:
        l = sum(i["quantity"] for i in r.items if i["unit"].lower().startswith("lt"))
        bad += abs(l - r.litres) > 0.01
    P["itemised_litres_differs_from_litres_column"] = bad
    P["vehicles_cases"] = sum(1 for r in rows if r.vehicles)
    print(json.dumps(P, indent=1, default=str))
    if a.json:
        Path(a.json).parent.mkdir(parents=True, exist_ok=True)
        Path(a.json).write_text(json.dumps(P, indent=1, default=str), encoding="utf-8")


if __name__ == "__main__":
    main()
