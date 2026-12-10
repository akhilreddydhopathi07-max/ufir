"""P22 item 4: Ask u-FIR question types for the P18 to P20 features, the station scorecard and the weekly digest.

No language model. A question type is picked by phrase rules in English, Telugu and Telugu typed in English letters; the answer
comes from the same scoped functions as the screens (src/insights/views*.py, src/reports/*, src/service.py). A station, district
or case outside the asker's scope gets the standard restricted reply. Answer lines (which are logged) hold counts and case
references only; rows that show a pseudonymised accused go in the table (shown, not logged).
Design and question set: reports/testdata/designs/p22_reports_questions_platform.md, data/ask/questions_p22.json.
"""
from __future__ import annotations

import re

from .. import service as S
from ..insights import registry

# A rule is a tuple of regular-expression fragments that must ALL be found in the question (lower case, punctuation and the
# zero-width joiner removed). ASCII fragments match at the start of a word, so "arrest" also finds "arrests" and "arrestlu".
RULES = {
    "pending_arrests": [("pending", "arrest"), ("to be arrested",), ("not", "arrested"), ("పెండింగ్", "అరెస్ట"), ("అరెస్టు చేయాల్సిన",), ("అరెస్టు కాని",),
                        ("arrest cheyalsina|arrest cheyyalsina",), ("arrest kaani|arrest kani",)],
    "no_accused_leads": [("no(?![a-z])", "accused"), ("unknown accused|unidentified accused|unnamed accused",), ("leads?",), ("పేరు లేని", "కేసు"), ("గుర్తు తెలియని",), ("ఆధారాలు",),
                         ("peru leni",), ("gurtu teliyani|gurthu teliyani",), ("teliyani nindit",)],
    "habitual": [(r"three|(?<!\d)3(?!\d)|3\+", "cases", "12 months|365 days|a year|one year"), ("మూడు", "కేసుల", "నెలల్లో|ఏడాది|సంవత్సర"),
                 ("moodu|mudu", "kesul", "nelal|samvatsara|yedadi|edadi")],
    "quantity_check": [("bottle", "litre|liter"), ("quantity check",), ("bottle count",), ("సీసాల", "లీటర్"), ("seesa|sisa|bottle", "litrel|litre|leetar")],
    "substance_check": [("substance", "not", "itemi[sz]ed|listed"), ("substance check",), ("description", "not", "item"), ("వివరణ", "జాబితాలో లేని|అంశాల్లో లేదు|లేని పదార్థ"),
                        ("vivarana", "leni|ledu", "padarth|items|jabita")],
    "shared_coords": [("same|shared?", "coordinate|latitude|location point"), ("ఒకే", "అక్షాంశ|కోఆర్డినేట్|రేఖాంశ"), ("oke", "coordinate|aksham|rekham")],
    "register_health": [("register", "health"), ("register check",), ("రిజిస్టర్", "ఆరోగ్యం|తనిఖీ"), ("register", "arogyam|aarogyam|tanikhi|thanikhi")],
    "where_next": [("where next",), ("next month|coming month",), ("వచ్చే నెల",), ("తదుపరి ఎక్కడ|తర్వాత ఎక్కడ",), ("vachche nela|vache nela|vacche nela",),
                   ("tarvata ekkada|tarvatha ekkada|taruvata ekkada",)],
    "belts": [("belts?",), ("manufactur",), ("being made|is made|are made",), ("repeated", "wash|jaggery"), ("తయారీ",), ("ఊట", "మండల"), ("tayari|tayaari",), ("mandal", "oota|bellam")],
    "movement": [("accused", "come from|live|residen"), ("movement",), ("different mandal|another mandal",), ("నిందితులు", "నుంచి|నుండి"), ("వేరే మండల",),
                 ("ninditulu", "nunchi|nundi"), ("vere mandal",)],
    "groups": [("co-accused|co accused|coaccused",), ("accused together",), ("సహ నిందితుల",), ("కలిసి నిందితుల",), ("గుంపు",), ("saha nindit",), ("gumpu",), ("kalisi nindit",)],
    "brand_words": [("brand",), ("బ్రాండ్",)],
    "hazard_words": [("hazard",), ("urea|ammonia|poison",), ("యూరియా|అమ్మోనియా|ప్రమాదకర",), ("pramadakara|pramaadakara",)],
    "unit_yield": [("detecting unit",), ("by(?![a-z])", "unit"), ("unit", "detect"), ("yield",), ("యూనిట్",), ("unit variga|unitlu|yunit",)],
    "spikes": [("spike",), ("unusual rise|sudden rise|sharp rise|unusual increase|sudden increase",), ("అకస్మాత్తు|అసాధారణ", "పెరుగ|పెరిగ"), ("akasmat|asadharan", "perug|perig")],
    "charged_differently": [("charged differently|unusual charging|charged unlike",), ("differently", "charged|section"), ("భిన్నంగా", "సెక్షన్|ఛార్జ్|చార్జ్"),
                            ("bhinnanga", "sekshan|section|charge")],
    "charging_for_case": [("cases like|similar cases|like this case",), ("charging practice",), ("లాంటి కేసు",), ("ఛార్జింగ్ పద్ధతి|చార్జింగ్ పద్ధతి",), ("lanti kesu|laanti kesu",),
                          ("charging paddhati|charging paddati",)],
    "forms_for_case": [("forms?",), ("documents?",), ("checklist|check list",), ("case file",), ("ఫారా|ఫారం|పత్రాల|చెక్లిస్ట్",), ("formlu|faaralu|patral",)],
    "scorecard": [("scorecard|score card",), ("స్కోర్కార్డ్|స్కోర్ కార్డ్",)],
    "digest": [("what changed|what has changed|what is new|whats new",), ("digest",), ("this week|latest week|last week",), ("ఈ వారం",), ("వారపు సారాంశ",),
               ("ee vaaram|ee varam|i varam",), ("vaarapu|varapu", "saramsam|saaramsam")],
}
NEEDS_CASE = ("charging_for_case", "forms_for_case")
FEATURE = {"pending_arrests": "pending", "no_accused_leads": "leads", "habitual": "habitual", "quantity_check": "quantity", "substance_check": "substance",
           "shared_coords": "coords", "register_health": "health", "where_next": "forecast", "belts": "belts", "movement": "movement", "groups": "groups",
           "brand_words": "brand", "hazard_words": "hazard", "unit_yield": "units", "spikes": "spikes", "charged_differently": "charging",
           "charging_for_case": "charging", "forms_for_case": "checklist", "scorecard": "scorecard", "digest": "digest"}
LABEL = {
    "pending_arrests": ("Pending arrests (as the register row says)", "పెండింగ్ అరెస్టులు (రిజిస్టర్ వరుసలో ఉన్నట్లు)"),
    "no_accused_leads": ("Cases with no named accused, and leads for review", "నిందితుడి పేరు లేని కేసులు, సమీక్ష కోసం ఆధారాలు"),
    "habitual": ("Accused in 3 or more cases within 12 months", "12 నెలల్లో 3 లేదా అంతకంటే ఎక్కువ కేసుల్లో నిందితులు"),
    "quantity_check": ("Quantity check: bottle count against litres", "పరిమాణ తనిఖీ: సీసాల సంఖ్య, లీటర్లు"),
    "substance_check": ("Substance check: named in the description, not itemised", "పదార్థ తనిఖీ: వివరణలో ఉంది, అంశాల్లో లేదు"),
    "shared_coords": ("Cases on shared coordinates", "ఒకే కోఆర్డినేట్లపై ఉన్న కేసులు"),
    "register_health": ("Register health: counts of each check per station", "రిజిస్టర్ ఆరోగ్యం: స్టేషన్ వారీగా ప్రతి తనిఖీ లెక్కలు"),
    "where_next": ("Where next: villages for review for the coming month", "తదుపరి ఎక్కడ: వచ్చే నెల సమీక్ష కోసం గ్రామాలు"),
    "belts": ("Manufacturing belts", "తయారీ ప్రాంతాలు"),
    "movement": ("Movement: where the accused live and where the case is", "కదలిక: నిందితుల నివాసం, కేసు ప్రదేశం"),
    "groups": ("Co-accused groups", "సహ నిందితుల గుంపులు"),
    "brand_words": ("Brand words in the descriptions", "వివరణల్లోని బ్రాండ్ పదాలు"),
    "hazard_words": ("Hazard words in the descriptions", "వివరణల్లోని ప్రమాదకర పదాలు"),
    "unit_yield": ("Cases and seizures by detecting unit (HQ only)", "గుర్తించిన యూనిట్ వారీగా కేసులు, స్వాధీనాలు (ప్రధాన కార్యాలయానికి మాత్రమే)"),
    "spikes": ("Spike alerts", "పెరుగుదల హెచ్చరికలు"),
    "charged_differently": ("Cases charged differently from most cases like them (for legal-cell review)", "ఇలాంటి చాలా కేసులకు భిన్నంగా సెక్షన్లు పెట్టిన కేసులు (న్యాయ విభాగం సమీక్ష కోసం)"),
    "charging_for_case": ("Charging practice for cases like one case", "ఒక కేసు లాంటి కేసులకు ఛార్జింగ్ పద్ధతి"),
    "forms_for_case": ("Documents u-FIR can prepare for a case", "ఒక కేసుకు u-FIR తయారు చేయగల పత్రాలు"),
    "scorecard": ("Station scorecard (counts, no ranking)", "స్టేషన్ స్కోర్‌కార్డ్ (లెక్కలు మాత్రమే, ర్యాంకింగ్ లేదు)"),
    "digest": ("What changed in the latest week of the register", "రిజిస్టర్ చివరి వారంలో ఏమి మారింది"),
}
EXAMPLES = {
    "pending_arrests": ["pending arrests in my station", "పెండింగ్ అరెస్టులు ఎన్ని", "pending arrestlu enni"],
    "no_accused_leads": ["cases with no named accused"], "habitual": ["accused in 3 or more cases in 12 months"], "quantity_check": ["quantity check"],
    "substance_check": ["substance check"], "shared_coords": ["cases that share the same coordinates"], "register_health": ["register health"],
    "where_next": ["where next", "వచ్చే నెల ఏ గ్రామాలు"], "belts": ["manufacturing belts"], "movement": ["where do the accused come from"],
    "groups": ["co-accused groups"], "brand_words": ["which brands appear"], "hazard_words": ["hazard words"], "unit_yield": ["yield by detecting unit"],
    "spikes": ["spike alerts"], "charged_differently": ["cases charged differently"], "charging_for_case": ["how were cases like <case number> charged"],
    "forms_for_case": ["which forms can be prepared for <case number>"], "scorecard": ["scorecard for my station"], "digest": ["what changed this week", "ee vaaram emi marindi"],
}
# Telugu and Telugu-in-English words for a rules question, put into the English form the P20 look-up reads.
RULE_WORDS = [("ఎక్సైజ్ చట్టం", "Excise Act"), ("ప్రొహిబిషన్ చట్టం|మద్యనిషేధ చట్టం", "Prohibition Act"), ("ఎన్‌డిపిఎస్ చట్టం|ఎన్డిపిఎస్ చట్టం", "NDPS Act"), ("సెక్షన్", "section"),
              ("నియమం|రూల్", "rule"), ("పాఠ్యం", "text"), ("ఏమి చెబుతోంది|ఏం చెబుతోంది|ఏమి చెబుతుంది", "say"),
              (r"\bexcise chattam\b", "Excise Act"), (r"\bprohibition chattam\b", "Prohibition Act"), (r"\bndps chattam\b", "NDPS Act"), (r"\bpaathyam\b|\bpathyam\b", "text"),
              (r"\bemi chebutondi\b|\bem chebutondi\b|\bemi chebutundi\b", "say")]
MY_RE = re.compile(r"\bmy (station|jurisdiction)\b|\bnaa station\b|నా స్టేషన్")
_PUNCT = re.compile(r"[?!.,;:()\[\]\"'’‘“”/]+")


def enabled() -> bool:
    return registry.enabled("ask_insights")


def norm(q: str) -> str:
    return re.sub(r"\s+", " ", _PUNCT.sub(" ", (q or "").lower().replace("‌", "").replace("‍", ""))).strip()


def _found(frag: str, qn: str) -> bool:
    pat = frag if re.search(r"[^\x00-\x7f]", frag) else rf"(?<![a-z])(?:{frag})"
    return re.search(pat, qn) is not None


def pick(q: str, has_case: bool) -> str | None:
    """The question type whose most specific rule matches (more fragments first, then longer ones); None when no rule matches."""
    qn, best = norm(q), None
    for intent, rules in RULES.items():
        if not registry.enabled(FEATURE[intent]) or (intent in NEEDS_CASE) != has_case and intent in NEEDS_CASE:
            continue
        for rule in rules:
            if all(_found(f, qn) for f in rule):
                rank = (len(rule), sum(len(f) for f in rule))
                if best is None or rank > best[0]:
                    best = (rank, intent)
    return best[1] if best else None


def rules_query(q: str) -> str | None:
    """A rules question written in Telugu or in Telugu with English letters, in the English form the look-up reads; None if it is not one."""
    out = q.replace("‌", "")
    for pat, en in RULE_WORDS:
        out = re.sub(pat, f" {en} ", out, flags=re.I)
    out = re.sub(r"\s+", " ", out).strip()
    if out == re.sub(r"\s+", " ", q.replace("‌", "")).strip():
        return None
    return out if re.search(r"(?i)\b(section|rule)\b", out) and re.search(r"(?i)\bAct\b", out) and re.search(r"\d", out) else None


def _te_station(q: str) -> str | None:
    """A station named in Telugu script: each Telugu word is written in English letters and matched against the station names."""
    words = re.findall(r"[ఀ-౿‌]{3,}", q)
    if not words:
        return None
    try:
        from indic_transliteration import sanscript
        from rapidfuzz import fuzz
    except ImportError:
        return None
    import unicodedata
    names = {code: re.sub(r"[^a-z]", "", s["station"].lower()) for code, s in S._jur().items()}
    best = None
    for w in words:
        r = sanscript.transliterate(w.replace("‌", ""), sanscript.TELUGU, sanscript.ITRANS).replace("M", "n")
        r = re.sub(r"[^a-z]", "", unicodedata.normalize("NFKD", r).lower())
        for code, n in names.items():
            for cand in (r, re.sub(r"(lo|loni|ki|ku)$", "", r)):
                sc = fuzz.ratio(cand, n)
                if len(cand) >= 4 and sc >= 82 and (best is None or sc > best[0]):
                    best = (sc, code)
    return best[1] if best else None


def parse(q: str, case_re, find_place):
    """(intent, slots) or None. `case_re` and `find_place` are the assistant's own, so a case number or a place is read one way everywhere."""
    if not enabled() or not S.is_register():
        return None
    m = case_re.search(q)
    intent = pick(q, bool(m))
    if intent is None:
        return None
    slots = {"case_id": m.group(1).upper() if m else None, "station": None, "district": None, "mine": bool(MY_RE.search(q.lower()))}
    place = find_place(q) if not m else None
    if place and place[0] == "station":
        slots["station"] = place[1]
    elif place and place[0] == "district":
        slots["district"] = place[1]
    if not slots["station"] and not m:
        slots["station"] = _te_station(q)
    return intent, slots


# ------------------------------------------------------------------------------------------------ answers
def _t(lang: str, en: str, te: str, **kw) -> str:
    return (te if lang == "te" else en).format(**kw)


def _station(user, slots) -> str | None:
    return slots.get("station") or (user.station if slots.get("mine") and user.role == "SI" else None)


def _table(out, columns, rows, limit: int = 100) -> None:
    out["items"].append({"table": {"columns": list(columns), "rows": [list(r) for r in rows[:limit]], "total": len(rows)}})


def _list(user, slots, lang, out, name: str) -> dict | None:
    """A list of src/reports/lists.py as the answer: the count goes in a line, the rows in a table, the case references in the sources."""
    r = S.insight_list(user, name, _station(user, slots), slots.get("district"), lang)
    if r.get("restricted"):
        out["restricted"].append(r)
        return None
    if "rows" not in r:
        out["lines"].append(r.get("error") or "")
        return None
    out["title"] = f"{r['title']} · {r['scope']}"
    out["lines"].append(_t(lang, "{n} row(s) in your scope (register up to {d}). For review.", "మీ పరిధిలో {n} వరుసలు (రిజిస్టర్ {d} వరకు). సమీక్ష కోసం.", n=f"{len(r['rows']):,}", d=r.get("as_of") or "—"))
    if r.get("note"):
        out["lines"].append(r["note"])
    if r["rows"]:
        _table(out, r["columns"], r["rows"])
    out["sources"]["cases"] += [c for c in r.get("case_ids", [])[:200] if user.sees(c)]
    out["slots"] = {**out["slots"], "rows": len(r["rows"])}
    return r


def _v2(key: str, lang: str, **kw) -> str:
    from ..ui.i18n import V2
    return V2[key][1 if lang == "te" else 0].format(**kw)


def a_pending_arrests(user, slots, lang, out):
    r = _list(user, slots, lang, out, "pending")
    if r:
        from ..insights import views as V
        rows = V.pending(user, _station(user, slots), slots.get("district"))["rows"]
        ph = sum(1 for x in rows if x["placeholder_only"])
        out["lines"].insert(0, _v2("pd_head", lang, n=f"{len(rows):,}", p=f"{ph:,}", k=f"{len(rows) - ph:,}"))
        out["lines"].append(_t(lang, "Over 365 days: {n}.", "365 రోజులకు పైగా: {n}.", n=f"{sum(1 for x in rows if x['band'] == 'over 365'):,}"))


def a_no_accused_leads(user, slots, lang, out):
    cid = slots.get("case_id")
    if not cid:
        r = _list(user, slots, lang, out, "no_accused")
        if r:
            out["lines"].insert(0, _v2("ld_head", lang, n=f"{len(r['rows']):,}", k=f"{sum(1 for x in r['rows'] if x[-1]):,}"))
            out["lines"].append(_t(lang, "Only a person with an earlier case can appear as a lead. A lead is for review, not evidence.",
                                   "ముందు కేసు ఉన్న వ్యక్తి మాత్రమే ఆధారంగా కనిపిస్తాడు. ఆధారం సమీక్ష కోసం, సాక్ష్యం కాదు."))
        return
    from ..insights import views as V
    if not user.sees(cid):
        out["restricted"].append(S.restricted(S._district_of_case(cid), user))
        return
    if not V.status().get("ok"):
        return
    r = V.leads_for(user, cid)
    out["title"] = _v2("ld_for", lang, c=cid)
    out["sources"]["cases"].append(cid)
    out["lines"].append(_t(lang, "{n} lead(s) for review for {c}. A lead is not evidence.", "{c} కు సమీక్ష కోసం {n} ఆధారాలు. ఆధారం సాక్ష్యం కాదు.", n=len(r["rows"]), c=cid))
    if r["rows"]:
        _table(out, [_v2(k, lang) for k in ("c_rank", "c_person", "ld_earlier", "ld_last", "ld_km")],
               [[x["rank"], x["name"], x["n_cases"], x["last_date"], x["min_km"]] for x in r["rows"]])
        out["sources"]["cases"] += [c for x in r["rows"] for c in x["cases"]]


def a_habitual(user, slots, lang, out):
    r = _list(user, slots, lang, out, "habitual")
    if r:
        out["lines"].insert(0, _v2("hb_head", lang, k=3, n=f"{len(r['rows']):,}"))


def a_quantity_check(user, slots, lang, out):
    r = _list(user, slots, lang, out, "quantity")
    if r:
        out["lines"].insert(0, _v2("qt_head", lang, n=f"{len(r['rows']):,}"))
        out["lines"].append(_v2("qt_pattern", lang, n=f"{sum(1 for x in r['rows'] if x[-1]):,}"))


def a_substance_check(user, slots, lang, out):
    _list(user, slots, lang, out, "substance")


def a_shared_coords(user, slots, lang, out):
    r = _list(user, slots, lang, out, "shared_coordinates")
    if r:
        out["lines"].insert(0, _v2("co_head", lang, n=f"{len(r['rows']):,}", k=f"{sum(x[2] for x in r['rows']):,}"))


def a_register_health(user, slots, lang, out):
    _list(user, slots, lang, out, "register_health")


def a_where_next(user, slots, lang, out):
    r = _list(user, slots, lang, out, "where_next_villages")
    if r:
        from ..insights import views19 as W
        sc = W.forecast_scores().get("village", {})
        if sc.get("score"):
            shown, plain = sc["score" if sc["shown"] == "decay" else sc["shown"]], max(sc["last3"]["hit"], sc["all"]["hit"])
            out["lines"].append(_v2("nx_test" if sc["shown"] == "decay" else "nx_test_count", lang, u=_v2("nx_u_village", lang), a=shown["hit"],
                                    x=round(shown["hit"] / sc["random"]) if sc["random"] else "—", b=plain if sc["shown"] == "decay" else sc["score"]["hit"], s=shown["sd"]))
        out["lines"].append(_t(lang, "Areas for review, not a prediction of an offence.", "సమీక్ష కోసం ప్రాంతాలు; నేరం జరుగుతుందనే అంచనా కాదు."))


def a_belts(user, slots, lang, out):
    r = _list(user, slots, lang, out, "belts")
    if r:
        from ..insights import views19 as W
        p = W.belts(user, _station(user, slots), slots.get("district"))["persistence"]
        if p.get("cases_2026") is not None:
            out["lines"].append(_v2("bl_persist", lang, a=p["cases_2025"], b=p["cases_2026"], c=p["litres_2025"], d=p["litres_2026"]))


def a_movement(user, slots, lang, out):
    r = _list(user, slots, lang, out, "movement")
    if r:
        from ..insights import views19 as W
        m = W.movement(user, _station(user, slots), slots.get("district"))
        out["lines"].insert(0, _v2("mv_head", lang, m=f"{m['moved']:,}", n=f"{m['entries']:,}", p=m["moved_pct"], f=len(r["rows"])))
        out["lines"].append(_t(lang, "A route with fewer than {k} entries is not shown.", "{k} కంటే తక్కువ నమోదులున్న మార్గాన్ని చూపించం.", k=m["min_flow"]))


def a_groups(user, slots, lang, out):
    r = _list(user, slots, lang, out, "groups")
    if r:
        out["lines"].insert(0, _v2("gp_head", lang, n=len(r["rows"])))


def _words(kind):
    def fn(user, slots, lang, out):
        r = S.insight_list(user, kind + "_words", _station(user, slots), slots.get("district"), lang)
        if r.get("restricted"):
            out["restricted"].append(r)
            return
        if "rows" not in r:
            return
        from collections import Counter
        n = Counter(x[-1] for x in r["rows"])
        out["title"] = f"{LABEL[kind + '_words'][1 if lang == 'te' else 0]} · {r['scope']}"
        out["lines"].append(_v2("wd_cases", lang, k=_v2("wd_" + kind, lang), n=f"{len(set(r['case_ids'])):,}"))
        out["lines"].append(_t(lang, "A word in a description is not a laboratory result.", "వివరణలోని పదం ప్రయోగశాల ఫలితం కాదు."))
        if n:
            _table(out, [_v2("wd_name", lang), _v2("c_cases", lang)], [[w, c] for w, c in n.most_common()])
        out["sources"]["cases"] += [c for c in r["case_ids"][:200] if user.sees(c)]
        out["slots"] = {**out["slots"], "rows": len(r["rows"])}
    return fn


a_brand_words, a_hazard_words = _words("brand"), _words("hazard")


def a_unit_yield(user, slots, lang, out):
    r = _list(user, slots, lang, out, "unit_yield")
    if r:
        out["lines"].append(_t(lang, "Descriptive, not a performance appraisal.", "వివరణ మాత్రమే; పనితీరు మదింపు కాదు."))


def a_spikes(user, slots, lang, out):
    r = _list(user, slots, lang, out, "spikes_now")
    if r:
        from ..insights import views19 as W
        d = W.spike_alerts(user, _station(user, slots), slots.get("district"))
        out["lines"][0] = _v2("sp_now", lang, d=d["current"][0]["as_of"] if d["current"] else (r.get("as_of") or "—"), n=len(d["current"]))
        out["lines"].append(_v2("sp_hist", lang, n=len(d["starts"])))
        out["lines"].append(_t(lang, "An alert is a prompt to look, not a finding: a rise can come from a drive or from late entries.",
                               "హెచ్చరిక పరిశీలనకు సూచన, నిర్ధారణ కాదు: ప్రత్యేక డ్రైవ్ లేదా ఆలస్యంగా నమోదు వల్ల కూడా పెరుగుదల రావచ్చు."))


def a_charged_differently(user, slots, lang, out):
    _list(user, slots, lang, out, "charged_differently")


def a_charging_for_case(user, slots, lang, out):
    from ..insights import views as V
    from ..insights import views19 as W
    cid = slots["case_id"]
    if not user.sees(cid):
        out["restricted"].append(S.restricted(S._district_of_case(cid), user))
        return
    out["title"] = _v2("cp_head", lang) + f" · {cid}"
    out["sources"]["cases"].append(cid)
    r = W.charging_for(user, cid) if V.status().get("ok") else {}
    if not r.get("top"):
        out["lines"].append(_t(lang, "No charging-practice figure for this case.", "ఈ కేసుకు ఛార్జింగ్ పద్ధతి అంకె లేదు."))
        return
    out["lines"].append(_v2("cp_this", lang, c=r["charged"], p=round(100 * (r["share_charged"] or 0))))
    _table(out, [_v2("c_pattern", lang), _v2("cp_share", lang)], [[p, round(100 * s, 1)] for p, s in r["top"]])
    out["lines"] += [f"{p}: {round(100 * s)}%" for p, s in r["top"]]
    out["lines"].append(_v2("cp_note2", lang))


def a_forms_for_case(user, slots, lang, out):
    cid = slots["case_id"]
    r = S.document_checklist(user, cid)
    if r.get("restricted"):
        out["restricted"].append(r)
        return
    if "rows" not in r or not r["rows"]:
        out["lines"].append(_t(lang, "Case not found.", "కేసు దొరకలేదు.") if r.get("error") else "")
        return
    out["title"] = _v2("ckl_head", lang) + f" · {cid}"
    out["sources"]["cases"].append(cid)
    ok = [x for x in r["rows"] if x["applies"]]
    out["lines"].append(_t(lang, "{n} document(s) can be prepared for {c}. Asking generates nothing.", "{c} కు {n} పత్రాలు తయారు చేయవచ్చు. అడగడం వల్ల ఏదీ తయారు కాదు.", n=len(ok), c=cid))
    out["lines"].append(_v2("ckl_note", lang))
    yes, no = _v2("yes", lang), _v2("ckl_no", lang)
    _table(out, [_v2(k, lang) for k in ("ckl_doc", "ckl_applies", "ckl_filled", "ckl_officer", "ckl_never")],
           [[x["title"] + (f" (A{x['accused_index']})" if x["accused_index"] else ""), yes if x["applies"] else no] +
            ([x["counts"]["filled"], x["counts"]["blank"], x["counts"]["never"]] if x["counts"] else ["", "", ""]) for x in r["rows"]])
    out["lines"] += [f"{x['title']}" + (f" (A{x['accused_index']})" if x["accused_index"] else "") + f": {x['counts']['filled']}/{x['counts']['fields']}" for x in ok]


def a_scorecard(user, slots, lang, out):
    st = _station(user, slots) or (user.station if user.role == "SI" else None)
    if not st:
        out["lines"].append(_t(lang, "Name a station in your scope, for example: scorecard for {s} station.", "మీ పరిధిలోని స్టేషన్ పేరు చెప్పండి, ఉదాహరణకు: {s} స్టేషన్ స్కోర్‌కార్డ్.",
                               s=(S.scorecard_stations(user) or [{"station": "…"}])[0]["station"]))
        out["slots"] = {**out["slots"], "needs": "station"}
        return
    r = S.station_scorecard(user, st)
    if r.get("restricted"):
        out["restricted"].append(r)
        return
    if "cases" not in r:
        return
    out["title"] = f"{LABEL['scorecard'][1 if lang == 'te' else 0]} · {r['station']}"
    c, p, k = r["cases"], r["pending"], r["checks"]
    L_ = [(_v2("kpi_cases", lang), f"{c['total']:,.0f}"), (_v2("kpi_litres", lang), f"{r['seizures']['litres']:,.1f}"), (_v2("kpi_kg", lang), f"{r['seizures']['kgs']:,.1f}"),
          (_v2("kpi_vehicles", lang), f"{r['seizures']['vehicles']:,.0f}"), (_v2("h_pending_named", lang), p["named"]), (_v2("h_pending_ph", lang), p["placeholder_only"]),
          (_v2("h_pending_365", lang), p["over_365"]), (_v2("h_no_accused", lang), r["no_accused"]["cases"]), (_v2("h_with_lead", lang), r["no_accused"]["with_lead"]),
          (_v2("h_quantity", lang), k["quantity"]), (_v2("qt_count", lang), k["litres_equal_bottle_count"]), (_v2("h_substance", lang), k["substance"]),
          (_v2("h_shared", lang), k["shared_other_village"])]
    if r["charging"]["charged_differently"] is not None:
        L_.append((_v2("ck_charging", lang), r["charging"]["charged_differently"]))
    out["lines"] += [f"{a}: {b}" for a, b in L_]
    out["lines"].append(_t(lang, "Counts for review. Stations differ in size and offence mix; this is not a comparison of stations.",
                           "సమీక్ష కోసం లెక్కలు. స్టేషన్ల పరిమాణం, నేరాల రకాలు వేరు; ఇది స్టేషన్ల పోలిక కాదు."))
    _table(out, [" ", " "], [[a, b] for a, b in L_])
    out["slots"] = {**out["slots"], "station": st}


def a_digest(user, slots, lang, out):
    r = S.weekly_digest(user, _station(user, slots), slots.get("district"))
    if r.get("restricted"):
        out["restricted"].append(r)
        return
    if "counts" not in r:
        return
    c = r["counts"]
    out["title"] = f"{LABEL['digest'][1 if lang == 'te' else 0]} · {r['week']['from']} → {r['week']['to']} · {r['scope']}"
    rows = [(_t(lang, "New spike alerts", "కొత్త పెరుగుదల హెచ్చరికలు"), c["spikes"]),
            (_t(lang, "Villages that entered the where-next list (first 20)", "తదుపరి-ఎక్కడ జాబితాలోకి (మొదటి 20) కొత్తగా వచ్చిన గ్రామాలు"), c["entered"]),
            (_t(lang, "New cases for people already on the repeat-accused list", "పునరావృత నిందితుల జాబితాలో ఇప్పటికే ఉన్నవారిపై కొత్త కేసులు"), c["repeat_cases"]),
            (_t(lang, "People who joined the repeat-accused list", "పునరావృత నిందితుల జాబితాలో కొత్తగా చేరినవారు"), c["repeat_joined"]),
            (_t(lang, "Pending arrests that passed 90, 180 or 365 days", "90, 180 లేదా 365 రోజులు దాటిన పెండింగ్ అరెస్టులు"), c["pending_crossed"])]
    out["lines"] += [f"{a}: {b}" for a, b in rows]
    out["lines"].append(_t(lang, "A description of the latest week in the register. Nothing here is a forecast.", "రిజిస్టర్ చివరి వారం వివరణ. ఇక్కడ ఏదీ అంచనా కాదు."))
    _table(out, [" ", " "], [[a, b] for a, b in rows])
    out["sources"]["cases"] += [x["case_id"] for x in ((r.get("pending") or {}).get("rows") or [])[:100]] + [x["case_id"] for x in ((r.get("repeat") or {}).get("rows") or [])]
    out["slots"] = {**out["slots"], **c}


def answer(intent: str, user, slots, lang, out) -> None:
    globals()["a_" + intent](user, slots, lang, out)
    out["lines"] = [ln for ln in out["lines"] if ln]
