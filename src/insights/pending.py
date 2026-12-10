"""P18 item 1: pending-arrest list. Design: reports/testdata/designs/pending_arrests.md.
A count of what the register row says: it has no arrest date and no status field, so later arrests may not be recorded."""
from __future__ import annotations

import datetime as dt

from .data import Case
from .params import AGE_BANDS

NOTE = "as recorded in the register; later arrests may not be recorded"


def band(age_days: int) -> str:
    for lo, hi, name in AGE_BANDS:
        if lo <= age_days <= hi:
            return name
    return AGE_BANDS[-1][2]


def build(cases: list[Case], as_of: dt.date | None = None) -> list[dict]:
    """One row per case whose "to be arrested" cell has at least one accused entry. Age is counted to the register's last date."""
    if not cases:
        return []
    as_of = as_of or max(c.date for c in cases)
    rows = []
    for c in cases:
        todo = [a for a in c.accused if a.status == "to_be_arrested"]
        if not todo:
            continue
        named = sum(1 for a in todo if not a.placeholder)
        age = (as_of - c.date).days
        rows.append({"case_id": c.case_id, "age_days": age, "band": band(age), "n_named": named, "n_placeholder": len(todo) - named,
                     "placeholder_only": int(named == 0), "as_of": as_of.isoformat()})
    return rows


def tally(rows: list[dict]) -> dict:
    out = {"cases": len(rows), "cases_with_a_named_entry": sum(1 for r in rows if not r["placeholder_only"]),
           "cases_placeholder_id_only": sum(r["placeholder_only"] for r in rows),
           "entries_named": sum(r["n_named"] for r in rows), "entries_placeholder_id": sum(r["n_placeholder"] for r in rows), "by_band": {}}
    for _, _, name in AGE_BANDS:
        rs = [r for r in rows if r["band"] == name]
        out["by_band"][name] = {"cases_named": sum(1 for r in rs if not r["placeholder_only"]), "cases_placeholder_id_only": sum(r["placeholder_only"] for r in rs),
                                "entries_named": sum(r["n_named"] for r in rs), "entries_placeholder_id": sum(r["n_placeholder"] for r in rs)}
    return out
