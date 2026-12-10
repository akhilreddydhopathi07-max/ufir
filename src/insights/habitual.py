"""P18 item 3: accused in 3 or more cases whose dates fall inside some 365-day span.
Design: reports/testdata/designs/habitual_offenders.md. Persons are pseudonymised records (P13); placeholder IDs are excluded.
The register does not record convictions: the list is for legal-cell review and says nothing about whether a provision applies."""
from __future__ import annotations

import datetime as dt
from collections import defaultdict

from .data import Case
from .params import HABITUAL_MIN_CASES, HABITUAL_SPAN_DAYS

PROVISION_IDS = ("APEA_1968:44", "APPA_1995:25A")   # entries of the verified statute index (data/statutes/index.json), shown as they are
NOTE = "for legal-cell review; the register does not record convictions"


def person_cases(cases: list[Case]) -> list[dict]:
    """One row per (person, case): the table the list is computed from at view time, so that only cases the viewer may see count."""
    rows, seen = [], set()
    for c in cases:
        for a in c.accused:
            if a.person_id and (a.person_id, c.case_id) not in seen:
                seen.add((a.person_id, c.case_id))
                rows.append({"person_id": a.person_id, "case_id": c.case_id, "date": c.date.isoformat(), "nature": c.nature, "station_code": c.station_code,
                             "district": c.district, "status": a.status})
    return rows


def most_in_span(dates: list[dt.date], span_days: int = HABITUAL_SPAN_DAYS) -> int:
    """The largest number of cases whose first and last dates are at most `span_days` apart."""
    ds = sorted(dates)
    best = lo = 0
    for hi in range(len(ds)):
        while (ds[hi] - ds[lo]).days > span_days:
            lo += 1
        best = max(best, hi - lo + 1)
    return best


def people(rows: list[dict], min_cases: int = HABITUAL_MIN_CASES, span_days: int = HABITUAL_SPAN_DAYS) -> list[dict]:
    by = defaultdict(list)
    for r in rows:
        by[r["person_id"]].append(r)
    out = []
    for pid, rs in by.items():
        k = most_in_span([dt.date.fromisoformat(r["date"]) for r in rs], span_days)
        if k >= min_cases:
            rs = sorted(rs, key=lambda r: r["date"])
            out.append({"person_id": pid, "cases_in_span": k, "n_cases": len(rs), "first": rs[0]["date"], "last": rs[-1]["date"],
                        "natures": sorted({r["nature"] for r in rs}), "stations": sorted({r["station_code"] for r in rs}), "cases": [r["case_id"] for r in rs]})
    return sorted(out, key=lambda p: (-p["cases_in_span"], -p["n_cases"], p["person_id"]))


def tally(rows: list[dict]) -> dict:
    p3, p2 = people(rows, 3), people(rows, 2)
    st3, st2 = defaultdict(int), defaultdict(int)
    by = defaultdict(lambda: defaultdict(list))
    for r in rows:
        by[r["station_code"]][r["person_id"]].append(dt.date.fromisoformat(r["date"]))
    for st, ps in by.items():                                 # per station: only that station's cases count, as an SI would see it
        for pid, ds in ps.items():
            k = most_in_span(ds)
            st3[st] += k >= 3
            st2[st] += k >= 2
    return {"persons_linked": len({r["person_id"] for r in rows}), "persons_3_or_more_in_365_days": len(p3), "persons_2_or_more_in_365_days": len(p2),
            "per_station_3_or_more": dict(sorted(st3.items())), "per_station_2_or_more": dict(sorted(st2.items())),
            "note": "per-station figures count only that station's cases; the overall figures count all 14 stations"}
