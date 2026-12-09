"""Section-of-law normaliser for register cells (P13 item 3): every spelling -> Act + section + clause.

    "u/s 7-B r/w 8-B of AP Prohibition Act, 1995"            -> PA 7B r/w 8B
    "u/s - r/w 7 (B) r/w 8(B), 7B r/w 8A of AP Prohibition…" -> PA 7B r/w 8B · PA 7B r/w 8A
    "u/s 7 r/w 8(a) of AP Prohibition Act, 1995"             -> PA 7 r/w 8(a)        (clause (a) of section 8, not section 8A)

How "8(a)" vs "8A" is decided - from the verified statute text, never by guess:
  * written with a hyphen or an attached capital ("8-A", "8A")  -> the lettered section 8A;
  * written in parentheses ("8(a)", "7 (B)"): if the section has such a clause in the verified index it is that clause; if it
    has none but a lettered section exists (s.7 has no clauses, s.7B exists) it is the lettered section;
  * when both readings exist (s.8 has clause (a) AND s.8A exists) the partner section decides: 7B pairs with 8A / 8B (their
    text says "in contravention of section 7-B"), 7 and 7A pair with clauses of s.8. Such citations are marked `ambiguous`.
Rules and orders (licence rules, IMFL permit rules, toddy rules, Gur Order) are recognised and listed, not resolved to text.
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from functools import lru_cache

ACTS = [("A.P. Prohibition Act, 1995", "PA", r"AP Prohibition Act,? 1995"),
        ("A.P. Excise Act, 1968", "EA", r"AP Excise Act,? 1968"),
        ("NDPS Act, 1985", "NDPS", r"NDPS Act,? 1985"),
        ("A.P. Intoxicating Liquors (Prohibition of Advertisements) Act, 1978", "ADV", r"AP Intoxicating Liquors \(Prohibition of Advertisements\) Act,? 1978")]
SHORT = {a: s for a, s, _ in ACTS}
RULE_FAMILIES = [("IMFL import, export and transport permit rules, 2005", r"Import, Export and Transport", "not supplied"),
                 ("Toddy licence rules, 2007", r"Toddy", "not supplied"),
                 ("Shop licence rules, 2024 (G.O.Ms 210)", r"by Shops? and Conditions", "supplied, not yet indexed"),
                 ("Bar licence rules (G.O.Ms 276)", r"by Bar and Conditions", "supplied, not yet indexed"),
                 ("In-house licence rules, 2005", r"In-house", "not supplied"),
                 ("Gur (Regulation of Use) Order, 1968", r"(?i)gur \(regulation", "not supplied")]
_RULE_PATTERNS = [
    r"(?:Rules?\s+[\d(),\s]*(?:\(clause \d+\)\s*)?(?:and\s+\d+\s*)?,?\s*)+of\s+[Tt]he Andhra Pradesh Excise \((?P<t1>.+?)\) Rules,? \d{4}",
    r"Clause \d+ of The (?P<t2>Gur \(Regulation of Use\)) Order,? 1968",
    r"\d+\s+(?P<t3>GUR \(Regulation of use\)) order,? 1968",
    r"(?:r/w\.?\s*)?[Rr]ule\s+\d+(?:\s*\(clause \d+\))?(?:\s*(?:and|,)\s*\d+)*",
]
_TOKEN_RE = re.compile(r"^(\d{1,3})\s*-?\s*([A-Z])?\s*((?:\(\s*[^()]*\s*\)\s*)*)$")


@dataclass
class Citation:
    act: str | None
    section: str                 # index style: "7B", "8(a)", "34(1)(i)", "20(b)(ii)(C)"
    base: str                    # "7B", "8", "34", "20"
    clauses: list = field(default_factory=list)
    raw: str = ""
    ambiguous: bool = False      # both a clause and a lettered section exist; resolved by the partner section
    in_index: bool | None = None

    @property
    def key(self) -> str:
        return f"{SHORT.get(self.act, '?')} {self.section}"


@dataclass
class Parsed:
    raw: str
    charges: list = field(default_factory=list)       # list[list[Citation]] - one inner list per "X r/w Y" group
    rules: list = field(default_factory=list)         # dicts: family, status, raw
    unparsed: list = field(default_factory=list)

    @property
    def citations(self) -> list:
        seen, out = set(), []
        for g in self.charges:
            for c in g:
                if (c.act, c.section) not in seen:
                    seen.add((c.act, c.section)); out.append(c)
        return out

    @property
    def charge_keys(self) -> list[str]:
        return [f"{SHORT.get(g[0].act, '?')} " + " r/w ".join(c.section for c in g) for g in self.charges if g]

    @property
    def pattern(self) -> str:
        """One canonical string for the whole cell - what the cross-station consistency view groups by."""
        parts = sorted(dict.fromkeys(self.charge_keys))
        parts += sorted({"+ " + r["family"] for r in self.rules})
        return " · ".join(parts) if parts else "(no section parsed)"

    @property
    def pattern_base(self) -> str:
        """Section-level pattern: clauses and rules dropped, "34(a) r/w 34(1)(i)" -> "EA 34". Two stations that differ only in
        how precisely they cite a clause get the same value; this is what stations are compared on."""
        parts = []
        for g in self.charges:
            if not g:
                continue
            bases = list(dict.fromkeys(c.base for c in g))
            parts.append(f"{SHORT.get(g[0].act, '?')} " + " r/w ".join(bases))
        parts = sorted(dict.fromkeys(parts))
        return " · ".join(parts) if parts else ("(rules or orders only)" if self.rules else "(no section parsed)")

    def to_json(self) -> dict:
        return {"raw": self.raw, "charges": [[asdict(c) for c in g] for g in self.charges], "rules": self.rules, "unparsed": self.unparsed,
                "pattern": self.pattern}


@lru_cache(maxsize=1)
def _index():
    from ..legal.index import StatuteIndex
    return StatuteIndex()


def _has_clause(act: str, base: str, letter: str) -> bool:
    e = _index().by_act_section.get((act, base))
    return bool(e) and bool(re.search(r"\(\s?" + re.escape(letter.lower()) + r"\s?\)", e["text"]))


def _has_section(act: str, base: str) -> bool:
    return (act, base) in _index().by_act_section


def _split_outside_parens(text: str, seps: str) -> list[tuple[str, str]]:
    """Split on any separator char in `seps` that is outside parentheses. Returns (piece, separator that preceded it)."""
    out, depth, cur, prev = [], 0, [], ""
    for ch in text:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)
        if ch in seps and depth == 0:
            out.append(("".join(cur), prev)); cur, prev = [], ch
        else:
            cur.append(ch)
    out.append(("".join(cur), prev))
    return out


def _token(tok: str, act: str | None):
    """-> (number, suffix letter or None, [clauses], single parenthesised letter still to be resolved or None)."""
    t = tok.strip().strip(".").strip()
    m = _TOKEN_RE.match(t)
    if not m:
        return None
    num, suf, rest = m.group(1), m.group(2), m.group(3) or ""
    clauses = [c.strip() for c in re.findall(r"\(\s*([^()]*?)\s*\)", rest)]
    pending = None
    if not suf and len(clauses) == 1 and re.fullmatch(r"[A-Za-z]", clauses[0]):
        pending, clauses = clauses[0], []
    return num, suf, clauses, pending


def _resolve(act, num, suf, clauses, pending, partner_bases: set) -> Citation:
    amb = False
    if pending:
        clause_ok = bool(act) and _has_clause(act, num, pending)
        lettered_ok = bool(act) and _has_section(act, num + pending.upper())
        if clause_ok and lettered_ok:
            amb = True
            if "7B" in partner_bases and num == "8":       # 8A / 8B punish contraventions of 7B (verified text)
                suf = pending.upper()
            else:
                clauses = [pending.lower()]
        elif lettered_ok and not clause_ok:
            suf = pending.upper()
        else:
            clauses = [pending.lower() if pending.isupper() and clause_ok else pending]
    base = num + (suf or "")
    section = base + "".join(f"({c})" for c in clauses)
    return Citation(act=act, section=section, base=base, clauses=clauses, ambiguous=amb,
                    in_index=_has_section(act, base) if act else None)


def parse(cell: str) -> Parsed:
    raw = " ".join((cell or "").replace("\xa0", " ").split())
    P = Parsed(raw=raw)
    text = re.sub(r"^\s*u/s\b", " ", raw)
    # 1. rules and orders
    for pat in _RULE_PATTERNS:
        def take(m):
            title = next((m.groupdict().get(k) for k in ("t1", "t2", "t3") if m.groupdict().get(k)), "") or ""
            fam = next(((n, st) for n, rx, st in RULE_FAMILIES if re.search(rx, title)), ("Rule cited without naming the rules", "not identifiable"))
            nums = re.findall(r"\d+(?:\(\d+\))?", re.sub(r"Rules,? \d{4}|Order,? 1968|order,? 1968|\(clause \d+\)", "", re.sub(r"of\s+[Tt]he.*", "", m.group(0))))
            P.rules.append({"family": fam[0], "status": fam[1], "rules": nums, "raw": m.group(0).strip()})
            return " "
        text = re.sub(pat, take, text)
    # 2. act segments: the sections written before each act name
    hits = sorted((m.start(), m.end(), act) for act, _, rx in ACTS for m in re.finditer(rx, text))
    pos, segments = 0, []
    for s, e, act in hits:
        segments.append((text[pos:s], act)); pos = e
    tail = text[pos:].strip(" ,&.-")
    if tail and re.search(r"\d", tail):
        segments.append((tail, hits[-1][2] if hits else None))
    for seg, act in segments:
        seg = re.sub(r"\bof\s*$", " ", seg.strip().rstrip(",&")).strip()
        seg = re.sub(r"\bof\s*$", " ", seg).strip()
        prev_group, prev_sep = None, ""
        for piece, sep in _split_outside_parens(seg, ",&"):
            toks = [t for t in re.split(r"r/w\.?", piece) if t.strip(" -.") != ""]
            parsed = []
            for t in toks:
                pt = _token(t, act)
                if pt is None:
                    if re.search(r"\d", t):
                        P.unparsed.append(t.strip())
                    continue
                parsed.append((pt, t.strip()))
            if not parsed:
                continue
            # "7-B r/w 8-A, 8-B": a lone section after a comma continues the previous lead when it has the same number
            if sep == "," and len(parsed) == 1 and prev_group and len(prev_group) >= 2 and parsed[0][0][0] == prev_group[-1][0][0]:
                parsed = prev_group[:-1] + parsed
            bases = {num + (suf or (pend.upper() if pend and pend.isupper() and not _has_clause(act or "", num, pend) else "")) for (num, suf, cl, pend), _ in parsed}
            group = []
            for (num, suf, cl, pend), rawtok in parsed:
                c = _resolve(act, num, suf, list(cl), pend, bases - {num})
                c.raw = rawtok
                group.append(c)
            P.charges.append(group)
            prev_group, prev_sep = parsed, sep
    return P


def cited_pairs(P: Parsed, level: str = "base") -> set:
    """{(act, section)} at 'base' level (7B, 8, 34) or 'full' level (8(a), 34(1)(i))."""
    return {(c.act, c.base if level == "base" else c.section) for c in P.citations if c.act}
