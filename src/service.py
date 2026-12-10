"""Shared service layer (P9a). Every read and write of the prototype goes through these functions — the FastAPI app
(src/api) and the Streamlit dashboard (src/ui) are thin wrappers over them.

Role scoping is applied INSIDE every function, from data/jurisdictions.json:
    SI  — one station · CI — one circle · DS (District Superintendent) — one district · HQ — the state.
A record outside the user's jurisdiction never returns content: only
    {"restricted": True, "district": "<district>", "message": "a linked record exists in <district>; request access from the District office"}.

AI outputs stay in their own tables; officer decisions are stored separately (`officer_decisions`) and overlaid on read, so a
re-run of the batch pipeline never erases a decision. Every decision is also written to the hash-chained audit log.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import sqlite3
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from .audit import log as audit
from .extract.store import DB_PATH, load_case_facts, load_case_meta
from .ingest import jurisdiction as _jurisdiction
from .ingest.jurisdiction import load_jurisdictions, station_code_from_case_id

_DB = {"path": DB_PATH}
ROLES = {"SI": "station_si", "CI": "circle_inspector", "DS": "district_superintendent", "HQ": "hq_commissioner"}
ROLE_LABEL = {"SI": "Sub-Inspector", "CI": "Circle Inspector", "DS": "District Superintendent", "HQ": "Commissioner (HQ)"}
RESTRICTED_EN = "a linked record exists in {d}; request access from the District office"
RESTRICTED_TE = "{d} జిల్లాలో అనుసంధానిత రికార్డు ఉంది; జిల్లా కార్యాలయం నుండి అనుమతి కోరండి"
# P10b: an SI / CI whose own district holds the record is told it is in another station of that district
RESTRICTED_OWN_EN = "a linked record exists in another station in {d} district; request access from the District office"
RESTRICTED_OWN_TE = "{d} జిల్లాలోని మరో స్టేషన్‌లో అనుసంధానిత రికార్డు ఉంది; జిల్లా కార్యాలయం నుండి అనుమతి కోరండి"
FACT_ACTIONS = {"accept", "edit", "reject"}
CARD_DECISIONS = {"same_person", "different_people", "unsure"}
LEGAL_ACTIONS = {"accept", "edit", "reject"}
FLAG_ACTIONS = {"acknowledge", "dismiss", "corrected"}
DECISION_SCHEMA = """
CREATE TABLE IF NOT EXISTS officer_decisions (
  decision_id INTEGER PRIMARY KEY AUTOINCREMENT, object_type TEXT, object_id TEXT, case_id TEXT, action TEXT, value_json TEXT,
  reason TEXT, user_id TEXT, role TEXT, jurisdiction TEXT, ts TEXT, audit_seq INTEGER);
CREATE INDEX IF NOT EXISTS idx_dec_obj ON officer_decisions(object_type, object_id);
"""


SYNTHETIC_LABEL = "prototype on synthetic data — no real case records used"
REGISTER_DB = Path(DB_PATH).parent / "testdata" / "ufir_register.db"      # built by `python3 -m src.register.build`
DEMO_DB = Path(DB_PATH).parent / "testdata" / "ufir_demo.db"               # P14: working copy of the frozen demo store (src/register/demo_store.py)
DEMO2_DB = Path(DB_PATH).parent / "testdata" / "ufir_demo2.db"             # P24: working copy of the presentation store (src/register/demo2.py); UFIR_STORE=demo2
_STORE = {"kind": "synthetic", "label": SYNTHETIC_LABEL}
_SYNTHETIC_DEMO_USERS: dict = {}


def _store_meta(path: Path) -> dict:
    """store_meta of a store (written by the register importer); {} for the synthetic store or a missing file."""
    try:
        con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        try:
            return dict(con.execute("SELECT key, value FROM store_meta"))
        finally:
            con.close()
    except sqlite3.Error:
        return {}


def configure(db_path: Path | str) -> None:
    """Point the service at another store (tests, demo mode, the Department's test register).

    P13: the store says what it is. A register store (store_meta.kind = 'register') switches the jurisdiction register to the
    14 test stations and the sign-in list to HQ, the two districts and one SI per station; any other store switches back."""
    _DB["path"] = Path(db_path)
    _cache_key.cache_clear()
    _SIG.clear()
    meta = _store_meta(Path(db_path))
    if not _SYNTHETIC_DEMO_USERS:
        _SYNTHETIC_DEMO_USERS.update(DEMO_USERS)
    if meta.get("kind") == "register":
        _jurisdiction.set_active(_jurisdiction.TESTDATA_JURISDICTIONS)
        _STORE.update(kind="register", label=meta.get("label") or "Department test data", practice_level=meta.get("practice_level") or "pattern")
        users = load_jurisdictions()["meta"].get("demo_users") or {}
        DEMO_USERS.clear(); DEMO_USERS.update({k: tuple(v) for k, v in users.items()})
    else:
        _jurisdiction.set_active(None)
        _STORE.update(kind="synthetic", label=SYNTHETIC_LABEL)
        DEMO_USERS.clear(); DEMO_USERS.update(_SYNTHETIC_DEMO_USERS)


def store_info() -> dict:
    """kind ('synthetic' | 'register'), the footer label for screens and slides, and the store path."""
    return {**_STORE, "path": str(_DB["path"]), "is_register": _STORE["kind"] == "register"}


def is_register() -> bool:
    return _STORE["kind"] == "register"


def default_user() -> str:
    """The sign-in the dashboard opens with: SI Machilipatnam on the synthetic store, the first SI on the register store."""
    if "si_mtm" in DEMO_USERS:
        return "si_mtm"
    return next((u for u, v in DEMO_USERS.items() if v[0] == "SI"), next(iter(DEMO_USERS)))


_SELECTED: dict = {}          # P17a: the UFIR_STORE path configure() was last called for by select_store()


def select_store() -> dict:
    """data/ufir.db when it exists (the full local pipeline). Otherwise — a fresh clone or the hosted demo — a working copy
    of the prebuilt demo/ufir_demo.db.gz in the temp folder, refreshed every 24 h (src/demo_db.py). UFIR_DEMO=1 forces the
    demo store even when data/ufir.db exists.

    P13 - UFIR_STORE chooses the store for the API and the dashboard: unset or "synthetic" = the behaviour above;
    "testdata" = data/testdata/ufir_register.db (the Department's test register); "demo" = data/testdata/ufir_demo.db (the
    working copy of the frozen demo store, reset with `python3 -m src.register.demo_store reset`); anything else = a path."""
    choice = os.environ.get("UFIR_STORE", "").strip()
    if choice and choice.lower() != "synthetic":
        path = (REGISTER_DB if choice.lower() in ("testdata", "register") else DEMO_DB if choice.lower() == "demo"
                else DEMO2_DB if choice.lower() == "demo2" else Path(choice))
        if not path.exists():
            raise FileNotFoundError(f"UFIR_STORE={choice}: store not found at {path} — build it with: python3 -m src.register.build --xlsx <TESTDATA.xlsx>")
        if Path(_DB["path"]) != path or _SELECTED.get("path") != str(path):      # P17a: select once per process - the dashboard calls this on
            configure(path)                                                       # every run, and configure() clears the cached indexes
            _SELECTED["path"] = str(path)
        return {"mode": _STORE["kind"], "path": path}
    if os.environ.get("UFIR_DEMO", "") != "1" and Path(DB_PATH).exists():
        info = {"mode": "local", "path": Path(DB_PATH)}
    else:
        from .demo_db import ensure_runtime_copy
        info = {"mode": "demo", **ensure_runtime_copy()}
    if Path(_DB["path"]) != Path(info["path"]) or _STORE["kind"] != "synthetic":
        configure(info["path"])
    return info


def _connect(path) -> sqlite3.Connection:
    """Open an EXISTING store read-write; never create an empty file by accident (a missing store is an error)."""
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"store not found: {p} — run the pipeline, or start the app without data/ufir.db to use the demo store")
    return sqlite3.connect(p, check_same_thread=False)


def _con() -> sqlite3.Connection:
    con = _connect(_DB["path"])
    con.executescript(DECISION_SCHEMA)
    return con


# ------------------------------------------------------------------------------------------------ users and scope
def _jur():
    return load_jurisdictions()["by_code"]


def district_te(d: str | None) -> str | None:
    for s in _jur().values():
        if s["district"] == d:
            return s.get("district_te") or d
    return d


@dataclass(frozen=True)
class User:
    user_id: str
    name: str
    role: str                      # SI | CI | DS | HQ
    station: str | None = None
    circle: str | None = None
    district: str | None = None
    stations: frozenset = field(default_factory=frozenset)

    @property
    def jurisdiction(self) -> str:
        if self.role == "HQ" and is_register():        # the test register covers two districts, not the state
            return f"the {len(self.stations)} stations in the test data"
        return {"SI": self.station, "CI": f"{self.circle} circle", "DS": f"{self.district} district", "HQ": "State"}[self.role] or "?"

    def sees(self, case_id: str | None) -> bool:
        return bool(case_id) and station_code_from_case_id(case_id) in self.stations


def make_user(role: str, jurisdiction: str | None = None, user_id: str | None = None, name: str | None = None) -> User:
    """role SI → jurisdiction = station code (e.g. MTM); CI → circle name; DS → district name; HQ → none."""
    role = (role or "").upper()
    if role not in ROLES:
        raise ValueError(f"unknown role {role!r}; use one of {sorted(ROLES)}")
    j = _jur()
    if role == "HQ":
        st = frozenset(j)
        return User(user_id or "hq", name or "Commissioner, HQ", "HQ", stations=st)
    if role == "SI":
        if jurisdiction not in j:
            raise ValueError(f"unknown station code {jurisdiction!r}")
        s = j[jurisdiction]
        return User(user_id or f"si_{jurisdiction.lower()}", name or f"SI {s['station']}", "SI", jurisdiction, s["circle"], s["district"], frozenset([jurisdiction]))
    if role == "CI" and is_register():
        raise ValueError("the Circle Inspector view is " + (load_jurisdictions()["meta"].get("circle_status") or "pending a station → circle list"))
    if role == "CI":
        st = frozenset(c for c, s in j.items() if s["circle"].lower() == (jurisdiction or "").lower())
        if not st:
            raise ValueError(f"unknown circle {jurisdiction!r}")
        s = j[next(iter(st))]
        return User(user_id or f"ci_{s['circle'].lower().replace(' ', '_')}", name or f"CI {s['circle']}", "CI", None, s["circle"], s["district"], st)
    st = frozenset(c for c, s in j.items() if s["district"].lower() == (jurisdiction or "").lower())
    if not st:
        raise ValueError(f"unknown district {jurisdiction!r}")
    d = j[next(iter(st))]["district"]
    return User(user_id or f"ds_{d.lower().replace(' ', '_')}", name or f"District Superintendent, {d}", "DS", None, None, d, st)


DEMO_USERS = {
    "si_mtm": ("SI", "MTM", "Mekala Prasad — SI, Machilipatnam station"),
    "ci_mtm": ("CI", "Machilipatnam", "Gorantla Hanumantha Rao — CI, Machilipatnam circle"),
    "ds_krishna": ("DS", "Krishna", "District Superintendent, Krishna"),
    "hq": ("HQ", None, "Commissioner, Prohibition & Excise (HQ)"),
}


def demo_user(user_id: str) -> User:
    role, jur, name = DEMO_USERS[user_id]
    return make_user(role, jur, user_id, name)


def _district_of_case(case_id: str) -> str | None:
    s = _jur().get(station_code_from_case_id(case_id) or "")
    return s["district"] if s else None


def restricted(district: str | None, user: "User | None" = None) -> dict:
    """The only thing an out-of-scope record returns. For an SI or CI the record's district may be their own (another station
    or circle in it): the message then says so instead of naming the district as if it were elsewhere."""
    d = district or "another district"
    own = bool(user is not None and district and user.role in ("SI", "CI") and user.district == district)
    en, te = (RESTRICTED_OWN_EN, RESTRICTED_OWN_TE) if own else (RESTRICTED_EN, RESTRICTED_TE)
    return {"restricted": True, "district": d, "message": en.format(d=d), "message_te": te.format(d=district_te(d) or d)}


def _stubs(case_ids, user: "User | None" = None) -> list[dict]:
    """Aggregate out-of-scope cases into one stub per district (no ids, no counts beyond 'linked')."""
    return [restricted(d, user) for d in sorted({_district_of_case(c) for c in case_ids} - {None})]


# ------------------------------------------------------------------------------------------------ cached indexes
_SIG: dict = {}                            # P18a: last (path, file id, mtime) checked -> signature of the tables the index reads
_INDEX_TABLES = ("facts", "mention_links", "resolved_persons", "cases")


def _index_signature(path: str) -> tuple:
    """P18a: what the name index depends on — the file's identity and the row count and last row id of the four tables it reads.

    The audit trail, officer decisions and drafts live in the same file, so the file's modification time changes on every logged
    action; keying the index on it forced a rebuild (about a second on the test register) after each one. Nothing in the service
    writes to these four tables, and a rebuilt store is a new file or goes through configure(), which clears the cache."""
    p = Path(path)
    st = p.stat()
    stamp = (str(p), st.st_ino, st.st_mtime)
    if _SIG.get("stamp") == stamp:
        return _SIG["sig"]
    con = _connect(path)
    try:
        parts = [st.st_ino]
        for t in _INDEX_TABLES:
            parts.extend(con.execute(f"SELECT count(*), coalesce(max(rowid), 0) FROM {t}").fetchone())
    finally:
        con.close()
    _SIG.update(stamp=stamp, sig=tuple(parts))
    return _SIG["sig"]


@lru_cache(maxsize=4)
def _cache_key(path: str, sig: tuple) -> dict:
    con = _connect(path)
    con.executescript(DECISION_SCHEMA)
    from .resolve.normalise import normalise_name
    mentions = defaultdict(list)          # person -> [(fact_id, case_id, role, name)]
    names = {fid: json.loads(vj).get("name_as_written", "") for fid, vj in con.execute("SELECT fact_id, value_json FROM facts WHERE field='person'")}
    for fid, pid, cid, role in con.execute("SELECT fact_id, person_id, case_id, role FROM mention_links"):
        mentions[pid].append((fid, cid, role, names.get(fid, "")))
    canon = dict(con.execute("SELECT person_id, canonical_name FROM resolved_persons"))
    spell_index = []
    seen = set()
    for pid, ms in mentions.items():
        for fid, cid, role, nm in ms:
            k = (pid, nm, cid)
            if nm and k not in seen:
                seen.add(k)
                spell_index.append((pid, nm, cid, normalise_name(nm)))
    cases = {r[0]: {"case_id": r[0], "station": r[1], "district": r[2], "cr_no": r[3], "fir_date": r[4], "n_documents": r[5]}
             for r in con.execute("SELECT case_id, station, district, cr_no, fir_date, n_documents FROM cases")}
    con.close()
    return {"mentions": dict(mentions), "canon": canon, "spell_index": spell_index, "cases": cases}


def _idx() -> dict:
    p = str(Path(_DB["path"]))
    return _cache_key(p, _index_signature(p))


def _person_cases(pid: str) -> set[str]:
    return {c for _, c, _, _ in _idx()["mentions"].get(pid, [])}


def _person_visible(user: User, pid: str) -> bool:
    return any(user.sees(c) for c in _person_cases(pid))


def _person_fully_visible(user: User, pid: str) -> bool:
    cs = _person_cases(pid)
    return bool(cs) and all(user.sees(c) for c in cs)


def _display_name(user: User, pid: str) -> str:
    ms = _idx()["mentions"].get(pid, [])
    canon = _idx()["canon"].get(pid)
    vis = [nm for _, c, _, nm in ms if user.sees(c) and nm]
    if canon in vis or (_person_fully_visible(user, pid) and canon):
        return canon
    return Counter(vis).most_common(1)[0][0] if vis else "—"


# ------------------------------------------------------------------------------------------------ decisions overlay
def _latest_decisions(con, object_type: str, ids: list[str] | None = None) -> dict[str, dict]:
    q = "SELECT object_id, action, value_json, reason, user_id, role, ts, audit_seq FROM officer_decisions WHERE object_type=?"
    out = {}
    for oid, action, vj, reason, uid, role, ts, seq in con.execute(q + " ORDER BY decision_id", (object_type,)):
        if ids is None or oid in ids:
            out[oid] = {"action": action, "value": json.loads(vj) if vj else None, "reason": reason, "by": uid, "role": role, "at": ts, "audit_seq": seq}
    return out


def _record_decision(con, user: User, object_type: str, object_id: str, case_id: str | None, scope_cases, action: str,
                     before, after, reason: str) -> dict:
    seq = audit.append(con, {"actor_type": "officer", "actor_id": user.user_id, "role": user.role, "jurisdiction": user.jurisdiction,
                             "event_type": "officer_action", "object_type": object_type, "object_id": object_id, "case_id": case_id,
                             "scope_stations": [station_code_from_case_id(c) for c in scope_cases], "action": action,
                             "before": before, "after": after, "reason": reason}, commit=False)
    ts = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    con.execute("INSERT INTO officer_decisions(object_type, object_id, case_id, action, value_json, reason, user_id, role, jurisdiction, ts, audit_seq) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?)", (object_type, object_id, case_id, action, json.dumps(after, ensure_ascii=False, default=str), reason,
                                                   user.user_id, user.role, user.jurisdiction, ts, seq))
    con.commit()
    return {"ok": True, "object_type": object_type, "object_id": object_id, "action": action, "audit_seq": seq, "at": ts}


# ------------------------------------------------------------------------------------------------ cases and documents
def _case_row(c: dict, con) -> dict:
    meta = con.execute("SELECT facts_json FROM legal_case_meta WHERE case_id=?", (c["case_id"],)).fetchone()
    fj = json.loads(meta[0]) if meta and meta[0] else {}
    return {**c, "station_code": station_code_from_case_id(c["case_id"]), "substances": sorted({s["cls"] for s in fj.get("seizures", [])}),
            "n_accused": fj.get("n_accused"), "vehicle": bool(fj.get("vehicles"))}


def list_cases(user: User, q: str | None = None, year: int | None = None, district: str | None = None, limit: int = 100, offset: int = 0) -> dict:
    con = _con()
    rows = [c for cid, c in sorted(_idx()["cases"].items(), key=lambda kv: (kv[1]["fir_date"] or "", kv[0]), reverse=True)
            if user.sees(cid) and (year is None or (c["fir_date"] or "").startswith(str(year))) and (district is None or c["district"] == district)
            and (not q or q.lower() in f"{cid} {c['cr_no']} {c['station']}".lower())]
    out = {"total": len(rows), "items": [_case_row(c, con) for c in rows[offset:offset + limit]]}
    con.close()
    return out


def get_case(user: User, case_id: str, lang: str = "en") -> dict:
    if case_id not in _idx()["cases"]:
        return {"error": "not found"}
    if not user.sees(case_id):
        return restricted(_district_of_case(case_id), user)
    con = _con()
    meta = load_case_meta(con, case_id)
    from .summarise.summarise import build_summary
    sents, tl, info = build_summary(case_id, con, lang)
    persons = []
    for fid, pid, role in con.execute("SELECT fact_id, person_id, role FROM mention_links WHERE case_id=?", (case_id,)):
        persons.append({"fact_id": fid, "person_id": pid, "role": role})
    by_pid = {}
    for p in persons:
        e = by_pid.setdefault(p["person_id"], {"person_id": p["person_id"], "name": _display_name(user, p["person_id"]), "roles": set(), "facts": []})
        e["roles"].add(p["role"]); e["facts"].append(p["fact_id"])
    people = []
    for e in by_pid.values():
        other = _person_cases(e["person_id"]) - {case_id}
        people.append({**e, "roles": sorted(e["roles"]), "other_cases_in_scope": sorted(c for c in other if user.sees(c)),
                       "linked_elsewhere": _stubs((c for c in other if not user.sees(c)), user)})
    n_sug = con.execute("SELECT COUNT(*) FROM legal_suggestions WHERE case_id=?", (case_id,)).fetchone()[0]
    n_flag = con.execute("SELECT COUNT(*) FROM consistency_flags WHERE case_id=?", (case_id,)).fetchone()[0]
    con.close()
    return {"case_id": case_id, "meta": meta, "jurisdiction": {k: (_jur()[station_code_from_case_id(case_id)] or {}).get(k) for k in ("station", "station_te", "circle", "district", "district_te")},
            "summary": [{"text": s.text, "fact_ids": s.fact_ids} for s in sents],
            "timeline": [{"date": e.date, "event": e.event, "text": e.text, "fact_ids": e.fact_ids} for e in tl], "info": info,
            "persons": sorted(people, key=lambda p: (p["roles"][0] != "accused", p["name"])), "legal": {"suggestions": n_sug, "flags": n_flag}}


def get_document(user: User, doc_id: str) -> dict:
    case_id = doc_id.split("/")[0]
    if case_id not in _idx()["cases"]:
        return {"error": "not found"}
    if not user.sees(case_id):
        return restricted(_district_of_case(case_id), user)
    con = _con()
    r = con.execute("SELECT doc_id, case_id, file, doc_type, language, source, text FROM documents WHERE doc_id=?", (doc_id,)).fetchone()
    if not r:
        con.close()
        return {"error": "not found"}
    dec = _latest_decisions(con, "fact")
    spans = []
    for fid, field_, vj, nj, conf, status, s, e, txt in con.execute(
            "SELECT f.fact_id, f.field, f.value_json, f.normalized_json, f.confidence, f.status, e.start, e.end, e.text FROM facts f "
            "JOIN evidence_spans e ON e.fact_id=f.fact_id WHERE f.doc_id=? ORDER BY e.start", (doc_id,)):
        spans.append({"fact_id": fid, "field": field_, "start": s, "end": e, "text": txt, "confidence": conf, "status": status,
                      "value": json.loads(vj), "normalized": json.loads(nj), "officer_decision": dec.get(fid)})
    con.close()
    return {"doc_id": r[0], "case_id": r[1], "file": r[2], "doc_type": r[3], "language": r[4], "source": r[5], "text": r[6], "spans": spans}


def get_facts(user: User, case_id: str, status: str | None = None) -> dict:
    if case_id not in _idx()["cases"]:
        return {"error": "not found"}
    if not user.sees(case_id):
        return restricted(_district_of_case(case_id), user)
    con = _con()
    facts = load_case_facts(con, case_id)
    dec = _latest_decisions(con, "fact", [f["fact_id"] for f in facts])
    con.close()
    for f in facts:
        f["officer_decision"] = dec.get(f["fact_id"])
    if status:
        facts = [f for f in facts if f["status"] == status]
    return {"case_id": case_id, "facts": facts}


# ------------------------------------------------------------------------------------------------ search
def search_persons(user: User, q: str, limit: int = 20, min_score: float = 0.8) -> dict:
    from .resolve.normalise import normalise_name
    from .resolve.resolver import _token_similarity
    if is_register():
        return _search_pseudonymised(user, q, limit)
    qp = normalise_name(q or "")
    if not qp.keys:
        return {"query": q, "persons": [], "restricted": []}
    best: dict[str, dict] = {}
    hidden_cases = set()
    qkeys = set(qp.keys)
    for pid, nm, cid, parts in _idx()["spell_index"]:
        s = _token_similarity(qp, parts)
        # P9c: every typed name token is in this spelling ("Bhaskar" ⊂ "Chintala Bhaskar") and no typed initial contradicts it
        # ("Ch. Bhaskar" must not lift "Kotha Bhaskar")
        if qkeys and qkeys <= set(parts.keys) and set(qp.initials) <= ({t[0] for t in parts.tokens if t} | set(parts.initials)):
            s = max(s, 0.97)
        if s < min_score:
            continue
        if not user.sees(cid):
            hidden_cases.add(cid)
            continue
        b = best.setdefault(pid, {"person_id": pid, "score": 0.0, "matched_spellings": set()})
        b["score"] = max(b["score"], s)
        b["matched_spellings"].add(nm)
    out = []
    for pid, b in sorted(best.items(), key=lambda kv: -kv[1]["score"])[:limit]:
        cases = _person_cases(pid)
        roles = sorted({r for _, c, r, _ in _idx()["mentions"][pid] if user.sees(c)})
        out.append({"person_id": pid, "name": _display_name(user, pid), "score": round(b["score"], 3), "matched_spellings": sorted(b["matched_spellings"]),
                    "roles": roles, "n_cases_in_scope": sum(1 for c in cases if user.sees(c)),
                    "linked_elsewhere": _stubs((c for c in cases if not user.sees(c)), user)})
    # matches that exist only outside the jurisdiction: one stub per district, never the person
    only_hidden = {c for c in hidden_cases if not any(c in _person_cases(p) for p in best)}
    return {"query": q, "persons": out, "restricted": _stubs(only_hidden, user)}


def search(user: User, q: str, limit: int = 20) -> dict:
    """One box: cases (id, Cr. No., station, place, vehicle, phone or any text in the documents) and persons (any spelling, any script)."""
    q = (q or "").strip()
    if not q:
        return {"query": q, "cases": [], "persons": [], "restricted": []}
    con = _con()
    ql = q.lower()
    qn = re.sub(r"[^a-z0-9]", "", ql)
    hits = set()
    for cid, c in _idx()["cases"].items():
        if ql in cid.lower() or (c["cr_no"] and ql == c["cr_no"].lower()) or ql in (c["station"] or "").lower():
            hits.add(cid)
    if len(qn) >= 4:
        for cid, nj in con.execute("SELECT case_id, normalized_json FROM facts WHERE field IN ('vehicle','phone')"):
            if qn in re.sub(r"[^a-z0-9]", "", (json.loads(nj).get("canonical") or "").lower()):
                hits.add(cid)
    if len(q) >= 3:
        for (cid,) in con.execute("SELECT DISTINCT case_id FROM documents WHERE instr(lower(text), ?) > 0", (ql,)):
            hits.add(cid)
    con.close()
    vis = sorted((c for c in hits if user.sees(c)), reverse=True)[:limit]
    con = _con()
    cases = [_case_row(_idx()["cases"][c], con) for c in vis]
    con.close()
    ppl = search_persons(user, q, limit)
    restricted_all = {r["district"]: r for r in _stubs((c for c in hits if not user.sees(c)), user) + ppl["restricted"]}
    return {"query": q, "cases": cases, "persons": ppl["persons"], "restricted": list(restricted_all.values())}


# ------------------------------------------------------------------------------------------------ persons, risk, networks
def get_person(user: User, person_id: str) -> dict:
    ms = _idx()["mentions"].get(person_id)
    if not ms:
        return {"error": "not found"}
    if not _person_visible(user, person_id):
        return restricted(sorted({_district_of_case(c) for c in _person_cases(person_id)})[0], user)
    con = _con()
    vis = [(fid, c, r, nm) for fid, c, r, nm in ms if user.sees(c)]
    spellings = Counter(nm for _, _, _, nm in vis if nm)
    by_case = defaultdict(set)
    for _, c, r, _ in vis:
        by_case[c].add(r)
    cases = [{"case_id": c, "roles": sorted(r), "fir_date": _idx()["cases"][c]["fir_date"], "district": _idx()["cases"][c]["district"],
              "station": _idx()["cases"][c]["station"]} for c, r in by_case.items()]
    cases.sort(key=lambda x: x["fir_date"] or "")
    by_district = defaultdict(list)
    for c in cases:
        by_district[c["district"]].append(c)
    hidden = _person_cases(person_id) - set(by_case)
    attrs = defaultdict(set)
    for fid, vj in con.execute(f"SELECT fact_id, value_json FROM facts WHERE fact_id IN ({','.join('?' * len(vis))})", [v[0] for v in vis]):
        v = json.loads(vj)
        for k in ("relation_name", "village", "age", "alias"):
            if v.get(k):
                attrs[k].add(str(v[k]))
    con.close()
    net = person_network(user, person_id)
    return {"person_id": person_id, "name": _display_name(user, person_id), "spellings": [s for s, _ in spellings.most_common()],
            "n_mentions_in_scope": len(vis), "roles": sorted({r for _, _, r, _ in vis}), "attributes": {k: sorted(v) for k, v in attrs.items()},
            "cases": cases, "cases_by_district": {d: [c["case_id"] for c in cs] for d, cs in by_district.items()},
            "linked_elsewhere": _stubs(hidden, user), "risk": get_risk_card(user, person_id), "network": net}


def list_persons(user: User, role: str | None = None, limit: int = 1000) -> dict:
    """Persons with at least one mention in the user's jurisdiction (display name from in-scope records only)."""
    out = []
    for pid, ms in _idx()["mentions"].items():
        vis = [(c, r) for _, c, r, _ in ms if user.sees(c)]
        if not vis or (role and role not in {r for _, r in vis}):
            continue
        out.append({"person_id": pid, "name": _display_name(user, pid), "roles": sorted({r for _, r in vis}), "n_cases_in_scope": len({c for c, _ in vis}),
                    "has_records_elsewhere": not _person_fully_visible(user, pid)})
    out.sort(key=lambda x: (-x["n_cases_in_scope"], x["name"]))
    return {"total": len(out), "persons": out[:limit]}


GUARDRAIL_EN = ("For prioritising review and follow-up only — never a basis for arrest, bail or any adverse action on its own. "
                "Every factor can be contested; this score and every action on it are logged in the audit trail.")
GUARDRAIL_TE = ("సమీక్ష, ఫాలో-అప్ ప్రాధాన్యత కోసం మాత్రమే — అరెస్టు, బెయిల్ లేదా ఏ ప్రతికూల చర్యకూ ఇది ఒక్కటే ఆధారం కాదు. "
                "ప్రతి అంశాన్ని సవాలు చేయవచ్చు; ఈ స్కోరు, దానిపై ప్రతి చర్య ఆడిట్ ట్రయిల్‌లో నమోదవుతాయి.")
BAND_TE = {"high": "అధిక", "medium": "మధ్యస్థ", "low": "తక్కువ"}


def get_risk_card(user: User, person_id: str) -> dict | None:
    if not _idx()["mentions"].get(person_id):
        return {"error": "not found"}
    if not _person_visible(user, person_id):
        return restricted(sorted({_district_of_case(c) for c in _person_cases(person_id)})[0], user)
    con = _con()
    try:
        rows = con.execute("SELECT score_id, cutoff, score, band, district, district_rank, district_n, top_pct, factors_json, model_version, features_json "
                           "FROM risk_scores WHERE person_id=? AND purpose='current' ORDER BY score DESC", (person_id,)).fetchall()
    except sqlite3.OperationalError:
        rows = []
    con.close()
    if not rows:
        return None                     # not accused in any case → not scored
    sid, cutoff, score, band, district, rank, n, top_pct, facs, mv, feats = rows[0]
    v = json.loads(feats)
    base = {"score_id": sid, "as_of": cutoff, "score": score, "band": band, "district": district, "district_rank": rank, "district_n": n, "top_pct": top_pct,
            "band_text_en": f"{band.title()} — top {top_pct}% in {district}", "band_text_te": f"{BAND_TE[band]} — {district_te(district)} జిల్లాలో టాప్ {top_pct}%",
            "model_version": mv, "guardrail_en": GUARDRAIL_EN, "guardrail_te": GUARDRAIL_TE}
    if not _person_fully_visible(user, person_id):
        # the score is state-wide; its factors are built from records outside this user's jurisdiction → not shown
        hidden = _person_cases(person_id) - {c for c in _person_cases(person_id) if user.sees(c)}
        return {**base, "factors": None, "summary": None, "factors_restricted": _stubs(hidden, user), "split_identities": len(rows) > 1}
    return {"score_id": sid, "as_of": cutoff, "score": score, "band": band, "district": district, "district_rank": rank, "district_n": n, "top_pct": top_pct,
            "band_text_en": f"{band.title()} — top {top_pct}% in {district}", "band_text_te": f"{BAND_TE[band]} — {district_te(district)} జిల్లాలో టాప్ {top_pct}%",
            "factors": json.loads(facs), "model_version": mv, "guardrail_en": GUARDRAIL_EN, "guardrail_te": GUARDRAIL_TE,
            "summary": {"n_prior_cases": int(v["n_prior_cases"]), "days_since_last_case": int(v["days_since_last_case"]), "network_size": int(v["network_size"])},
            "split_identities": len(rows) > 1}


def _projection_edges(con, members: set[str], case_ok=None) -> list[dict]:
    """Links and leads among `members` (person ids) from graph_edges: co-accused, shared vehicle / phone, disclosed associate.
    A disclosed-associate edge is a LEAD unless corroborated (≥ 2 cases, or backed by a hard edge for the same pair).
    `case_ok` restricts the evidence to cases the user may see — an edge seen only in another jurisdiction is not shown at all."""
    pn = {f"person:{m}" for m in members}
    pair = defaultdict(lambda: {"types": set(), "cases": set()})
    owners = defaultdict(set)
    for src, dst, et, cid in con.execute("SELECT src, dst, edge_type, case_id FROM graph_edges WHERE edge_type IN ('co_accused','disclosed_associate','used_vehicle','phone_of')"):
        if case_ok is not None and not case_ok(cid):
            continue
        if et in ("co_accused", "disclosed_associate"):
            if src in pn and dst in pn:
                k = tuple(sorted((src, dst)))
                pair[k]["types"].add(et); pair[k]["cases"].add(cid)
        else:
            for a, b in ((src, dst), (dst, src)):
                if a in pn and not b.startswith("person:"):
                    owners[b].add((a, cid))
    for obj, own in owners.items():
        ps = sorted({a for a, _ in own})
        for i in range(len(ps)):
            for j in range(i + 1, len(ps)):
                k = (ps[i], ps[j])
                pair[k]["types"].add("shared_" + obj.split(":")[0]); pair[k]["cases"].update(c for _, c in own)
    out = []
    for (a, b), d in pair.items():
        hard = d["types"] - {"disclosed_associate"}
        kind = "link" if hard or len(d["cases"]) >= 2 else "lead"
        out.append({"a": a.replace("person:", ""), "b": b.replace("person:", ""), "types": sorted(d["types"]), "cases": sorted(d["cases"]), "kind": kind})
    return out


def _networks(con) -> list[dict]:
    return [{"network_id": r[0], "size": r[1], "members": [m.replace("person:", "") for m in json.loads(r[2])]}
            for r in con.execute("SELECT network_id, size, members_json FROM networks ORDER BY size DESC, network_id")]


def _scoped_network(user: User, con, n: dict) -> dict:
    vis = [m for m in n["members"] if _person_visible(user, m)]
    hid = [m for m in n["members"] if m not in vis]
    edges = _projection_edges(con, set(vis), user.sees)
    return {"network_id": n["network_id"], "size": n["size"], "visible_members": [{"person_id": m, "name": _display_name(user, m)} for m in vis],
            "links": [e for e in edges if e["kind"] == "link"], "leads": [e for e in edges if e["kind"] == "lead"],
            "restricted_members": _stubs((c for m in hid for c in _person_cases(m)), user)}


def list_networks(user: User, min_size: int = 3) -> dict:
    con = _con()
    out = []
    for n in _networks(con):
        if n["size"] < min_size or not any(_person_visible(user, m) for m in n["members"]):
            continue
        vis = [m for m in n["members"] if _person_visible(user, m)]
        out.append({"network_id": n["network_id"], "size": n["size"], "n_visible": len(vis),
                    "visible_districts": sorted({_district_of_case(c) for m in vis for c in _person_cases(m) if user.sees(c)}),
                    "members_preview": [_display_name(user, m) for m in vis[:4]]})
    con.close()
    return {"networks": out}


def get_network(user: User, network_id: str) -> dict:
    con = _con()
    n = next((x for x in _networks(con) if x["network_id"] == network_id), None)
    if not n:
        con.close()
        return {"error": "not found"}
    if not any(_person_visible(user, m) for m in n["members"]):
        con.close()
        return restricted(sorted({_district_of_case(c) for m in n["members"] for c in _person_cases(m)})[0], user)
    out = _scoped_network(user, con, n)
    con.close()
    return out


def person_network(user: User, person_id: str) -> dict | None:
    con = _con()
    n = next((x for x in _networks(con) if f"{person_id}" in x["members"]), None)
    out = _scoped_network(user, con, n) if n else None
    con.close()
    return out


# ------------------------------------------------------------------------------------------------ legal
def get_legal(user: User, case_id: str) -> dict:
    if case_id not in _idx()["cases"]:
        return {"error": "not found"}
    if not user.sees(case_id):
        return restricted(_district_of_case(case_id), user)
    con = _con()
    sug = [json.loads(r[1]) | {"suggestion_id": r[0]} for r in con.execute("SELECT suggestion_id, card_json FROM legal_suggestions WHERE case_id=? ORDER BY rowid", (case_id,))]
    flags = [json.loads(r[1]) | {"flag_id": r[0]} for r in con.execute("SELECT flag_id, flag_json FROM consistency_flags WHERE case_id=? ORDER BY rowid", (case_id,))]
    meta = con.execute("SELECT era, offence_date, notes_json FROM legal_case_meta WHERE case_id=?", (case_id,)).fetchone()
    ds = _latest_decisions(con, "legal_suggestion", [s["suggestion_id"] for s in sug])
    df = _latest_decisions(con, "consistency_flag", [f["flag_id"] for f in flags])
    con.close()
    for s in sug:
        s["officer_decision"] = ds.get(s["suggestion_id"])
    for f in flags:
        f["officer_decision"] = df.get(f["flag_id"])
    out = {"case_id": case_id, "era": meta[0] if meta else None, "offence_date": meta[1] if meta else None,
           "notes": json.loads(meta[2]) if meta and meta[2] else [], "suggestions": sug, "flags": flags}
    if is_register():
        out["charged"] = _charged_and_practice(case_id)
    return out


def _charged_and_practice(case_id: str) -> dict:
    """P13: what the register says officers charged in this case, and how the same offence type was charged in 2025.
    Aggregates over all stations (counts only). 'What officers charged' - not ground truth."""
    con = _con()
    r = con.execute("SELECT nature, charge_pattern, charge_base FROM register_cases WHERE case_id=?", (case_id,)).fetchone()
    if not r:
        con.close()
        return {}
    if _STORE.get("practice_level") == "section":             # P24 store: at section level, so one practice is not shown as several because of
        rows = con.execute("SELECT charge_base, count(*) FROM register_cases WHERE nature=? AND date BETWEEN '2025-01-01' AND '2025-12-31' "   # how the cell was written
                           "AND charge_base != '' GROUP BY 1 ORDER BY 2 DESC, 1", (r[0],)).fetchall()
        tot = sum(n for _, n in rows) or 1
        con.close()
        return {"offence_type": r[0], "charged": r[1], "charged_section_level": r[2], "level": "section",
                "practice_2025": [{"pattern": p, "cases_2025": n, "share_2025": n / tot} for p, n in rows[:3]]}
    practice = [{"pattern": p, "cases_2025": n, "share_2025": sh} for p, n, sh in con.execute(
        "SELECT pattern, n_ref, share_ref FROM charge_practice WHERE nature=? AND n_ref>0 ORDER BY n_ref DESC LIMIT 3", (r[0],))]
    con.close()
    return {"offence_type": r[0], "charged": r[1], "charged_section_level": r[2], "practice_2025": practice}


# ------------------------------------------------------------------------------------------------ review queues
def identity_review_cards(user: User, limit: int = 20, offset: int = 0, include_decided: bool = False) -> dict:
    con = _con()
    dec = _latest_decisions(con, "identity_review_card")
    cards = []
    for cid_, n, persons, reasons, maxs in con.execute("SELECT card_id, n_persons, persons_json, reasons_json, max_score FROM identity_review_cards ORDER BY card_id"):
        ps = json.loads(persons)
        if not any(_person_visible(user, p) for p in ps):
            continue
        if dec.get(cid_) and dec[cid_]["action"] != "unsure" and not include_decided:     # 'unsure' keeps the card in the queue
            continue
        cards.append((cid_, ps, json.loads(reasons), maxs))
    total = len(cards)
    out = []
    for cid_, ps, reasons, maxs in cards[offset:offset + limit]:
        out.append(_card_view(user, con, cid_, ps, reasons, maxs, dec.get(cid_)))
    con.close()
    return {"total": total, "cards": out}


def _card_view(user, con, card_id, ps, reasons, maxs, decision) -> dict:
    ev = []
    for p in ps:
        if not _person_visible(user, p):
            ev.append({"person_id": None, **restricted(sorted({_district_of_case(c) for c in _person_cases(p)})[0], user)})
            continue
        vis = [(fid, c, r, nm) for fid, c, r, nm in _idx()["mentions"].get(p, []) if user.sees(c)]
        rows = con.execute(f"SELECT fact_id, case_id, value_json FROM facts WHERE fact_id IN ({','.join('?' * len(vis))})", [v[0] for v in vis]).fetchall()
        rel, vil, age = set(), set(), set()
        for fid, cid, vj in rows:
            v = json.loads(vj)
            if v.get("relation_name"):
                rel.add(f"{v.get('relation_type') or ''} {v['relation_name']}".strip())
            if v.get("village"):
                vil.add(v["village"])
            if v.get("age"):
                age.add(f"{v['age']} ({cid.split('_')[-2]})")
        cases = sorted({c for _, c, _, _ in vis})
        veh = {json.loads(nj).get("canonical") for cid, nj in con.execute(f"SELECT case_id, normalized_json FROM facts WHERE field='vehicle' AND case_id IN ({','.join('?' * len(cases))})", cases)}
        ev.append({"person_id": p, "spellings": sorted({nm for _, _, _, nm in vis if nm}), "roles": sorted({r for _, _, r, _ in vis}), "cases": cases,
                   "relation_names": sorted(rel), "villages": sorted(vil), "ages": sorted(age), "vehicles": sorted(veh - {None}),
                   "fully_in_scope": _person_fully_visible(user, p)})
    return {"card_id": card_id, "n_persons": len(ps), "reasons": reasons, "max_score": maxs, "evidence": ev, "officer_decision": decision,
            "can_decide": all(_person_fully_visible(user, p) for p in ps)}


def low_confidence_facts(user: User, limit: int = 50, offset: int = 0, include_decided: bool = False) -> dict:
    con = _con()
    dec = _latest_decisions(con, "fact")
    rows = [r for r in con.execute("""SELECT f.fact_id, f.case_id, f.doc_id, f.field, f.value_json, f.normalized_json, f.confidence, f.rule, e.start, e.end, e.text
                                      FROM facts f JOIN evidence_spans e ON e.fact_id=f.fact_id WHERE f.status='needs_review' ORDER BY f.confidence, f.fact_id""")
            if user.sees(r[1]) and (include_decided or r[0] not in dec)]
    out = []
    for fid, cid, did, fld, vj, nj, conf, rule, s, e, txt in rows[offset:offset + limit]:
        doc = con.execute("SELECT text FROM documents WHERE doc_id=?", (did,)).fetchone()[0]
        out.append({"fact_id": fid, "case_id": cid, "doc_id": did, "field": fld, "value": json.loads(vj), "normalized": json.loads(nj), "confidence": conf,
                    "rule": rule, "evidence": {"start": s, "end": e, "text": txt}, "context_before": doc[max(0, s - 90):s], "context_after": doc[e:e + 90],
                    "officer_decision": dec.get(fid)})
    con.close()
    return {"total": len(rows), "facts": out}


# ------------------------------------------------------------------------------------------------ officer decisions (all audited)
def decide_fact(user: User, fact_id: str, action: str, new_value: dict | str | None = None, reason: str = "") -> dict:
    case_id = fact_id.split(":")[0]
    if case_id not in _idx()["cases"]:
        return {"error": "not found"}
    if not user.sees(case_id):
        return restricted(_district_of_case(case_id), user)
    if action not in FACT_ACTIONS:
        return {"error": f"action must be one of {sorted(FACT_ACTIONS)}"}
    if action == "edit" and new_value in (None, ""):
        return {"error": "an edit needs the corrected value"}
    con = _con()
    r = con.execute("SELECT field, value_json, normalized_json, status, confidence FROM facts WHERE fact_id=?", (fact_id,)).fetchone()
    if not r:
        con.close()
        return {"error": "not found"}
    prev = _latest_decisions(con, "fact", [fact_id]).get(fact_id)
    before = {"field": r[0], "value": json.loads(r[1]), "normalized": json.loads(r[2]), "status": r[3], "confidence": r[4], "previous_officer_decision": prev}
    after = {"status": {"accept": "officer_accepted", "edit": "officer_edited", "reject": "officer_rejected"}[action], "officer_value": new_value}
    out = _record_decision(con, user, "fact", fact_id, case_id, [case_id], action, before, after, reason)
    con.close()
    return out


def decide_identity_card(user: User, card_id: str, decision: str, reason: str = "") -> dict:
    con = _con()
    r = con.execute("SELECT persons_json FROM identity_review_cards WHERE card_id=?", (card_id,)).fetchone()
    if not r:
        con.close()
        return {"error": "not found"}
    ps = json.loads(r[0])
    if not any(_person_visible(user, p) for p in ps):
        con.close()
        return restricted(sorted({_district_of_case(c) for p in ps for c in _person_cases(p)})[0], user)
    if not all(_person_fully_visible(user, p) for p in ps):
        hidden = {c for p in ps for c in _person_cases(p) if not user.sees(c)}
        con.close()
        return {**restricted(sorted({_district_of_case(c) for c in hidden})[0], user), "decision_blocked": True}
    if decision not in CARD_DECISIONS:
        con.close()
        return {"error": f"decision must be one of {sorted(CARD_DECISIONS)}"}
    cases = sorted({c for p in ps for c in _person_cases(p)})
    before = {"persons": ps, "previous_officer_decision": _latest_decisions(con, "identity_review_card", [card_id]).get(card_id)}
    after = {"decision": decision, "effect": {"same_person": "merge applied at the next resolution run (must-link)",
                                              "different_people": "kept apart at the next resolution run (cannot-link)",
                                              "unsure": "stays in the queue"}[decision]}
    out = _record_decision(con, user, "identity_review_card", card_id, None, cases, decision, before, after, reason)
    con.close()
    return out


def decide_legal_suggestion(user: User, suggestion_id: str, action: str, reason: str = "", edited_citation: str | None = None) -> dict:
    case_id = suggestion_id.split(":")[0]
    if case_id not in _idx()["cases"]:
        return {"error": "not found"}
    if not user.sees(case_id):
        return restricted(_district_of_case(case_id), user)
    if action not in LEGAL_ACTIONS:
        return {"error": f"action must be one of {sorted(LEGAL_ACTIONS)}"}
    con = _con()
    r = con.execute("SELECT citation, tier FROM legal_suggestions WHERE suggestion_id=?", (suggestion_id,)).fetchone()
    if not r:
        con.close()
        return {"error": "not found"}
    if action == "edit":
        from .legal.index import StatuteIndex
        m = re.match(r"\s*(.+?)\s+s\.?\s*(\S+)\s*$", edited_citation or "")
        if not m or not StatuteIndex().verify(m.group(1), m.group(2))[0]:
            con.close()
            return {"error": "an edited citation must be a verified section ('<Act> s.<section>' present in data/statutes/index.json)"}
    out = _record_decision(con, user, "legal_suggestion", suggestion_id, case_id, [case_id], action,
                           {"citation": r[0], "tier": r[1]}, {"decision": action, "citation": edited_citation or r[0]}, reason)
    con.close()
    return out


def decide_consistency_flag(user: User, flag_id: str, action: str, reason: str = "") -> dict:
    case_id = flag_id.split(":")[0]
    if case_id not in _idx()["cases"]:
        return {"error": "not found"}
    if not user.sees(case_id):
        return restricted(_district_of_case(case_id), user)
    if action not in FLAG_ACTIONS:
        return {"error": f"action must be one of {sorted(FLAG_ACTIONS)}"}
    con = _con()
    r = con.execute("SELECT flag_type, act, section FROM consistency_flags WHERE flag_id=?", (flag_id,)).fetchone()
    if not r:
        con.close()
        return {"error": "not found"}
    out = _record_decision(con, user, "consistency_flag", flag_id, case_id, [case_id], action, {"type": r[0], "act": r[1], "section": r[2]},
                           {"decision": action}, reason)
    con.close()
    return out


# ------------------------------------------------------------------------------------------------ hotspots
def hotspots(user: User, offence: str | None = None, start: str | None = None, end: str | None = None) -> dict:
    from .hotspots.hotspots import detect, detect_all, geocode_cases
    if is_register():                       # P13: register coordinates and the stored ranked clusters
        from .hotspots.ranking import register_points
        con = _con()
        pts = register_points(con, start, end, set(user.stations))
        con.close()
        cl = [c for c in ranked_hotspots(user, offence)["clusters"] if (start is None or c["last"] >= start) and (end is None or c["first"] <= end)]
        by = defaultdict(list)
        for c in cl:
            by[c["offence"]].append(c)
        return {"points": [p for p in pts if offence is None or p["offence"] == offence], "clusters": dict(by), "ranked": cl}
    con = _con()
    pts = geocode_cases(con, stations=set(user.stations))
    con.close()
    clusters = detect_all(pts, start, end) if offence is None else {offence: detect(pts, offence, start, end)}
    return {"points": [p for p in pts if (start is None or p["date"] >= start) and (end is None or p["date"] <= end)
                       and (offence is None or p["offence"] == offence)], "clusters": clusters}


# ------------------------------------------------------------------------------------------------ audit
def audit_log(user: User, limit: int = 100, offset: int = 0, object_type: str | None = None, case_id: str | None = None,
              event_type: str | None = None) -> dict:
    if case_id and not user.sees(case_id):
        return restricted(_district_of_case(case_id), user)
    con = _con()
    audit.ensure(con)
    q = "SELECT " + ", ".join(audit.FIELDS + ["row_hash"]) + " FROM audit_log WHERE 1=1"
    args = []
    if object_type:
        q += " AND object_type=?"; args.append(object_type)
    if case_id:
        q += " AND case_id=?"; args.append(case_id)
    if event_type:
        q += " AND event_type=?"; args.append(event_type)
    q += " ORDER BY seq DESC"
    rows, hidden = [], 0
    for r in con.execute(q, args):
        row = dict(zip(audit.FIELDS + ["row_hash"], r))
        st = set(json.loads(row["scope_stations"])) if row["scope_stations"] else None
        ok = (user.role == "HQ") or (st is not None and st and st <= set(user.stations))
        if not ok:
            hidden += 1
            continue
        rows.append(row)
    con.close()
    return {"total_visible": len(rows), "not_in_your_jurisdiction": hidden, "rows": rows[offset:offset + limit]}


def verify_audit(user: User) -> dict:
    con = _con()
    r = audit.verify_chain(con)
    con.close()
    return r


# ------------------------------------------------------------------------------------------------ drafts (P9c, C5 / O2)
DRAFT_SCHEMA = """
CREATE TABLE IF NOT EXISTS officer_drafts (
  draft_id INTEGER PRIMARY KEY AUTOINCREMENT, case_id TEXT, kind TEXT, lang TEXT, officer_text TEXT, generated_text TEXT,
  edited INTEGER, placeholders_left INTEGER, reason TEXT, user_id TEXT, role TEXT, jurisdiction TEXT, ts TEXT, audit_seq INTEGER);
"""


def get_draft(user: User, case_id: str, kind: str = "chargesheet", lang: str = "en") -> dict:
    """Charge sheet or next case diary draft, built from stored facts only, every line with its sources."""
    if case_id not in _idx()["cases"]:
        return {"error": "not found"}
    if not user.sees(case_id):
        return restricted(_district_of_case(case_id), user)
    from .draft.build import KINDS, build, public, source_details, to_text
    if kind not in KINDS:
        return {"error": f"kind must be one of {list(KINDS)}"}
    con = _con()
    d = build(con, case_id, kind, lang)
    out = public(d) | {"text": to_text(d), "sources": source_details(d), "accepted": list_drafts(user, case_id, con=con)["drafts"]}
    con.close()
    return out


def list_drafts(user: User, case_id: str, con=None) -> dict:
    if not user.sees(case_id):
        return restricted(_district_of_case(case_id), user)
    own = con is None
    con = con or _con()
    con.executescript(DRAFT_SCHEMA)
    rows = [{"draft_id": r[0], "kind": r[1], "lang": r[2], "officer_text": r[3], "edited": bool(r[4]), "placeholders_left": r[5],
             "by": r[6], "role": r[7], "at": r[8], "audit_seq": r[9]}
            for r in con.execute("SELECT draft_id, kind, lang, officer_text, edited, placeholders_left, user_id, role, ts, audit_seq "
                                 "FROM officer_drafts WHERE case_id=? ORDER BY draft_id DESC", (case_id,))]
    if own:
        con.close()
    return {"case_id": case_id, "drafts": rows}


def accept_draft(user: User, case_id: str, kind: str, lang: str, officer_text: str, reason: str = "") -> dict:
    """Save the officer's version of a draft; the audit log keeps the generated draft (with every line's sources) as `before`
    and the officer's text as `after`."""
    if case_id not in _idx()["cases"]:
        return {"error": "not found"}
    if not user.sees(case_id):
        return restricted(_district_of_case(case_id), user)
    from .draft.build import KINDS, build, to_text
    from .draft.templates import PH
    if kind not in KINDS:
        return {"error": f"kind must be one of {list(KINDS)}"}
    if not (officer_text or "").strip():
        return {"error": "the officer's text is empty"}
    con = _con()
    con.executescript(DRAFT_SCHEMA)
    d = build(con, case_id, kind, lang)
    generated = to_text(d)
    edited = officer_text.strip() != generated.strip()
    left = officer_text.count(PH["en"]) + officer_text.count(PH["te"])
    before = {"generated_text": generated, "line_sources": [[ln["text"], ln["sources"]] for s in d["sections"] for ln in s["lines"]],
              "basis_documents": d["basis_documents"]}
    after = {"officer_text": officer_text, "edited": edited, "placeholders_left": left}
    out = _record_decision(con, user, "draft", f"{case_id}:{kind}:{lang}", case_id, [case_id], "accept_edited" if edited else "accept",
                           before, after, reason)
    con.execute("INSERT INTO officer_drafts(case_id, kind, lang, officer_text, generated_text, edited, placeholders_left, reason, user_id, role, "
                "jurisdiction, ts, audit_seq) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (case_id, kind, lang, officer_text, generated, int(edited), left, reason, user.user_id, user.role, user.jurisdiction, out["at"], out["audit_seq"]))
    con.commit()
    con.close()
    return out | {"edited": edited, "placeholders_left": left}


# ------------------------------------------------------------------------------------------------ query helpers (P9c, used by src/chat)
def _canon(s: str | None) -> str:
    return re.sub(r"[^A-Z0-9]", "", (s or "").upper())


def persons_linked_to(user: User, vehicle: str | None = None, phone: str | None = None) -> dict:
    """Persons the record links to a vehicle or phone number (resolver graph: used_vehicle / phone_of edges), in scope only.
    Cases outside the jurisdiction that hold the same number come back only as district stubs."""
    key = ("vehicle:" + _canon(vehicle)) if vehicle else ("phone:" + _canon(phone)[-10:])
    field = "vehicle" if vehicle else "phone"
    con = _con()
    cases_with = set()
    for cid, nj, vj in con.execute("SELECT case_id, normalized_json, value_json FROM facts WHERE field=?", (field,)):
        canon = _canon(json.loads(nj).get("canonical") or json.loads(vj).get("as_written"))
        if (vehicle and canon == _canon(vehicle)) or (phone and canon[-10:] == _canon(phone)[-10:]):
            cases_with.add(cid)
    people = defaultdict(lambda: {"cases": set(), "facts": set()})
    for src, dst, cid, fid in con.execute("SELECT src, dst, case_id, evidence_fact_id FROM graph_edges WHERE edge_type IN ('used_vehicle','phone_of')"):
        if dst.replace(" ", "") == key and user.sees(cid):
            pid = src.replace("person:", "")
            people[pid]["cases"].add(cid)
            people[pid]["facts"].add(fid)
    con.close()
    vis_cases = sorted(c for c in cases_with if user.sees(c))
    out = [{"person_id": p, "name": _display_name(user, p), "cases": sorted(v["cases"]), "facts": sorted(v["facts"])} for p, v in people.items()]
    out.sort(key=lambda x: (-len(x["cases"]), x["name"]))
    return {"query": vehicle or phone, "kind": field, "persons": out, "cases": vis_cases, "restricted": _stubs((c for c in cases_with if not user.sees(c)), user)}


def cases_between(user: User, stations: list[str] | None = None, district: str | None = None, start: str | None = None,
                  end: str | None = None) -> dict:
    """Cases by station(s) / district and FIR-date window, in scope; matching cases outside scope → district stubs."""
    hits = []
    for cid, c in _idx()["cases"].items():
        code = station_code_from_case_id(cid)
        if stations and code not in stations:
            continue
        if district and (c["district"] or "").lower() != district.lower():
            continue
        d = c["fir_date"] or ""
        if (start and d < start) or (end and d > end):
            continue
        hits.append(cid)
    vis = sorted((c for c in hits if user.sees(c)), key=lambda c: (_idx()["cases"][c]["fir_date"] or "", c))
    con = _con()
    items = [_case_row(_idx()["cases"][c], con) for c in vis]
    con.close()
    return {"total": len(vis), "items": items, "restricted": _stubs((c for c in hits if not user.sees(c)), user)}


def repeat_offenders(user: User, min_cases: int = 2) -> dict:
    """Persons accused in at least `min_cases` cases inside the user's jurisdiction; persons whose other accused cases lie
    outside it are flagged with district stubs only."""
    out = []
    for pid, ms in _idx()["mentions"].items():
        acc = {c for _, c, r, _ in ms if r == "accused"}
        vis = sorted(c for c in acc if user.sees(c))
        if len(vis) >= min_cases or (vis and len(acc) >= min_cases):
            out.append({"person_id": pid, "name": _display_name(user, pid), "cases_in_scope": vis,
                        "repeat_in_scope": len(vis) >= min_cases, "linked_elsewhere": _stubs(acc - set(vis), user)})
    out.sort(key=lambda x: (-len(x["cases_in_scope"]), x["name"]))
    return {"persons": out}


# ------------------------------------------------------------------------------------------------ register store (P13)
# Everything below reads the Department's test register (store_meta.kind = 'register'). Scope is applied in SQL through the
# user's station codes before anything is aggregated, so an SI's totals are the SI's station only.
PSEUDONYMISED_LABEL = "pseudonymised records"


def _search_pseudonymised(user: User, q: str, limit: int = 20) -> dict:
    """Register accused are 'Test Accused-N': names cannot be matched by spelling, only by the pseudonymised id."""
    m = re.search(r"(\d+)\s*$", (q or "").strip()) or re.search(r"accused\D{0,3}(\d+)", q or "", re.I)
    if not m:
        return {"query": q, "persons": [], "restricted": [], "note": "accused are pseudonymised: search by the id number, e.g. Test Accused-123"}
    want = f"Test Accused-{int(m.group(1))}"
    out, hidden = [], set()
    for pid, ms in _idx()["mentions"].items():
        if not any(nm == want for _, _, _, nm in ms):
            continue
        vis = [c for _, c, _, _ in ms if user.sees(c)]
        if not vis:
            hidden.update(c for _, c, _, _ in ms)
            continue
        out.append({"person_id": pid, "name": _display_name(user, pid), "score": 1.0, "matched_spellings": [want], "roles": ["accused"],
                    "n_cases_in_scope": len(set(vis)), "linked_elsewhere": _stubs((c for _, c, _, _ in ms if not user.sees(c)), user)})
    out.sort(key=lambda p: (-p["n_cases_in_scope"], p["name"]))
    return {"query": q, "persons": out[:limit], "restricted": _stubs(hidden, user) if not out else [], "label": PSEUDONYMISED_LABEL}


def _reg_filter(user: User, station: str | None = None, nature: str | None = None, start: str | None = None, end: str | None = None,
                district: str | None = None) -> tuple[str, list]:
    codes = sorted(user.stations if station is None else ({station} & set(user.stations)))
    where = [f"station_code IN ({','.join('?' * len(codes))})" if codes else "0"]
    args: list = list(codes)
    for col, op, v in (("nature", "=", nature), ("date", ">=", start), ("date", "<=", end), ("district", "=", district)):
        if v:
            where.append(f"{col} {op} ?"); args.append(v)
    return " AND ".join(where), args


def register_summary(user: User, group_by: str = "station", station: str | None = None, nature: str | None = None, start: str | None = None,
                     end: str | None = None, district: str | None = None) -> dict:
    """Cases and seizures from the register's structured columns, grouped by station | offence | month | year | district."""
    if not is_register():
        return {"error": "register questions need the test-data store"}
    if station and station not in user.stations:
        return {**restricted(_jur().get(station, {}).get("district"), user), "rows": []}
    col = {"station": "station", "offence": "nature", "month": "substr(date,1,7)", "year": "substr(date,1,4)", "district": "district"}.get(group_by)
    if not col:
        raise ValueError("group_by must be station, offence, month, year or district")
    where, args = _reg_filter(user, station, nature, start, end, district)
    con = _con()
    q = (f"SELECT {col} AS k, COUNT(*), ROUND(SUM(litres),1), ROUND(SUM(kgs),1), SUM(vehicles), SUM(n_arrested), SUM(n_to_arrest), MIN(date), MAX(date) "
         f"FROM register_cases WHERE {where} GROUP BY k ORDER BY " + ("k" if group_by in ("month", "year") else "COUNT(*) DESC"))
    rows = [{"key": r[0], "cases": r[1], "litres": r[2] or 0, "kgs": r[3] or 0, "vehicles": r[4] or 0, "arrested": r[5] or 0, "to_be_arrested": r[6] or 0,
             "first": r[7], "last": r[8]} for r in con.execute(q, args)]
    con.close()
    tot = {k: round(sum(r[k] for r in rows), 1) for k in ("cases", "litres", "kgs", "vehicles", "arrested", "to_be_arrested")}
    return {"group_by": group_by, "filters": {"station": station, "nature": nature, "start": start, "end": end, "district": district},
            "rows": rows, "total": tot, "stations_in_scope": len(user.stations), "source": "register structured columns"}


def ranked_hotspots(user: User, offence: str | None = None, limit: int | None = None) -> dict:
    """Ranked hotspots lying wholly inside the user's stations, with the fixed parameters they were built with."""
    from .hotspots.ranking import load_ranked, params
    con = _con()
    cl = load_ranked(con, None if user.role == "HQ" else set(user.stations), offence, None)
    con.close()
    for i, c in enumerate(cl, 1):
        c["rank_in_scope"] = i
    return {"clusters": cl[:limit] if limit else cl, "total": len(cl), "params": params(), "as_of": cl[0]["as_of"] if cl else None}


def consistency_view(user: User) -> dict:
    """How each offence type was charged (2025 reference year) and, per station in scope, whether the station's most used
    section-level pattern differs from the one most used overall. For legal-cell review - never an error list."""
    con = _con()
    practice = [{"offence_type": r[0], "pattern": r[1], "cases_2025": r[2], "share_2025": r[3], "cases_all": r[4], "rank_2025": r[5]}
                for r in con.execute("SELECT nature, pattern, n_ref, share_ref, n_all, rank_ref FROM charge_practice WHERE n_ref > 0 ORDER BY nature, n_ref DESC")]
    stations = [{"offence_type": r[0], "station_code": r[1], "station": r[2], "district": r[3], "cases": r[4], "top_pattern": r[5], "top_share": r[6],
                 "overall_pattern": r[7], "share_of_overall_pattern": r[8], "differs": bool(r[9])}
                for r in con.execute("SELECT * FROM station_practice ORDER BY differs DESC, n_cases DESC") if r[1] in user.stations]
    n_flag = sum(1 for (cid,) in con.execute("SELECT case_id FROM consistency_flags") if user.sees(cid))
    con.close()
    return {"practice": practice, "stations": stations, "stations_differing": sum(s["differs"] for s in stations), "cases_flagged_in_scope": n_flag,
            "note": "Patterns are what officers charged, after normalising the spelling of sections. A difference is for legal-cell review, not an error."}


def base_rate() -> dict:
    con = _con()
    r = con.execute("SELECT value FROM store_meta WHERE key='base_rate'").fetchone()
    con.close()
    return json.loads(r[0]) if r else {}


def overview(user: User) -> dict:
    """HQ / district / station overview on the register: cases, seizures, ranked hotspots, consistency - all within scope."""
    if not is_register():
        return {"error": "the overview needs the test-data store"}
    by_station = register_summary(user, "station")
    con = _con()
    where, args = _reg_filter(user)
    persons_named = con.execute(f"SELECT SUM(n_accused_named), SUM(has_placeholder_id) FROM register_cases WHERE {where}", args).fetchone()
    scoped_rep = sum(1 for p in repeat_offenders(user)["persons"] if p["repeat_in_scope"])
    con.close()
    return {"label": _STORE["label"], "scope": user.jurisdiction, "total": by_station["total"], "by_station": by_station["rows"],
            "by_offence": register_summary(user, "offence")["rows"], "by_month": register_summary(user, "month")["rows"],
            "by_year": register_summary(user, "year")["rows"], "hotspots": ranked_hotspots(user, limit=10),
            "consistency": consistency_view(user), "accused_entries": persons_named[0] or 0, "cases_with_placeholder_id": persons_named[1] or 0,
            "repeat_accused_in_scope": scoped_rep, "base_rate": base_rate() if user.role == "HQ" else {}, "persons_label": PSEUDONYMISED_LABEL}


# ------------------------------------------------------------------------------------------------ P16: the Department's own forms
CASE_FORMS = ("fir", "chargesheet", "vehicle")        # per case; "destruction" is per station and period


def _form_builders() -> dict:
    from .forms import fields as FF
    return {k: getattr(FF, f"build_{k}") for k in ("fir", "chargesheet", "destruction", "vehicle") if hasattr(FF, f"build_{k}")}


def case_forms(user: User, case_id: str) -> dict:
    """Which Department forms can be pre-filled for this case (register store only). The vehicle form needs a vehicle."""
    if not is_register():
        return {"forms": [], "reason": "Department forms are pre-filled from the test register only"}
    if case_id not in _idx()["cases"]:
        return {"error": "not found"}
    if not user.sees(case_id):
        return restricted(_district_of_case(case_id), user)
    con = _con()
    r = con.execute("SELECT vehicles FROM register_cases WHERE case_id=?", (case_id,)).fetchone()
    con.close()
    have = _form_builders()
    return {"case_id": case_id, "forms": [k for k in CASE_FORMS if k in have and (k != "vehicle" or (r and (r[0] or 0) > 0))]}


def _build_form(user: User, form: str, case_id: str | None, station: str | None, start: str | None, end: str | None):
    if not is_register():
        return {"error": "Department forms are pre-filled from the test register only"}, None
    have = _form_builders()
    if form not in have:
        return {"error": f"form must be one of {sorted(have)}"}, None
    if form == "destruction":
        if not station or station not in user.stations:
            return restricted(_jur().get(station or "", {}).get("district"), user), None
        if not (start and end) or start > end:
            return {"error": "choose a period: start and end dates"}, None
        con = _con()
        out = have[form](con, station, start, end)
        con.close()
        return out, [station]
    if not case_id or case_id not in _idx()["cases"]:
        return {"error": "not found"}, None
    if not user.sees(case_id):
        return restricted(_district_of_case(case_id), user), None
    if form not in case_forms(user, case_id).get("forms", []):
        return {"error": "this form does not apply to this case"}, None
    con = _con()
    out = have[form](con, case_id)
    con.close()
    return out, [station_code_from_case_id(case_id)]


def form_preview(user: User, form: str, case_id: str | None = None, station: str | None = None, start: str | None = None, end: str | None = None) -> dict:
    """Every field of the form with its value (or blank) and its source. Nothing is written or logged."""
    out, _ = _build_form(user, form, case_id, station, start, end)
    if "fields" in out:
        from .forms.fields import counts
        out = out | {"counts": counts(out)}
    return out


def generate_form(user: User, form: str, case_id: str | None = None, station: str | None = None, start: str | None = None, end: str | None = None) -> dict:
    """The form as .docx. One audit entry per generation: form type, case or station-period, counts only - never any content."""
    out, scope = _build_form(user, form, case_id, station, start, end)
    if "fields" not in out:
        return out
    from .forms.docx_fill import render
    from .forms.fields import counts
    doc = render(out, _STORE.get("label", ""))
    c = counts(out)
    after = {"form": form, "layout": doc["layout"], **c} | ({"cases": out["n_rows"]} if form == "destruction" else {})
    con = _con()
    seq = audit.append(con, {"actor_type": "officer", "actor_id": user.user_id, "role": user.role, "jurisdiction": user.jurisdiction,
                             "event_type": "officer_action", "object_type": "department_form", "object_id": f"{form}:{out['object_id']}",
                             "case_id": case_id if form != "destruction" else None, "scope_stations": scope, "action": "generate",
                             "before": None, "after": after, "reason": ""})
    con.close()
    name = f"{form}_{out['object_id'].replace(':', '_')}.docx"
    return {"form": form, "title": out["title"], "object_id": out["object_id"], "counts": c, "layout": doc["layout"], "template": doc["template"],
            "docx": doc["docx"], "filename": name, "audit_seq": seq}


# ------------------------------------------------------------------------------------------------ P20: six more forms, the case file, the checklist
# New functions only. The P16 functions above are unchanged; the forms here use the same builders' rules and the same audit entry.
def _more_forms_mod():
    from .forms import more as MF
    return MF


def _form_on(form: str) -> bool:
    from .insights import registry
    return registry.enabled("form_" + form)


def more_forms(user: User, case_id: str) -> dict:
    """The P20 forms that can be prepared for this case: {"forms": [{"form", "title", "accused": [{"index", "name"}] or None}]}.
    Per-accused forms list the accused entries they may be made for (grounds, intimation and remand: entries listed as arrested)."""
    if not is_register():
        return {"forms": [], "reason": "Department forms are pre-filled from the test register only"}
    if case_id not in _idx()["cases"]:
        return {"error": "not found"}
    if not user.sees(case_id):
        return restricted(_district_of_case(case_id), user)
    MF = _more_forms_mod()
    con = _con()
    acc = MF.accused_options(con, case_id)
    con.close()
    out = []
    for f in MF.ALL:
        if not _form_on(f):
            continue
        if f in MF.PER_ACCUSED:
            who = [a for a in acc if MF.offered(f, a["status"])]
            if who:
                out.append({"form": f, "title": MF.TITLES[f], "accused": [{"index": a["index"], "name": a["name"]} for a in who]})
        else:
            out.append({"form": f, "title": MF.TITLES[f], "accused": None})
    return {"case_id": case_id, "forms": out}


def _build_more(user: User, form: str, case_id: str, accused_index: int | None):
    MF = _more_forms_mod()
    if not is_register():
        return {"error": "Department forms are pre-filled from the test register only"}, None
    if form not in MF.BUILDERS or not _form_on(form):
        return {"error": f"form must be one of {sorted(k for k in MF.BUILDERS if _form_on(k))}"}, None
    if not case_id or case_id not in _idx()["cases"]:
        return {"error": "not found"}, None
    if not user.sees(case_id):
        return restricted(_district_of_case(case_id), user), None
    con = _con()
    out = MF.BUILDERS[form](con, case_id, accused_index)
    con.close()
    if out is None:
        return {"error": "this form does not apply to this case or this accused"}, None
    return out, [station_code_from_case_id(case_id)]


def more_form_preview(user: User, form: str, case_id: str, accused_index: int | None = None) -> dict:
    """Every field with its value (or blank) and its source. Nothing is written or logged."""
    out, _ = _build_more(user, form, case_id, accused_index)
    if "fields" in out:
        from .forms.fields import counts
        out = out | {"counts": counts(out)}
    return out


def more_generate_form(user: User, form: str, case_id: str, accused_index: int | None = None) -> dict:
    """The form as .docx. One audit entry: form type, case (and accused entry number), counts only - never any content."""
    out, scope = _build_more(user, form, case_id, accused_index)
    if "fields" not in out:
        return out
    from .forms.docx_fill import render
    from .forms.fields import counts
    doc = render(out, _STORE.get("label", ""))
    c = counts(out)
    con = _con()
    seq = audit.append(con, {"actor_type": "officer", "actor_id": user.user_id, "role": user.role, "jurisdiction": user.jurisdiction,
                             "event_type": "officer_action", "object_type": "department_form", "object_id": f"{form}:{out['object_id']}", "case_id": case_id,
                             "scope_stations": scope, "action": "generate", "before": None, "after": {"form": form, "layout": doc["layout"], **c}, "reason": ""})
    con.close()
    return {"form": form, "title": out["title"], "object_id": out["object_id"], "counts": c, "layout": doc["layout"], "template": doc["template"],
            "docx": doc["docx"], "filename": f"{form}_{out['object_id'].replace(':', '_')}.docx", "audit_seq": seq}


def _case_file_parts(user: User, case_id: str) -> list[tuple]:
    """(form, accused_index, form dict) for every form that applies to the case: the P16 case forms, then the P20 forms."""
    parts = []
    for f in case_forms(user, case_id).get("forms", []):
        out, _ = _build_form(user, f, case_id, None, None, None)
        if "fields" in out:
            parts.append((f, None, out))
    for m in more_forms(user, case_id).get("forms", []):
        for a in (m["accused"] or [None]):
            out, _ = _build_more(user, m["form"], case_id, a["index"] if a else None)
            if "fields" in out:
                parts.append((m["form"], a["index"] if a else None, out))
    return parts


def case_file(user: User, case_id: str) -> dict:
    """Every form that applies to the case, pre-filled, in one zip. ONE audit entry for the batch: case, number of forms, total counts."""
    from .insights import registry
    if not is_register() or not registry.enabled("case_file"):
        return {"error": "the case file is made from the test register only"}
    if case_id not in _idx()["cases"]:
        return {"error": "not found"}
    if not user.sees(case_id):
        return restricted(_district_of_case(case_id), user)
    import io
    import zipfile
    from .forms.docx_fill import FOOTER, render
    from .forms.fields import counts
    parts = _case_file_parts(user, case_id)
    if not parts:
        return {"error": "no form applies to this case"}
    total = {"fields": 0, "filled": 0, "blank": 0, "never": 0}
    listing, layouts = [], set()
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for form, idx, out in parts:
            doc = render(out, _STORE.get("label", ""))
            c = counts(out)
            name = f"{form}_{case_id}" + (f"_A{idx}" if idx is not None else "") + ".docx"         # never a person's name in a file name
            z.writestr(name, doc["docx"])
            layouts.add(doc["layout"])
            for k in total:
                total[k] += c[k]
            listing.append(f"{name}\t{out['title']}\tfields {c['fields']}\tpre-filled {c['filled']}\tfor the officer {c['blank']}\tnever pre-filled {c['never']}")
        z.writestr("CONTENTS.txt", "\n".join([f"Case file for {case_id}: {len(parts)} forms.", "Pre-filled from the register; the officer decides; nothing here is final.",
                                               FOOTER, ""] + listing) + "\n")
    con = _con()
    seq = audit.append(con, {"actor_type": "officer", "actor_id": user.user_id, "role": user.role, "jurisdiction": user.jurisdiction,
                             "event_type": "officer_action", "object_type": "department_form_batch", "object_id": f"case_file:{case_id}", "case_id": case_id,
                             "scope_stations": [station_code_from_case_id(case_id)], "action": "generate", "before": None,
                             "after": {"forms": len(parts), "layouts": sorted(layouts), **total}, "reason": ""})
    con.close()
    return {"case_id": case_id, "forms": len(parts), "counts": total, "zip": buf.getvalue(), "filename": f"case_file_{case_id}.zip", "audit_seq": seq,
            "names": [x.split("\t")[0] for x in listing]}


def document_checklist(user: User, case_id: str) -> dict:
    """The documents u-FIR can prepare for a case: whether each applies, how much the register pre-fills, and the audit entry of an
    earlier generation if there was one. Reads only; writes nothing. It does not say that a document is legally required."""
    from .insights import registry
    if not is_register() or not registry.enabled("checklist"):
        return {"rows": []}
    if case_id not in _idx()["cases"]:
        return {"error": "not found"}
    if not user.sees(case_id):
        return restricted(_district_of_case(case_id), user)
    from .forms.fields import FORM_TITLES, counts
    MF = _more_forms_mod()
    con = _con()
    gen = {}
    for seq, otype, oid in con.execute("SELECT seq, object_type, object_id FROM audit_log WHERE case_id = ? AND object_type IN ('department_form', 'department_form_batch') "
                                       "ORDER BY seq", (case_id,)):
        gen[oid] = seq
    acc = MF.accused_options(con, case_id)
    veh = (con.execute("SELECT vehicles FROM register_cases WHERE case_id = ?", (case_id,)).fetchone() or [0])[0] or 0
    con.close()
    have16 = set(case_forms(user, case_id).get("forms", []))
    rows = []
    for f in CASE_FORMS:
        applies = f in have16
        why = "" if applies else ("needs a seized vehicle" if f == "vehicle" and not veh else "not available")
        cn = counts(_build_form(user, f, case_id, None, None, None)[0]) if applies else None
        rows.append({"form": f, "title": FORM_TITLES[f], "accused_index": None, "accused": None, "applies": applies, "why_not": why, "counts": cn,
                     "generated_seq": gen.get(f"{f}:{case_id}")})
    for f in MF.ALL:
        if not _form_on(f):
            continue
        if f in MF.PER_CASE:
            out, _ = _build_more(user, f, case_id, None)
            rows.append({"form": f, "title": MF.TITLES[f], "accused_index": None, "accused": None, "applies": "fields" in out, "why_not": "",
                         "counts": counts(out) if "fields" in out else None, "generated_seq": gen.get(f"{f}:{case_id}")})
            continue
        who = [a for a in acc if MF.offered(f, a["status"])]
        if not who:
            rows.append({"form": f, "title": MF.TITLES[f], "accused_index": None, "accused": None, "applies": False,
                         "why_not": "needs an accused listed as arrested" if f in MF.NEEDS_ARREST else "needs an accused listed as to be arrested", "counts": None,
                         "generated_seq": None})
        for a in who:
            out, _ = _build_more(user, f, case_id, a["index"])
            rows.append({"form": f, "title": MF.TITLES[f], "accused_index": a["index"], "accused": a["name"], "applies": "fields" in out, "why_not": "",
                         "counts": counts(out) if "fields" in out else None, "generated_seq": gen.get(f"{f}:{case_id}:A{a['index']}")})
    rows.append({"form": "destruction", "title": FORM_TITLES["destruction"], "accused_index": None, "accused": None, "applies": False,
                 "why_not": "prepared per station and month, not per case", "counts": None, "generated_seq": None})
    return {"case_id": case_id, "rows": rows, "case_file_seq": gen.get(f"case_file:{case_id}"),
            "heading": "documents u-FIR can prepare", "enclosures_note": "The remand report's own list of enclosures is printed on the Department's form."}


# ------------------------------------------------------------------------------------------------ P22: reports, lists, exports
# New functions only. Each takes the signed-in user; scope comes from the same views as the screens (src/insights/views*.py).
def insight_list(user: User, name: str, station: str | None = None, district: str | None = None, lang: str = "en") -> dict:
    """One list of the Review lists or Patterns pages as plain rows (src/reports/lists.py). Reads only; writes nothing."""
    if not is_register():
        return {"error": "the lists need the test-data store"}
    from .reports import lists as L
    return L.get(user, name, station, district, lang)


def insight_list_names() -> list[str]:
    from .reports import lists as L
    return L.names() if is_register() else []


def export_list(user: User, name: str, fmt: str = "csv", station: str | None = None, district: str | None = None, lang: str = "en") -> dict:
    """A list as masked CSV or Excel. One audit entry per export: list, format, row and column counts - never any content."""
    from .insights import registry
    if not registry.enabled("exports"):
        return {"error": "exports are switched off"}
    if fmt not in ("csv", "xlsx"):
        return {"error": "format must be csv or xlsx"}
    lst = insight_list(user, name, station, district, lang)
    if "rows" not in lst or lst.get("restricted"):
        return lst
    from .reports import export as X
    out = X.render(lst, fmt, lang, is_register())
    jur = _jur()
    scope = sorted(c for c in user.stations if (not station or c == station) and (not district or (jur.get(c) or {}).get("district", "").lower() == district.lower()))
    con = _con()
    seq = audit.append(con, {"actor_type": "officer", "actor_id": user.user_id, "role": user.role, "jurisdiction": user.jurisdiction,
                             "event_type": "officer_action", "object_type": "export", "object_id": f"{name}:{fmt}", "case_id": None, "scope_stations": scope,
                             "action": "export", "before": None,
                             "after": {"list": name, "format": fmt, "rows": out["rows"], "columns": out["columns"], "station": station, "district": district}, "reason": ""})
    con.close()
    return {**out, "name": name, "format": fmt, "audit_seq": seq}


def scorecard_stations(user: User) -> list[dict]:
    from .reports import scorecard as SC
    return SC.stations(user) if is_register() else []


def station_scorecard(user: User, station: str) -> dict:
    """Counts for one station (P22 item 1). No ranking of stations. Reads only; writes nothing."""
    from .reports import scorecard as SC
    return SC.scorecard(user, station)


def weekly_digest(user: User, station: str | None = None, district: str | None = None) -> dict:
    """What changed in the latest week of the register (P22 item 3). Reads only; writes nothing."""
    from .reports import digest as DG
    return DG.digest(user, station, district)


def monthly_report_preview(user: User, month: str, station: str | None = None, district: str | None = None) -> dict:
    """The counts the monthly report prints. Reads only; writes nothing."""
    from .reports import monthly as MR
    return MR.data(user, month, station, district)


def monthly_report(user: User, month: str, station: str | None = None, district: str | None = None, lang: str = "en") -> dict:
    """The monthly review report as .docx (u-FIR's own layout, not a Department form). One audit entry: scope, month and counts only."""
    from .reports import monthly as MR
    d = MR.data(user, month, station, district)
    if "offence" not in d:
        return d
    doc = MR.render(d, lang, is_register())
    jur = _jur()
    scope = sorted(c for c in user.stations if (not station or c == station) and (not district or (jur.get(c) or {}).get("district", "").lower() == district.lower()))
    con = _con()
    seq = audit.append(con, {"actor_type": "officer", "actor_id": user.user_id, "role": user.role, "jurisdiction": user.jurisdiction,
                             "event_type": "officer_action", "object_type": "ufir_report", "object_id": f"monthly:{d['scope_id']}:{month}", "case_id": None,
                             "scope_stations": scope, "action": "generate", "before": None,
                             "after": {"report": "monthly", "month": month, "sections": doc["sections"], "tables": doc["tables"], "cases": int(d["total"]["this"]), "lang": lang},
                             "reason": ""})
    con.close()
    return {"month": month, "scope": d["scope"], "docx": doc["docx"], "filename": f"ufir_monthly_{d['scope_id'].replace(' ', '_')}_{month}.docx", "sections": doc["sections"],
            "tables": doc["tables"], "cases": int(d["total"]["this"]), "audit_seq": seq}


def ai_components() -> dict:
    """Every analytic component with its method, inputs, measured results, limits and what it never uses (P22 item 9). No store is read."""
    from .insights import components as CP
    return CP.components()
