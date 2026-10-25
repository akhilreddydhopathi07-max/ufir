"""Draft generation from stored facts (P9c — C5 / O2). No language model.

Two drafts, in English and Telugu:
  * chargesheet(con, case_id, lang) — a charge sheet / final report draft built ONLY from the facts of documents that come
    before a charge sheet (FIR, case diaries). A charge sheet already in the record is never read, so the draft is what u-FIR
    would have produced on the day the officer sat down to write it — and the evaluation can compare it with the real one.
  * next_diary(con, case_id, lang) — the next case diary entry: progress so far, suggested next steps, and blanks for today.

How "never guessed" is enforced. Every line is a fixed template (src/draft/templates.py) whose {slots} are filled by small
pure renderers from cited sources: stored facts (fact ids), offence-map entries that the verified statute index confirms
(MAP:…), stored legal suggestions (SUG:…), officer decisions (DEC:…), identity review cards (CARD:…) and documents of the
record (DOC:…). Integer parameters number the lists. Anything the record does not hold is the visible placeholder
"[to be filled by officer]". `verify_line` re-renders a line from its cited sources and checks every source exists in the
draft's basis — the tests run it on every line of every draft.
"""
from __future__ import annotations

import json
import sqlite3
from collections import defaultdict
from functools import lru_cache

from ..extract.store import load_case_facts, load_case_meta
from ..ingest.jurisdiction import load_jurisdictions, station_code_from_case_id
from ..ingest.translit import has_telugu
from ..summarise.summarise import _best_name, _dedupe_seizures, _describe_person, _seizure_text, fmt_iso
from .templates import AND, DOC_TITLE, DOC_UNDATED, PH, template

KINDS = ("chargesheet", "diary")
EVENT_ORDER = ("arrest", "remand", "absconding", "statement", "sample_sent", "ce_report")


# ------------------------------------------------------------------------------------------------ context (the draft's basis)
@lru_cache(maxsize=1)
def _legal():
    from ..legal.suggest import LegalEngine
    eng = LegalEngine()
    return eng, {e["id"]: e for e in eng.map["entries"]}


class Ctx:
    """Everything a draft may cite. `facts` holds only the facts of the documents the draft is built from."""

    def __init__(self, con: sqlite3.Connection, case_id: str, exclude_doc_types: tuple[str, ...] = ()):
        self.case_id = case_id
        self.meta = load_case_meta(con, case_id) or {"documents": []}
        self.docs = {d["doc_id"]: d for d in self.meta["documents"] if d["doc_type"] not in exclude_doc_types}
        self.excluded_docs = [d["doc_id"] for d in self.meta["documents"] if d["doc_type"] in exclude_doc_types]
        order = {d: i for i, d in enumerate(sorted(self.docs, key=lambda d: self.docs[d]["file"]))}
        facts = [f for f in load_case_facts(con, case_id) if f["doc_id"] in self.docs]
        facts.sort(key=lambda f: (order[f["doc_id"]], f["evidence"]["start"]))
        self.facts = {f["fact_id"]: f for f in facts}
        self.order = list(self.facts)
        self.links = dict(con.execute("SELECT fact_id, person_id FROM mention_links WHERE case_id=?", (case_id,)).fetchall())
        self.edges = [r for r in con.execute("SELECT src, dst, edge_type, evidence_fact_id FROM graph_edges WHERE case_id=? AND edge_type IN "
                                             "('phone_of','used_vehicle')", (case_id,)) if r[3] in self.facts]
        dec = {}
        try:
            for did, ot, oid, action, vj, uid, role, ts in con.execute(
                    "SELECT decision_id, object_type, object_id, action, value_json, user_id, role, ts FROM officer_decisions "
                    "WHERE object_type IN ('legal_suggestion','identity_review_card') ORDER BY decision_id"):
                dec[(ot, oid)] = {"id": f"DEC:{did}", "action": action, "value": json.loads(vj) if vj else None, "user": uid, "role": role, "ts": ts}
        except sqlite3.OperationalError:
            pass
        self.latest = dec
        self.decisions = {d["id"]: d for d in dec.values()}
        self.sugs = {sid: json.loads(cj) for sid, cj in con.execute("SELECT suggestion_id, card_json FROM legal_suggestions WHERE case_id=?", (case_id,))}
        self.cards = {cid: json.loads(pj) for cid, pj in con.execute("SELECT card_id, persons_json FROM identity_review_cards")}
        try:     # queued identity pairs (P6b triage): the precise "these two may be one person" statements behind each card
            self.pairs = [(a, b, c) for a, b, c in con.execute(
                "SELECT person_a, person_b, card_id FROM identity_review_queue WHERE tier='active' AND card_id IS NOT NULL")]
        except sqlite3.OperationalError:
            self.pairs = []
        eng, entries = _legal()
        self.map_entries = entries
        from ..legal.suggest import suggest_for_case
        _, res = suggest_for_case(con, case_id, eng, facts=facts)          # engine run on THIS basis only
        self.engine_suggestions = res["suggestions"]

    # -- helpers
    def of(self, field: str, **cond) -> list[dict]:
        return [self.facts[i] for i in self.order if self.facts[i]["field"] == field
                and all(self.facts[i]["value"].get(k) == v for k, v in cond.items())]

    def doc_date_fact(self, doc_id: str) -> str | None:
        dtype = self.docs[doc_id]["doc_type"]
        cands = [f for f in self.facts.values() if f["doc_id"] == doc_id and f["field"] == "date" and f["value"].get("event_type") == dtype
                 and f["normalized"].get("iso")]
        cands.sort(key=lambda f: (f["status"] != "auto_accepted", -f["confidence"], f["evidence"]["start"]))
        return cands[0]["fact_id"] if cands else None

    def doc_ref(self, doc_id: str) -> str:
        return self.doc_date_fact(doc_id) or f"DOC:{doc_id}"

    def has(self, ref: str) -> bool:
        kind, _, key = ref.partition(":") if ref.split(":")[0] in ("MAP", "SUG", "DEC", "CARD", "DOC", "JUR") else ("FACT", "", ref)
        if kind == "FACT":
            return ref in self.facts
        if kind == "MAP":
            e = self.map_entries.get(key)
            return bool(e) and _legal()[0].index.verify(e["act"], e["section"])[0]
        if kind == "SUG":
            return key in self.sugs
        if kind == "DEC":
            return ref in self.decisions
        if kind == "CARD":
            return key in self.cards
        if kind == "JUR":          # the Department's station register (data/jurisdictions.json) — only this case's station
            return key == station_code_from_case_id(self.case_id) and key in load_jurisdictions()["by_code"]
        return key in self.docs


# ------------------------------------------------------------------------------------------------ renderers (pure functions of cited sources)
def _group(ctx: Ctx, ids: list[str]) -> list[list[dict]]:
    groups: dict[str, list[dict]] = {}
    for i in ids:
        f = ctx.facts[i]
        groups.setdefault(ctx.links.get(i, i), []).append(f)
    return list(groups.values())


def _name(group: list[dict], lang: str) -> str:
    if lang == "te":
        te = [g["value"]["name_as_written"] for g in group if has_telugu(g["value"]["name_as_written"])]
        if te:
            return max(te, key=len)
    return _best_name(group)[0]


def _join(xs: list[str], lang: str) -> str:
    xs = [x for x in xs if x]
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + AND[lang] + xs[-1] if xs else ""


def _vehicle(f: dict) -> str:
    plate = f["normalized"].get("canonical") or f["value"].get("as_written", "")
    vt = (f["value"].get("vehicle_type") or "").strip()
    for pre in ("in a ", "in an ", "in ", "a ", "an "):
        if vt.lower().startswith(pre):
            vt = vt[len(pre):]
            break
    return f"{plate} ({vt})" if vt else plate


def _doc_title(ctx: Ctx, ref: str, lang: str) -> str:
    li = 1 if lang == "te" else 0
    if ref.startswith("DOC:"):
        d = ctx.docs[ref[4:]]
        return DOC_UNDATED.get(d["doc_type"], ("{file}", "{file}"))[li].format(file=d["file"])
    f = ctx.facts[ref]
    return DOC_TITLE[f["value"]["event_type"]][li].format(date=fmt_iso(f["normalized"]["iso"], lang))


def _citation(ctx: Ctx, ref: str) -> str:
    kind, _, key = ref.partition(":")
    if kind == "MAP":
        e = ctx.map_entries[key]
        return f"{e['act']} s.{e['section']}"
    if kind == "SUG":
        return ctx.sugs[key]["citation"]
    d = ctx.decisions[ref]                     # an officer's edited citation
    return (d["value"] or {}).get("citation") or "?"


def _decision(ctx: Ctx, ref: str, lang: str) -> str:
    d = ctx.decisions[ref]
    when = (d["ts"] or "")[:10]
    return f"{d['user']} ({d['role']}), {when}"


RENDER = {
    "person": lambda ctx, ids, lang: (lambda g: _describe_person(_name(g, lang), [o for o in _best_name(g)[1] if o != _name(g, lang)][:3],
                                                                 _best_name(g)[2], lang))(_group(ctx, ids)[0]),
    "names": lambda ctx, ids, lang: _join([_name(g, lang) for g in _group(ctx, ids)], lang),
    "date": lambda ctx, ids, lang: fmt_iso(ctx.facts[ids[0]]["normalized"]["iso"], lang),
    "cr_no": lambda ctx, ids, lang: ctx.facts[ids[0]]["value"]["cr_no"],
    "name_value": lambda ctx, ids, lang: ctx.facts[ids[0]]["value"]["name"],
    "seizure": lambda ctx, ids, lang: _seizure_text(ctx.facts[ids[0]], lang),
    "seizures": lambda ctx, ids, lang: "; ".join(_seizure_text(ctx.facts[i], lang) for i in ids),
    "vehicle": lambda ctx, ids, lang: _vehicle(ctx.facts[ids[0]]),
    "vehicles": lambda ctx, ids, lang: ", ".join(_vehicle(ctx.facts[i]) for i in ids),
    "phones": lambda ctx, ids, lang: ", ".join(dict.fromkeys(ctx.facts[i]["normalized"].get("canonical") or ctx.facts[i]["value"]["as_written"] for i in ids)),
    "sections_cited": lambda ctx, ids, lang: ", ".join(dict.fromkeys(
        (f"{ctx.facts[i]['normalized']['act']} s.{ctx.facts[i]['normalized']['section']}" if ctx.facts[i]["normalized"].get("act") else ctx.facts[i]["value"]["raw"])
        for i in ids)),
    "citation": lambda ctx, ids, lang: _citation(ctx, ids[0]),
    "decision": lambda ctx, ids, lang: _decision(ctx, ids[0], lang),
    "docs": lambda ctx, ids, lang: ", ".join(dict.fromkeys(_doc_title(ctx, r, lang) for r in ids)),
    "doc": lambda ctx, ids, lang: _doc_title(ctx, ids[0], lang),
    "card": lambda ctx, ids, lang: ids[0].split(":", 1)[1],
    "jur_station": lambda ctx, ids, lang: (lambda j: (j.get("station_te") if lang == "te" else None) or j["station"])(load_jurisdictions()["by_code"][ids[0][4:]]),
    "jur_district": lambda ctx, ids, lang: (lambda j: (j.get("district_te") if lang == "te" else None) or j["district"])(load_jurisdictions()["by_code"][ids[0][4:]]),
}


def render_line(ctx: Ctx, line: dict, lang: str) -> str:
    vals = {name: RENDER[r](ctx, ids, lang) for name, (r, ids) in line["slots"].items()}
    return template(line["tid"], lang).format(PH=PH[lang], **line["params"], **vals)


def make(ctx: Ctx, lang: str, tid: str, slots: dict | None = None, params: dict | None = None, extra: list[str] | None = None) -> dict:
    slots = slots or {}
    params = params or {}
    assert all(isinstance(v, int) for v in params.values()), "parameters must be integers"
    srcs = list(dict.fromkeys([i for _, ids in slots.values() for i in ids] + list(extra or [])))
    line = {"tid": tid, "slots": slots, "params": params, "sources": srcs}
    line["text"] = render_line(ctx, line, lang)
    tpl = template(tid, lang)
    line["kind"] = "placeholder" if "{PH}" in tpl else ("fact" if srcs else "template")
    return line


def verify_line(ctx: Ctx, line: dict, lang: str) -> list[str]:
    """Problems with one line: a missing source, a source outside the basis, case content without a source, or text that
    does not re-render from its template and sources."""
    problems = [f"source not in basis: {s}" for s in line["sources"] if not ctx.has(s)]
    if line["slots"] and not line["sources"]:
        problems.append("slots without sources")
    if not problems and render_line(ctx, line, lang) != line["text"]:
        problems.append("text does not re-render from its sources")
    tpl = template(line["tid"], lang)
    if "{" in tpl.replace("{PH}", "").replace("{i}", "").replace("{j}", "").replace("{n}", "") and not line["slots"]:
        problems.append("template has slots but none were filled")
    return problems


# ------------------------------------------------------------------------------------------------ shared pieces
def _pick(facts: list[dict], lang: str, key: str = "name", prefer: str | None = None) -> dict | None:
    """Selection only (the cited fact is rendered as recorded): a value matching `prefer` first, then the draft's script,
    then auto-accepted facts."""
    if not facts:
        return None
    norm = lambda x: "".join(ch for ch in str(x).lower() if ch.isalnum())  # noqa: E731
    return sorted(facts, key=lambda f: (bool(prefer) and norm(f["value"].get(key, "")) != norm(prefer),
                                        has_telugu(str(f["value"].get(key, ""))) != (lang == "te"), f["status"] != "auto_accepted"))[0]


def _persons(ctx: Ctx, role: str, rule_has: str | None = None, rule_not: str | None = None) -> list[list[str]]:
    """Persons with at least one mention in this role; each group holds ALL their mentions in the basis (any role), so the
    name and particulars come from everything the record says about them."""
    ids = [f["fact_id"] for f in ctx.of("person", role=role) if (rule_has is None or rule_has in (f["rule"] or ""))
           and (rule_not is None or rule_not not in (f["rule"] or ""))]
    pids = list(dict.fromkeys(ctx.links.get(i, i) for i in ids))
    allp = ctx.of("person")
    return [[f["fact_id"] for f in allp if ctx.links.get(f["fact_id"], f["fact_id"]) == pid] for pid in pids]


def _events(ctx: Ctx) -> dict[str, list[dict]]:
    out = defaultdict(list)
    for f in ctx.of("event"):
        out[f["value"].get("event_type")].append(f)
    return out


def _event_line(ctx, lang, tid, evs: list[dict]) -> dict:
    refs = list(dict.fromkeys(ctx.doc_ref(f["doc_id"]) for f in evs))
    return make(ctx, lang, tid, {"docs": ("docs", refs)}, extra=[f["fact_id"] for f in evs])


def _case_lines(ctx: Ctx, lang: str) -> list[dict]:
    L = []
    jur = f"JUR:{station_code_from_case_id(ctx.case_id)}"
    for field, tid, rend in (("station", "station", "jur_station"), ("district", "district", "jur_district")):
        f = _pick(ctx.of(field), lang, prefer=ctx.meta.get(field) if lang == "en" else None)
        if f and has_telugu(f["value"]["name"]) == (lang == "te"):
            L.append(make(ctx, lang, tid, {tid: ("name_value", [f["fact_id"]])}))
        elif ctx.has(jur):     # the record names it only in the other script (or not at all): the station register's name
            L.append(make(ctx, lang, tid, {tid: (rend, [jur])}, extra=[f["fact_id"]] if f else None))
        else:
            L.append(make(ctx, lang, tid + "_ph"))
    cr = _pick(ctx.of("cr_no"), lang, "cr_no")
    L.append(make(ctx, lang, "crno", {"cr_no": ("cr_no", [cr["fact_id"]])}) if cr else make(ctx, lang, "crno_ph"))
    return L


def _dates(ctx: Ctx, event: str) -> list[dict]:
    return [f for f in ctx.of("date", event_type=event) if f["normalized"].get("iso")]


def _raid_lines(ctx: Ctx, lang: str) -> list[dict]:
    raid = _pick(_dates(ctx, "raid"), lang, "raw")
    comp = _persons(ctx, "complainant")
    place = _pick(ctx.of("place", role="offence_location"), lang)
    if raid and comp and place:
        return [make(ctx, lang, "bf_raid", {"date": ("date", [raid["fact_id"]]), "complainant": ("names", comp[0]),
                                            "place": ("name_value", [place["fact_id"]])})]
    if raid and comp:
        return [make(ctx, lang, "bf_raid_noplace", {"date": ("date", [raid["fact_id"]]), "complainant": ("names", comp[0])})]
    return [make(ctx, lang, "bf_raid_ph")]


def _accused_groups(ctx: Ctx) -> list[list[str]]:
    return _persons(ctx, "accused")


def _seizure_ids(ctx: Ctx) -> list[str]:
    return [f["fact_id"] for f in _dedupe_seizures([ctx.facts[i] for i in ctx.order])]


def _vehicle_ids(ctx: Ctx, lang: str = "en") -> list[str]:
    seen, out = set(), []
    for f in sorted(ctx.of("vehicle"), key=lambda f: (has_telugu(f["value"].get("vehicle_type") or "") != (lang == "te"), f["status"] != "auto_accepted")):
        k = f["normalized"].get("canonical") or f["value"].get("as_written")
        if k not in seen:
            seen.add(k)
            out.append(f["fact_id"])
    return out


def _open_cards_between(ctx: Ctx, pids: list[str]) -> dict[tuple[int, int], str]:
    """(i, j) accused positions that the resolver queued as a possible same-person pair, on a card no officer has decided."""
    out = {}
    pos = {p: k for k, p in enumerate(pids)}
    for a, b, cid in ctx.pairs:
        if a in pos and b in pos and a != b:
            d = ctx.latest.get(("identity_review_card", cid))
            if d and d["action"] in ("same_person", "different_people"):
                continue
            i, j = sorted((pos[a], pos[b]))
            out.setdefault((i, j), cid)
    return out


def _sections(ctx: Ctx, lang: str) -> tuple[list[dict], int]:
    """Officer-accepted suggestions; if none, the engine's core suggestions on this basis, marked pending. Returns lines and
    the number of pending suggestions."""
    L = []
    accepted = [(oid, d) for (ot, oid), d in ctx.latest.items() if ot == "legal_suggestion" and oid.startswith(ctx.case_id + ":")
                and d["action"] in ("accept", "edit")]
    rejected = {oid for (ot, oid), d in ctx.latest.items() if ot == "legal_suggestion" and d["action"] == "reject"}
    pending = 0
    if accepted:
        for oid, d in sorted(accepted):
            cite = ("citation", [d["id"]]) if d["action"] == "edit" else ("citation", [f"SUG:{oid}"])
            L.append(make(ctx, lang, "sec_accepted", {"citation": cite, "decision": ("decision", [d["id"]])}))
    else:
        for c in ctx.engine_suggestions:
            if c["tier"] != "core" or f"{ctx.case_id}:L:{c['map_entry']}" in rejected:
                continue
            pending += 1
            L.append(make(ctx, lang, "sec_pending", {"citation": ("citation", [f"MAP:{c['map_entry']}"])},
                          extra=[t["fact_id"] for t in c["triggering_facts"] if t["fact_id"] in ctx.facts]))
    fir_secs = [f["fact_id"] for f in ctx.of("section") if ctx.docs[f["doc_id"]]["doc_type"] == "fir"]
    if fir_secs:
        L.append(make(ctx, lang, "sec_fir", {"sections": ("sections_cited", fir_secs)}))
    if not L:
        L.append(make(ctx, lang, "sec_none"))
    return L, pending


def _ce_line(ctx: Ctx, lang: str, ev: dict) -> dict:
    if ev.get("ce_report"):
        return _event_line(ctx, lang, "ce_received", ev["ce_report"])
    if ev.get("sample_sent"):
        return _event_line(ctx, lang, "ce_awaited", ev["sample_sent"])
    return make(ctx, lang, "ce_none")


# ------------------------------------------------------------------------------------------------ the two drafts
def _section(heading_tid: str | None, lines: list[dict], ctx: Ctx, lang: str) -> dict:
    return {"heading": template(heading_tid, lang) if heading_tid else None, "heading_tid": heading_tid, "lines": lines}


def chargesheet(con: sqlite3.Connection, case_id: str, lang: str = "en") -> dict:
    ctx = Ctx(con, case_id, exclude_doc_types=("chargesheet",))
    ev = _events(ctx)
    top = [make(ctx, lang, "banner"), make(ctx, lang, "basis_cs", params={"n": len(ctx.docs)}), make(ctx, lang, "court")]

    case = _case_lines(ctx, lang)
    fir = _pick(_dates(ctx, "fir"), lang, "raw")
    case.append(make(ctx, lang, "firdate", {"date": ("date", [fir["fact_id"]])}) if fir else make(ctx, lang, "firdate_ph"))
    raid = _pick(_dates(ctx, "raid"), lang, "raw")
    case.append(make(ctx, lang, "raiddate", {"date": ("date", [raid["fact_id"]])}) if raid else make(ctx, lang, "raiddate_ph"))
    place = _pick(ctx.of("place", role="offence_location"), lang)
    case.append(make(ctx, lang, "place", {"place": ("name_value", [place["fact_id"]])}) if place else make(ctx, lang, "place_ph"))
    case.append(make(ctx, lang, "subdate"))

    acc = []
    groups = _accused_groups(ctx)
    pids = [ctx.links.get(g[0], g[0]) for g in groups]
    pairs = _open_cards_between(ctx, pids)
    for k, g in enumerate(groups, 1):
        acc.append(make(ctx, lang, "acc", {"person": ("person", g)}, {"i": k}))
        acc.append(make(ctx, lang, "acc_status"))
        for (a, b), cid in pairs.items():
            if b == k - 1:
                acc.append(make(ctx, lang, "acc_card", {"card": ("card", [f"CARD:{cid}"])}, {"j": a + 1}))
    if not groups:
        acc.append(make(ctx, lang, "acc_none"))
    phones = [f["fact_id"] for f in ctx.of("phone")]
    if phones:      # case-level: which accused a number belongs to is for the officer to confirm
        acc.append(make(ctx, lang, "acc_phones", {"phones": ("phones", phones)}))

    secs, _ = _sections(ctx, lang)

    bf = _raid_lines(ctx, lang)
    if groups:
        bf.append(make(ctx, lang, "bf_accused", {"accused": ("names", [i for g in groups for i in g])}))
    seiz = _seizure_ids(ctx)
    if seiz:
        bf.append(make(ctx, lang, "bf_seized", {"seizures": ("seizures", seiz)}))
    veh = _vehicle_ids(ctx, lang)
    if veh:
        bf.append(make(ctx, lang, "bf_vehicle", {"vehicles": ("vehicles", veh)}))
    for et, tid in (("arrest", "bf_arrest"), ("remand", "bf_remand"), ("absconding", "bf_abscond"), ("statement", "bf_statement"),
                    ("sample_sent", "bf_sample")):
        if ev.get(et):
            bf.append(_event_line(ctx, lang, tid, ev[et]))
    disc = _persons(ctx, "disclosed_associate")
    if disc:
        bf.append(make(ctx, lang, "bf_disclosure", {"names": ("names", [i for g in disc for i in g])}))
    bf.append(make(ctx, lang, "bf_conclusion"))

    prop = [make(ctx, lang, "prop", {"seizure": ("seizure", [i])}, {"i": k}) for k, i in enumerate(seiz, 1)] or [make(ctx, lang, "prop_none")]
    vehl = [make(ctx, lang, "veh", {"vehicle": ("vehicle", [i])}, {"i": k}) for k, i in enumerate(veh, 1)] or [make(ctx, lang, "veh_none")]

    wit, seen, k = [], {ctx.links.get(i, i) for g in groups for i in g}, 0
    for role, tid, kw in (("complainant", "lw_complainant", {}), ("witness", "lw_mediator", {"rule_has": "mediator"}),
                          ("witness", "lw_witness", {"rule_not": "mediator"}), ("officer", "lw_officer", {})):
        for g in _persons(ctx, role, **kw):
            pid = ctx.links.get(g[0], g[0])
            if pid in seen:
                continue
            seen.add(pid)
            k += 1
            wit.append(make(ctx, lang, tid, {"person": ("person", g)}, {"i": k}))
    if ev.get("sample_sent"):
        k += 1
        wit.append(make(ctx, lang, "lw_ce", {"docs": ("docs", list(dict.fromkeys(ctx.doc_ref(f["doc_id"]) for f in ev["sample_sent"])))},
                        {"i": k}, extra=[f["fact_id"] for f in ev["sample_sent"]]))
    if not wit:
        wit.append(make(ctx, lang, "lw_none"))

    docs = [make(ctx, lang, "doc", {"doc": ("doc", [ctx.doc_ref(d)])}, {"i": k}) for k, d in enumerate(sorted(ctx.docs, key=lambda d: ctx.docs[d]["file"]), 1)]
    docs.append(make(ctx, lang, "doc_mahazar", params={"i": len(docs) + 1}))

    sections = [_section(None, top, ctx, lang), _section("h_case", case, ctx, lang), _section("h_accused", acc, ctx, lang),
                _section("h_sections", secs, ctx, lang), _section("h_facts", bf, ctx, lang), _section("h_property", prop, ctx, lang),
                _section("h_vehicle", vehl, ctx, lang), _section("h_witnesses", wit, ctx, lang),
                _section("h_ce", [_ce_line(ctx, lang, ev)], ctx, lang), _section("h_docs", docs, ctx, lang),
                _section("h_submit", [make(ctx, lang, "sub_io"), make(ctx, lang, "sub_sig")], ctx, lang)]
    return _finish(ctx, "chargesheet", lang, template("cs_title", lang), sections)


def next_diary(con: sqlite3.Connection, case_id: str, lang: str = "en") -> dict:
    ctx = Ctx(con, case_id)
    ev = _events(ctx)
    diaries = [d for d in ctx.docs if ctx.docs[d]["doc_type"] == "case_diary"]
    n = len(diaries) + 1
    top = [make(ctx, lang, "banner"), make(ctx, lang, "basis_cd", params={"n": len(ctx.docs)})]
    head = _case_lines(ctx, lang) + [make(ctx, lang, "cd_date")]

    prog = []
    fir = _pick(_dates(ctx, "fir"), lang, "raw")
    if fir:
        prog.append(make(ctx, lang, "cd_fir", {"date": ("date", [fir["fact_id"]])}))
    fir_secs = [f["fact_id"] for f in ctx.of("section") if ctx.docs[f["doc_id"]]["doc_type"] == "fir"]
    if fir_secs:
        prog.append(make(ctx, lang, "sec_fir", {"sections": ("sections_cited", fir_secs)}))
    prog += _raid_lines(ctx, lang)
    groups = _accused_groups(ctx)
    if groups:
        prog.append(make(ctx, lang, "bf_accused", {"accused": ("names", [i for g in groups for i in g])}))
    seiz = _seizure_ids(ctx)
    if seiz:
        prog.append(make(ctx, lang, "bf_seized", {"seizures": ("seizures", seiz)}))
    veh = _vehicle_ids(ctx, lang)
    if veh:
        prog.append(make(ctx, lang, "bf_vehicle", {"vehicles": ("vehicles", veh)}))
    for et, tid in (("arrest", "bf_arrest"), ("remand", "bf_remand"), ("absconding", "bf_abscond"), ("statement", "bf_statement"),
                    ("sample_sent", "bf_sample")):
        if ev.get(et):
            prog.append(_event_line(ctx, lang, tid, ev[et]))
    prog.append(_ce_line(ctx, lang, ev))
    disc = _persons(ctx, "disclosed_associate")
    if disc:
        prog.append(make(ctx, lang, "bf_disclosure", {"names": ("names", [i for g in disc for i in g])}))
    cs = _pick(_dates(ctx, "chargesheet"), lang, "raw")
    if cs:
        prog.append(make(ctx, lang, "cd_cs", {"date": ("date", [cs["fact_id"]])}))

    nxt = []
    if ev.get("sample_sent") and not ev.get("ce_report"):
        nxt.append(_event_line(ctx, lang, "ns_ce", ev["sample_sent"]))
    if ev.get("absconding"):
        nxt.append(_event_line(ctx, lang, "ns_abscond", ev["absconding"]))
    for g in disc:
        nxt.append(make(ctx, lang, "ns_disclosure", {"names": ("names", g)}))
    pids = [ctx.links.get(g[0], g[0]) for g in groups]
    for cid in dict.fromkeys(_open_cards_between(ctx, pids).values()):
        nxt.append(make(ctx, lang, "ns_identity", {"card": ("card", [f"CARD:{cid}"])}))
    secs, pending = _sections(ctx, lang)
    if pending:
        maps = [s for line in secs if line["tid"] == "sec_pending" for s in line["sources"] if s.startswith("MAP:")]
        nxt.append(make(ctx, lang, "ns_sections", params={"n": pending}, extra=maps))
    if not cs and not ev.get("ce_report") and ev.get("sample_sent"):
        nxt.append(make(ctx, lang, "ns_cs", extra=[f["fact_id"] for f in ev["sample_sent"]]))

    today = [make(ctx, lang, t) for t in ("cd_today", "cd_wit_today", "cd_next_officer", "cd_sig")]
    title = template("cd_title", lang).format(n=n)
    sections = [_section(None, top + head, ctx, lang), _section("h_progress", prog, ctx, lang), _section("h_next", nxt, ctx, lang),
                _section("h_today", today, ctx, lang)]
    return _finish(ctx, "diary", lang, title, sections, entry_no=n)


def _finish(ctx: Ctx, kind: str, lang: str, title: str, sections: list[dict], **extra) -> dict:
    lines = [ln for s in sections for ln in s["lines"]]
    return {"case_id": ctx.case_id, "kind": kind, "lang": lang, "title": title, "sections": sections,
            "basis_documents": sorted(ctx.docs), "excluded_documents": ctx.excluded_docs,
            "n_lines": len(lines), "n_placeholders": sum(ln["text"].count(PH[lang]) for ln in lines),
            "n_fact_lines": sum(1 for ln in lines if ln["kind"] == "fact"), **extra, "_ctx": ctx}


def to_text(draft: dict) -> str:
    out = [draft["title"], ""]
    for s in draft["sections"]:
        if s["heading"]:
            out += ["", s["heading"]]
        out += [ln["text"] for ln in s["lines"]]
    return "\n".join(out).strip() + "\n"


def build(con: sqlite3.Connection, case_id: str, kind: str, lang: str = "en") -> dict:
    if kind not in KINDS:
        raise ValueError(f"kind must be one of {KINDS}")
    return chargesheet(con, case_id, lang) if kind == "chargesheet" else next_diary(con, case_id, lang)


def source_details(draft: dict) -> dict[str, dict]:
    """What each cited source is, for hover text / footnotes in the UI."""
    ctx: Ctx = draft["_ctx"]
    out = {}
    for s in draft["sections"]:
        for ln in s["lines"]:
            for ref in ln["sources"]:
                if ref in out:
                    continue
                if ref in ctx.facts:
                    f = ctx.facts[ref]
                    out[ref] = {"type": "fact", "field": f["field"], "doc_id": f["doc_id"], "evidence": f["evidence"]["text"],
                                "confidence": f["confidence"], "status": f["status"]}
                elif ref.startswith("MAP:"):
                    e = ctx.map_entries[ref[4:]]
                    out[ref] = {"type": "verified section (offence map + statute index)", "evidence": f"{e['act']} s.{e['section']}"}
                elif ref.startswith("SUG:"):
                    out[ref] = {"type": "stored legal suggestion", "evidence": ctx.sugs[ref[4:]]["citation"]}
                elif ref.startswith("DEC:"):
                    d = ctx.decisions[ref]
                    out[ref] = {"type": "officer decision", "evidence": f"{d['action']} by {d['user']} ({d['role']}) {d['ts']}"}
                elif ref.startswith("CARD:"):        # only the persons of THIS case — a card can hold records from other jurisdictions
                    here = set(ctx.links.values())
                    out[ref] = {"type": "identity review card (pending)", "evidence": ", ".join(p for p in ctx.cards[ref[5:]] if p in here)}
                elif ref.startswith("DOC:"):
                    out[ref] = {"type": "document", "evidence": ctx.docs[ref[4:]]["file"]}
    return out


def public(draft: dict) -> dict:
    """The draft without its internal context (for the API / audit log)."""
    return {k: v for k, v in draft.items() if k != "_ctx"}
