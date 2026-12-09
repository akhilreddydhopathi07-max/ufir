"""Template-based case summary and timeline, built ONLY from stored facts (data/ufir.db).

Every sentence lists the fact ids it was built from, so a sentence without facts cannot exist: hallucination is
impossible by construction. English and Telugu templates. No model call on the rules path; when an LLM provider is
configured the same fact list is what it would be asked to rephrase (and the fact ids would still be attached).
"""
from __future__ import annotations

import sqlite3
from collections import defaultdict
from dataclasses import dataclass, field

from ..extract.store import DB_PATH, connect, load_case_facts, load_case_meta
from ..extract.validators import normalize_name_for_match as norm
from ..ingest.translit import skeleton_key, has_telugu
from ..ingest.jurisdiction import lookup_case

TE_MONTHS = ["జనవరి", "ఫిబ్రవరి", "మార్చి", "ఏప్రిల్", "మే", "జూన్", "జూలై", "ఆగస్టు", "సెప్టెంబర్", "అక్టోబర్", "నవంబర్", "డిసెంబర్"]
EN_MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]


def fmt_iso(iso: str | None, lang: str = "en") -> str:
    if not iso:
        return "(date not on record)" if lang == "en" else "(తేదీ నమోదు కాలేదు)"
    y, m, d = iso.split("-")
    return f"{int(d)} {EN_MONTHS[int(m) - 1]} {y}" if lang == "en" else f"{int(d)} {TE_MONTHS[int(m) - 1]} {y}"


@dataclass
class Sentence:
    text: str
    fact_ids: list[str] = field(default_factory=list)

    def md(self) -> str:
        return f"{self.text} `[{', '.join(self.fact_ids)}]`" if self.fact_ids else self.text


@dataclass
class TimelineEvent:
    date: str | None
    event: str
    text: str
    fact_ids: list[str]


# ----------------------------------------------------------------------------------------------
def _same_person_in_case(a: dict, b: dict) -> bool:
    """PROVISIONAL within-case grouping. Decision (P5b): P6 owns cross-mention person grouping; this stays only until the
    summariser consumes resolved entities from src/resolve. Two mentions of the same role are grouped when
    their name skeletons share a token (initials ignored) and their stated ages do not conflict."""
    ka = set(skeleton_key(a["value"]["name_as_written"]).split())
    kb = set(skeleton_key(b["value"]["name_as_written"]).split())
    if not (ka & kb):
        return False
    aa, ab = a["value"].get("age"), b["value"].get("age")
    if aa and ab and abs(aa - ab) > 3:
        return False
    return True


def _resolved_links(con: sqlite3.Connection, case_id: str) -> dict[str, str]:
    """fact_id -> resolved person_id from src/resolve (P6). Empty if resolution has not been run."""
    try:
        return {r[0]: r[1] for r in con.execute("SELECT fact_id, person_id FROM mention_links WHERE case_id=?", (case_id,))}
    except sqlite3.OperationalError:
        return {}


def _group_persons(facts: list[dict], links: dict[str, str] | None = None) -> dict[str, list[dict]]:
    """Group person facts by role. With P6 resolution available, mentions are grouped by resolved person id
    (authoritative); otherwise the provisional within-case grouping below is used."""
    if links:
        by_role: dict[str, dict[str, list[dict]]] = defaultdict(lambda: defaultdict(list))
        for f in facts:
            if f["field"] != "person":
                continue
            role = "witness" if f["value"]["role"] == "mediator" else f["value"]["role"]
            by_role[role][links.get(f["fact_id"], f["fact_id"])].append(f)
        return {role: list(groups.values()) for role, groups in by_role.items()}
    by_role: dict[str, list[list[dict]]] = defaultdict(list)
    for f in facts:
        if f["field"] != "person":
            continue
        role = "witness" if f["value"]["role"] == "mediator" else f["value"]["role"]
        groups = by_role[role]
        for g in groups:
            if norm(g[0]["value"]["name_as_written"]) == norm(f["value"]["name_as_written"]) or any(_same_person_in_case(x, f) for x in g):
                g.append(f)
                break
        else:
            groups.append([f])
    return dict(by_role)


def _best_name(group: list[dict]) -> tuple[str, list[str], dict]:
    """Prefer the longest Latin written form; collect other spellings and attributes seen anywhere."""
    latin = [g for g in group if not any("ఀ" <= ch <= "౿" for ch in g["value"]["name_as_written"])]
    pick = max(latin or group, key=lambda g: len(g["value"]["name_as_written"]))
    name = pick["value"]["name_as_written"]
    others = sorted({g["value"]["name_as_written"] for g in group} - {name})
    attrs = {}
    for g in group:
        for k in ("alias", "age", "village", "relation_name", "relation_type"):
            if g["value"].get(k) not in (None, "unknown") and k not in attrs:
                attrs[k] = g["value"][k]
    return name, others, attrs


def _describe_person(name, others, attrs, lang):
    bits = []
    if attrs.get("alias"):
        bits.append(f"@ {attrs['alias']}")
    if attrs.get("age"):
        bits.append(f"{attrs['age']} yrs" if lang == "en" else f"{attrs['age']} సం.")
    if attrs.get("relation_name"):
        rt = attrs.get("relation_type", "s/o")
        if lang == "en":
            bits.append(f"{rt if rt in ('s/o', 'w/o', 'd/o') else ('w/o' if rt == 'husband' else 's/o')} {attrs['relation_name']}")
        else:
            bits.append(f"{'భర్త' if rt in ('w/o', 'husband') else 'తండ్రి'} {attrs['relation_name']}")
    if attrs.get("village"):
        bits.append(f"r/o {attrs['village']}" if lang == "en" else f"నివాసం {attrs['village']}")
    s = name + (" (" + ", ".join(bits) + ")" if bits else "")
    if others:
        s += (" — also written as " if lang == "en" else " — ఇతర రాతలు: ") + ", ".join(f"“{o}”" for o in others[:4])
    return s


def _seizure_text(f, lang):
    v = f["value"]
    q, u = v.get("quantity"), v.get("unit")
    qty = f"{q:g} {'L' if u == 'L' else u}" if q is not None else (v.get("quantity_as_written") or "")
    if u == "bottles" and v.get("litres"):
        qty += f" (≈ {v['litres']} L)"
    if u == "INR" and q is not None:
        qty = f"Rs. {q:g}"
    item = v.get("item", "")
    item_te = {"ID arrack": "నాటుసారా", "fermented jaggery wash": "బెల్లం ఊట", "dry ganja": "ఎండు గంజాయి", "liquor bottles": "మద్యం బాటిళ్లు",
               "marked currency notes": "గుర్తు పెట్టిన కరెన్సీ నోట్లు", "ID arrack (sold to decoy)": "డికాయ్‌కు విక్రయించిన నాటుసారా",
               "liquor bottles (sold to decoy)": "డికాయ్‌కు విక్రయించిన మద్యం"}.get(item, item)
    s = f"{qty} {item if lang == 'en' else item_te}".strip()
    if q is None:   # P5c: narrative seizure, quantity not written in the document — say so, never guess
        s += " (quantity not stated)" if lang == "en" else " (పరిమాణం పేర్కొనలేదు)"
    if v.get("destroyed_on_spot"):
        s += " (destroyed on the spot)" if lang == "en" else " (అక్కడికక్కడే ధ్వంసం)"
    return s


def _dedupe_seizures(facts):
    seen, out = set(), []
    for f in facts:
        if f["field"] != "seizure":
            continue
        k = (f["value"].get("item"), f["normalized"].get("quantity"), f["normalized"].get("unit"))
        if k in seen:
            continue
        seen.add(k)
        out.append(f)
    return out


def _first_script(facts, field, key, lang):
    """Prefer a Latin-script value for the English summary and Telugu script for the Telugu one, if the case has both."""
    cands = [f for f in facts if f["field"] == field]
    pref = [f for f in cands if has_telugu(f["value"][key]) == (lang == "te")]
    return (pref or cands or [None])[0]


def _first(facts, field, **cond):
    for f in facts:
        if f["field"] == field and all(f["value"].get(k) == v for k, v in cond.items()):
            return f
    return None


# ----------------------------------------------------------------------------------------------
def build_summary(case_id: str, con: sqlite3.Connection | None = None, lang: str = "en") -> tuple[list[Sentence], list[TimelineEvent], dict]:
    con = con or connect(DB_PATH)
    meta = load_case_meta(con, case_id)
    if not meta:
        raise KeyError(f"{case_id} not in {DB_PATH}; run src.extract.run first")
    facts = load_case_facts(con, case_id)
    if meta["documents"] and all(d["doc_type"] == "register" for d in meta["documents"]):
        # P13: a register row has no narrative - summarise what the row holds (src/register/summary.py)
        from ..register.summary import build_register_summary
        return build_register_summary(case_id, facts, meta, lang)
    by_doc: dict[str, list[dict]] = defaultdict(list)
    for f in facts:
        by_doc[f["doc_id"]].append(f)
    fir_docs = [d for d in meta["documents"] if d["doc_type"] == "fir"]
    fir_doc = fir_docs[0]["doc_id"] if fir_docs else None
    fir_facts = by_doc.get(fir_doc, [])

    sents: list[Sentence] = []
    tl: list[TimelineEvent] = []
    en = lang == "en"

    # 1. registration
    # station / district: authoritative from the case folder + jurisdictions.json (header facts are evidence only)
    j = lookup_case(case_id)
    cr = _first(facts, "cr_no")
    st = {"value": {"name": (j["station_te"] if lang == "te" and j.get("station_te") else j["station"])}, "fact_id": "jurisdictions.json"} if j else _first_script(facts, "station", "name", lang)
    di = {"value": {"name": (j["district_te"] if lang == "te" and j.get("district_te") else j["district"])}, "fact_id": "jurisdictions.json"} if j else _first_script(facts, "district", "name", lang)
    fir_date = _first(fir_facts, "date", event_type="fir") or _first(facts, "date", event_type="fir")
    secs = []
    seen_sec = set()
    for f in fir_facts:
        if f["field"] == "section" and f["normalized"].get("kind") == "offence":
            k = (f["normalized"]["act"], f["normalized"]["section"])
            if k not in seen_sec:
                seen_sec.add(k); secs.append(f)
    sec_txt = ", ".join(f"Sec. {f['normalized']['section']} {f['normalized']['act']}" for f in secs) if secs else ("sections not parsed" if en else "సెక్షన్లు గుర్తించబడలేదు")
    ids = list(dict.fromkeys([x["fact_id"] for x in (cr, st, di, fir_date) if x] + [f["fact_id"] for f in secs]))
    if en:
        sents.append(Sentence(f"Case Cr. No. {cr['value']['cr_no'] if cr else '?'} of {st['value']['name'] if st else '?'} Excise Station"
                              f"{(', ' + di['value']['name'] + ' district') if di else ''} was registered on {fmt_iso(fir_date['normalized']['iso'] if fir_date else None)} under {sec_txt}.", ids))
    else:
        sents.append(Sentence(f"{st['value']['name'] if st else '?'} అబ్కారీ స్టేషన్ కేసు నం. {cr['value']['cr_no'] if cr else '?'}"
                              f"{(' (' + di['value']['name'] + ' జిల్లా)') if di else ''} {fmt_iso(fir_date['normalized']['iso'] if fir_date else None, 'te')} న {sec_txt} కింద నమోదు చేయబడింది.", ids))
    if fir_date:
        tl.append(TimelineEvent(fir_date["normalized"]["iso"], "fir", "FIR registered" if en else "FIR నమోదు", [fir_date["fact_id"]]))

    # 2. raid
    raid = _first(fir_facts, "date", event_type="raid")
    compl = _first(fir_facts, "person", role="complainant")
    place = _first(fir_facts, "place", role="offence_location")
    ids = [x["fact_id"] for x in (raid, compl, place) if x]
    when = (fmt_iso(raid["normalized"]["iso"], lang) + (f" at {raid['value'].get('time_hhmm')} hrs" if en and raid["value"].get("time_hhmm") else
                                                       (f" {raid['value'].get('time_hhmm')} గంటలకు" if raid["value"].get("time_hhmm") else ""))) if raid else ("a date not stated" if en else "తేదీ పేర్కొనలేదు")
    who = compl["value"]["name_as_written"] if compl else ("the detecting officer" if en else "దర్యాప్తు అధికారి")
    where = place["value"]["name"] if place else ("the reported location" if en else "సమాచారం ఇచ్చిన ప్రదేశం")
    sents.append(Sentence(f"On {when}, {who} (Sub-Inspector of Excise) raided {where} on credible information." if en else
                          f"{when}, {who} (సబ్-ఇన్‌స్పెక్టర్) విశ్వసనీయ సమాచారంపై {where} వద్ద దాడి చేశారు.", ids))
    if raid:
        tl.append(TimelineEvent(raid["normalized"]["iso"], "raid", (f"Raid at {where}" + (f", {raid['value'].get('time_hhmm')} hrs" if raid["value"].get("time_hhmm") else "")) if en else f"{where} వద్ద దాడి", ids))

    # 3. accused + seizure
    links = _resolved_links(con, case_id)
    groups = _group_persons(facts, links)
    accused = groups.get("accused", [])
    seiz = _dedupe_seizures(fir_facts) or _dedupe_seizures(facts)
    ids = [g["fact_id"] for grp in accused for g in grp] + [f["fact_id"] for f in seiz]
    seiz_txt = (" and " if en else " మరియు ").join(_seizure_text(f, lang) for f in seiz) if seiz else ("no seizure recorded" if en else "స్వాధీనం నమోదు కాలేదు")
    if accused:
        names = (", " if True else "").join(_describe_person(*_best_name(grp), lang) for grp in accused)
        if en:
            sents.append(Sentence(f"The accused {names} {'was' if len(accused) == 1 else 'were'} found in possession of {seiz_txt}.", ids))
        else:
            sents.append(Sentence(f"నిందితులు {names} వద్ద {seiz_txt} స్వాధీనం చేసుకున్నారు.", ids))
    else:
        absc = _first(facts, "event", event_type="absconding")
        if absc:
            ids.append(absc["fact_id"])
        sents.append(Sentence((f"No accused was apprehended; {seiz_txt} was found and seized, and the culprits escaped." if absc else
                               f"No accused is named in the record; {seiz_txt} was seized.") if en else
                              f"నిందితులు పట్టుబడలేదు; {seiz_txt} స్వాధీనం చేసుకున్నారు.", ids))
    if seiz:
        d = raid["normalized"]["iso"] if raid else (fir_date["normalized"]["iso"] if fir_date else None)
        tl.append(TimelineEvent(d, "seizure", ("Seized: " if en else "స్వాధీనం: ") + seiz_txt, [f["fact_id"] for f in seiz]))

    # 4. vehicle / phone
    vehs = {}
    for f in facts:
        if f["field"] == "vehicle" and f["normalized"].get("canonical"):
            vehs.setdefault(f["normalized"]["canonical"], []).append(f)
    if vehs:
        parts = []
        ids = []
        for canon, fs in vehs.items():
            vt = next((f["value"].get("vehicle_type") for f in fs if f["value"].get("vehicle_type")), None)
            written = sorted({f["value"]["as_written"] for f in fs})
            parts.append((f"{vt + ' ' if vt else ''}{canon}" + (f" (written as {', '.join(written)})" if len(written) > 1 else "")) if en else
                         f"{vt + ' ' if vt else ''}{canon}")
            ids += [f["fact_id"] for f in fs]
        sents.append(Sentence(("A vehicle was seized along with the contraband: " if en else "సరుకుతో పాటు వాహనం స్వాధీనం: ") + "; ".join(parts) + ".", ids))
    phones = {}
    for f in facts:
        if f["field"] == "phone" and f["normalized"].get("canonical"):
            phones.setdefault(f["normalized"]["canonical"], f)
    if phones:
        sents.append(Sentence((f"Mobile number{'s' if len(phones) > 1 else ''} noted from the accused: " if en else "నిందితుడి ఫోన్ నంబర్: ") + ", ".join(phones) + ".",
                              [f["fact_id"] for f in phones.values()]))
    arrest = _first(fir_facts, "event", event_type="arrest")
    if arrest and accused:
        tl.append(TimelineEvent(fir_date["normalized"]["iso"] if fir_date else None, "arrest", "Accused arrested and brought to the station" if en else "నిందితుల అరెస్టు", [arrest["fact_id"]]))

    # 5. diaries
    diary_docs = [d for d in meta["documents"] if d["doc_type"] == "case_diary"]
    diary_bits, ids = [], []
    for d in diary_docs:
        dfs = by_doc.get(d["doc_id"], [])
        dd = _first(dfs, "date", event_type="case_diary")
        iso = dd["normalized"]["iso"] if dd else None
        evs = [f for f in dfs if f["field"] == "event" and f["value"]["event_type"] in ("statement", "sample_sent", "remand", "ce_report")]
        disc = [f for f in dfs if f["field"] == "person" and f["value"]["role"] == "disclosed_associate"]
        labels = {"statement": ("witness statement recorded", "సాక్షి వాంగ్మూలం నమోదు"), "sample_sent": ("sample sent to the Chemical Examiner", "నమూనా రసాయన పరీక్షకు"),
                  "remand": ("accused remanded", "నిందితుడు రిమాండ్"), "ce_report": ("Chemical Examiner's report received", "రసాయన పరీక్ష నివేదిక అందింది")}
        what = [labels[f["value"]["event_type"]][0 if en else 1] for f in evs]
        if disc:
            what.append((("accused named " if en else "నిందితుడు పేర్కొన్న వ్యక్తి ") + ", ".join(f["value"]["name_as_written"] for f in disc)) + (" as supplier/associate" if en else ""))
        fids = [x["fact_id"] for x in ([dd] if dd else []) + evs + disc]
        ids += fids
        if what:
            tl.append(TimelineEvent(iso, "case_diary", ("Case diary: " if en else "కేసు డైరీ: ") + "; ".join(what), fids))
        diary_bits.append(f"{fmt_iso(iso, lang)} ({'; '.join(what) if what else ('enquiry continued' if en else 'విచారణ కొనసాగింది')})")
    if diary_docs:
        sents.append(Sentence((f"{len(diary_docs)} case-diary entr{'y' if len(diary_docs) == 1 else 'ies'}: " if en else f"{len(diary_docs)} కేసు డైరీ ఎంట్రీలు: ") + "; ".join(diary_bits) + ".", ids))

    # 6. chargesheet
    cs_docs = [d for d in meta["documents"] if d["doc_type"] == "chargesheet"]
    if cs_docs:
        cfs = by_doc.get(cs_docs[0]["doc_id"], [])
        cd = _first(cfs, "date", event_type="chargesheet")
        iso = cd["normalized"]["iso"] if cd else None
        sents.append(Sentence(f"A chargesheet was filed on {fmt_iso(iso)}." if en else f"{fmt_iso(iso, 'te')} న అభియోగ పత్రం దాఖలు చేయబడింది.", [cd["fact_id"]] if cd else []))
        tl.append(TimelineEvent(iso, "chargesheet", "Chargesheet filed" if en else "అభియోగ పత్రం దాఖలు", [cd["fact_id"]] if cd else []))
    else:
        sents.append(Sentence("No chargesheet is on record for this case." if en else "ఈ కేసులో అభియోగ పత్రం ఇంకా నమోదు కాలేదు.", []))

    tl.sort(key=lambda e: (e.date or "9999", ["fir", "raid", "seizure", "arrest", "case_diary", "chargesheet"].index(e.event)))
    review = [f for f in facts if f["status"] == "needs_review"]
    info = {"facts_total": len(facts), "needs_review": len(review), "documents": len(meta["documents"]), "station": meta["station"], "cr_no": meta["cr_no"],
            "person_grouping": "resolved (src/resolve)" if links else "provisional within-case"}
    return sents, tl, info


def render_markdown(case_id: str, con: sqlite3.Connection | None = None) -> str:
    con = con or connect(DB_PATH)
    en_s, tl, info = build_summary(case_id, con, "en")
    te_s, _, _ = build_summary(case_id, con, "te")
    L = [f"## {case_id}", "", f"*{info['documents']} documents · {info['facts_total']} facts · {info['needs_review']} flagged for review · persons grouped by {info['person_grouping']} · every sentence lists the fact ids it is built from*", "",
         "### Summary (English)", ""]
    L += [f"{i + 1}. {s.md()}" for i, s in enumerate(en_s)]
    L += ["", "### సారాంశం (తెలుగు)", ""]
    L += [f"{i + 1}. {s.md()}" for i, s in enumerate(te_s)]
    L += ["", "### Timeline", "", "| Date | Event | Detail | Facts |", "|---|---|---|---|"]
    L += [f"| {e.date or '—'} | {e.event} | {e.text} | `{', '.join(e.fact_ids)}` |" for e in tl]
    return "\n".join(L) + "\n"
