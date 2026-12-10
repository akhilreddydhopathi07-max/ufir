"""Look up passages in the Department-supplied index and the verified index. Passages come back word for word, with their
document, section or page and a label saying which index they are from. Nothing is generated or summarised."""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

from .build import LABEL, OUT

ROOT = Path(__file__).resolve().parents[2]
VERIFIED = ROOT / "data" / "statutes" / "index.json"
VERIFIED_LABEL = "verified index"
ACT_WORDS = [("APEA_1968", r"\bexcise\b|\bapea\b"), ("APPA_1995", r"\bprohibition\b|\bappa\b"), ("NDPS_1985", r"\bndps\b|\bnarcotic\w*|\bganja\b"),
             ("BNSS_2023", r"\bbnss\b|nagarik\s+suraksha"), ("BNS_2023", r"\bbns\b|nyaya\s+sanhita"), ("IPC_1860", r"\bipc\b|penal\s+code"),
             ("GO_MS210_2024", r"\bshop\s+(?:licen[cs]e\s+)?rules?\b|selling\s+by\s+shop|g\.?o\.?\s*ms\.?\s*(?:no\.?\s*)?210\b"),
             ("GO_MS276_2025", r"\bbar\s+(?:licen[cs]e\s+)?rules?\b|selling\s+by\s+bar|g\.?o\.?\s*ms\.?\s*(?:no\.?\s*)?276\b")]
# a letter belongs to the number only when attached or hyphenated ("7A", "8-B"), never a following word ("29 of")
NUM_RE = re.compile(r"(?i)\b(?:section|sec\.?|s\.|u/s\.?|rule)\s*(\d{1,3}(?:\s?-\s?[A-Za-z]{1,2}|[A-Za-z]{1,2})?)\b")
TOPIC_ON = True          # set False (or UFIR_FEATURES_OFF=rules_topic) if the topic test misses its bar


def _num(s: str) -> str:
    return re.sub(r"[\s-]", "", s).upper()


@lru_cache(maxsize=4)
def _load(dept_path: str, dept_mtime: float, ver_mtime: float) -> tuple:
    entries = []
    if VERIFIED.exists():
        for e in json.loads(VERIFIED.read_text(encoding="utf-8")).get("entries", []):
            entries.append({"id": e["id"], "doc": e["id"].split(":")[0], "doc_title": e.get("act", ""), "kind": "section", "number": _num(str(e.get("section", ""))),
                            "title": e.get("title", ""), "text": e.get("text", ""), "page": None, "file": None, "label": VERIFIED_LABEL, "note": ""})
    p = Path(dept_path)
    if p.exists():
        for e in json.loads(p.read_text(encoding="utf-8")).get("entries", []):
            entries.append({**e, "number": _num(e["number"]) if e["kind"] in ("section", "rule") else e["number"], "label": LABEL})
    return tuple(entries)


def entries(dept_path: Path | None = None) -> tuple:
    p = Path(dept_path or OUT)
    return _load(str(p), p.stat().st_mtime if p.exists() else 0.0, VERIFIED.stat().st_mtime if VERIFIED.exists() else 0.0)


def has_department_index(dept_path: Path | None = None) -> bool:
    return Path(dept_path or OUT).exists()


def parse(question: str) -> dict:
    q = question or ""
    acts = [a for a, rx in ACT_WORDS if re.search(rx, q, re.I)]
    if any(a.startswith("GO_") for a in acts):               # "rule 40 of the shop licence rules made under the Excise Act": the rules are meant
        acts = [a for a in acts if a.startswith("GO_")]
    m = NUM_RE.search(q)
    return {"acts": acts, "number": _num(m.group(1)) if m else None}


@lru_cache(maxsize=4)
def _tfidf(key: tuple):
    from sklearn.feature_extraction.text import TfidfVectorizer
    ents = _load(*key)
    docs = [(e["title"] + ". ") * 3 + e["text"] for e in ents]
    vec = TfidfVectorizer(lowercase=True, ngram_range=(1, 2), sublinear_tf=True, stop_words="english", min_df=1)
    return vec, vec.fit_transform(docs)


def search(question: str, k: int = 3, dept_path: Path | None = None) -> dict:
    """-> {"mode": "number" | "topic" | "none", "passages": [entry + "score"], "parsed": {...}}"""
    ents = entries(dept_path)
    p = parse(question)
    if p["number"]:
        hits = [e for e in ents if e["kind"] in ("section", "rule") and e["number"] == p["number"] and (not p["acts"] or e["doc"] in p["acts"])]
        if not p["acts"]:                                    # no Act or rules named: sections of the Acts, not rules of a licence
            hits = [e for e in hits if e["kind"] == "section"] or hits
        hits.sort(key=lambda e: (e["label"] != VERIFIED_LABEL, not e["doc"].startswith("AP"), e["doc"]))      # verified text first, then the State Acts
        if hits:
            return {"mode": "number", "passages": [{**e, "score": 1.0} for e in hits[:k]], "parsed": p}
    if not TOPIC_ON or not ents:
        return {"mode": "none", "passages": [], "parsed": p}
    pth = Path(dept_path or OUT)
    key = (str(pth), pth.stat().st_mtime if pth.exists() else 0.0, VERIFIED.stat().st_mtime if VERIFIED.exists() else 0.0)
    vec, X = _tfidf(key)
    from sklearn.metrics.pairwise import linear_kernel
    sims = linear_kernel(vec.transform([question]), X)[0]
    order = sorted(range(len(ents)), key=lambda i: (-sims[i], ents[i]["label"] != VERIFIED_LABEL, ents[i]["id"]))
    out, seen = [], set()
    for i in order:
        e = ents[i]
        if sims[i] <= 0 or (p["acts"] and e["doc"] not in p["acts"]) or (e["doc"], e["number"]) in seen:
            continue
        seen.add((e["doc"], e["number"]))                    # the same section from both indexes is shown once (verified text first)
        out.append({**e, "score": round(float(sims[i]), 3)})
        if len(out) == k:
            break
    return {"mode": "topic" if out else "none", "passages": out, "parsed": p}


RULE_FAMILY_DOC = {"Shop licence rules, 2024 (G.O.Ms 210)": "GO_MS210_2024", "Bar licence rules (G.O.Ms 276)": "GO_MS276_2025"}


def resolve_citation(family: str, rules: list, dept_path: Path | None = None) -> list:
    """A rule citation of the register (its family and rule numbers, P13) -> the index entries it resolves to, if the rules were supplied."""
    doc = RULE_FAMILY_DOC.get(family)
    if not doc:
        return []
    want = {re.match(r"\d+", str(r)).group(0) for r in rules or [] if re.match(r"\d+", str(r))}
    return [e for e in entries(dept_path) if e["doc"] == doc and e["kind"] == "rule" and e["number"] in want]


def evaluate(questions: list[dict], dept_path: Path | None = None) -> dict:
    res = {"number": {"n": 0, "first": 0, "top3": 0}, "topic": {"n": 0, "first": 0, "top3": 0}}
    for q in questions:
        got = [(e["doc"], e["number"]) for e in search(q["q"], 3, dept_path)["passages"]]
        want = tuple(q["expect"].split(":"))
        r = res[q["kind"]]
        r["n"] += 1
        r["first"] += bool(got) and got[0] == want
        r["top3"] += want in got
    return res
