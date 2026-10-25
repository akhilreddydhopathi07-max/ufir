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

from fastapi import Depends, FastAPI, Header, HTTPException, Query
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
              event_type: Literal["ai_output", "officer_action"] | None = None, user: S.User = Depends(current_user)):
    return _out(S.audit_log(user, limit, offset, object_type, case_id, event_type))


@app.get("/audit/verify", tags=["audit"], summary="Recompute every hash in the chain; reports the first broken row if any")
def audit_verify(user: S.User = Depends(current_user)):
    return S.verify_audit(user)
