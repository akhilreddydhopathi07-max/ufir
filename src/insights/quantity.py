"""P18 item 4: bottle count x bottle size against the litres recorded. Design: reports/testdata/designs/quantity_check.md.

Input is the description as stored (after the P13 masking step). A description is read only when every quantity phrase in it is
understood; otherwise it is left out, not guessed. Differences are for the station to review."""
from __future__ import annotations

import re

from .data import Case

NATURES = ("Duty Paid - Liquor", "Non-Duty Paid - Liquor", "Duty Paid - Beer", "Non-Duty Paid - Beer")
SIZES_ML = (90, 180, 375, 650, 750)          # the bottle sizes that occur at least 5 times in the 2025 descriptions
REL_GRID = (0.01, 0.02, 0.05, 0.10)
ABS_GRID = (0.05, 0.1, 0.2)                   # litres
BOTTLE = r"(?:bottles?|btls?|nips?|tins?|cans?)"
NUM = r"(\d+(?:\.\d+)?)"
# size first:  "180 ml - 12 bottles", "(180 ml) size – 12 bottles", "180 ml = 12", "180 ml of 12 bottles"
A_RE = re.compile(NUM + r"\s*ml\b\s*\)?\s*(?:size|capacity)?\s*\)?\s*(?:of)?\s*[-–—=:]*\s*\(?\s*(\d+)\s*\)?(?!\s*(?:ml\b|/|\.\d|\d))(\s*" + BOTTLE + r"\b)?", re.I)
# count first: "(12) liquor bottles each bottle 180 ml"
B_RE = re.compile(r"\(?\s*(\d+)\s*\)?\s*(?:[A-Za-z\[\]&.'’]+\s+){0,4}?" + BOTTLE + r"\s*,?\s*(?:of\s+)?each\s*(?:bottle\s*)?(?:of\s+|containing\s+|contains\s+)?" + NUM + r"\s*ml\b", re.I)
ML_RE = re.compile(NUM + r"\s*ml\b", re.I)
COUNT_RE = re.compile(r"(\d+)\s*(?:[A-Za-z]+\s+){0,2}?" + BOTTLE + r"\b", re.I)
TOTAL_RE = re.compile(r"(?:total|totally|in all|altogether)\s*(?:no\.?\s*of\s*)?(?:[A-Za-z]+\s+){0,2}[-–—=:]*\s*$", re.I)


def read(description: str) -> dict:
    """{"readable": bool, "litres": implied litres, "pairs": [(count, size_ml)], "spans": [(start, end)], "why": reason when not readable}"""
    text = description or ""
    pairs, spans = [], []
    for m in B_RE.finditer(text):
        pairs.append((int(m.group(1)), float(m.group(2)))); spans.append(m.span())
    inside = lambda s, e: any(a <= s and e <= b for a, b in spans)
    for m in A_RE.finditer(text):
        if inside(*m.span(1)) or any(a < m.end() and m.start() < b for a, b in spans):
            continue
        pairs.append((int(m.group(2)), float(m.group(1)))); spans.append(m.span())
    if not pairs:
        return {"readable": False, "why": "no size and count found", "pairs": [], "spans": [], "litres": None}
    for m in ML_RE.finditer(text):                           # every size must belong to a pair
        if not inside(*m.span()):
            return {"readable": False, "why": "a size with no count", "pairs": pairs, "spans": spans, "litres": None}
    for m in COUNT_RE.finditer(text):                        # every bottle count must belong to a pair, or be a stated total
        if inside(*m.span()) or any(a < m.end() and m.start() < b for a, b in spans):
            continue
        if TOTAL_RE.search(text[max(0, m.start() - 40):m.start()]):
            continue
        return {"readable": False, "why": "a bottle count with no size", "pairs": pairs, "spans": spans, "litres": None}
    if any(size not in SIZES_ML for _, size in pairs):
        return {"readable": False, "why": "a bottle size outside the common sizes", "pairs": pairs, "spans": spans, "litres": None}
    return {"readable": True, "why": "", "pairs": pairs, "spans": sorted(spans), "litres": round(sum(n * s for n, s in pairs) / 1000.0, 3)}


def agrees(implied: float, recorded: float, rel: float, floor: float) -> bool:
    return abs(implied - recorded) <= max(floor, rel * max(implied, recorded))


def in_scope(c: Case) -> bool:
    return c.nature in NATURES


def tally(cases: list[Case], rel: float, floor: float) -> dict:
    scope = [c for c in cases if in_scope(c)]
    n_read = n_agree = n_differ = n_norec = 0
    why = {}
    for c in scope:
        r = read(c.description)
        if not r["readable"]:
            why[r["why"]] = why.get(r["why"], 0) + 1
            continue
        if c.litres is None:
            n_norec += 1
            continue
        n_read += 1
        if agrees(r["litres"], c.litres, rel, floor):
            n_agree += 1
        else:
            n_differ += 1
    return {"rel": rel, "floor_l": floor, "in_scope": len(scope), "readable": n_read, "readable_pct": round(100 * n_read / len(scope), 1) if scope else None,
            "agree": n_agree, "differ": n_differ, "agree_pct": round(100 * n_agree / n_read, 1) if n_read else None,
            "readable_but_no_litres_recorded": n_norec, "not_readable": why}


def choose(grid: list[dict]) -> dict:
    """Design rule: the smallest pair after which the next step raises the agreement rate by less than one percentage point.
    Order of steps: tolerance pairs sorted by floor within relative tolerance (1%/0.05 L first, 10%/0.2 L last)."""
    order = sorted(grid, key=lambda g: (g["rel"], g["floor_l"]))
    for a, b in zip(order, order[1:]):
        if b["agree_pct"] - a["agree_pct"] < 1.0:
            return a
    return order[-1]


def build(cases: list[Case], rel: float, floor: float) -> list[dict]:
    rows = []
    for c in cases:
        if not in_scope(c) or c.litres is None:
            continue
        r = read(c.description)
        if r["readable"] and not agrees(r["litres"], c.litres, rel, floor):
            rows.append({"case_id": c.case_id, "implied_l": r["litres"], "recorded_l": c.litres, "diff_l": round(r["litres"] - c.litres, 3),
                         "pairs": r["pairs"], "spans": r["spans"]})
    return rows
