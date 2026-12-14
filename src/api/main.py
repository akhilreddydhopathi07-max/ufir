"""u-FIR prototype REST API (P9a) — a thin wrapper over the shared service layer (src/service.py).

    uvicorn src.api.main:app --port 8000        → OpenAPI docs at http://localhost:8000/docs

Prototype authentication: every request carries the officer's role and jurisdiction in headers
    X-Role: SI | CI | DS | HQ
    X-Jurisdiction: station code (SI, e.g. MTM) · circle name (CI, e.g. Machilipatnam) · district name (DS, e.g. Krishna) · empty (HQ)
    X-User: officer id (optional, written to the audit log)
Production replaces the headers with the Department's SSO / signed tokens; the scoping itself lives in the service layer, so
every endpoint below is scoped the same way as the dashboard. Out-of-jurisdiction records answer 403 with only
"a linked record exists in <district>; request access from the District office" (or "… in another station in <district> district …" for the user's own district).
"""
from __future__ import annotations

from typing import Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from .. import service as S

STORE = S.select_store()          # data/ufir.db, or the prebuilt demo store on a fresh clone (src/demo_db.py)

app = FastAPI(
    title="u-FIR prototype API",
    version="0.9a",
    description="AI-Enabled Unified FIR — AP Prohibition & Excise. Every response is scoped to the caller's role and jurisdiction; "
                "every officer decision is written to the hash-chained audit log. Prototype auth: X-Role / X-Jurisdiction / X-User headers.",
    openapi_tags=[{"name": t} for t in ("session", "cases", "persons", "networks", "legal", "drafts", "ask", "review", "hotspots", "audit")],
)


def current_user(x_role: str = Header(..., description="SI | CI | DS | HQ"),
                 x_jurisdiction: str | None = Header(None, description="station code (SI) · circle (CI) · district (DS) · empty for HQ"),
                 x_user: str | None = Header(None, description="officer id, recorded in the audit log")) -> S.User:
    try:
        return S.make_user(x_role, x_jurisdiction, x_user)
    except ValueError as e:
        raise HTTPException(status_code=401, detail=str(e))


def _out(r):
    """Map service results to HTTP: not found → 404, out of jurisdiction → 403 with the stub only, bad input → 400."""
    if isinstance(r, dict):
        if r.get("restricted") and set(r) <= {"restricted", "district", "message", "message_te", "decision_blocked"}:
            return JSONResponse(status_code=403, content=r)
        if r.get("error") == "not found":
            raise HTTPException(status_code=404, detail="not found")
        if r.get("error"):
            raise HTTPException(status_code=400, detail=r["error"])
    return r


class FactDecision(BaseModel):
    action: Literal["accept", "edit", "reject"]
    value: dict | str | None = Field(None, description="corrected value (required for edit)")
    reason: str = ""


class CardDecision(BaseModel):
    decision: Literal["same_person", "different_people", "unsure"]
    reason: str = ""


class LegalDecision(BaseModel):
    action: Literal["accept", "edit", "reject"]
    edited_citation: str | None = Field(None, description="'<Act> s.<section>' — must exist in the verified statute index")
    reason: str = ""


class FlagDecision(BaseModel):
    action: Literal["acknowledge", "dismiss", "corrected"]
    reason: str = ""


# ------------------------------------------------------------------------------------------------ session
@app.get("/health", tags=["session"])
def health():
    return {"ok": True, "store": STORE["mode"]}


@app.get("/me", tags=["session"])
def me(user: S.User = Depends(current_user)):
    return {"user_id": user.user_id, "role": user.role, "jurisdiction": user.jurisdiction, "stations": sorted(user.stations), "district": user.district}


# ------------------------------------------------------------------------------------------------ cases, documents, facts
@app.get("/cases", tags=["cases"])
def cases(q: str | None = None, year: int | None = None, district: str | None = None, limit: int = Query(50, le=500), offset: int = 0,
          user: S.User = Depends(current_user)):
    return S.list_cases(user, q, year, district, limit, offset)


@app.get("/search", tags=["cases"], summary="One box: cases and persons by id, Cr. No., station, vehicle, phone, document text or any spelling / script")
def search(q: str, user: S.User = Depends(current_user)):
    return S.search(user, q)


@app.get("/cases/{case_id}", tags=["cases"])
def case_detail(case_id: str, lang: Literal["en", "te"] = "en", user: S.User = Depends(current_user)):
    return _out(S.get_case(user, case_id, lang))


@app.get("/cases/{case_id}/facts", tags=["cases"])
def case_facts(case_id: str, status: str | None = None, user: S.User = Depends(current_user)):
    return _out(S.get_facts(user, case_id, status))


@app.get("/documents/{doc_id:path}", tags=["cases"], summary="Document text with evidence spans (doc_id like AMP_2021_002/01_fir.txt)")
def document(doc_id: str, user: S.User = Depends(current_user)):
    return _out(S.get_document(user, doc_id))


# ------------------------------------------------------------------------------------------------ persons and networks
@app.get("/persons", tags=["persons"], summary="Search persons by any spelling, initials or Telugu script")
def persons(q: str, limit: int = 20, user: S.User = Depends(current_user)):
    return S.search_persons(user, q, limit)


@app.get("/persons-in-scope", tags=["persons"], summary="Persons with at least one record in the caller's jurisdiction")
def persons_in_scope(role: str | None = None, limit: int = 1000, user: S.User = Depends(current_user)):
    return S.list_persons(user, role, limit)


@app.get("/persons/{person_id}", tags=["persons"])
def person(person_id: str, user: S.User = Depends(current_user)):
    return _out(S.get_person(user, person_id))


@app.get("/persons/{person_id}/risk", tags=["persons"], summary="Risk card: rank band in district, score, top factors, guardrail")
def risk(person_id: str, user: S.User = Depends(current_user)):
    r = S.get_risk_card(user, person_id)
    if r is None:
        raise HTTPException(status_code=404, detail="not scored (not accused in any case)")
    return _out(r)


@app.get("/persons/{person_id}/network", tags=["networks"])
def person_network(person_id: str, user: S.User = Depends(current_user)):
    if S.get_person(user, person_id).get("restricted"):
        return _out(S.get_person(user, person_id))
    return S.person_network(user, person_id) or {"network": None}


@app.get("/networks", tags=["networks"])
def networks(min_size: int = 3, user: S.User = Depends(current_user)):
    return S.list_networks(user, min_size)


@app.get("/networks/{network_id}", tags=["networks"], summary="Members, links (corroborated) and leads (single uncorroborated disclosure) — kept separate")
def network(network_id: str, user: S.User = Depends(current_user)):
    return _out(S.get_network(user, network_id))


# ------------------------------------------------------------------------------------------------ legal
@app.get("/cases/{case_id}/legal", tags=["legal"], summary="Verified section suggestions and consistency flags (for officer / prosecutor review)")
def legal(case_id: str, user: S.User = Depends(current_user)):
    return _out(S.get_legal(user, case_id))


@app.post("/legal/suggestions/{suggestion_id:path}/decision", tags=["legal"])
def legal_decision(suggestion_id: str, body: LegalDecision, user: S.User = Depends(current_user)):
    return _out(S.decide_legal_suggestion(user, suggestion_id, body.action, body.reason, body.edited_citation))


@app.post("/legal/flags/{flag_id:path}/decision", tags=["legal"])
def flag_decision(flag_id: str, body: FlagDecision, user: S.User = Depends(current_user)):
    return _out(S.decide_consistency_flag(user, flag_id, body.action, body.reason))


# ------------------------------------------------------------------------------------------------ review queues
@app.get("/review/identity-cards", tags=["review"], summary="'Are these N spellings one person?' cards, side-by-side evidence")
def identity_cards(limit: int = 20, offset: int = 0, include_decided: bool = False, user: S.User = Depends(current_user)):
    return S.identity_review_cards(user, limit, offset, include_decided)


@app.post("/review/identity-cards/{card_id}/decision", tags=["review"])
def identity_card_decision(card_id: str, body: CardDecision, user: S.User = Depends(current_user)):
    return _out(S.decide_identity_card(user, card_id, body.decision, body.reason))


@app.get("/review/facts", tags=["review"], summary="Low-confidence extracted facts with their evidence span")
def review_facts(limit: int = 50, offset: int = 0, include_decided: bool = False, user: S.User = Depends(current_user)):
    return S.low_confidence_facts(user, limit, offset, include_decided)


@app.post("/facts/{fact_id:path}/decision", tags=["review"], summary="Accept / edit / reject an extracted fact (logged with before and after)")
def fact_decision(fact_id: str, body: FactDecision, user: S.User = Depends(current_user)):
    return _out(S.decide_fact(user, fact_id, body.action, body.value, body.reason))


# ------------------------------------------------------------------------------------------------ drafts and questions (P9c)
class DraftAccept(BaseModel):
    kind: Literal["chargesheet", "diary"]
    lang: Literal["en", "te"] = "en"
    text: str = Field(..., description="the officer's version (edited or not)")
    reason: str = ""


class Question(BaseModel):
    question: str
    lang: Literal["en", "te"] = "en"


@app.get("/cases/{case_id}/draft", tags=["drafts"], summary="Charge sheet or next case diary draft from stored facts; every line lists its sources")
def draft(case_id: str, kind: Literal["chargesheet", "diary"] = "chargesheet", lang: Literal["en", "te"] = "en", user: S.User = Depends(current_user)):
    return _out(S.get_draft(user, case_id, kind, lang))


@app.get("/cases/{case_id}/drafts", tags=["drafts"], summary="Officer-accepted draft versions")
def drafts(case_id: str, user: S.User = Depends(current_user)):
    return _out(S.list_drafts(user, case_id))


@app.post("/cases/{case_id}/draft/accept", tags=["drafts"], summary="Save the officer's version; generated and final text go to the audit log")
def draft_accept(case_id: str, body: DraftAccept, user: S.User = Depends(current_user)):
    return _out(S.accept_draft(user, case_id, body.kind, body.lang, body.text, body.reason))


@app.post("/ask", tags=["ask"], summary="Ask u-FIR: seven question types, no language model, role-filtered, logged")
def ask(body: Question, user: S.User = Depends(current_user)):
    from ..chat.assistant import answer
    return answer(user, body.question, body.lang)


# ------------------------------------------------------------------------------------------------ hotspots
@app.get("/hotspots", tags=["hotspots"], summary="DBSCAN hotspots per offence type in the caller's jurisdiction (optional date window)")
def hotspots(offence: Literal["arrack", "wash", "liquor", "ganja", "decoy_sale"] | None = None, start: str | None = None, end: str | None = None,
             user: S.User = Depends(current_user)):
    return S.hotspots(user, offence, start, end)


# ------------------------------------------------------------------------------------------------ audit
@app.get("/audit", tags=["audit"], summary="Audit log rows within the caller's jurisdiction, newest first")
def audit_log(limit: int = Query(100, le=1000), offset: int = 0, object_type: str | None = None, case_id: str | None = None,
              event_type: Literal["ai_output", "officer_action", "query"] | None = None, user: S.User = Depends(current_user)):
    return _out(S.audit_log(user, limit, offset, object_type, case_id, event_type))


@app.get("/audit/verify", tags=["audit"], summary="Recompute every hash in the chain; reports the first broken row if any")
def audit_verify(user: S.User = Depends(current_user)):
    return S.verify_audit(user)


# ================================================================================================ P22: endpoints for the P18 to P22 features
# Thin wrappers over the same scoped functions the screens use. A station, district or case outside the caller's scope answers 403
# with the standard stub; HQ-only views answer 403 for other roles. Anything that creates a document is a POST and writes ONE
# audit entry (counts only), exactly as on the screen. Reads write nothing.
from fastapi.responses import Response  # noqa: E402

DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
HQ_ONLY = {"restricted": True, "district": "HQ", "message": "This view is shown to HQ only.", "message_te": "ఈ విభాగం ప్రధాన కార్యాలయానికి మాత్రమే కనిపిస్తుంది."}
for _t in ("review lists", "patterns", "charging", "rules", "forms", "reports", "exports", "components"):
    app.openapi_tags.append({"name": _t})


def _view(user: S.User, feature: str, fn, station: str | None, district: str | None, *extra, hq_only: bool = False):
    """Run one scoped view: 400 on the synthetic store, 404 when the feature is switched off, 503 when the lists are not built."""
    from ..insights import registry
    from ..insights import views as V
    from ..reports import lists as L
    if not S.is_register():
        raise HTTPException(status_code=400, detail="this endpoint needs the test-data store (UFIR_STORE=demo or testdata)")
    if not registry.enabled(feature):
        raise HTTPException(status_code=404, detail=f"the feature '{feature}' is switched off")
    if not V.status().get("ok"):
        raise HTTPException(status_code=503, detail="the review lists are not built for this store: python -m src.insights.build")
    g = L.guard(user, station, district)
    if g:
        return JSONResponse(status_code=403, content=g)
    if hq_only and user.role != "HQ":
        return JSONResponse(status_code=403, content=HQ_ONLY)
    return _out(fn(user, station, district, *extra))


def _file(r: dict, key: str, mime: str):
    """A generated document as a download; the audit entry number travels in the X-Audit-Seq header."""
    r = _out(r)
    if isinstance(r, JSONResponse):
        return r
    headers = {"Content-Disposition": f'attachment; filename="{r["filename"]}"', "X-Audit-Seq": str(r.get("audit_seq", ""))}
    if r.get("layout"):
        headers["X-Layout"] = str(r["layout"])               # UI v3: "department" (filled in place) or "rebuilt", as the v2 screen says after generating
    if key == "data" and r.get("rows") is not None:
        headers["X-Rows"] = str(r["rows"])                   # UI v3: how many rows an export holds
    if key == "zip" and r.get("forms") is not None:
        headers["X-Forms"] = str(r["forms"])                 # UI v3: how many forms the case file holds
    return Response(content=r[key], media_type=mime, headers=headers)


def _V():
    from ..insights import views as V
    return V


def _W():
    from ..insights import views19 as W
    return W


@app.get("/insights/status", tags=["review lists"], summary="Are the review lists built for the store in use, and which features are switched on")
def insights_status(user: S.User = Depends(current_user)):
    from ..insights import registry
    st = _V().status() if S.is_register() else {"ok": False, "reason": "register_only"}
    return {"ok": st.get("ok", False), "reason": st.get("reason"), "as_of": st.get("as_of"), "features_on": registry.active(), "lists": S.insight_list_names()}


@app.get("/lists", tags=["exports"], summary="Names of the lists that can be read as rows or exported")
def list_names(user: S.User = Depends(current_user)):
    return {"lists": S.insight_list_names()}


@app.get("/lists/{name}", tags=["exports"], summary="One list as plain rows: the same rows and columns the screen shows")
def list_rows(name: str, station: str | None = None, district: str | None = None, lang: Literal["en", "te"] = "en", user: S.User = Depends(current_user)):
    return _out(S.insight_list(user, name, station, district, lang))


@app.post("/exports/{name}", tags=["exports"], summary="A list as masked CSV or Excel (routes under 5 entries are never written; HQ-only stays HQ-only). One audit entry")
def export(name: str, format: Literal["csv", "xlsx"] = "csv", station: str | None = None, district: str | None = None, lang: Literal["en", "te"] = "en",
           user: S.User = Depends(current_user)):
    r = _out(S.export_list(user, name, format, station, district, lang))
    return r if isinstance(r, JSONResponse) else _file(r, "data", r["mime"])


# ---- P18: review lists
@app.get("/review/pending-arrests", tags=["review lists"], summary="Cases with an arrest pending, by age band (as the register row says)")
def pending_arrests(station: str | None = None, district: str | None = None, user: S.User = Depends(current_user)):
    return _view(user, "pending", _V().pending, station, district)


@app.get("/review/no-accused", tags=["review lists"], summary="Cases with no named accused, each with its number of leads for review")
def no_accused(station: str | None = None, district: str | None = None, user: S.User = Depends(current_user)):
    return _view(user, "leads", _V().leads, station, district)


@app.get("/cases/{case_id}/leads", tags=["review lists"], summary="Leads for one case with no named accused (lead for review, not evidence)")
def case_leads(case_id: str, user: S.User = Depends(current_user)):
    if not user.sees(case_id):
        return JSONResponse(status_code=403, content=S.restricted(S._district_of_case(case_id), user))
    return _view(user, "leads", lambda u, s, d: _V().leads_for(u, case_id), None, None)


@app.get("/review/repeat-accused", tags=["review lists"], summary="Pseudonymised accused with 3 or more cases within 365 days (for legal-cell review)")
def repeat_accused(station: str | None = None, district: str | None = None, min_cases: int = Query(3, ge=2, le=10), user: S.User = Depends(current_user)):
    return _view(user, "habitual", _V().habitual, station, district, min_cases)


@app.get("/review/quantity", tags=["review lists"], summary="Bottle count x size against the recorded litres, with the 'litres equal the bottle count' pattern marked")
def quantity(station: str | None = None, district: str | None = None, user: S.User = Depends(current_user)):
    return _view(user, "quantity", _V().quantity, station, district)


@app.get("/review/substance", tags=["review lists"], summary="Description names a substance that the itemised cell does not list")
def substance(station: str | None = None, district: str | None = None, user: S.User = Depends(current_user)):
    return _view(user, "substance", _V().substance, station, district)


@app.get("/review/shared-coordinates", tags=["review lists"], summary="Coordinates shared by several cases, for the station to review")
def shared_coordinates(station: str | None = None, district: str | None = None, heavy_only: bool = False, user: S.User = Depends(current_user)):
    return _view(user, "coords", _V().shared_points, station, district, heavy_only)


@app.get("/review/register-health", tags=["review lists"], summary="Counts of each check per station. Counts only; stations are not ranked")
def register_health(station: str | None = None, district: str | None = None, user: S.User = Depends(current_user)):
    return _view(user, "health", _V().health, station, district)


# ---- P19: patterns
@app.get("/patterns/where-next", tags=["patterns"], summary="Areas for review for the month after the register ends (villages or map cells), with the 2026 test figures")
def where_next(kind: Literal["village", "cell"] = "village", station: str | None = None, district: str | None = None, limit: int = Query(100, le=500),
               user: S.User = Depends(current_user)):
    return _view(user, "forecast", _W().where_next, station, district, kind, limit)


@app.get("/patterns/belts", tags=["patterns"], summary="Manufacturing belts: mandals and villages with repeated wash or jaggery cases")
def belts(station: str | None = None, district: str | None = None, user: S.User = Depends(current_user)):
    return _view(user, "belts", _W().belts, station, district)


@app.get("/patterns/movement", tags=["patterns"], summary="Where the accused live against where the case is, mandal to mandal. Routes under 5 entries are never returned")
def movement(station: str | None = None, district: str | None = None, user: S.User = Depends(current_user)):
    def fn(u, s, d):
        m = _W().movement(u, s, d)
        return {**m, "flows": [f for f in m["flows"] if f["entries"] >= m["min_flow"]]}
    return _view(user, "movement", fn, station, district)


@app.get("/patterns/groups", tags=["patterns"], summary="Co-accused groups of 3 or more (accused in the same case; not evidence of an organisation)")
def co_accused_groups(min_size: int = Query(3, ge=2), user: S.User = Depends(current_user)):
    return _view(user, "groups", lambda u, s, d: _W().groups(u, min_size), None, None)


@app.get("/patterns/words/{kind}", tags=["patterns"], summary="Brand or hazard words found in the masked descriptions")
def words(kind: Literal["brand", "hazard", "source"], station: str | None = None, district: str | None = None, user: S.User = Depends(current_user)):
    return _view(user, kind, lambda u, s, d: _W().word_flags(u, kind, s, d), station, district)


@app.get("/patterns/unit-yield", tags=["patterns"], summary="HQ only: cases and seizures by detecting unit (descriptive, not a performance appraisal)")
def unit_yield(station: str | None = None, district: str | None = None, user: S.User = Depends(current_user)):
    return _view(user, "units", _W().unit_yield, station, district, hq_only=True)


@app.get("/patterns/spikes", tags=["patterns"], summary="Spike alerts per station and offence type: alerts at the end of the register and earlier alert starts")
def spikes(station: str | None = None, district: str | None = None, user: S.User = Depends(current_user)):
    return _view(user, "spikes", _W().spike_alerts, station, district)


@app.get("/patterns/spikes/cases", tags=["patterns"], summary="The cases behind one alert (that station and offence type in the 28 days to the date)")
def spike_cases(station: str, nature: str, end: str, user: S.User = Depends(current_user)):
    return _view(user, "spikes", lambda u, s, d: {"cases": _W().spike_cases(u, station, nature, end)}, station, None)


# ---- P20: charging practice, rules, forms
@app.get("/charging/unusual", tags=["charging"], summary="Cases charged differently from most cases like them, at section level (for legal-cell review, not an error)")
def charging_unusual(station: str | None = None, district: str | None = None, user: S.User = Depends(current_user)):
    return _view(user, "charging", _W().charging_unusual, station, district)


@app.get("/cases/{case_id}/charging", tags=["charging"], summary="What cases like this one were charged as (top 3 with shares), and what this case was charged as")
def case_charging(case_id: str, user: S.User = Depends(current_user)):
    if not user.sees(case_id):
        return JSONResponse(status_code=403, content=S.restricted(S._district_of_case(case_id), user))
    return _view(user, "charging", lambda u, s, d: {**_W().charging_for(u, case_id), "scores": _W().charging_scores()}, None, None)


@app.get("/rules/search", tags=["rules"], summary="The text of a section, rule or order, word for word (nothing is generated). Not register data: no role scope applies")
def rules_search(q: str, k: int = Query(3, ge=1, le=10), user: S.User = Depends(current_user)):
    from ..insights import registry
    if not registry.enabled("rules"):
        raise HTTPException(status_code=404, detail="the feature 'rules' is switched off")
    from ..rules import search as RS
    r = RS.search(q, k)
    return {"mode": r["mode"], "department_index_built": RS.has_department_index(),
            "passages": [{k2: e.get(k2) for k2 in ("doc_title", "kind", "number", "title", "label", "note", "file", "page", "text")} for e in r["passages"]]}


P16_FORMS = ("fir", "chargesheet", "vehicle")


@app.get("/cases/{case_id}/forms", tags=["forms"], summary="The Department forms that can be pre-filled for this case, and for which accused entries")
def case_forms(case_id: str, user: S.User = Depends(current_user)):
    a = _out(S.case_forms(user, case_id))
    if isinstance(a, JSONResponse):
        return a
    b = S.more_forms(user, case_id)
    return {"case_id": case_id, "forms": [{"form": f, "accused": None} for f in a.get("forms", [])] + [{"form": f["form"], "accused": f["accused"]} for f in b.get("forms", [])]}


@app.get("/cases/{case_id}/forms/{form}/preview", tags=["forms"], summary="Every field of the form with its value (or blank) and its source column. Writes nothing")
def form_preview(case_id: str, form: str, accused: int | None = None, user: S.User = Depends(current_user)):
    r = S.form_preview(user, form, case_id=case_id) if form in P16_FORMS else S.more_form_preview(user, form, case_id, accused)
    return _out(r)


@app.post("/cases/{case_id}/forms/{form}", tags=["forms"], summary="Generate the form as .docx. One audit entry: form, case, counts only")
def form_generate(case_id: str, form: str, accused: int | None = None, user: S.User = Depends(current_user)):
    r = S.generate_form(user, form, case_id=case_id) if form in P16_FORMS else S.more_generate_form(user, form, case_id, accused)
    return _file(r, "docx", DOCX)


@app.get("/forms/destruction/preview", tags=["forms"], summary="I.D. liquor destruction proposal for a station and period: fields and counts. Writes nothing")
def destruction_preview(station: str, start: str, end: str, user: S.User = Depends(current_user)):
    return _out(S.form_preview(user, "destruction", station=station, start=start, end=end))


@app.post("/forms/destruction", tags=["forms"], summary="Generate the destruction proposal as .docx. One audit entry")
def destruction_generate(station: str, start: str, end: str, user: S.User = Depends(current_user)):
    return _file(S.generate_form(user, "destruction", station=station, start=start, end=end), "docx", DOCX)


@app.post("/cases/{case_id}/case-file", tags=["forms"], summary="Every form that applies to the case in one zip. ONE audit entry for the batch")
def case_file(case_id: str, user: S.User = Depends(current_user)):
    return _file(S.case_file(user, case_id), "zip", "application/zip")


@app.get("/cases/{case_id}/checklist", tags=["forms"], summary="The documents u-FIR can prepare for a case and how much the register pre-fills. Writes nothing")
def checklist(case_id: str, user: S.User = Depends(current_user)):
    return _out(S.document_checklist(user, case_id))


# ---- P22: scorecard, monthly report, digest, AI components
@app.get("/reports/scorecard", tags=["reports"], summary="Stations the caller may open a scorecard for, in name order")
def scorecard_stations(user: S.User = Depends(current_user)):
    return {"stations": S.scorecard_stations(user)}


@app.get("/reports/scorecard/{station}", tags=["reports"], summary="Station scorecard: counts for one station. No score and no ranking of stations")
def scorecard(station: str, user: S.User = Depends(current_user)):
    return _out(S.station_scorecard(user, station))


@app.get("/reports/monthly", tags=["reports"], summary="The counts the monthly review report prints, for a station or district and a month (YYYY-MM). Writes nothing")
def monthly_preview(month: str, station: str | None = None, district: str | None = None, user: S.User = Depends(current_user)):
    return _out(S.monthly_report_preview(user, month, station, district))


@app.post("/reports/monthly", tags=["reports"], summary="Monthly review report as .docx: u-FIR's own layout, marked 'u-FIR report, not a Department form'. One audit entry")
def monthly_generate(month: str, station: str | None = None, district: str | None = None, lang: Literal["en", "te"] = "en", user: S.User = Depends(current_user)):
    return _file(S.monthly_report(user, month, station, district, lang), "docx", DOCX)


@app.get("/reports/digest", tags=["reports"], summary="What changed in the latest week of the register: spike alerts, where-next entries, repeat-accused cases, pending-arrest marks")
def digest(station: str | None = None, district: str | None = None, user: S.User = Depends(current_user)):
    return _out(S.weekly_digest(user, station, district))


@app.get("/ai-components", tags=["components"], summary="Every analytic component: method, inputs, 2025 and 2026 results, limits, what it never uses, and its status")
def ai_components(user: S.User = Depends(current_user)):
    return S.ai_components()


# ================================================================================================ UI v3 (web/): read-only endpoints and the built app
# Three thin reads for the single-page app in web/, and the committed production build served under /app. Nothing here writes:
# the caller is built from the same three headers and every figure comes from the same service function the dashboards call.
import os
from pathlib import Path  # noqa: E402

from fastapi.responses import FileResponse  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402

app.openapi_tags.append({"name": "ui"})


@app.get("/session/demo-users", tags=["session"], summary="The demo sign-in list (id, title, role, jurisdiction) and the store's kind and label. No passwords exist; writes nothing")
def session_demo_users():
    info = S.store_info()
    return {"store": {"kind": info["kind"], "label": info["label"]},
            "users": [{"user_id": k, "title": v[2], "role": v[0], "jurisdiction": v[1]} for k, v in S.DEMO_USERS.items()]}


@app.get("/overview", tags=["cases"], summary="Totals, cases by station, offence type, month and year within the caller's scope (test-data store). Writes nothing")
def overview(user: S.User = Depends(current_user)):
    return _out(S.overview(user))


@app.get("/register/summary", tags=["cases"], summary="Cases and seizures from the register's structured columns, grouped; a station outside the caller's scope answers 403 with the stub only")
def register_summary(group_by: Literal["station", "offence", "month", "year", "district"] = "station", station: str | None = None, district: str | None = None,
                     nature: str | None = None, start: str | None = None, end: str | None = None, user: S.User = Depends(current_user)):
    r = S.register_summary(user, group_by, station=station, nature=nature, start=start, end=end, district=district)
    if r.get("restricted"):
        return JSONResponse(status_code=403, content={k: v for k, v in r.items() if k != "rows"})
    return _out(r)


@app.get("/case-list", tags=["cases"], summary="Every case in the caller's scope, newest first, as the v2 case list reads it; the register's offence type is added when the review lists are built. Writes nothing")
def case_list(user: S.User = Depends(current_user)):
    r = S.list_cases(user, limit=100000)                     # the same call as the v2 list (src/ui/v2/core.py c_cases)
    nature = {}
    if S.is_register() and _V().status().get("ok"):
        ids = [c["case_id"] for c in r["items"]]
        for i in range(0, len(ids), 500):
            nature.update({x["case_id"]: x["nature"] for x in _V().case_refs(user, ids[i:i + 500])})
    return {"total": r["total"], "items": [{**c, "nature": nature.get(c["case_id"])} for c in r["items"]]}


# ---- UI v3, stage 3: thin reads over existing scoped functions, for the review-list and pattern pages. None of them writes.
def _lists_ready():
    if not S.is_register():
        raise HTTPException(status_code=400, detail="this endpoint needs the test-data store (UFIR_STORE=demo or testdata)")
    if not _V().status().get("ok"):
        raise HTTPException(status_code=503, detail="the review lists are not built for this store: python -m src.insights.build")


@app.get("/stations", tags=["ui"], summary="The stations in the caller's scope, with the mean coordinates of their cases (for the offline drawings). Writes nothing")
def stations_in_scope(user: S.User = Depends(current_user)):
    j = S._jur()                                             # the same rows v2 draws (src/ui/v2/core.py c_stations)
    return {"stations": sorted(({"code": c, "station": j[c]["station"], "district": j[c].get("district"), "lat": j[c].get("lat"), "lon": j[c].get("lon")}
                                for c in user.stations if c in j), key=lambda x: x["station"])}


@app.get("/hotspots/ranked", tags=["hotspots"], summary="Ranked hotspots lying wholly inside the caller's stations, as the v2 hotspot screen reads them. Writes nothing")
def hotspots_ranked(offence: str | None = None, user: S.User = Depends(current_user)):
    return S.ranked_hotspots(user, offence=offence)


@app.get("/case-refs", tags=["review lists"], summary="Cr. No., date, station and offence type for up to 200 case IDs; cases outside the caller's scope are left out. Writes nothing")
def case_refs(ids: str = Query(..., description="comma-separated case IDs, at most 200"), user: S.User = Depends(current_user)):
    lst = [x for x in ids.split(",") if x.strip()]
    if len(lst) > 200:
        raise HTTPException(status_code=422, detail="at most 200 case IDs per request")
    _lists_ready()
    return {"cases": _V().case_refs(user, lst)}


@app.get("/cases/{case_id}/description", tags=["review lists"], summary="A case's description as stored when the lists were built (masked). Writes nothing")
def case_description(case_id: str, user: S.User = Depends(current_user)):
    if not user.sees(case_id):
        return JSONResponse(status_code=403, content=S.restricted(S._district_of_case(case_id), user))
    _lists_ready()
    return {"case_id": case_id, "text": _V().description(user, case_id)}


@app.get("/review/notes", tags=["review lists"], summary="The committed test figures the review screens quote (leads 2026 test, substance hand check). Counts only; writes nothing")
def review_notes(user: S.User = Depends(current_user)):
    _lists_ready()
    return {"leads": _V().leads_scores(), "substance_check": _V().substance_check()}


@app.get("/export-lists", tags=["exports"], summary="The lists the caller may export, with their screen titles (HQ-only lists only for HQ). Writes nothing")
def export_lists(user: S.User = Depends(current_user)):
    from ..insights import registry
    from ..reports import lists as L
    return {"enabled": registry.enabled("exports"),
            "lists": [{"name": n, "label_key": L.LISTS[n][1], "hq_only": L.LISTS[n][2]} for n in L.names() if user.role == "HQ" or not L.LISTS[n][2]]}


@app.get("/ask/examples", tags=["ask"], summary="The suggestion questions v2 shows for the store in use, by question type. Writes nothing")
def ask_examples(user: S.User = Depends(current_user)):
    from ..chat import assistant as A
    return {"examples": A.examples()}



# ------------------------------------------------------------------------------------------------ New FIR intake (switch: new_fir)
# One guided flow from an uploaded FIR to a registered case and its life cycle. Cases go to their OWN store (data/intake/ufir_intake.db)
# with its own chained audit log; the selected store is only read. Viewing writes nothing; each action writes one entry there.
def _intake():
    from ..insights import registry
    if not registry.enabled("new_fir"):
        raise HTTPException(status_code=404, detail="not found")
    from ..intake import service as I
    return I


def _intake_do(fn, *a, **k):
    I = _intake()
    try:
        return _out(fn(I)(*a, **k))
    except I.Refused as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/intake/status", tags=["intake"], summary="Whether an OCR engine was found, the accepted file types and the life-cycle stages. Writes nothing")
def intake_status(user: S.User = Depends(current_user)):
    I = _intake()
    return {"ocr": I.ocr_available(), "text_types": list(I.TEXT_TYPES), "image_types": list(I.IMAGE_TYPES) if I.ocr_available() else [], "stages": I.STAGES,
            "synthetic_available": bool(I.synthetic_path())}


@app.post("/intake/extract", tags=["intake"], summary="Read the uploaded file (raw request body; file name in X-File-Name) and run the extractor live. The original file is not kept. The text read from it is saved in the New FIR store on this laptop so the case page can show it, and is wiped by reset. One audit entry in the intake store: type, size, fact counts")
async def intake_extract(request: Request, x_file_name: str = Header(...), user: S.User = Depends(current_user)):
    from urllib.parse import unquote
    data = await request.body()
    return _intake_do(lambda I: I.extract, user, unquote(x_file_name), data)


@app.post("/intake/match", tags=["intake"], summary="Candidates for each accused among cases registered through u-FIR and the synthetic case set (the resolver's own scoring). Writes nothing")
def intake_match(body: dict, user: S.User = Depends(current_user)):
    return _intake_do(lambda I: I.match, user, body.get("persons") or [], body.get("vehicles"), body.get("phones"))


@app.post("/intake/decision", tags=["intake"], summary="The officer's decision on one candidate: same_person, different_people or unsure. One audit entry")
def intake_decision(body: dict, user: S.User = Depends(current_user)):
    return _intake_do(lambda I: I.decide, user, body.get("draft_id"), body.get("person_index"), body.get("source"), body.get("candidate_id"), body.get("decision"), body.get("score"),
                      body.get("shown"), body.get("shown_total"))


@app.get("/intake/station", tags=["intake"], summary="The station suggested for a place of offence, from the selected store's own village-to-station counts. Writes nothing")
def intake_station(place: str = "", user: S.User = Depends(current_user)):
    return _intake_do(lambda I: I.suggest_station, user, place)


@app.post("/intake/assign", tags=["intake"], summary="Assign the station and an investigating officer from that station's officer accounts. One audit entry")
def intake_assign(body: dict, user: S.User = Depends(current_user)):
    return _intake_do(lambda I: I.assign, user, body.get("draft_id"), body.get("station_code"), body.get("io_id"), body.get("place") or "")


@app.post("/intake/register", tags=["intake"], summary="Register the case in the intake store with a provisional number. One audit entry")
def intake_register(body: dict, user: S.User = Depends(current_user)):
    if "text" in body:
        raise HTTPException(status_code=400, detail="Send the accepted facts only.")
    return _intake_do(lambda I: I.register, user, body.get("draft_id"), body.get("facts") or {}, body.get("edits") or {})


@app.get("/intake/cases", tags=["intake"], summary="Cases registered through u-FIR, within the caller's stations. Writes nothing")
def intake_cases(user: S.User = Depends(current_user)):
    return _intake_do(lambda I: I.list_cases, user)


@app.get("/intake/cases/{case_id}", tags=["intake"], summary="One case registered through u-FIR with its life cycle (403 stub outside the caller's stations). Writes nothing")
def intake_case(case_id: str, user: S.User = Depends(current_user)):
    return _intake_do(lambda I: I.get_case, user, case_id)


@app.get("/intake/cases/{case_id}/page", tags=["intake"], summary="Everything the case page of a case registered through u-FIR draws: top card, saved text with spans, fact list, summary, sections cited with their verified-index entries, persons with the match decisions, life cycle (403 stub outside the caller's stations). Writes nothing")
def intake_case_page(case_id: str, lang: str = "en", user: S.User = Depends(current_user)):
    return _intake_do(lambda I: I.case_page, user, case_id, "te" if lang == "te" else "en")


@app.post("/intake/cases/{case_id}/stage", tags=["intake"], summary="Mark the next pending life-cycle stage done. One audit entry")
def intake_stage(case_id: str, body: dict, user: S.User = Depends(current_user)):
    return _intake_do(lambda I: I.mark_stage, user, case_id, body.get("stage"))


# ------------------------------------------------------------------------------------------------ jury round: custom forms, report builder
# New routes only; every existing route above is unchanged. Reads write nothing; each save, upload or generated document writes
# ONE entry to the existing audit log (names and counts only). Templates live in data/custom_forms/ (src/custom/forms.py).
def _CF():
    from ..custom import forms as CF
    return CF


def _CR():
    from ..custom import report as CR
    return CR


@app.get("/forms/custom", tags=["forms"], summary="Custom forms the caller's stations may use (made by a station or HQ). Writes nothing")
def custom_forms(user: S.User = Depends(current_user)):
    return _CF().list_templates(user)


@app.get("/forms/custom/catalog", tags=["forms"], summary="The FIR fields a custom form field may take its value from (key, label). Writes nothing")
def custom_forms_catalog(user: S.User = Depends(current_user)):
    return _CF().catalog(user)


@app.post("/forms/custom", tags=["forms"], summary="Create a custom form: name, stations (none = all), fields (label + FIR source or 'text'). One audit entry")
def custom_form_create(body: dict, user: S.User = Depends(current_user)):
    return _out(_CF().save(user, body))


@app.post("/forms/custom/upload", tags=["forms"], summary="Upload a station's Word form (.docx, raw body; name in X-File-Name) with {{placeholders}} as a new custom form. One audit entry")
async def custom_form_upload(request: Request, x_file_name: str = Header(""), x_stations: str = Header(""), user: S.User = Depends(current_user)):
    from urllib.parse import unquote
    data = await request.body()
    return _out(_CF().upload(user, data, unquote(x_file_name), [s for s in x_stations.split(",") if s.strip()]))


@app.put("/forms/custom/{tpl_id}", tags=["forms"], summary="Change a custom form (the station that made it, or HQ). One audit entry")
def custom_form_update(tpl_id: str, body: dict, user: S.User = Depends(current_user)):
    return _out(_CF().save(user, body, tpl_id))


@app.delete("/forms/custom/{tpl_id}", tags=["forms"], summary="Remove a custom form from the list (kept on disk and in the log). One audit entry")
def custom_form_archive(tpl_id: str, user: S.User = Depends(current_user)):
    return _out(_CF().archive(user, tpl_id))


@app.get("/forms/custom/{tpl_id}/preview", tags=["forms"], summary="Every field of a custom form for one case, with its value and source. Writes nothing")
def custom_form_preview(tpl_id: str, case_id: str, user: S.User = Depends(current_user)):
    return _out(_CF().preview(user, tpl_id, case_id))


@app.post("/forms/custom/{tpl_id}/generate", tags=["forms"], summary="The custom form for one case as .docx (the officer's edits in the body). One audit entry: counts only")
def custom_form_generate(tpl_id: str, case_id: str, body: dict | None = None, user: S.User = Depends(current_user)):
    return _file(_CF().generate(user, tpl_id, case_id, (body or {}).get("values")), "docx", DOCX)


@app.get("/reports/builder", tags=["reports"], summary="Report builder: every section's count and table for the caller's scope (optionally a station or district). Writes nothing")
def report_builder_data(station: str | None = None, district: str | None = None, user: S.User = Depends(current_user)):
    return _out(_CR().data(user, station, district))


@app.post("/reports/builder", tags=["reports"], summary="Generate the built report as .docx: chosen sections in order, renamed, with notes and officer-written sections, in a layout. One audit entry")
def report_builder_generate(body: dict, user: S.User = Depends(current_user)):
    return _file(_CR().generate(user, body), "docx", DOCX)

# The landing page (landing/dist, built from landing/src): GET / and the files under /assets that the page asks for.
# No sign-in, no store read, no audit entry. Only index.html and assets/ are served: components.html and
# telugu-strings.csv in the same folder are not. UFIR_LANDING_DIST points at another build (used to check a build
# before it replaces landing/dist). Without landing/dist/index.html none of this is added.
LANDING_DIST = Path(os.environ.get("UFIR_LANDING_DIST") or Path(__file__).resolve().parents[2] / "landing" / "dist").resolve()
if (LANDING_DIST / "index.html").is_file():
    @app.get("/", include_in_schema=False)
    def landing_page():
        return FileResponse(LANDING_DIST / "index.html", media_type="text/html", headers={"Cache-Control": "no-cache"})

    # content types are fixed here, not left to the machine's own table (which does not know .webp everywhere)
    LANDING_TYPES = {".css": "text/css; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".woff2": "font/woff2",
                     ".webp": "image/webp", ".svg": "image/svg+xml"}

    @app.get("/assets/{path:path}", include_in_schema=False)
    def landing_asset(path: str):
        f = (LANDING_DIST / "assets" / path).resolve()
        if f.suffix not in LANDING_TYPES or not f.is_file() or (LANDING_DIST / "assets") not in f.parents:
            raise HTTPException(status_code=404, detail="Not Found")
        return FileResponse(f, media_type=LANDING_TYPES[f.suffix])

WEB_DIST = Path(__file__).resolve().parents[2] / "web" / "dist"
if (WEB_DIST / "index.html").exists():
    app.mount("/app/assets", StaticFiles(directory=WEB_DIST / "assets"), name="ui-v3-assets")

    @app.get("/app", include_in_schema=False)
    @app.get("/app/{path:path}", include_in_schema=False)
    def ui_v3(path: str = ""):
        """The single-page app: a real file in the build if one is asked for, otherwise index.html (so deep links load)."""
        f = (WEB_DIST / path).resolve()
        if path and f.is_file() and WEB_DIST in f.parents:
            return FileResponse(f)
        return FileResponse(WEB_DIST / "index.html", headers={"Cache-Control": "no-cache"})
