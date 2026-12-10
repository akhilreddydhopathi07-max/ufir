"""P19 item 5: brand, source and hazard words in the description. Design: reports/testdata/designs/brand_source_hazard.md.
Lists built from 2025 descriptions only and frozen. A flag says a word is in the (masked) description; it is not a laboratory result."""
from __future__ import annotations

import re

from .data import Case

# brand names seen before a bottle size in 5 or more 2025 cases (spelling variants folded)
BRANDS = {
    "Old Admiral": r"\bold\s+ad[a-z]*m[a-z]*ral\b", "Kerala Malted": r"\bkerala\s*mal\w*", "Bangalore Whisky": r"\bb[ae]ng[a-z]*l[a-z]*r[ue]\s+whi\w+",
    "Shot Whisky": r"\bsho[r]?t\s+whi\w+", "Sentini Special Deluxe": r"\bsentini\b", "Binnie's Super Fine": r"\bbinn\w*['’]?s?\s+super", "Classic Blue": r"\bclassic\s+blue\b",
    "Sumo Classic": r"\bsumo\b", "Royal Lancer": r"\broyal\s+lancer\b", "Good Friends": r"\bgood\s+friends\b", "Tropicana": r"\btropicana\b",
    "Officer's Choice": r"\bofficer['’]?s?\s+choice\b", "Choice Elegant": r"\bchoice\s+elegant\b", "McDowell's No.1": r"\bmc\.?\s*do\w+|\bluxury\s+supreme\b",
    "Mansion House": r"\bmansion\s+house\b", "Silver Stripes": r"\bsilver\s+stripes?\b", "Imperial Blue": r"\bimperial\s+blue\b"}
_LIQ = r"(?:liquor|whisk(?:e)?y|brandy|rum|beer|bottles?|imfl|ndpl|dpl|sale)"
_STATE = r"(?:telangana|karnataka|goa|odisha|orissa|tamil\s*nadu|pondicherry|puducherry|yanam|maharashtra|chhattisgarh|haryana|punjab|delhi|kerala(?!\s*mal))"
SOURCE = {"non-duty-paid wording": r"\bndpl\b|\bnon[\s-]*duty[\s-]*paid\b",
          "another State named with the liquor": r"\b" + _LIQ + r"\b[^.;\n]{0,40}\b" + _STATE + r"\b|\b" + _STATE + r"\b[^.;\n]{0,40}\b" + _LIQ + r"\b|\bfor\s+sale\s+in\b"}
HAZARD = {"urea": r"\burea\b", "ammonia / ammonium": r"\bammoni\w*|\bnavasaram\b", "alum": r"\balum\b|\bpatika\b", "battery / cell powder": r"\bbattery\b|\bcell\s+powder\b",
          "sedative": r"\bchloral\w*|\bdiazepam\b|\balprazolam\b", "methanol": r"\bmethanol\b|\bmethyl\s+alcohol\b", "spurious / adulterated": r"\bspurious\b|\badulterat\w*"}
KINDS = {"brand": BRANDS, "source": SOURCE, "hazard": HAZARD}
_RX = {kind: {name: re.compile(rx, re.I) for name, rx in d.items()} for kind, d in KINDS.items()}
NEG_RE = re.compile(r"\b(?:no|not|without|nil)\s+(?:[A-Za-z.]+\s+){0,2}$", re.I)


def read(description: str) -> dict:
    """{kind: {name: [(start, end)]}} for the words found, outside a negation."""
    text = description or ""
    out = {}
    for kind, rxs in _RX.items():
        for name, rx in rxs.items():
            for m in rx.finditer(text):
                if NEG_RE.search(text[max(0, m.start() - 30):m.start()]):
                    continue
                out.setdefault(kind, {}).setdefault(name, []).append(m.span())
    return out


def build(cases: list[Case]) -> list[dict]:
    rows = []
    for c in cases:
        for kind, names in read(c.description).items():
            for name, spans in names.items():
                rows.append({"case_id": c.case_id, "kind": kind, "name": name, "spans": spans})
    return rows


def tally(cases: list[Case]) -> dict:
    rows = build(cases)
    out = {"cases": len(cases)}
    for kind in KINDS:
        rs = [r for r in rows if r["kind"] == kind]
        names = {}
        for r in rs:
            names[r["name"]] = names.get(r["name"], 0) + 1
        out[kind] = {"cases_flagged": len({r["case_id"] for r in rs}), "by_name": dict(sorted(names.items(), key=lambda kv: -kv[1]))}
    return out
