"""P19 item 6: yield by detecting unit (HQ only). Design: reports/testdata/designs/detecting_unit_yield.md.
Descriptive, not a performance appraisal: units take different kinds of case."""
from __future__ import annotations

import re
import statistics
from collections import defaultdict

from .data import Case

NOTE = "descriptive, not a performance appraisal"
KINDS = ("SHO", "ESTF", "ENF", "AC ENF", "STF", "DPEO", "AC", "other")
_MAP = {"sho": "SHO", "estf": "ESTF", "enf": "ENF", "ac enf": "AC ENF", "stf": "STF", "dpeo": "DPEO", "chk dpeo": "DPEO", "ac": "AC"}


def unit_kind(detected_by: str) -> str:
    head = re.sub(r"\s+", " ", (detected_by or "").split(",")[0].strip().lower().replace(".", ""))
    return _MAP.get(head, "other")


def table(cases: list[Case]) -> list[dict]:
    by = defaultdict(list)
    for c in cases:
        by[(unit_kind(c.detected_by), c.nature)].append(c)
        by[(unit_kind(c.detected_by), "All offence types")].append(c)
    out = []
    for (kind, nature), cs in by.items():
        lit = [c.litres for c in cs if c.litres]
        pct = lambda n: round(100 * n / len(cs), 1)
        out.append({"unit": kind, "nature": nature, "cases": len(cs), "median_litres": round(statistics.median(lit), 2) if lit else None,
                    "with_arrest_pct": pct(sum(1 for c in cs if any(a.status == "arrested" for a in c.accused))),
                    "with_vehicle_pct": pct(sum(1 for c in cs if c.vehicles)), "no_accused_pct": pct(sum(1 for c in cs if not c.accused))})
    return sorted(out, key=lambda r: (KINDS.index(r["unit"]), r["nature"] != "All offence types", -r["cases"]))


def tally(cases: list[Case]) -> dict:
    out = {}
    for label, cs in (("2025", [c for c in cases if c.year == 2025]), ("2026", [c for c in cases if c.year == 2026])):
        out[label] = {r["unit"]: {k: r[k] for k in ("cases", "median_litres", "with_arrest_pct", "with_vehicle_pct", "no_accused_pct")}
                      for r in table(cs) if r["nature"] == "All offence types"}
    return out
