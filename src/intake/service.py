"""The New FIR flow: read an uploaded file, extract, look for people already known, suggest the station, assign, register, life cycle.

The original file is not kept. The text read from it is saved in the New FIR store on this laptop so the case page can show it,
and is wiped by reset."""
from __future__ import annotations

import datetime as dt
import io
import json
import os
import re
import sqlite3
import uuid
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

from .. import service as S
from ..audit import log as audit

ROOT = Path(__file__).resolve().parents[2]
STAGES = ["registered", "assigned", "sample_sent", "report_received", "chargesheet_filed", "property_disposed", "closed"]
TEXT_TYPES = (".txt", ".docx", ".pdf")
IMAGE_TYPES = (".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp")
MAX_BYTES = 10 * 1024 * 1024
SCHEMA = """
CREATE TABLE IF NOT EXISTS intake_cases (
  case_id TEXT PRIMARY KEY, prov_no TEXT, station_code TEXT, station TEXT, district TEXT, place TEXT, facts_json TEXT, decisions_json TEXT,
  transfer INTEGER, transfer_from TEXT, io_id TEXT, io_title TEXT, assigned_by TEXT, assigned_title TEXT, assigned_at TEXT,
  registered_by TEXT, registered_title TEXT, registered_at TEXT);
CREATE TABLE IF NOT EXISTS intake_stages (case_id TEXT, stage TEXT, done_by TEXT, done_title TEXT, done_at TEXT, PRIMARY KEY (case_id, stage));
CREATE TABLE IF NOT EXISTS intake_drafts (draft_id TEXT PRIMARY KEY, user_id TEXT, created_at TEXT, decisions_json TEXT, assign_json TEXT);
-- round d: the text READ from the upload and the reader's fact list, first with the draft, then with the case. New tables only, so a
-- store made before round d still opens and its rows are not rewritten. The uploaded file's bytes are never kept.
CREATE TABLE IF NOT EXISTS intake_draft_docs (draft_id TEXT PRIMARY KEY, created_at TEXT, text TEXT, facts_json TEXT, kind TEXT, ocr INTEGER, language TEXT);
CREATE TABLE IF NOT EXISTS intake_case_docs (case_id TEXT PRIMARY KEY, text TEXT, facts_json TEXT, removed INTEGER, kind TEXT, ocr INTEGER, language TEXT, shown_json TEXT);
"""
DRAFT_HOURS = 24
EDITABLE = {"person": ["name_as_written", "relation_name", "age", "village"], "place": ["name"], "section": ["raw"], "seizure": ["item", "quantity", "unit"],
            "date": ["iso"], "vehicle": ["as_written"], "phone": ["as_written"], "station": ["name"], "district": ["name"], "cr_no": ["cr_no"]}


class Refused(Exception):
    """Bad input or a step out of order: the API answers 400 with this message."""


def db_path() -> Path:
    return Path(os.environ.get("UFIR_INTAKE_DB") or ROOT / "data" / "intake" / "ufir_intake.db")


def _con() -> sqlite3.Connection:
    p = db_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(p)
    con.executescript(SCHEMA)
    audit.ensure(con)
    return con


def _ro() -> sqlite3.Connection | None:
    """The intake store for reading. Viewing never creates or changes the file: no store yet means nothing to show."""
    p = db_path()
    if not p.exists():
        return None
    return sqlite3.connect(f"file:{p}?mode=ro", uri=True)


def reset() -> str:
    p = db_path()
    for q in (p, Path(str(p) + "-journal"), Path(str(p) + "-wal"), Path(str(p) + "-shm")):
        if q.exists():
            q.unlink()
    _con().close()
    return f"intake store emptied (cases, drafts, the saved FIR text and its audit log): {p}"


def status_line() -> str:
    con = _ro()
    if con is None:
        return f"intake store not created yet (cases 0): {db_path()} | OCR engine: {'found' if ocr_available() else 'not found'}"
    n = con.execute("SELECT COUNT(*) FROM intake_cases").fetchone()[0]
    head = con.execute("SELECT COALESCE(MAX(seq), 0) FROM audit_log").fetchone()[0]
    con.close()
    return f"intake store: {db_path()} | cases {n} | audit head {head} | OCR engine: {'found' if ocr_available() else 'not found'}"


def _now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def _title(user: S.User) -> str:
    u = S.DEMO_USERS.get(user.user_id)
    return u[2] if u else user.name


def _log(con, user: S.User, object_type: str, object_id: str, action: str, after: dict, case_id: str | None = None, stations=None) -> int:
    return audit.append(con, {"actor_type": "officer", "actor_id": user.user_id, "role": user.role, "jurisdiction": user.jurisdiction,
                              "event_type": "officer_action", "object_type": object_type, "object_id": object_id, "case_id": case_id,
                              "scope_stations": sorted(stations) if stations else sorted(user.stations) if user.role == "SI" else None,
                              "action": action, "after": after})


# ------------------------------------------------------------------------------------------------ 1. reading the upload
@lru_cache(maxsize=1)
def ocr_available() -> bool:
    """An OCR engine is optional: pytesseract AND a working tesseract binary. Neither is a requirement of u-FIR."""
    try:
        import pytesseract
        pytesseract.get_tesseract_version()
        from PIL import Image  # noqa: F401
        return True
    except Exception:
        return False


def unwrap(text: str) -> str:
    """A page image breaks every paragraph into lines. Join a line to the next when it runs (nearly) the full width of the page,
    so a sentence is one line again, as in a typed file. Short lines (headers, the end of a paragraph) keep their break."""
    lines = [ln.rstrip() for ln in text.split("\n")]
    width = max((len(ln) for ln in lines), default=0)
    out, cur = [], ""
    for ln in lines:
        cur = f"{cur} {ln.strip()}" if cur else ln
        if not ln.strip() or len(ln) < 0.8 * width:
            out.append(cur)
            cur = ""
    if cur:
        out.append(cur)
    return "\n".join(out)


def _ocr(img) -> str:
    import pytesseract
    return unwrap(pytesseract.image_to_string(img, lang="eng"))


def read_upload(name: str, data: bytes) -> dict:
    """The text of an uploaded file. {text, kind, ocr}. Scanned pages are read only when an OCR engine is present."""
    ext = Path(name or "").suffix.lower()
    if not data:
        raise Refused("The file is empty.")
    if len(data) > MAX_BYTES:
        raise Refused("The file is larger than 10 MB.")
    if ext == ".txt":
        for enc in ("utf-8-sig", "utf-16"):
            try:
                return {"text": data.decode(enc), "kind": "txt", "ocr": False}
            except UnicodeError:
                continue
        raise Refused("The text file is not in UTF-8 or UTF-16.")
    if ext == ".docx":
        import docx
        try:
            d = docx.Document(io.BytesIO(data))
        except Exception:
            raise Refused("The Word file could not be opened.")
        lines = [p.text for p in d.paragraphs]
        for t in d.tables:
            for r in t.rows:
                lines.append("  ".join(c.text for c in r.cells))
        return {"text": "\n".join(lines), "kind": "docx", "ocr": False}
    if ext == ".pdf":
        import pdfplumber
        try:
            with pdfplumber.open(io.BytesIO(data)) as pdf:
                pages = pdf.pages[:10]
                text = "\n".join((p.extract_text() or "") for p in pages)
                if len(text.strip()) >= 40:
                    return {"text": text, "kind": "pdf", "ocr": False}
                if not ocr_available():
                    raise Refused("This PDF has no text layer (scanned pages). Scanned pages: pilot work.")
                return {"text": "\n".join(_ocr(p.to_image(resolution=200).original) for p in pages), "kind": "pdf_scan", "ocr": True}
        except Refused:
            raise
        except Exception:
            raise Refused("The PDF could not be opened.")
    if ext in IMAGE_TYPES:
        if not ocr_available():
            raise Refused("Scanned pages: pilot work. No OCR engine was found on this computer.")
        from PIL import Image
        try:
            return {"text": _ocr(Image.open(io.BytesIO(data))), "kind": "image", "ocr": True}
        except Exception:
            raise Refused("The image could not be read.")
    raise Refused("Use a .txt, .docx or .pdf file" + (" or an image of a printed English page." if ocr_available() else "."))


def register_sections(text: str, facts: list[dict]) -> list[dict]:
    """In this flow only: when the extractor read no section on the "Sections" line, read that line with the register's own
    section reader (src/register/sections.py, the one that parses "7-B r/w 8-B"). Neither reader is changed; the line is only
    put into the form of a register cell first ("u/s ... of AP Prohibition Act, 1995")."""
    from ..extract.rules import SECTION_LINE_RE
    from ..register import sections as RS
    out = []
    for m in SECTION_LINE_RE.finditer(text):
        s, e = m.start(1), m.end(1)
        if any(f["field"] == "section" and s <= f["start"] < e for f in facts):
            continue
        cell = re.sub(r"\b(?:Sec(?:tion)?s?\.?|u\s?/\s?s)\s*", " ", m.group(1), flags=re.I)
        cell = re.sub(r"A\.\s?P\.\s?", "AP ", cell)
        for act, _, _rx in RS.ACTS:
            base, year = act.replace("A.P. ", "AP ").rsplit(", ", 1)
            cell = re.sub(re.escape(base) + r"(?!,? \d{4})", f"{base}, {year}", cell)
        P = RS.parse("u/s " + cell.strip())
        for c in P.citations:
            if not c.act:
                continue
            out.append({"id": f"R{len(out) + 1:03d}", "field": "section", "value": {"raw": c.raw}, "normalized": {"act": c.act, "section": c.section, "kind": "offence"},
                        "confidence": 0.9, "status": "auto_accepted", "rule": "register_section_reader", "start": s, "end": e, "read": text[s:e]})
    return out


def purge_drafts(con, now: dt.datetime | None = None) -> int:
    """Abandoned drafts: delete drafts older than 24 hours together with their saved text. Run whenever a new extract runs."""
    cut = ((now or dt.datetime.now(dt.timezone.utc)) - dt.timedelta(hours=DRAFT_HOURS)).isoformat(timespec="seconds")
    old = [r[0] for r in con.execute("SELECT draft_id FROM intake_drafts WHERE created_at < ?", (cut,))]
    old += [r[0] for r in con.execute("SELECT draft_id FROM intake_draft_docs WHERE created_at < ?", (cut,))]
    for d in set(old):
        con.execute("DELETE FROM intake_drafts WHERE draft_id=?", (d,))
        con.execute("DELETE FROM intake_draft_docs WHERE draft_id=?", (d,))
    con.commit()
    return len(set(old))


def extract(user: S.User, name: str, data: bytes) -> dict:
    """Run the existing rule extractor on the uploaded file, live. One audit entry: file type, size and fact counts only.
    The original file is not kept. The text read from it and the reader's fact list are saved with the draft (and moved to the
    case at registration) so the case page can show them; reset wipes them."""
    from ..extract.rules import RuleExtractor
    from ..ingest.language import detect_language
    from ..ingest.loader import Document
    up = read_upload(name, data)
    text = up["text"].replace("\r\n", "\n")
    if len(text.strip()) < 40:
        raise Refused("No readable text was found in the file.")
    draft = "D" + uuid.uuid4().hex[:10]
    lang = detect_language(text)
    doc = Document(doc_id=f"{draft}/01_fir", case_id=draft, file="01_fir.txt", text=text, doc_type="fir", language=lang, source="ocr" if up["ocr"] else "typed")
    facts = []
    for i, f in enumerate(RuleExtractor().extract_document(doc), 1):
        facts.append({"id": f"F{i:03d}", "field": f.field, "value": f.value, "normalized": f.normalized, "confidence": f.confidence, "status": f.status,
                      "rule": f.rule, "start": f.evidence.start, "end": f.evidence.end, "read": f.evidence.text})
    facts += register_sections(text, facts)
    con = _con()
    purge_drafts(con)
    now = _now()
    con.execute("INSERT INTO intake_drafts VALUES (?,?,?,?,?)", (draft, user.user_id, now, "[]", None))
    con.execute("INSERT INTO intake_draft_docs VALUES (?,?,?,?,?,?,?)", (draft, now, text, json.dumps(facts, ensure_ascii=False), up["kind"], int(up["ocr"]), lang))
    seq = _log(con, user, "fir_upload", draft, "extracted", {"file_type": up["kind"], "bytes": len(data), "ocr": up["ocr"], "language": lang, "facts": len(facts),
                                                              "by_field": dict(sorted(Counter(f["field"] for f in facts).items()))})
    con.close()
    return {"draft_id": draft, "text": text, "facts": facts, "language": lang, "kind": up["kind"], "ocr": up["ocr"], "audit_seq": seq}


# ------------------------------------------------------------------------------------------------ 3. already known?
def synthetic_path() -> Path | None:
    """The synthetic case set: data/ufir.db when it is there, otherwise the working copy of the committed demo store. Read-only."""
    p = ROOT / "data" / "ufir.db"
    if p.exists():
        return p
    try:
        from .. import demo_db
        demo_db.ensure_runtime_copy()
        q = demo_db.runtime_path()
        return q if q.exists() else None
    except Exception:
        return None


@lru_cache(maxsize=2)
def _synthetic(path: str, mtime: float):
    from ..resolve import resolver as R
    con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    ms = [m for m in R.load_mentions(con) if m.role in R.ROLE_ACCUSED]
    link = dict(con.execute("SELECT fact_id, person_id FROM mention_links").fetchall())
    people = {r[0]: {"name": r[1], "cases": r[2], "stations": json.loads(r[3] or "[]")}
              for r in con.execute("SELECT person_id, canonical_name, n_cases_as_accused, stations_json FROM resolved_persons")}
    veh, ph = defaultdict(set), defaultdict(set)
    for cid, field, nj in con.execute("SELECT case_id, field, normalized_json FROM facts WHERE field IN ('vehicle','phone')"):
        c = json.loads(nj or "{}").get("canonical")
        if c:
            (veh if field == "vehicle" else ph)[c].add(cid)
    con.close()
    return ms, link, people, veh, ph


def _mention(p: dict, case_id: str, district: str | None, year: int, idx: int):
    from ..resolve import resolver as R
    from ..resolve.normalise import gender_from_relation, normalise_name
    rel = (p.get("relation_name") or "").strip() or None
    parts = normalise_name(p.get("name") or "")
    m = R.Mention(fact_id=f"{case_id}:P{idx}", case_id=case_id, doc_id=f"{case_id}/01_fir", name=p.get("name") or "", role="accused", parts=parts,
                  alias=(p.get("alias") or parts.alias), relation_name=rel, relation_type=p.get("relation_type"),
                  relation_parts=normalise_name(rel) if rel else None, gender=gender_from_relation(p.get("relation_type")),
                  age=int(p["age"]) if str(p.get("age") or "").isdigit() else None, village=(p.get("village") or "").lower().strip() or None,
                  district=district, year=year, span=(idx, idx), accused_index=p.get("accused_index"))
    if m.alias:
        m.alias = re.sub(r"[^a-z]", "", normalise_name(m.alias).latin.replace(" ", "")) or None
    return m


def _reasons(f: dict) -> list[str]:
    """The resolver's features as reason keys for the screen (the words are in the string tables)."""
    out = [f"name:{round(100 * f['name'])}"]
    if f["relation"] is not None:
        out.append("relation_same" if f["relation"] >= 0.85 else "relation_close")
    if f["village"] is not None:
        out.append("village_same" if f["village"] == 1.0 else "village_differs")
    if f["age"] is not None:
        out.append("age_fits" if f["age"] == 1.0 else "age_near")
    if f["alias"] == 1.0:
        out.append("alias_same")
    if f["phone"]:
        out.append("phone_shared")
    if f["vehicle"]:
        out.append("vehicle_shared")
    if f["weak_name"]:
        out.append("weak_name")
    return out


def match(user: S.User, persons: list[dict], vehicles: list[str] | None = None, phones: list[str] | None = None, year: int | None = None) -> dict:
    """For each accused: candidates among (a) people in cases registered through u-FIR that this officer may see and (b) the
    synthetic case set. The resolver's own normalisation, features, cannot_link and score; no other rule. Reads only."""
    from ..resolve import resolver as R
    year = year or dt.date.today().year
    pools = []                                                 # (source, mention, person key, label, cases, stations)
    con = _ro()
    if con is not None:
        for cid, prov, code, st, dist, fj, reg_at in con.execute("SELECT case_id, prov_no, station_code, station, district, facts_json, registered_at FROM intake_cases"):
            if code not in user.stations:
                continue
            for i, p in enumerate(json.loads(fj).get("accused", [])):
                pools.append(("intake", _mention(p, cid, dist, int(reg_at[:4]), i), f"{cid}:{i}", p.get("name"), [prov], [st]))
        con.close()
    sp = synthetic_path()
    syn = _synthetic(str(sp), sp.stat().st_mtime) if sp else ([], {}, {}, {}, {})
    for m in syn[0]:
        pid = syn[1].get(m.fact_id)
        info = syn[2].get(pid, {})
        pools.append(("synthetic", m, pid or m.fact_id, info.get("name") or m.name, None, info.get("stations") or [m.station]))
    out = []
    for i, p in enumerate(persons):
        a = _mention(p, "NEW", p.get("district"), year, i)
        best: dict = {}
        if a.parts.tokens or a.parts.initials:
            for source, b, key, label, cases, stations in pools:
                f = R.features(a, b)
                if f["name"] < 0.6 or R.cannot_link(a, b, f):
                    continue
                s = R.score(f)
                k = (source, key)
                if k not in best or s > best[k]["score"]:
                    n_cases = len(cases) if cases else (syn[2].get(key, {}).get("cases") or 1)
                    best[k] = {"source": source, "candidate_id": key, "name": label, "as_written": b.name, "relation_name": b.relation_name, "village": b.village,
                               "score": s, "strength": "strong" if s >= R.T_AUTO else "likely" if s >= R.T_REVIEW else "weak", "reasons": _reasons(f),
                               "cases": n_cases, "stations": sorted(set(x for x in stations if x))[:6], "prov_no": cases[0] if cases else None}
        cands = sorted(best.values(), key=lambda c: -c["score"])
        out.append({"index": i, "name": p.get("name"), "candidates": [c for c in cands if c["score"] >= 0.75][:3]})
    things = []
    from ..extract import validators as V  # noqa: F401
    for kind, values, table in (("vehicle", vehicles or [], syn[3]), ("phone", phones or [], syn[4])):
        for v in values:
            canon = re.sub(r"[^A-Za-z0-9]", "", v or "").upper()
            things.append({"kind": kind, "value": v, "synthetic_cases": len(table.get(canon, ()))})
    return {"persons": out, "things": things, "thresholds": {"strong": R.T_AUTO, "likely": R.T_REVIEW}, "synthetic_available": bool(sp)}


def _draft(con, user: S.User, draft_id: str):
    r = con.execute("SELECT user_id, decisions_json, assign_json FROM intake_drafts WHERE draft_id=?", (draft_id,)).fetchone()
    if not r or r[0] != user.user_id:
        raise Refused("This draft is not open for you. Upload the file again.")
    return json.loads(r[1] or "[]"), json.loads(r[2]) if r[2] else None


SHOWN_KEYS = ("name", "as_written", "relation_name", "village", "strength", "reasons", "cases", "stations", "prov_no")


def decide(user: S.User, draft_id: str, person_index: int, source: str, candidate_id: str, decision: str, score: float | None = None,
           shown: dict | None = None, shown_total: int | None = None) -> dict:
    """`shown` is the candidate as it was on the officer's screen (name, where from, cases, strength, reasons): it is kept with the
    decision so the case page can show it later without running the match again. It never goes into the audit entry."""
    if decision not in ("same_person", "different_people", "unsure"):
        raise Refused("decision must be same_person, different_people or unsure")
    keep = {k: shown[k] for k in SHOWN_KEYS if isinstance(shown, dict) and k in shown and len(json.dumps(shown[k])) < 400} if shown else None
    con = _con()
    decisions, _ = _draft(con, user, draft_id)
    decisions = [d for d in decisions if not (d["person_index"] == person_index and d["source"] == source and d["candidate_id"] == candidate_id)]
    d = {"person_index": person_index, "source": source, "candidate_id": candidate_id, "decision": decision, "score": score, "by": user.user_id, "by_title": _title(user), "at": _now(),
         "shown": keep, "shown_total": int(shown_total) if isinstance(shown_total, int) else None}
    decisions.append(d)
    con.execute("UPDATE intake_drafts SET decisions_json=? WHERE draft_id=?", (json.dumps(decisions), draft_id))
    seq = _log(con, user, "identity_match", draft_id, decision, {"person_index": person_index, "source": source, "candidate_id": candidate_id, "score": score})
    con.close()
    return {**d, "audit_seq": seq}


# ------------------------------------------------------------------------------------------------ 4. station and officer
def _village(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").split(",")[0]).strip().casefold()


@lru_cache(maxsize=4)
def _place_counts(path: str, mtime: float) -> dict:
    """village (lower case) -> {station code: cases}, from the selected store's own offence places. Read-only."""
    con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    out: dict = defaultdict(Counter)
    for cid, vj in con.execute("SELECT case_id, value_json FROM facts WHERE field='place'"):
        v = json.loads(vj)
        if v.get("role") == "offence_location" and v.get("name"):
            out[_village(v["name"])][S.station_code_from_case_id(cid)] += 1
    con.close()
    return out


def officers(code: str) -> list[dict]:
    return [{"user_id": k, "title": v[2]} for k, v in S.DEMO_USERS.items() if v[0] == "SI" and v[1] == code]


def suggest_station(user: S.User, place: str) -> dict:
    p = Path(S.store_info()["path"])
    counts = _place_counts(str(p), p.stat().st_mtime).get(_village(place), Counter()) if place else Counter()
    jur = S._jur()
    rows = [{"station_code": c, "station": jur[c]["station"], "district": jur[c].get("district"), "cases": n, "in_your_limits": c in user.stations,
             "officers": officers(c)} for c, n in counts.most_common(5) if c in jur]
    top = rows[0] if rows else None
    own = None
    if user.role == "SI" and user.station in jur:
        own = {"station_code": user.station, "station": jur[user.station]["station"], "district": jur[user.station].get("district"), "officers": officers(user.station)}
    return {"place": place, "candidates": rows, "suggested": top, "own": own, "total": sum(counts.values()),
            "transfer": bool(top and not top["in_your_limits"]), "store": S.store_info()["label"]}


def assign(user: S.User, draft_id: str, station_code: str, io_id: str, place: str = "") -> dict:
    jur = S._jur()
    if station_code not in jur:
        raise Refused("Unknown station.")
    io = next((o for o in officers(station_code) if o["user_id"] == io_id), None)
    if not io:
        raise Refused("The investigating officer must be one of that station's officer accounts.")
    con = _con()
    _draft(con, user, draft_id)
    transfer = station_code not in user.stations
    a = {"station_code": station_code, "station": jur[station_code]["station"], "district": jur[station_code].get("district"), "io_id": io_id, "io_title": io["title"],
         "by": user.user_id, "by_title": _title(user), "at": _now(), "transfer": transfer, "transfer_from": user.station if transfer else None, "place": place}
    con.execute("UPDATE intake_drafts SET assign_json=? WHERE draft_id=?", (json.dumps(a), draft_id))
    seq = _log(con, user, "intake_assignment", draft_id, "assigned", {"station": station_code, "io": io_id, "transfer": transfer}, stations={station_code} | set(user.stations if user.role == "SI" else []))
    con.close()
    return {**a, "audit_seq": seq}


# ------------------------------------------------------------------------------------------------ 5. register and life cycle
def _has_text_key(x) -> bool:
    if isinstance(x, dict):
        return "text" in x or any(_has_text_key(v) for v in x.values())
    if isinstance(x, list):
        return any(_has_text_key(v) for v in x)
    return False


def _clean(v, limit: int = 300):
    return v[:limit] if isinstance(v, str) else v if isinstance(v, (int, float)) or v is None else str(v)[:limit]


def build_facts(saved: list[dict], edits: dict) -> tuple[list[dict], dict]:
    """The case's fact list: the server's own saved facts, with the officer's corrections applied (the value as read is kept beside
    it), removed facts left out and added facts appended. Each fact is marked read / corrected / added. Returns (facts, counts)."""
    corrected = edits.get("corrected") or {}
    removed = set(edits.get("removed") or [])
    if not isinstance(corrected, dict) or not all(isinstance(v, dict) for v in corrected.values()):
        raise Refused("corrected must map a fact id to its new values")
    ids = {f["id"] for f in saved}
    if not set(corrected) <= ids or not {x for x in removed if not str(x).startswith("A")} <= ids:
        raise Refused("An edit names a fact the reader did not find.")
    out, n_corr = [], 0
    for f in saved:
        if f["id"] in removed:
            continue
        g = {"id": f["id"], "field": f["field"], "value": dict(f["value"]), "normalized": dict(f.get("normalized") or {}), "confidence": f["confidence"], "status": f["status"],
             "rule": f["rule"], "start": f["start"], "end": f["end"], "read": f.get("read", ""), "source": "read"}
        patch = {k: _clean(v) for k, v in (corrected.get(f["id"]) or {}).items() if k in EDITABLE.get(f["field"], [])}
        changed = {k: v for k, v in patch.items() if str(v if v is not None else "") != str((g["normalized"].get("iso") if k == "iso" else g["value"].get(k)) or "")}
        if changed:
            g["as_read"] = {"value": dict(f["value"]), "normalized": dict(f.get("normalized") or {})}
            for k, v in changed.items():
                if k == "iso":
                    g["normalized"]["iso"] = v
                else:
                    g["value"][k] = v
            if f["field"] == "section":
                g["normalized"] = {}                       # the reader's Act and section no longer describe the corrected text
            g["source"], g["confidence"] = "corrected", None
            n_corr += 1
        out.append(g)
    added = edits.get("added") or []
    n_add = 0
    for i, a in enumerate(added if isinstance(added, list) else [], 1):
        if not isinstance(a, dict) or a.get("field") not in EDITABLE or f"A{i}" in removed:
            continue
        v = a.get("value") if isinstance(a.get("value"), dict) else {}
        keys = EDITABLE[a["field"]] + ["role", "relation_type", "accused_index", "event_type"]
        val = {k: _clean(v.get(k)) for k in keys if k in v and k != "iso"}
        norm = {"iso": _clean((a.get("normalized") or {}).get("iso"))} if a["field"] == "date" else {}
        out.append({"id": f"A{i}", "field": a["field"], "value": val, "normalized": norm, "confidence": None, "status": "added", "rule": "added_by_officer",
                    "start": 0, "end": 0, "read": "", "source": "added"})
        n_add += 1
    return out, {"corrected": n_corr, "removed": len([f for f in saved if f["id"] in removed]), "added": n_add}


def accepted_from(facts: list[dict], language: str | None = None) -> dict:
    """The accepted facts in the short form the list, the top card and the match pool use, derived on the server from the fact list."""
    by = lambda k: [f for f in facts if f["field"] == k]                                    # noqa: E731
    v = lambda f, k: f["value"].get(k)                                                      # noqa: E731
    persons = by("person")
    place = next((f for f in by("place") if v(f, "role") == "offence_location"), None)
    date = next((f for f in by("date") if v(f, "event_type") == "fir"), None) or (by("date")[0] if by("date") else None)
    return {"accused": [{"name": v(f, "name_as_written"), "relation_name": v(f, "relation_name") or None, "relation_type": v(f, "relation_type"),
                         "age": v(f, "age") or None, "village": v(f, "village") or None, "accused_index": v(f, "accused_index"), "alias": v(f, "alias")}
                        for f in persons if v(f, "role") == "accused"],
            "place": (v(place, "name") if place else "") or "", "cr_no": v(by("cr_no")[0], "cr_no") if by("cr_no") else "",
            "date": (date["normalized"].get("iso") if date else "") or "", "station_as_written": v(by("station")[0], "name") if by("station") else "",
            "sections": [{"raw": v(f, "raw"), "act": f["normalized"].get("act"), "section": f["normalized"].get("section")} for f in by("section")],
            "seizures": [{"item": v(f, "item"), "quantity": v(f, "quantity"), "unit": v(f, "unit")} for f in by("seizure")],
            "vehicles": [v(f, "as_written") for f in by("vehicle")], "phones": [v(f, "as_written") for f in by("phone")],
            "others": [{"name": v(f, "name_as_written"), "role": v(f, "role")} for f in persons if v(f, "role") != "accused"], "language": language}


def register(user: S.User, draft_id: str, facts: dict, edits: dict | None = None) -> dict:
    """Write the case to the intake store with a provisional number. The case's facts are built on the SERVER from the fact list it
    saved at extraction plus `edits` = {corrected: {fact id: {key: new value}}, removed: [fact ids], added: [{field, value}],
    shown: {accused index: candidates shown}}. The text read at extraction moves from the draft to the case. A `text` key from the
    browser is refused: the page shows the text the server read, never text sent back."""
    con = _con()
    decisions, a = _draft(con, user, draft_id)
    if not a:
        raise Refused("Assign a station and an investigating officer first.")
    edits = edits or {}
    if not isinstance(facts, dict) or not isinstance(edits, dict) or _has_text_key(facts) or _has_text_key(edits):
        raise Refused("Send the accepted facts only.")
    dd = con.execute("SELECT text, facts_json, kind, ocr, language FROM intake_draft_docs WHERE draft_id=?", (draft_id,)).fetchone()
    counts = {"corrected": int(facts.get("corrected") or 0), "removed": int(facts.get("removed") or 0), "added": int(facts.get("added") or 0)}
    built = None
    if dd:                                                 # the server's own copy decides; what the browser sent as `facts` is not used
        built, counts = build_facts(json.loads(dd[1]), edits)
        facts = {**accepted_from(built, dd[4]), **counts}
    year = dt.date.today().year
    n = con.execute("SELECT COUNT(*) FROM intake_cases WHERE station_code=?", (a["station_code"],)).fetchone()[0] + 1
    prov = f"P-{a['station_code']}-{year}-{n:04d}"
    case_id = f"{a['station_code']}_{year}_P{n:04d}"
    now = _now()
    con.execute("INSERT INTO intake_cases VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (case_id, prov, a["station_code"], a["station"], a["district"], facts.get("place") or a.get("place"), json.dumps(facts, ensure_ascii=False), json.dumps(decisions, ensure_ascii=False),
                 int(a["transfer"]), a["transfer_from"], a["io_id"], a["io_title"], a["by"], a["by_title"], a["at"], user.user_id, _title(user), now))
    if built is not None:
        shown = {str(k): int(v) for k, v in (edits.get("shown") or {}).items() if str(k).isdigit() and isinstance(v, int)} if isinstance(edits.get("shown"), dict) else {}
        con.execute("INSERT INTO intake_case_docs VALUES (?,?,?,?,?,?,?,?)", (case_id, dd[0], json.dumps(built, ensure_ascii=False), counts["removed"], dd[2], dd[3], dd[4], json.dumps(shown)))
    con.execute("INSERT INTO intake_stages VALUES (?,?,?,?,?)", (case_id, "registered", user.user_id, _title(user), now))
    con.execute("INSERT INTO intake_stages VALUES (?,?,?,?,?)", (case_id, "assigned", a["by"], a["by_title"], a["at"]))
    con.execute("DELETE FROM intake_drafts WHERE draft_id=?", (draft_id,))
    con.execute("DELETE FROM intake_draft_docs WHERE draft_id=?", (draft_id,))
    seq = _log(con, user, "intake_case", case_id, "registered", {"prov_no": prov, "station": a["station_code"], "accused": len(facts.get("accused") or []),
               "sections": len(facts.get("sections") or []), "seizures": len(facts.get("seizures") or []), "match_decisions": len(decisions), "transfer": a["transfer"],
               **counts, "text_kept": built is not None},
               case_id=case_id, stations={a["station_code"]})
    con.close()
    return {"case_id": case_id, "prov_no": prov, "audit_seq": seq, "in_your_limits": a["station_code"] in user.stations}


def _row(r) -> dict:
    keys = ["case_id", "prov_no", "station_code", "station", "district", "place", "facts_json", "decisions_json", "transfer", "transfer_from", "io_id", "io_title",
            "assigned_by", "assigned_title", "assigned_at", "registered_by", "registered_title", "registered_at"]
    d = dict(zip(keys, r))
    d["facts"] = json.loads(d.pop("facts_json") or "{}")
    d["decisions"] = json.loads(d.pop("decisions_json") or "[]")
    d["transfer"] = bool(d["transfer"])
    return d


def _stages(con, case_id: str) -> list[dict]:
    done = {r[0]: {"by": r[1], "by_title": r[2], "at": r[3]} for r in con.execute("SELECT stage, done_by, done_title, done_at FROM intake_stages WHERE case_id=?", (case_id,))}
    out, nxt = [], False
    for s in STAGES:
        d = done.get(s)
        out.append({"stage": s, "done": bool(d), **(d or {}), "next": (not d) and not nxt})
        nxt = nxt or not d
    return out


def list_cases(user: S.User) -> dict:
    con = _ro()
    if con is None:
        return {"cases": [], "elsewhere": 0}
    rows, hidden = [], 0
    for r in con.execute("SELECT * FROM intake_cases ORDER BY registered_at DESC"):
        d = _row(r)
        if d["station_code"] not in user.stations:
            hidden += 1
            continue
        st = _stages(con, d["case_id"])
        rows.append({k: d[k] for k in ("case_id", "prov_no", "station_code", "station", "district", "place", "io_title", "registered_at", "transfer")} |
                    {"accused": len(d["facts"].get("accused") or []), "offence": (d["facts"].get("seizures") or [{}])[0].get("item"),
                     "next_stage": next((s["stage"] for s in st if s["next"]), None), "last_stage": [s["stage"] for s in st if s["done"]][-1]})
    con.close()
    return {"cases": rows, "elsewhere": hidden}


def get_case(user: S.User, case_id: str) -> dict:
    con = _ro()
    r = con.execute("SELECT * FROM intake_cases WHERE case_id=?", (case_id,)).fetchone() if con is not None else None
    if not r:
        if con is not None:
            con.close()
        return {"error": "not found"}
    d = _row(r)
    if d["station_code"] not in user.stations:
        con.close()
        return S.restricted(d["district"], user)
    d["stages"] = _stages(con, case_id)
    con.close()
    return d


def mark_stage(user: S.User, case_id: str, stage: str) -> dict:
    c = get_case(user, case_id)
    if c.get("restricted") or c.get("error"):
        return c
    nxt = next((s["stage"] for s in c["stages"] if s["next"]), None)
    if stage != nxt:
        raise Refused("Only the next pending stage can be marked done.")
    con = _con()
    con.execute("INSERT INTO intake_stages VALUES (?,?,?,?,?)", (case_id, stage, user.user_id, _title(user), _now()))
    seq = _log(con, user, "intake_stage", case_id, stage, {"stage": stage, "of": len(STAGES)}, case_id=case_id, stations={c["station_code"]})
    con.close()
    return {**get_case(user, case_id), "audit_seq": seq}


# ------------------------------------------------------------------------------------------------ round d: the case page
def _table(con, name: str) -> bool:
    return bool(con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)).fetchone())


@lru_cache(maxsize=1)
def _statutes():
    from ..legal.index import StatuteIndex                 # the verified index, read only
    return StatuteIndex()


_CITE = re.compile(r"(\d{1,3})\s*-?\s*([A-Za-z])?\s*((?:\(\s*[^()]{1,6}\s*\)\s*)*)")


def cited_entries(act: str | None, raw: str, section: str | None = None) -> list[dict]:
    """The verified-index entries a citation AS WRITTEN can mean. "7-B" or "7B" is the lettered section. "8(B)" can be clause (b)
    of section 8 or the lettered section 8B: every reading that exists in the verified index is returned and the officer decides.
    Nothing is returned for an Act or section that is not in the index; no title is ever supplied from anywhere else."""
    if not act:
        return []
    idx = _statutes()
    text = re.sub(r"\b(?:Sec(?:tion)?s?\.?|u\s?/\s?s)\s*", " ", raw or "", flags=re.I).strip()
    m = _CITE.match(text) or (_CITE.match(section) if section else None)
    if not m:
        return []
    num, letter, parens = m.group(1), m.group(2), re.findall(r"\(\s*([^()]+?)\s*\)", m.group(3) or "")
    readings = []
    if letter:
        readings.append(num + letter.upper())
    else:
        if parens and len(parens[0]) == 1 and parens[0].isalpha():
            if idx.verify(act, f"{num}({parens[0].lower()})")[0]:
                readings.append(f"{num}({parens[0].lower()})")
            readings.append(num + parens[0].upper())
        else:
            readings.append(num + "".join(f"({x})" for x in parens))
    out, seen = [], set()
    for r in readings:
        base = re.match(r"\d+[A-Z]?", r).group(0)
        e = idx.by_act_section.get((act, base))
        if not e or e["id"] in seen or (r != base and not idx.verify(act, r)[0]):
            continue
        seen.add(e["id"])
        out.append({"reading": r, "section": e["section"], "act": e["act"], "title": e.get("title"), "statute_passage": e["text"], "source_url": e["source"]["url"],
                    "fetched": e.get("fetched"), "sha256_text": e.get("sha256_text")})
    return out


def _legal(facts: list[dict]) -> dict:
    rows = []
    for f in facts:
        if f["field"] != "section":
            continue
        raw, norm = f["value"].get("raw") or "", f.get("normalized") or {}
        act, sec = norm.get("act"), norm.get("section")
        if not act:                                        # a corrected or added citation: read it again with the two existing readers
            from ..extract import validators as V
            parsed, ok = V.parse_section(raw)
            if ok:
                act, sec = parsed["act"], parsed["section"]
            else:
                hit = register_sections("Sections: " + raw + "\n", [])
                if hit:
                    act, sec = hit[0]["normalized"]["act"], hit[0]["normalized"]["section"]
        entries = cited_entries(act, raw, sec)
        rows.append({"fact_id": f["fact_id"], "citation": raw, "act": act, "source": f["source"], "entries": entries, "in_index": bool(entries)})
    return {"sections": rows, "cited": len(rows)}


def _qty(q) -> str:
    """20.0 -> "20"; 19.7 -> "19.7"; a corrected value is shown as the officer typed it."""
    if q is None:
        return ""
    return str(int(q)) if isinstance(q, float) and q.is_integer() else str(q)


def _d(iso: str | None, lang: str) -> str:
    from ..summarise.summarise import fmt_iso             # the summariser's own date words; imported, not edited
    try:
        return fmt_iso(iso, lang) if iso else ""
    except Exception:
        return iso or ""


def summary_from_facts(facts: list[dict], lang: str = "en") -> tuple[list[dict], list[dict]]:
    """Sentences with fixed templates, written here from the case's facts. Every sentence lists the fact ids it came from and says
    nothing that is not in one of them. The timeline holds the dates read from the FIR only (no life-cycle steps)."""
    en = lang != "te"
    by = lambda k: [f for f in facts if f["field"] == k]                                    # noqa: E731
    v = lambda f, k: (f["value"].get(k) if f else None)                                     # noqa: E731
    out: list[dict] = []

    def add(text: str, fs: list[dict]) -> None:
        if text and fs:
            out.append({"text": text, "fact_ids": [f["fact_id"] for f in fs]})

    cr, stn, dist = (by("cr_no") or [None])[0], (by("station") or [None])[0], (by("district") or [None])[0]
    fir = next((f for f in by("date") if v(f, "event_type") == "fir"), None)
    secs = by("section")
    bits, used = [], []
    if cr:
        bits.append((f"Cr. No. {v(cr, 'cr_no')}" if en else f"క్రైమ్ నం. {v(cr, 'cr_no')}")); used.append(cr)
    if stn:
        bits.append((f"station as written: {v(stn, 'name')}" if en else f"రాసినట్లు స్టేషన్: {v(stn, 'name')}")); used.append(stn)
    if dist:
        bits.append((f"district as written: {v(dist, 'name')}" if en else f"రాసినట్లు జిల్లా: {v(dist, 'name')}")); used.append(dist)
    if fir and fir["normalized"].get("iso"):
        bits.append((f"dated {_d(fir['normalized']['iso'], 'en')}" if en else f"తేదీ {_d(fir['normalized']['iso'], 'te')}")); used.append(fir)
    add((("The FIR reads: " if en else "FIR లో ఉన్నది: ") + "; ".join(bits) + "."), used)
    if secs:
        cite = lambda f: str(v(f, "raw") or "")                                             # noqa: E731  (as written, not as normalised)
        add((("Sections written in the FIR: " if en else "FIR లో రాసిన సెక్షన్లు: ") + "; ".join(cite(f) for f in secs) + "."), secs)
    place = next((f for f in by("place") if v(f, "role") == "offence_location"), None)
    raid = next((f for f in by("date") if v(f, "event_type") == "raid"), None)
    if place or raid:
        parts, used = [], []
        if place:
            parts.append((f"Place of offence: {v(place, 'name')}" if en else f"నేర స్థలం: {v(place, 'name')}")); used.append(place)
        if raid and raid["normalized"].get("iso"):
            hh = v(raid, "time_hhmm")
            parts.append((f"raid dated {_d(raid['normalized']['iso'], 'en')}" + (f" at {hh} hrs" if hh else "")) if en else (f"దాడి తేదీ {_d(raid['normalized']['iso'], 'te')}" + (f", {hh} గంటలకు" if hh else "")))
            used.append(raid)
        add("; ".join(parts) + ".", used)

    def person(f) -> str:
        rel = v(f, "relation_name")
        rt = v(f, "relation_type") if v(f, "relation_type") not in (None, "unknown") else ("s/o / w/o" if en else "తండ్రి / భర్త")
        bits = [(f"A-{v(f, 'accused_index')} " if v(f, "accused_index") and v(f, "role") == "accused" else "") + str(v(f, "name_as_written") or "")]
        if rel:
            bits.append(f"{rt} {rel}")
        if v(f, "age"):
            bits.append(f"{v(f, 'age')} years" if en else f"{v(f, 'age')} సం.")
        if v(f, "village"):
            bits.append((f"of {v(f, 'village')}" if en else f"నివాసం {v(f, 'village')}"))
        return ", ".join(bits)

    acc = [f for f in by("person") if v(f, "role") == "accused"]
    if acc:
        add((("Accused: " if en else "నిందితులు: ") + "; ".join(person(f) for f in acc) + "."), acc)
    seiz = by("seizure")
    if seiz:
        add((("Seized: " if en else "స్వాధీనం: ") + "; ".join(f"{_qty(v(f, 'quantity'))} {v(f, 'unit') or ''} {v(f, 'item') or ''}".strip() for f in seiz) + "."), seiz)
    veh, ph = by("vehicle"), by("phone")
    if veh:
        add((("Vehicle: " if en else "వాహనం: ") + "; ".join(str(v(f, "as_written")) for f in veh) + "."), veh)
    if ph:
        add((("Phone number noted: " if en else "నమోదైన ఫోన్ నంబర్: ") + "; ".join(str(v(f, "as_written")) for f in ph) + "."), ph)
    comp = [f for f in by("person") if v(f, "role") == "complainant"]
    if comp:
        add((("Complainant: " if en else "ఫిర్యాదుదారు: ") + "; ".join(str(v(f, "name_as_written")) for f in comp) + "."), comp)
    wit = [f for f in by("person") if v(f, "role") in ("witness", "mediator")]
    if wit:
        add((("Mediators / witnesses: " if en else "మధ్యవర్తులు / సాక్షులు: ") + "; ".join(person(f) for f in wit) + "."), wit)
    words = {"fir": ("FIR dated", "FIR తేదీ"), "raid": ("Raid", "దాడి")}
    tl = []
    for f in by("date"):
        iso = f["normalized"].get("iso")
        if not iso or not re.match(r"^\d{4}-\d{2}-\d{2}$", str(iso)):
            continue
        w = words.get(v(f, "event_type"), (str(v(f, "event_type") or "Date"), str(v(f, "event_type") or "తేదీ")))[0 if en else 1]
        hh = v(f, "time_hhmm")
        tl.append({"date": iso, "text": w + ((f", {hh} hrs" if en else f", {hh} గంటలకు") if hh else ""), "fact_ids": [f["fact_id"]]})
    tl.sort(key=lambda x: x["date"])
    return out, tl


def case_page(user: S.User, case_id: str, lang: str = "en") -> dict:
    """Everything the case page draws, in the shapes the register case page reads. Same guards as get_case: the restricted stub
    outside the caller's stations, and nothing else is read before that. Reads only: no audit entry, the store is never created."""
    c = get_case(user, case_id)
    if c.get("restricted") or c.get("error"):
        return c
    con = _ro()
    doc = con.execute("SELECT text, facts_json, removed, kind, ocr, language, shown_json FROM intake_case_docs WHERE case_id=?", (case_id,)).fetchone() if _table(con, "intake_case_docs") else None
    seen_cases = {r[0]: (r[1], r[2]) for r in con.execute("SELECT case_id, prov_no, station_code FROM intake_cases")}
    con.close()
    acc_in = c["facts"]
    if doc:
        raw = json.loads(doc[1])
        facts = [{"fact_id": f"{case_id}:{f['id']}", "doc_id": f"{case_id}/fir", "field": f["field"], "value": f["value"], "normalized": f.get("normalized") or {},
                  "confidence": f["confidence"] if f["source"] == "read" else None, "rule": f["rule"], "source": f["source"], "as_read": f.get("as_read"),
                  "start": f["start"], "end": f["end"]} for f in raw]
        text = doc[0]
        spans = []
        for f in facts:
            s, e = f["start"], f["end"]
            while s < e and text[s].isspace():
                s += 1
            if f["source"] != "added" and e > s:
                spans.append({"fact_id": f["fact_id"], "field": f["field"], "start": s, "end": e})
        document = {"text": text, "spans": spans, "kind": doc[3], "ocr": bool(doc[4]), "language": doc[5]}
        removed, shown_counts = int(doc[2] or 0), json.loads(doc[6] or "{}")
    else:                                                  # registered before the text was kept: the accepted facts only
        facts, n = [], 0

        def put(field, value, normalized=None):
            nonlocal n
            n += 1
            facts.append({"fact_id": f"{case_id}:K{n:03d}", "doc_id": None, "field": field, "value": value, "normalized": normalized or {}, "confidence": None,
                          "rule": None, "source": "accepted", "as_read": None, "start": 0, "end": 0})
        if acc_in.get("cr_no"):
            put("cr_no", {"cr_no": acc_in["cr_no"]})
        if acc_in.get("station_as_written"):
            put("station", {"name": acc_in["station_as_written"]})
        if acc_in.get("date"):
            put("date", {"event_type": "fir"}, {"iso": acc_in["date"]})
        for x in acc_in.get("sections") or []:
            put("section", {"raw": x.get("raw")}, {k: x[k] for k in ("act", "section") if x.get(k)})
        if acc_in.get("place") or c.get("place"):
            put("place", {"name": acc_in.get("place") or c.get("place"), "role": "offence_location"})
        for x in acc_in.get("accused") or []:
            put("person", {"name_as_written": x.get("name"), "role": "accused", "relation_name": x.get("relation_name"), "relation_type": x.get("relation_type"),
                           "age": x.get("age"), "village": x.get("village"), "accused_index": x.get("accused_index")})
        for x in acc_in.get("others") or []:
            put("person", {"name_as_written": x.get("name"), "role": x.get("role")})
        for x in acc_in.get("seizures") or []:
            put("seizure", {"item": x.get("item"), "quantity": x.get("quantity"), "unit": x.get("unit")})
        for x in acc_in.get("vehicles") or []:
            put("vehicle", {"as_written": x})
        for x in acc_in.get("phones") or []:
            put("phone", {"as_written": x})
        document, removed, shown_counts = None, int(acc_in.get("removed") or 0), {}
    sents, tl = summary_from_facts(facts, lang)
    # persons: accused first, each with the decisions recorded at registration, as the officer saw them then
    persons, ai = [], 0
    people = [f for f in facts if f["field"] == "person"]
    for f in sorted(people, key=lambda f: 0 if f["value"].get("role") == "accused" else 1):
        v = f["value"]
        p = {"fact_id": f["fact_id"], "name": v.get("name_as_written"), "role": v.get("role"), "accused_index": v.get("accused_index"), "relation_name": v.get("relation_name"),
             "relation_type": v.get("relation_type"), "age": v.get("age"), "village": v.get("village"), "source": f["source"], "decisions": [], "others_shown": None}
        if v.get("role") == "accused":
            for d in c["decisions"]:
                if d.get("person_index") != ai:
                    continue
                e = {k: d.get(k) for k in ("source", "candidate_id", "decision", "score", "by", "by_title", "at", "shown")}
                if d.get("source") == "intake":
                    cid = str(d.get("candidate_id") or "").split(":")[0]
                    if cid in seen_cases and seen_cases[cid][1] in user.stations:
                        e["link_case_id"], e["link_prov_no"] = cid, seen_cases[cid][0]
                p["decisions"].append(e)
            total = max([d.get("shown_total") or 0 for d in c["decisions"] if d.get("person_index") == ai] + [int(shown_counts.get(str(ai), 0))])
            p["others_shown"] = max(0, total - len(p["decisions"])) if total else None
            ai += 1
        p["roles"] = [p["role"]]
        same = next((q for q in persons if p["role"] != "accused" and q["role"] != "accused" and (q["name"] or "").strip().casefold() == (p["name"] or "").strip().casefold() and p["name"]), None)
        if same:                                           # display only: the stored facts stay two facts
            same["roles"] += [r for r in p["roles"] if r not in same["roles"]]
            same["fact_ids"] = same.get("fact_ids", [same["fact_id"]]) + [p["fact_id"]]
            for k in ("relation_name", "relation_type", "age", "village"):
                same[k] = same[k] or p[k]
            continue
        persons.append(p)
    done = [s for s in c["stages"] if s["done"]]
    card = {"cr_no_written": acc_in.get("cr_no") or None, "fir_date": acc_in.get("date") or None, "place": c.get("place") or acc_in.get("place") or None,
            "accused": len(acc_in.get("accused") or []), "seizures": [f"{_qty(x.get('quantity'))} {x.get('unit') or ''} {x.get('item') or ''}".strip() for x in acc_in.get("seizures") or []],
            "sections": [x.get("raw") or (f"{x.get('section')} — {x.get('act')}") for x in acc_in.get("sections") or []],      # as written in the FIR
            "last_stage": done[-1]["stage"] if done else None, "next_stage": next((s["stage"] for s in c["stages"] if s["next"]), None)}
    return {"case": c, "card": card, "has_text": document is not None, "document": document, "facts": facts, "removed": removed, "summary": sents, "timeline": tl,
            "legal": _legal(facts), "persons": persons, "info": {"facts_total": len(facts)}}

