"""Ask u-FIR — a query assistant without a language model (P9c, O5).

Seven question types, asked in English, transliterated Telugu or Telugu script, recognised with patterns and fuzzy keyword
matching (rapidfuzz), so typos and mixed-language questions still work:

    cases_against      "cases against Chintala Bhaskar" · "Bhaskar meeda kesulu" · "చ. భాస్కర్ పై కేసులు"
    linked_to          "who is linked to vehicle AP07BJ3085" · "phone 6860765265 evaridi"
    cases_in_place     "cases in Machilipatnam between 2021 and 2023" · "Krishna district lo 2024 kesulu"
    repeat_offenders   "repeat offenders in my jurisdiction" · "malli malli nerasthulu"
    sections_for_case  "sections suggested for MTM_2021_002"
    my_pending         "my pending review items" · "naa pending panulu"
    network_of         "network of Kakarla Siva" · "Kakarla Siva mutha"

Every answer is assembled ONLY from src/service.py functions called as the asking officer, so the role filter applies before
anything is retrieved. Every answer lists the case ids / documents / facts it used; matches outside the officer's jurisdiction
come back only as "a linked record exists in <district>; request access from the District office" (or "… in another station in <district> district …" for the user's own district). Every question and its
answer are written to the hash-chained audit log. Free-form questions are the LLM upgrade path for the pilot: an on-premise model
would answer from exactly what these same scoped calls return.
"""
from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass, field

from rapidfuzz import fuzz

from .. import service as S
from ..audit import log as audit
from ..ingest.jurisdiction import load_jurisdictions, station_code_from_case_id

INTENTS = ("cases_against", "linked_to", "cases_in_place", "repeat_offenders", "sections_for_case", "my_pending", "network_of")

# keywords per intent — English, transliterated Telugu, Telugu script (fuzzy-matched, so small typos still count)
KEYWORDS = {
    "repeat_offenders": ["repeat offender", "repeat offenders", "habitual offender", "repeaters", "malli malli", "punaravruta", "punaravrutha",
                         "పునరావృత", "మళ్లీ మళ్లీ"],
    "my_pending": ["pending review", "my pending", "review items", "pending items", "to review", "naa pending", "pending panulu", "pending",
                   "పెండింగ్", "సమీక్ష"],
    "network_of": ["network of", "network", "gang", "associates of", "mutha", "muta", "mutha sabhyulu", "ముఠా", "నెట్‌వర్క్"],
    "sections_for_case": ["sections suggested", "sections for", "section for", "sections", "sekshanlu", "sections enti", "సెక్షన్లు", "సెక్షన్"],
    "linked_to": ["linked to", "who used", "who owns", "owner of", "vehicle", "phone", "mobile", "number", "vahanam", "vaahanam", "bandi", "evaridi",
                  "వాహనం", "ఫోన్", "నంబరు"],
    "cases_in_place": ["cases in", "cases at", "between", "lo kesulu", "lo cases", "kesulu", "లో కేసులు"],
    "cases_against": ["cases against", "case against", "cases of", "cases on", "meeda kesulu", "pai kesulu", "meeda cases", "kesulu", "పై కేసులు",
                      "మీద కేసులు", "కేసులు"],
}
STOP = {"cases", "case", "against", "of", "on", "in", "the", "a", "an", "for", "who", "is", "are", "show", "me", "list", "all", "please", "find",
        "network", "gang", "associates", "mutha", "muta", "meeda", "pai", "kesulu", "kesu", "lo", "naa", "my", "what", "which", "get", "tell",
        "పై", "మీద", "కేసులు", "కేసు", "ముఠా", "నెట్‌వర్క్", "యొక్క", "sabhyulu", "evaru", "enti", "and", "with", "about", "person", "accused"}
MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}
CASE_RE = re.compile(r"\b([A-Z]{2,5}(?:_[A-Z])?_\d{4}_\d{3,5}[a-z]?)\b", re.I)   # P13: register crime numbers run to 4 digits
VEHICLE_RE = re.compile(r"\b([A-Z]{2})[\s-]?(\d{1,2})[\s-]?([A-Z]{1,3})[\s-]?(\d{3,4})\b", re.I)
PHONE_RE = re.compile(r"(?:\+?91[\s-]?)?\b([6-9]\d{4}[\s-]?\d{5})\b")
EXAMPLES = {
    "cases_against": ["cases against Chintala Bhaskar", "Bhaskar meeda kesulu", "చ. భాస్కర్ పై కేసులు"],
    "linked_to": ["who is linked to vehicle AP07BJ3085", "phone 6860765265 evaridi"],
    "cases_in_place": ["cases in Machilipatnam between 2021 and 2023", "Krishna district lo 2024 kesulu"],
    "repeat_offenders": ["repeat offenders in my jurisdiction", "malli malli nerasthulu"],
    "sections_for_case": ["sections suggested for MTM_2021_002"],
    "my_pending": ["my pending review items", "naa pending panulu"],
    "network_of": ["network of Kakarla Siva", "Kakarla Siva mutha"],
}
LABEL = {"cases_against": ("Cases against a person (any spelling or script)", "ఒక వ్యక్తిపై కేసులు (ఏ స్పెల్లింగ్ / లిపిలోనైనా)"),
         "linked_to": ("Persons linked to a vehicle or phone number", "వాహనం / ఫోన్ నంబరుతో అనుసంధానమైన వ్యక్తులు"),
         "cases_in_place": ("Cases in a station or district between dates", "స్టేషన్ / జిల్లాలో తేదీల మధ్య కేసులు"),
         "repeat_offenders": ("Repeat offenders in my jurisdiction", "నా పరిధిలో పునరావృత నేరస్థులు"),
         "sections_for_case": ("Sections suggested for a case", "ఒక కేసుకు సూచించిన సెక్షన్లు"),
         "my_pending": ("My pending review items", "నా పెండింగ్ సమీక్షలు"),
         "network_of": ("Network of a person", "ఒక వ్యక్తి నెట్‌వర్క్")}


# ---- P13: questions answered from the register's structured columns (test-data store only)
REGISTER_INTENTS = ("register_seizures", "register_counts", "top_hotspots", "charging_practice")
REGISTER_KEYWORDS = {
    "register_seizures": ["seized", "seizure", "seizures", "litres", "liters", "ltrs", "quantity", "how much", "contraband", "kgs"],
    "register_counts": ["how many", "number of cases", "count of cases", "cases by", "case count", "total cases", "cases registered", "cases booked"],
    "top_hotspots": ["hotspot", "hotspots", "hot spot", "hot spots"],
    "charging_practice": ["charged", "charging", "which sections are used", "sections used for", "how is", "how are"],
}
NATURE_KEYWORDS = [("Illicitly Distilled - Liquor", ["illicitly distilled", "id liquor", "idl", "arrack", "natu sara", "naatu saara"]),
                   ("Fermented Jaggery Wash", ["jaggery wash", "fj wash", "wash"]),
                   ("Non-Duty Paid - Liquor", ["non-duty paid", "non duty paid", "ndpl"]),
                   ("Duty Paid - Liquor", ["duty paid", "dpl", "imfl"]),
                   ("Public Consumption", ["public consumption", "drinking in public", "consumption"]),
                   ("Dry Ganja", ["ganja"]), ("Black Jaggery", ["black jaggery"])]
REGISTER_EXAMPLES = {
    "register_counts": ["how many cases in my station in 2026", "cases by offence type in 2025", "number of cases by month"],
    "register_seizures": ["how many litres were seized by station in 2025", "ID liquor seized in 2026", "seizures by offence type"],
    "repeat_offenders": ["repeat offenders in my jurisdiction"],
    "top_hotspots": ["top hotspots in my jurisdiction", "hotspots for fermented jaggery wash"],
    "charging_practice": ["how is illicitly distilled liquor charged"],
    "sections_for_case": ["sections suggested for ELR_2025_012"],
    "cases_in_place": ["cases in Eluru between 2025 and 2026"],
    "cases_against": ["cases against Test Accused-123"],
}
REGISTER_LABEL = {
    "register_counts": ("Cases by station, offence type or period (register)", "స్టేషన్, నేర రకం లేదా కాలం వారీగా కేసులు (రిజిస్టర్)"),
    "register_seizures": ("Seizures by station, offence type or period (register)", "స్టేషన్, నేర రకం లేదా కాలం వారీగా స్వాధీనాలు (రిజిస్టర్)"),
    "top_hotspots": ("Ranked hotspots in my jurisdiction", "నా పరిధిలో ర్యాంక్ చేసిన హాట్‌స్పాట్‌లు"),
    "charging_practice": ("How an offence type was charged (for legal-cell review)", "ఒక నేర రకానికి ఏ సెక్షన్లు వాడారు (న్యాయ విభాగం సమీక్ష కోసం)"),
}


# ---- P20: the text of an Act or a Government Order (the rules assistant). Passages are returned word for word; nothing is generated.
RULE_ASK_RE = re.compile(r"(?i)\b(?:what\s+does\s+(?:section|sec\.?|s\.|rule|the\s+(?:a\.?p\.?\s+)?(?:excise|prohibition|ndps))|text\s+of\s+(?:section|sec\.?|s\.|rule)|"
                         r"rules?\s+(?:on|for|about)\b|law\s+on\b|provisions?\s+(?:on|for|about)\b)")
RULE_EXAMPLES = ["what does section 59 of the Excise Act say", "text of section 23 of the Prohibition Act", "rule on compounding an offence under the excise act"]
LABEL["rule_lookup"] = ("Text of a section, rule or order (word for word)", "సెక్షన్, నియమం లేదా ఉత్తర్వు పాఠ్యం (యథాతథంగా)")
REGISTER_EXAMPLES["rule_lookup"] = RULE_EXAMPLES
EXAMPLES["rule_lookup"] = RULE_EXAMPLES


def _parse_rules(q: str) -> "Parsed | None":
    """A rules question: it asks for the text of a numbered section of a named Act, or says "rule on ...". Never a case question."""
    from ..insights import registry
    if CASE_RE.search(q) or not registry.enabled("rules"):
        return None
    from ..rules import search as RS
    p = RS.parse(q)
    if RULE_ASK_RE.search(q) or (p["number"] and p["acts"] and re.search(r"(?i)\b(?:section|sec\.?|rule)\b", q)):
        return Parsed("rule_lookup", {"number": p["number"], "acts": p["acts"]}, 100)
    return None


def _a_rule_lookup(user, slots, lang, out):
    """The passages themselves go in out["items"] (shown, not logged); out["lines"] holds only their references (logged)."""
    from ..rules import search as RS
    out["title"] = _t(lang, "Text as written — nothing here is generated or summarised", "యథాతథ పాఠ్యం — ఇక్కడ ఏదీ రూపొందించలేదు, సంక్షిప్తం చేయలేదు")
    r = RS.search(slots.get("query") or out["question"])       # P22: a Telugu question is searched in its English form
    if not RS.has_department_index():
        out["lines"].append(_t(lang, "The Department-supplied index has not been built on this computer (python -m src.rules.build); only the verified index was searched.",
                               "శాఖ అందించిన సూచిక ఈ కంప్యూటర్‌లో తయారు కాలేదు (python -m src.rules.build); ధృవీకరించిన సూచికలో మాత్రమే వెతికాం."))
    if not r["passages"]:
        out["lines"].append(_t(lang, "No passage found. Try the Act and the section number.", "పాఠ్యం దొరకలేదు. చట్టం పేరు, సెక్షన్ సంఖ్యతో ప్రయత్నించండి."))
        return
    for e in r["passages"]:
        ref = f"{e['doc_title']}, " + (f"s.{e['number']} — {e['title']}" if e["kind"] == "section" else f"rule {e['number']} — {e['title']}" if e["kind"] == "rule" else e["title"])
        out["lines"].append(f"{ref} [{e['label'].split(':')[0]}]")
        out["items"].append({"passage": e["text"], "ref": ref, "label": e["label"], "note": e.get("note") or "", "file": e.get("file"), "page": e.get("page"), "mode": r["mode"]})
    out["slots"] = {**out["slots"], "mode": r["mode"], "passages": len(r["passages"])}


# ---- P22: question types for the P18 to P20 features, the scorecard and the digest (src/chat/insight_questions.py). No language model.
def _parse_insights(q: str) -> "Parsed | None":
    from . import insight_questions as IQ
    if not S.is_register():
        return None
    rq = IQ.rules_query(q) if IQ.enabled() else None          # a rules question in Telugu or in Telugu with English letters
    if rq and not CASE_RE.search(q):
        pr = _parse_rules(rq)
        if pr:
            pr.slots["query"] = rq
            return pr
    r = IQ.parse(q, CASE_RE, _find_place)
    return Parsed(r[0], r[1], 100) if r else None


def _insight_answer(intent):
    def fn(user, slots, lang, out):
        from . import insight_questions as IQ
        IQ.answer(intent, user, slots, lang, out)
    return fn


def _register_insights() -> None:
    from . import insight_questions as IQ
    for k in IQ.RULES:
        globals()["_a_" + k] = _insight_answer(k)
        REGISTER_LABEL[k] = IQ.LABEL[k]
        REGISTER_EXAMPLES[k] = IQ.EXAMPLES[k]


_register_insights()


def examples() -> dict:
    """Example questions for the store in use (the dashboard lists these when a question is not recognised)."""
    return REGISTER_EXAMPLES if S.is_register() else EXAMPLES


def label(intent: str) -> tuple[str, str]:
    return REGISTER_LABEL.get(intent) or LABEL[intent]


def _nature(q: str) -> str | None:
    ql = q.lower()
    for nature, kws in NATURE_KEYWORDS:
        if any(k in ql for k in kws):
            return nature
    return None


def _group_by(q: str, default: str) -> str:
    ql = q.lower()
    if re.search(r"by (offence|offense|type|nature|crime)|per (offence|type)|offence[- ]wise|type[- ]wise", ql):
        return "offence"
    if re.search(r"by month|per month|month[- ]wise|monthly", ql):
        return "month"
    if re.search(r"by year|per year|year[- ]wise|yearly", ql):
        return "year"
    if re.search(r"by station|per station|station[- ]wise|each station", ql):
        return "station"
    if re.search(r"by district|per district|district[- ]wise", ql):
        return "district"
    return default


def _parse_register(q: str) -> "Parsed | None":
    scores = {i: _kw_score(q, REGISTER_KEYWORDS[i]) for i in REGISTER_INTENTS}
    if CASE_RE.search(q) or not any(scores.values()):
        return None
    intent = "register_seizures" if scores["register_seizures"] else max(REGISTER_INTENTS, key=lambda i: scores[i])
    place = _find_place(q)
    start, end = _dates(q)
    slots = {"nature": _nature(q), "start": start, "end": end,
             "station": place[1] if place and place[0] == "station" else None, "district": place[1] if place and place[0] == "district" else None}
    if intent in ("register_seizures", "register_counts"):
        slots["group_by"] = _group_by(q, "offence" if (slots["station"] or re.search(r"\bmy (station|jurisdiction)\b", q.lower())) and not slots["nature"] else "station")
    return Parsed(intent, slots, scores[intent])


@dataclass
class Parsed:
    intent: str | None
    slots: dict = field(default_factory=dict)
    score: float = 0.0


# ------------------------------------------------------------------------------------------------ parsing
def _kw_score(q: str, kws: list[str]) -> float:
    ql = q.lower()
    best = 0.0
    for k in kws:
        if k in ql:
            best = max(best, 100.0 + len(k))           # exact substring beats fuzzy, longer beats shorter
        elif len(k) >= 5:
            best = max(best, fuzz.partial_ratio(k, ql) if fuzz.partial_ratio(k, ql) >= 88 else 0.0)
    return best


def _places() -> list[tuple[str, str, str]]:
    """(name, kind, key): station / district names in English and Telugu, plus station codes."""
    out = []
    for code, s in load_jurisdictions()["by_code"].items():
        out += [(s["station"], "station", code), (code, "station", code)]
        if s.get("station_te"):
            out.append((s["station_te"], "station", code))
        out.append((s["district"], "district", s["district"]))
        if s.get("district_te"):
            out.append((s["district_te"], "district", s["district"]))
    return out


def _find_place(q: str) -> tuple[str, str, bool] | None:
    """(kind, key, anchored): the best station / district named in the question; `anchored` when it reads as a place
    ("in Krishna", "Machilipatnam lo", "Krishna district") rather than, say, part of a person's name."""
    ql = q.lower()
    wants_district = bool(re.search(r"\bdistrict\b|\bjilla\b|జిల్లా", ql))
    best = None
    for name, kind, key in _places():
        n = name.lower()
        if len(n) < 3 or (len(n) <= 5 and kind == "station" and name.isupper() and not re.search(rf"\b{re.escape(n)}\b", ql)):
            continue
        m = re.search(rf"(?<![a-z]){re.escape(n)}(?![a-z])", ql)
        sc = 100 if m else (fuzz.partial_ratio(n, ql) if len(n) >= 6 else 0)
        if sc < 90:
            continue
        anchored = bool(m) and bool(re.search(rf"\b(in|at|from)\s+{re.escape(n)}|{re.escape(n)}\s*(lo\b|లో|district|station|jilla|జిల్లా)", ql))
        rank = (sc, kind == "district" if wants_district else kind == "station", len(n))
        if best is None or rank > best[0]:
            best = (rank, kind, key, anchored)
    return (best[1], best[2], best[3]) if best else None


def _dates(q: str) -> tuple[str | None, str | None]:
    ql = q.lower()
    pts = []    # (start, end) of each date expression, in order of appearance
    mon = "|".join(MONTHS)
    for m in re.finditer(rf"\b(\d{{1,2}})[/-](\d{{1,2}})[/-](20\d\d)\b|\b({mon})[a-z]*\.?\s+(20\d\d)\b|\b(20\d\d)\b", ql):
        if m.group(3):
            d = dt.date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
            pts.append((m.start(), d.isoformat(), d.isoformat()))
        elif m.group(4) and m.group(4) in MONTHS:
            y, mo = int(m.group(5)), MONTHS[m.group(4)]
            last = (dt.date(y + (mo == 12), mo % 12 + 1, 1) - dt.timedelta(days=1)).day
            pts.append((m.start(), f"{y}-{mo:02d}-01", f"{y}-{mo:02d}-{last:02d}"))
        elif m.group(6) and not (m.start() > 0 and ql[m.start() - 1] in "_/-"):
            pts.append((m.start(), f"{m.group(6)}-01-01", f"{m.group(6)}-12-31"))
    if not pts:
        return None, None
    pts.sort()
    if re.search(r"\bsince\b|\bafter\b|\bfrom\b", ql) and len(pts) == 1:
        return pts[0][1], None
    if re.search(r"\bbefore\b|\buntil\b|\btill\b", ql) and len(pts) == 1:
        return None, pts[0][2]
    return pts[0][1], pts[-1][2]


def _name_query(q: str, intent: str) -> str:
    s = q
    for k in sorted(KEYWORDS[intent] + KEYWORDS["cases_against"], key=len, reverse=True):
        s = re.sub(re.escape(k), " ", s, flags=re.I)
    toks = [t for t in re.split(r"[\s,?!;:]+", s) if t and t.lower().strip(".") not in STOP]
    return " ".join(toks).strip(" .")


def parse(question: str) -> Parsed:
    q = (question or "").strip()
    if not q:
        return Parsed(None)
    pr = _parse_rules(q)                                      # P20: the text of a section, rule or order
    if pr:
        return pr
    pi = _parse_insights(q)                                   # P22: question types for the P18 to P20 features (only when one of their own phrases matches)
    if pi:
        return pi
    if S.is_register():
        pr = _parse_register(q)
        if pr:
            return pr
    case = CASE_RE.search(q)
    veh = VEHICLE_RE.search(q) if not case else None
    phone = PHONE_RE.search(q)
    scores = {i: _kw_score(q, KEYWORDS[i]) for i in INTENTS}
    if scores["repeat_offenders"]:
        return Parsed("repeat_offenders", {}, scores["repeat_offenders"])
    if case and scores["sections_for_case"]:
        return Parsed("sections_for_case", {"case_id": case.group(1).upper()}, scores["sections_for_case"])
    if scores["my_pending"] and not (case or veh or phone):
        return Parsed("my_pending", {}, scores["my_pending"])
    if veh or (phone and scores["linked_to"]):
        if veh:
            return Parsed("linked_to", {"vehicle": "".join(veh.groups()).upper()}, 100)
        return Parsed("linked_to", {"phone": re.sub(r"\D", "", phone.group(1))}, 100)
    if scores["network_of"]:
        name = _name_query(q, "network_of")
        if name:
            return Parsed("network_of", {"name": name}, scores["network_of"])
    place = _find_place(q)
    start, end = _dates(q)
    if place and (place[2] or start or end):
        return Parsed("cases_in_place", {"place_kind": place[0], "place": place[1], "start": start, "end": end}, 100)
    if case:
        return Parsed("sections_for_case", {"case_id": case.group(1).upper()}, 50)
    if scores["cases_against"]:
        name = _name_query(q, "cases_against")
        if name:
            return Parsed("cases_against", {"name": name}, scores["cases_against"])
    return Parsed(None)


# ------------------------------------------------------------------------------------------------ answers (service layer only)
def _t(lang: str, en: str, te: str, **kw) -> str:
    return (te if lang == "te" else en).format(**kw)


def _stub_lines(stubs: list[dict], lang: str) -> list[str]:
    return [s["message_te"] if lang == "te" else s["message"] for s in stubs]


def answer(user: S.User, question: str, lang: str = "en", log: bool = True) -> dict:
    p = parse(question)
    out = {"question": question, "intent": p.intent, "recognised": p.intent is not None, "slots": p.slots, "lines": [], "items": [],
           "sources": {"cases": [], "documents": [], "facts": []}, "restricted": []}
    if p.intent is None:
        out["title"] = _t(lang, "Question not recognised — u-FIR answers these kinds of question:", "ప్రశ్న అర్థం కాలేదు — u-FIR ఈ రకాల ప్రశ్నలకు జవాబిస్తుంది:")
        out["examples"] = examples()
    else:
        globals()["_a_" + p.intent](user, p.slots, lang, out)
    out["sources"]["cases"] = sorted(set(out["sources"]["cases"]))
    for k in ("facts", "documents"):
        out["sources"][k] = sorted(set(out["sources"][k]))
    out["restricted"] = list({r["district"]: r for r in out["restricted"]}.values())      # one line per district
    assert all(user.sees(c) for c in out["sources"]["cases"]), "an answer cited a case outside the user's jurisdiction"
    if log:
        out["audit_seq"] = _log(user, out)
    return out


def _best(user, persons: list[dict]) -> list[dict]:
    """The closest spelling matches only (within 0.05 of the best score)."""
    if not persons:
        return []
    top = max(p["score"] for p in persons)
    return [p for p in persons if p["score"] >= top - 0.05]


def _a_cases_against(user, slots, lang, out):
    r = S.search_persons(user, slots["name"], limit=10)
    out["title"] = _t(lang, "Cases against the matching person(s) in your jurisdiction", "మీ పరిధిలో సరిపోలిన వ్యక్తి(ల)పై కేసులు")
    best = _best(user, r["persons"])
    accused = [p for p in best if "accused" in p["roles"]]
    for p in (accused or best)[:5]:
        info = S.get_person(user, p["person_id"])
        acc = [c for c in info["cases"] if "accused" in c["roles"]]
        other = [c for c in info["cases"] if "accused" not in c["roles"]]
        out["items"].append({"person_id": p["person_id"], "name": p["name"], "spellings_matched": p["matched_spellings"],
                             "accused_in": [c["case_id"] for c in acc], "other_roles_in": [c["case_id"] for c in other]})
        out["lines"].append(_t(lang, "{n} ({pid}): accused in {k} case(s) — {cases}", "{n} ({pid}): {k} కేసు(ల)లో నిందితుడు — {cases}",
                               n=p["name"], pid=p["person_id"], k=len(acc), cases=", ".join(c["case_id"] for c in acc) or "—"))
        if other:
            out["lines"].append(_t(lang, "    also named in other roles: {cases}", "    ఇతర పాత్రల్లో: {cases}",
                                   cases=", ".join(f"{c['case_id']} ({', '.join(c['roles'])})" for c in other)))
        out["sources"]["cases"] += [c["case_id"] for c in info["cases"]]
        out["sources"]["facts"] += [fid for fid, c, _r, _n in S._idx()["mentions"].get(p["person_id"], []) if user.sees(c)]
        out["restricted"] += info["linked_elsewhere"]
    out["restricted"] += r["restricted"]
    if not r["persons"]:
        out["lines"].append(_t(lang, "No matching person in your jurisdiction.", "మీ పరిధిలో సరిపోలిన వ్యక్తి లేరు."))


def _a_linked_to(user, slots, lang, out):
    r = S.persons_linked_to(user, vehicle=slots.get("vehicle"), phone=slots.get("phone"))
    what = _t(lang, "vehicle", "వాహనం") if r["kind"] == "vehicle" else _t(lang, "phone number", "ఫోన్ నంబరు")
    out["title"] = _t(lang, "Persons linked to {w} {x}", "{w} {x} తో అనుసంధానమైన వ్యక్తులు", w=what, x=r["query"])
    for p in r["persons"]:
        out["items"].append(p)
        out["lines"].append(_t(lang, "{n} ({pid}) — {cases}", "{n} ({pid}) — {cases}", n=p["name"], pid=p["person_id"], cases=", ".join(p["cases"])))
        out["sources"]["facts"] += p["facts"]
    out["sources"]["cases"] += r["cases"]
    if r["cases"] and not r["persons"]:
        out["lines"].append(_t(lang, "The number appears in {cases}, but no person is linked to it in the record.",
                               "ఈ నంబరు {cases} లో ఉంది, కానీ రికార్డులో ఏ వ్యక్తికీ అనుసంధానం లేదు.", cases=", ".join(r["cases"])))
    if not r["cases"]:
        out["lines"].append(_t(lang, "Not found in your jurisdiction.", "మీ పరిధిలో కనబడలేదు."))
    out["restricted"] += r["restricted"]


def _a_cases_in_place(user, slots, lang, out):
    j = load_jurisdictions()["by_code"]
    if slots["place_kind"] == "station":
        r = S.cases_between(user, stations=[slots["place"]], start=slots["start"], end=slots["end"])
        place = (j[slots["place"]].get("station_te") if lang == "te" else None) or j[slots["place"]]["station"]
    else:
        r = S.cases_between(user, district=slots["place"], start=slots["start"], end=slots["end"])
        place = (S.district_te(slots["place"]) if lang == "te" else None) or slots["place"]
    span = f"{slots['start'] or '…'} → {slots['end'] or '…'}"
    out["title"] = _t(lang, "Cases in {p}, FIR dates {s}", "{p} లో కేసులు, FIR తేదీలు {s}", p=place, s=span)
    for c in r["items"]:
        out["items"].append(c)
        out["lines"].append(f"{c['case_id']} · {c['fir_date']} · {c['station']} · {', '.join(c['substances']) or '—'}")
        out["sources"]["cases"].append(c["case_id"])
    out["lines"].insert(0, _t(lang, "{n} case(s) in your jurisdiction.", "మీ పరిధిలో {n} కేసులు.", n=r["total"]))
    out["restricted"] += r["restricted"]


def _a_repeat_offenders(user, slots, lang, out):
    r = S.repeat_offenders(user)
    out["title"] = _t(lang, "Repeat offenders in your jurisdiction (accused in 2 or more cases)", "మీ పరిధిలో పునరావృత నేరస్థులు (2 లేదా అంతకంటే ఎక్కువ కేసుల్లో నిందితులు)")
    here = [p for p in r["persons"] if p["repeat_in_scope"]]
    for p in here:
        out["items"].append(p)
        out["lines"].append(_t(lang, "{n} ({pid}) — {k} cases: {cases}", "{n} ({pid}) — {k} కేసులు: {cases}", n=p["name"], pid=p["person_id"],
                               k=len(p["cases_in_scope"]), cases=", ".join(p["cases_in_scope"])))
        out["sources"]["cases"] += p["cases_in_scope"]
    elsewhere = [p for p in r["persons"] if not p["repeat_in_scope"]]
    if elsewhere:
        out["lines"].append(_t(lang, "{k} more person(s) accused here also have accused records outside your jurisdiction:",
                               "ఇక్కడ నిందితులైన మరో {k} మందికి మీ పరిధి వెలుపల కూడా నిందిత రికార్డులు ఉన్నాయి:", k=len(elsewhere)))
        for p in elsewhere:
            out["lines"].append(f"    {p['name']} ({p['person_id']}) — {', '.join(p['cases_in_scope'])}")
            out["sources"]["cases"] += p["cases_in_scope"]
            out["restricted"] += p["linked_elsewhere"]
    if not r["persons"]:
        out["lines"].append(_t(lang, "None in your jurisdiction.", "మీ పరిధిలో ఎవరూ లేరు."))


def _span(slots) -> str:
    return f"{slots.get('start') or '…'} → {slots.get('end') or '…'}" if (slots.get("start") or slots.get("end")) else "all dates"


def _register_rows(user, slots, lang, out, what: str):
    r = S.register_summary(user, slots.get("group_by") or "station", station=slots.get("station"), nature=slots.get("nature"),
                           start=slots.get("start"), end=slots.get("end"), district=slots.get("district"))
    scope = slots.get("station") or slots.get("district") or user.jurisdiction
    kind = slots.get("nature") or "all offence types"
    out["title"] = f"{what} by {r.get('group_by', slots.get('group_by'))} · {kind} · {scope} · {_span(slots)}"
    if r.get("restricted"):
        out["restricted"].append(r)
        return None
    for row in r["rows"]:
        out["items"].append(row)
    t = r["total"]
    out["lines"].append(f"Total in your jurisdiction: {t['cases']:,.0f} cases · {t['litres']:,.1f} litres · {t['kgs']:,.1f} kg · {t['vehicles']:,.0f} vehicles "
                        f"· {t['arrested']:,.0f} arrested, {t['to_be_arrested']:,.0f} to be arrested.")
    out["lines"].append("Source: the register's structured columns (Department test data: accused pseudonymised, personal details masked).")
    return r


def _a_register_counts(user, slots, lang, out):
    r = _register_rows(user, slots, lang, out, "Cases")
    if r:
        for row in r["rows"][:40]:
            out["lines"].insert(len(out["lines"]) - 2, f"{row['key']}: {row['cases']:,} cases ({row['first']} → {row['last']})")


def _a_register_seizures(user, slots, lang, out):
    r = _register_rows(user, slots, lang, out, "Seizures")
    if r:
        for row in r["rows"][:40]:
            out["lines"].insert(len(out["lines"]) - 2, f"{row['key']}: {row['litres']:,.1f} litres · {row['kgs']:,.1f} kg · {row['vehicles']} vehicles · {row['cases']:,} cases")


def _a_top_hotspots(user, slots, lang, out):
    r = S.ranked_hotspots(user, slots.get("nature"), 10)
    out["title"] = f"Top hotspots in {user.jurisdiction}" + (f" · {slots['nature']}" if slots.get("nature") else "") + f" (as of {r['as_of'] or '—'})"
    for c in r["clusters"]:
        out["items"].append({k: c[k] for k in ("cluster_id", "offence", "n_cases", "n_recent", "priority", "first", "last", "stations", "localities")})
        out["lines"].append(f"#{c['rank_in_scope']} {c['cluster_id']} · {c['offence']} · {c['n_cases']} cases, {c['n_recent']} in the last 90 days · "
                            f"{', '.join(c['localities'][:2])} · {c['first']} → {c['last']}" + (" · wide area" if c["wide_area"] else ""))
        out["sources"]["cases"] += c["case_ids"]
    out["lines"].append(f"{r['total']} hotspot(s) lie wholly inside your jurisdiction. Rule: 5+ cases of one offence type within 1 km; ranked by recency and offence type."
                        if r["total"] else "No hotspot lies wholly inside your jurisdiction.")


def _a_charging_practice(user, slots, lang, out):
    v = S.consistency_view(user)
    nature = slots.get("nature")
    out["title"] = "How " + (nature or "each offence type") + " was charged in 2025 — what officers charged, for legal-cell review"
    rows = [p for p in v["practice"] if (nature is None or p["offence_type"] == nature) and p["rank_2025"] and p["rank_2025"] <= (5 if nature else 2)]
    for p in rows:
        out["items"].append(p)
        out["lines"].append(f"{p['offence_type']}: {p['pattern']} — {p['cases_2025']:,} cases ({100 * p['share_2025']:.0f}%)")
    for s_ in v["stations"]:
        if s_["differs"] and (nature is None or s_["offence_type"] == nature):
            out["lines"].append(f"{s_['station']} mostly charges {s_['offence_type']} as {s_['top_pattern']} ({100 * s_['top_share']:.0f}% of {s_['cases']} cases); "
                                f"most stations use {s_['overall_pattern']}. For legal-cell review — not an error.")
    if not rows:
        out["lines"].append("No offence type recognised in the question. Try: how is illicitly distilled liquor charged")


def _a_sections_for_case(user, slots, lang, out):
    cid = slots["case_id"]
    out["title"] = _t(lang, "Sections suggested for {c}", "{c} కు సూచించిన సెక్షన్లు", c=cid)
    r = S.get_legal(user, cid)
    if r.get("restricted"):
        out["restricted"].append(r)
        return
    if r.get("error"):
        out["lines"].append(_t(lang, "No such case.", "అలాంటి కేసు లేదు."))
        return
    for s in r["suggestions"]:
        dec = s.get("officer_decision")
        out["items"].append({"citation": s["citation"], "tier": s["tier"], "decision": dec["action"] if dec else None})
        out["lines"].append(f"{s['citation']} — {s['tier']}" + (f" · {dec['action']} by {dec['by']}" if dec else ""))
        out["sources"]["facts"] += [t["fact_id"] for t in s["triggering_facts"]]
    out["sources"]["cases"].append(cid)
    ch = r.get("charged") or {}
    if ch:                                  # P13 (register store): what officers charged, and common practice for the offence type
        out["lines"].insert(0, f"Charged in the register: {ch['charged']} ({ch['offence_type']}).")
        if ch.get("practice_2025"):
            out["lines"].insert(1, "In 2025 this offence type was charged as: " + "; ".join(
                f"{p['pattern']} ({100 * p['share_2025']:.0f}%)" for p in ch["practice_2025"]) + ". What officers charged — for legal-cell review.")
        out["lines"].insert(2, "Suggestions from the verified statute index:")
    if r["flags"]:
        out["lines"].append(_t(lang, "{k} consistency flag(s) for review — open the case's legal tab.", "{k} సమన్వయ ఫ్లాగ్‌లు సమీక్షకు — కేసు లీగల్ ట్యాబ్ చూడండి.",
                               k=len(r["flags"])))


def _a_my_pending(user, slots, lang, out):
    cards = S.identity_review_cards(user, limit=5)
    facts = S.low_confidence_facts(user, limit=5)
    decidable = sum(1 for c in S.identity_review_cards(user, limit=500)["cards"] if c["can_decide"])
    out["title"] = _t(lang, "Your pending review items", "మీ పెండింగ్ సమీక్షలు")
    out["lines"].append(_t(lang, "Identity cards: {n} open in your jurisdiction, {d} you can decide.", "గుర్తింపు కార్డులు: మీ పరిధిలో {n}, మీరు నిర్ణయించగలిగేవి {d}.",
                           n=cards["total"], d=decidable))
    out["lines"].append(_t(lang, "Low-confidence facts: {n} waiting.", "తక్కువ విశ్వసనీయత వాస్తవాలు: {n}.", n=facts["total"]))
    for f in facts["facts"]:
        out["lines"].append(f"    {f['fact_id']} · {f['field']} · {f['evidence']['text']} ({f['confidence']:.2f})")
        out["sources"]["facts"].append(f["fact_id"])
        out["sources"]["cases"].append(f["case_id"])
        out["sources"]["documents"].append(f["doc_id"])
    out["items"] = {"identity_cards": [c["card_id"] for c in cards["cards"]], "facts": [f["fact_id"] for f in facts["facts"]]}


def _a_network_of(user, slots, lang, out):
    r = S.search_persons(user, slots["name"], limit=10)
    out["title"] = _t(lang, "Network of the matching person", "సరిపోలిన వ్యక్తి నెట్‌వర్క్")
    out["restricted"] += r["restricted"]
    if not r["persons"]:
        out["lines"].append(_t(lang, "No matching person in your jurisdiction.", "మీ పరిధిలో సరిపోలిన వ్యక్తి లేరు."))
        return
    best = _best(user, r["persons"])
    p = next((x for x in best if S.person_network(user, x["person_id"])), best[0])
    net = S.person_network(user, p["person_id"])
    if not net:
        out["lines"].append(_t(lang, "{n} ({pid}) is not part of a detected network.", "{n} ({pid}) గుర్తించిన నెట్‌వర్క్‌లో లేరు.", n=p["name"], pid=p["person_id"]))
        return
    names = {m["person_id"]: m["name"] for m in net["visible_members"]}
    out["lines"].append(_t(lang, "{n} ({pid}) belongs to {net}: {k} people, {v} in your records.", "{n} ({pid}) {net} లో ఉన్నారు: {k} మంది, మీ రికార్డుల్లో {v}.",
                           n=p["name"], pid=p["person_id"], net=net["network_id"], k=net["size"], v=len(names)))
    for e in net["links"]:
        out["lines"].append(_t(lang, "    link: {a} — {b} ({t})", "    లింక్: {a} — {b} ({t})", a=names.get(e["a"], e["a"]), b=names.get(e["b"], e["b"]),
                               t=", ".join(e["types"])))
        out["sources"]["cases"] += e["cases"]
    for e in net["leads"]:
        out["lines"].append(_t(lang, "    lead (verify first): {a} — {b}", "    సూచన (ముందు తనిఖీ చేయండి): {a} — {b}", a=names.get(e["a"], e["a"]), b=names.get(e["b"], e["b"])))
        out["sources"]["cases"] += e["cases"]
    out["items"] = {"network_id": net["network_id"], "members": list(names), "links": net["links"], "leads": net["leads"]}
    out["restricted"] += net["restricted_members"]


def _mask_q(q: str) -> str:
    """P13: on the test-data store a typed phone or vehicle number is masked before the question reaches the audit log."""
    if not S.is_register():
        return q
    from ..register.mask import mask_free_text
    return mask_free_text(q)


def _log(user: S.User, out: dict) -> int:
    srcs = out["sources"]["cases"]
    con = S._con()
    seq = audit.append(con, {"actor_type": "officer", "actor_id": user.user_id, "role": user.role, "jurisdiction": user.jurisdiction,
                             "event_type": "query", "object_type": "query", "object_id": dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%S%f"),
                             "scope_stations": sorted(set(user.stations) | {station_code_from_case_id(c) for c in srcs}),
                             "action": out["intent"] or "unrecognised",
                             "before": {"question": _mask_q(out["question"])},
                             "after": {"intent": out["intent"], "slots": out["slots"], "title": out.get("title"), "lines": out["lines"],
                                       "sources": out["sources"], "restricted": [r["message"] for r in out["restricted"]]}})
    con.close()
    return seq
