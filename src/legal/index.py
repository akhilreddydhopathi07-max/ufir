"""Verified statute index (data/statutes/index.json) — the ONLY source of sections the suggestion engine may emit."""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INDEX_PATH = ROOT / "data" / "statutes" / "index.json"
MAP_PATH = ROOT / "data" / "statutes" / "offence_section_map.json"

_BASE_RE = re.compile(r"^\s*(\d{1,3}[A-Z]{0,2})")
_SUB_RE = re.compile(r"\(([^()]+)\)")
_CLAUSE_START = re.compile(r"^\s*(?:\d+\s?\[)?\(?(?:[a-z]{1,2}|[ivx]{1,4}|[A-Z]|\d{1,2})\)")


def split_section(section: str) -> tuple[str, list[str]]:
    """'20(b)(ii)(B)' -> ('20', ['b', 'ii', 'B']); '7A' -> ('7A', []); '13(1)(f)' -> ('13', ['1', 'f'])."""
    m = _BASE_RE.match(section or "")
    base = m.group(1) if m else (section or "").strip()
    return base, _SUB_RE.findall(section or "")


def passages_of(text: str, min_len: int = 60) -> list[str]:
    """Clause-level passages: a new passage starts at a clause marker '(a)', '(1)', '(ii)'; short fragments are merged."""
    out, cur = [], []
    for ln in text.split("\n"):
        s = ln.strip()
        if not s:
            continue
        if _CLAUSE_START.match(s) and cur and len(" ".join(cur)) >= min_len:
            out.append(" ".join(cur)); cur = []
        cur.append(s)
    if cur:
        out.append(" ".join(cur))
    merged = []
    for p in out:
        if merged and len(merged[-1]) < min_len:
            merged[-1] = merged[-1] + " " + p
        else:
            merged.append(p)
    return merged


class StatuteIndex:
    def __init__(self, path: Path = INDEX_PATH):
        self.path = path
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        self.built = data.get("built")
        self.entries: dict[str, dict] = {e["id"]: e for e in data["entries"]}
        self.by_act_section: dict[tuple[str, str], dict] = {}
        for e in data["entries"]:
            if e.get("kind") == "quantity_notification":
                continue
            self.by_act_section[(e["act"], e["section"])] = e
        self.not_verified = data.get("not_verified", [])
        self._passages: dict[str, list[str]] = {eid: passages_of(e["text"]) for eid, e in self.entries.items()}

    # ---- lookups
    def get(self, index_id: str) -> dict | None:
        return self.entries.get(index_id)

    def lookup(self, act: str, section: str) -> dict | None:
        base, _ = split_section(section)
        return self.by_act_section.get((act, base))

    def verify(self, act: str, section: str) -> tuple[bool, str]:
        """(ok, reason). ok only if the base section is indexed for that act AND every sub-clause token written in the
        citation occurs as '(token)' in the verified text — so '7(1)(a)' is rejected when s.7 has no sub-clauses."""
        e = self.lookup(act, section)
        if e is None:
            return False, "section not in verified index"
        _, subs = split_section(section)
        for s in subs:
            if not re.search(r"\(\s*" + re.escape(s) + r"\s*\)", e["text"]):
                return False, f"sub-clause ({s}) not found in the verified text of s.{e['section']}"
        return True, "verified"

    def passages(self, index_id: str) -> list[str]:
        return self._passages.get(index_id, [])

    def all_passages(self) -> list[tuple[str, int, str]]:
        return [(eid, i, p) for eid, ps in self._passages.items() for i, p in enumerate(ps)]

    def quantity_bands(self, key: str) -> dict | None:
        e = self.entries.get(key)
        if not e or e.get("kind") != "quantity_notification":
            return None
        return {"small_grams": e["small_quantity_grams"], "commercial_grams": e["commercial_quantity_grams"], "index_id": e["id"], "url": e["source"]["url"]}


def load_map(path: Path = MAP_PATH) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))
