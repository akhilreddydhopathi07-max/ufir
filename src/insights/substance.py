"""P18 item 5: the description names two or more substances but the itemised cell lists one.
Design: reports/testdata/designs/substance_check.md. The word list below was built from 2025 descriptions only and is frozen.

One change from the design, stated in the report: duty-paid and non-duty-paid liquor and beer are one class here ("bottled
liquor / beer"), because brand and drink words (whisky, brandy, beer) cannot tell the two apart."""
from __future__ import annotations

import re

from .data import Case

CLASSES = {
    "illicit":  ("Illicitly distilled liquor", r"\bi\.?\s?d\.?\s?(?:liquor|arrack)|\billicit(?:ly)?\s+distilled|\barrack\b|\bnatu\s*sara\b"),
    "wash":     ("Fermented jaggery wash", r"\bf\.?\s?j\.?\s?wash|\bjaggery\s+wash|\bfermented\s+wash|\bwash\b"),
    "bottled":  ("Bottled liquor / beer", r"\bwhisk(?:e)?y\b|\bbrandy\b|\brum\b|\bvodka\b|\bgin\b|\bwine\b|\bbeer\b|\bimfl\b|\bn?dpl\b|\b(?:non[\s-]*)?duty[\s-]*paid\b"),
    "toddy":    ("Toddy", r"\btoddy\b|\bkallu\b"),
    "spirit":   ("Spirit", r"\brectified\s+spirit\b|\br\.\s?s\.?\b|\bspirit\b"),
    "jaggery":  ("Black jaggery", r"\bblack\s+jaggery\b|\bbellam\b|\bjaggery\b(?!\s+wash)"),
    "ganja":    ("Ganja / narcotics", r"\bganja\b|\bcannabis\b"),
}
ITEM_CLASS = {"Illicitly Distilled - Liquor": "illicit", "Fermented Jaggery Wash": "wash", "Duty Paid - Liquor": "bottled", "Duty Paid - Beer": "bottled",
              "Non-Duty Paid - Liquor": "bottled", "Non-Duty Paid - Beer": "bottled", "Public Consumption": "bottled", "Black Jaggery": "jaggery",
              "Dry Ganja": "ganja", "Narcotics Drugs & Psychotropic Substances": "ganja", "Toddy Samples - TCS": "toddy", "Toddy Samples - TFT": "toddy",
              "Rectified Spirit": "spirit"}
_RX = {k: re.compile(v[1], re.I) for k, v in CLASSES.items()}
NEG_RE = re.compile(r"\b(?:no|not|without|nil)\s+(?:[A-Za-z.]+\s+){0,2}$", re.I)
# "... for the manufacture of ID liquor", "used to prepare ...": the substance is named as a purpose, not as something seized
SOURCE_RE = re.compile(r"\b(?:for|to)\s+(?:the\s+)?(?:manufactur\w*|prepar\w*|distil\w*|mak\w*|produc\w*)\s+(?:of\s+)?(?:the\s+)?$|\b(?:useful|used|meant|intended)\s+for\s+(?:[A-Za-z]+\s+){0,2}$", re.I)
# "in empty whisky bottles", "filled in beer bottles": the bottle is a container for something else
CONTAINER_BEFORE = re.compile(r"\b(?:empty|in|into)\s+(?:[A-Za-z]+\s+){0,2}$", re.I)
CONTAINER_AFTER = re.compile(r"^\s*(?:[A-Za-z]+\s+){0,1}(?:bottles?|tins?|cans?)\b", re.I)


def named(description: str) -> dict:
    """{class: [(start, end), ...]} for the classes the description names as seized."""
    text = description or ""
    out = {}
    for k, rx in _RX.items():
        for m in rx.finditer(text):
            before = text[max(0, m.start() - 40):m.start()]
            if NEG_RE.search(before) or SOURCE_RE.search(before):
                continue
            if k == "bottled" and CONTAINER_BEFORE.search(before) and CONTAINER_AFTER.search(text[m.end():m.end() + 30]):
                continue
            if k == "spirit" and "rectified" not in m.group(0).lower() and not re.search(r"\b(?:lts?|ltrs?|lit(?:er|re)s?)\s+(?:of\s+)?$", before, re.I):
                continue                                      # a bare "spirit" counts only as a quantity of spirit
            out.setdefault(k, []).append(m.span())
    return out


def item_classes(c: Case) -> set:
    return {ITEM_CLASS.get(i.get("item")) for i in c.items} - {None}


def check(c: Case) -> dict | None:
    if not c.items or any(ITEM_CLASS.get(i.get("item")) is None for i in c.items):
        return None                                          # an item this check has no class for: not judged
    listed = item_classes(c)
    if len(listed) != 1:
        return None
    n = named(c.description)
    if len(n) < 2:
        return None
    extra = sorted(set(n) - listed)
    if not extra:
        return None
    return {"case_id": c.case_id, "listed": sorted(listed)[0], "named": sorted(n), "not_listed": extra,
            "spans": sorted(s for k in extra for s in n[k])}


def tally(cases: list[Case]) -> dict:
    judged = [c for c in cases if c.items and all(ITEM_CLASS.get(i.get("item")) for i in c.items) and len(item_classes(c)) == 1]
    flags = [f for f in (check(c) for c in cases) if f]
    pairs = {}
    for f in flags:
        for x in f["not_listed"]:
            key = f"{f['listed']} listed, {x} also named"
            pairs[key] = pairs.get(key, 0) + 1
    return {"cases": len(cases), "judged_one_class_itemised": len(judged), "flagged": len(flags),
            "flagged_pct_of_judged": round(100 * len(flags) / len(judged), 1) if judged else None, "by_pair": dict(sorted(pairs.items(), key=lambda kv: -kv[1]))}


def build(cases: list[Case]) -> list[dict]:
    return [f for f in (check(c) for c in cases) if f]
