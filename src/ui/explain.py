"""Plain-language wording for the review queue (P9b) — presentation only, nothing here changes a decision or a score.

Internal reason codes from resolution / triage and extraction are turned into sentences an officer can act on, and each
identity card gets a short "what agrees / what differs" comparison built from the evidence the service layer returns.
"""
from __future__ import annotations

import re

# why a card needs a person (triage impact + resolver queue reason) — (English, Telugu)
REASON_TEXT = {
    "recent case (2026)": ("Involves a recent case (2026)", "ఇటీవలి కేసు (2026) ఉంది"),
    "changes network membership": ("Decides who belongs to a detected network", "గుర్తించిన నెట్‌వర్క్‌లో ఎవరున్నారో ఇది నిర్ణయిస్తుంది"),
    "changes repeat-offender status": ("Decides whether someone is a repeat offender", "ఒకరు పునరావృత నేరస్థుడా కాదా అనేది ఇది నిర్ణయిస్తుంది"),
    "adds cases to a repeat offender": ("Would add cases to a repeat offender's record", "పునరావృత నేరస్థుడి రికార్డుకు కేసులు చేరుతాయి"),
    "queue: role_gate: witness/officer vs accused": ("One record is a witness or officer, the other an accused — these are never merged automatically",
                                                     "ఒక రికార్డు సాక్షి లేదా అధికారి, మరొకటి నిందితుడు — ఇలాంటివి స్వయంచాలకంగా ఎప్పుడూ కలపబడవు"),
    "queue: score_in_review_band": ("Similar, but not similar enough to merge automatically", "పోలిక ఉంది, కానీ స్వయంచాలకంగా కలపడానికి సరిపోదు"),
    "queue: constraint_conflict_in_cluster": ("Merging would join records with a conflicting detail, such as a different father's name",
                                              "కలిపితే విరుద్ధమైన వివరాలున్న రికార్డులు ఒకటవుతాయి (ఉదా. వేరే తండ్రి పేరు)"),
    "queue: context_strong_but_name_weak": ("Details match (village, vehicle, phone or father's name) but the names are spelled quite differently",
                                            "వివరాలు (గ్రామం, వాహనం, ఫోన్ లేదా తండ్రి పేరు) సరిపోతున్నాయి, కానీ పేర్ల స్పెల్లింగ్ చాలా వేరు"),
}

# why an extracted fact has low confidence (extraction penalties) and how it was found (extraction rule)
PENALTY_TEXT = {
    "fuzzy_cue": ("the word before the name only loosely matched a known cue", "పేరు ముందున్న పదం తెలిసిన సూచికతో కొంచెమే సరిపోలింది"),
    "cue_only_no_attributes": ("no age, village or father's name next to the name", "పేరు పక్కన వయస్సు, గ్రామం లేదా తండ్రి పేరు లేదు"),
    "no_capitalisation": ("the name is not capitalised", "పేరు పెద్ద అక్షరాలతో మొదలవలేదు"),
    "unusual_length": ("unusually long or short for a name", "పేరుకు అసాధారణ పొడవు"),
    "token_resembles_vocabulary": ("part of it looks like an ordinary word", "ఇందులో ఒక భాగం సాధారణ పదంలా ఉంది"),
}
RULE_TEXT = [
    ("mediators_list", ("named as a mediator / panch witness", "మధ్యవర్తి / పంచ సాక్షిగా పేర్కొనబడింది")),
    ("disclosure", ("named in the accused's disclosure", "నిందితుడి వెల్లడిలో పేర్కొనబడింది")),
    ("complainant", ("named as the complainant", "ఫిర్యాదుదారుగా పేర్కొనబడింది")),
    ("accused", ("named as an accused", "నిందితుడిగా పేర్కొనబడింది")),
    ("place", ("named as the place of offence", "నేర స్థలంగా పేర్కొనబడింది")),
]
STRONG = 0.95      # = the resolver's automatic-merge threshold (src/resolve/resolver.T_AUTO)
_REL = re.compile(r"^(s/o|d/o|w/o|son of|daughter of|wife of|husband|father|mother|unknown)\s+", re.I)


def _pick(pair: tuple[str, str], lang: str) -> str:
    return pair[1] if lang == "te" else pair[0]


def reason_text(code: str, lang: str = "en") -> str:
    if code in REASON_TEXT:
        return _pick(REASON_TEXT[code], lang)
    return code.replace("queue: ", "").replace("_", " ")


def penalty_text(key: str, lang: str = "en") -> str:
    return _pick(PENALTY_TEXT[key], lang) if key in PENALTY_TEXT else key.replace("_", " ")


def rule_text(rule: str, lang: str = "en") -> str:
    for k, v in RULE_TEXT:
        if k in (rule or ""):
            return _pick(v, lang)
    return ""


def match_strength(score: float, lang: str = "en") -> str:
    if score >= STRONG:
        return "బలమైన పోలిక" if lang == "te" else "Strong match"
    return "మధ్యస్థ పోలిక" if lang == "te" else "Moderate match"


def _relations(e: dict) -> list[frozenset]:
    """Father's / husband's names as token sets (Latin script only; 's/o', 'father' etc. removed)."""
    out = []
    for r in e.get("relation_names", []):
        toks = frozenset(t for t in re.findall(r"[a-z]+", _REL.sub("", r.strip()).lower()) if len(t) > 1)
        if toks:
            out.append(toks)
    return out


def _same_relation(ra: list[frozenset], rb: list[frozenset]) -> bool:
    """'Ravi' and 'Kotha Ravi' agree (one name contains the other); 'Basha' and 'Koteswara Rao' do not."""
    return any(x <= y or y <= x for x in ra for y in rb)


def _birth_years(e: dict) -> list[int]:
    out = []
    for a in e.get("ages", []):
        m = re.match(r"\s*(\d+)\s*\((\d{4})\)", a)
        if m:
            out.append(int(m.group(2)) - int(m.group(1)))
    return out


def compare(a: dict, b: dict, lang: str = "en") -> tuple[list[str], list[str]]:
    """What agrees and what differs between two persons on a card (evidence dicts from service.identity_review_cards)."""
    te = lang == "te"
    agree, differ = [], []
    sa, sb = set(a.get("spellings", [])), set(b.get("spellings", []))
    common = sa & sb
    if common:
        agree.append((f"ఒకే స్పెల్లింగ్ ({sorted(common)[0]})" if te else f"same spelling ({sorted(common)[0]})"))
    else:
        best = lambda ss_: max(ss_, key=lambda t: (t.isascii(), not t.isupper(), len(t), t)) if ss_ else "?"  # noqa: E731
        x, y = best(sa), best(sb)
        differ.append(f"స్పెల్లింగ్ వేరు ('{x}' / '{y}')" if te else f"different spelling ('{x}' vs '{y}')")
    ra, rb = _relations(a), _relations(b)
    if ra and rb:
        if _same_relation(ra, rb):
            agree.append("ఒకే తండ్రి / భర్త పేరు" if te else "same father's / husband's name")
        else:
            na = next(iter(a["relation_names"])); nb = next(iter(b["relation_names"]))
            differ.append(f"తండ్రి / భర్త పేరు వేరు ({na} / {nb})" if te else f"father's / husband's name differs ({na} vs {nb})")
    va, vb = {v.lower() for v in a.get("villages", [])}, {v.lower() for v in b.get("villages", [])}
    if va and vb:
        if va & vb:
            agree.append(f"ఒకే గ్రామం ({sorted(a['villages'])[0]})" if te else f"same village ({sorted(a['villages'])[0]})")
        else:
            differ.append(f"గ్రామం వేరు ({sorted(a['villages'])[0]} / {sorted(b['villages'])[0]})" if te
                          else f"different village ({sorted(a['villages'])[0]} vs {sorted(b['villages'])[0]})")
    shared_v = set(a.get("vehicles", [])) & set(b.get("vehicles", []))
    if shared_v:
        agree.append(f"ఒకే వాహనం ({sorted(shared_v)[0]})" if te else f"same vehicle ({sorted(shared_v)[0]})")
    ya, yb = _birth_years(a), _birth_years(b)
    if ya and yb:
        gap = min(abs(x - y) for x in ya for y in yb)
        if gap <= 2:
            agree.append("వయస్సులు సరిపోతున్నాయి" if te else "ages fit")
        else:
            differ.append(f"వయస్సులు సరిపోవడం లేదు (~{gap} ఏళ్ల తేడా)" if te else f"ages do not fit (~{gap} years apart)")
    roles_a, roles_b = set(a.get("roles", [])), set(b.get("roles", []))
    if ("accused" in roles_a) != ("accused" in roles_b):
        differ.append("ఒకరు నిందితుడు, మరొకరు సాక్షి / అధికారి" if te else "one is an accused, the other a witness / officer")
    return agree, differ


def pair_sentence(a: dict, b: dict, lang: str = "en") -> str:
    """One line for the officer, e.g. "Same vehicle (AP07BJ3085) and same village — but different spelling"."""
    agree, differ = compare(a, b, lang)
    te = lang == "te"
    if agree and differ:
        s = f"{', '.join(agree)} — {'కానీ' if te else 'but'} {', '.join(differ)}"
    elif agree:
        s = ", ".join(agree)
    elif differ:
        s = ", ".join(differ)
    else:
        s = "పోల్చడానికి వివరాలు లేవు" if te else "too few details to compare"
    return s[:1].upper() + s[1:]


def pair_conflicts(a: dict, b: dict) -> bool:
    """True when two records disagree on something other than spelling (father's name, village, age, role)."""
    _agree, differ = compare(a, b, "en")
    return any(not d.startswith("different spelling") for d in differ)


def card_badge(card: dict) -> str:
    """'mixed' when the pairs on one card point different ways (some agree, some conflict) — then each pair must be checked;
    otherwise 'strong' / 'moderate' from the resolver score (P9c)."""
    vis = [e for e in card.get("evidence", []) if e.get("person_id")]
    if len(vis) >= 3:
        verdicts = {pair_conflicts(vis[0], e) for e in vis[1:]}
        if len(verdicts) > 1:
            return "mixed"
    return "strong" if card.get("max_score", 0) >= STRONG else "moderate"


BADGE_TEXT = {"mixed": ("Mixed — check each pair", "మిశ్రమం — ప్రతి జంటను విడిగా చూడండి"), "strong": ("Strong match", "బలమైన పోలిక"),
              "moderate": ("Moderate match", "మధ్యస్థ పోలిక")}
