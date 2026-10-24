"""Fixed extraction schema (pydantic). Every fact carries an evidence span and a confidence.

The same schema is the target for the LLM provider path (JSON mode) and for the rules path, so the two are
interchangeable and can be scored with the same evaluator.
"""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field

Role = Literal["accused", "witness", "mediator", "complainant", "officer", "disclosed_associate", "unknown"]
RelationType = Literal["s/o", "w/o", "d/o", "father", "husband", "unknown"]
EventType = Literal["fir", "raid", "seizure", "arrest", "case_diary", "chargesheet", "statement", "remand", "other"]
Status = Literal["auto_accepted", "needs_review", "rejected"]


class EvidenceSpan(BaseModel):
    doc_id: str
    start: int
    end: int
    text: str


class Fact(BaseModel):
    """Common envelope. `value` is the raw extraction, `normalized` the validator output."""
    fact_id: Optional[str] = None
    case_id: str
    field: str                      # person | place | vehicle | phone | seizure | section | date | event
    value: dict
    normalized: dict = Field(default_factory=dict)
    confidence: float = Field(ge=0.0, le=1.0)
    status: Status = "needs_review"
    rule: str = ""                  # which pattern produced it (for the audit log)
    evidence: EvidenceSpan
    validator_ok: Optional[bool] = None


class PersonMention(BaseModel):
    name_as_written: str
    role: Role = "unknown"
    alias: Optional[str] = None
    relation_name: Optional[str] = None
    relation_type: RelationType = "unknown"
    age: Optional[int] = None
    village: Optional[str] = None
    accused_index: Optional[int] = None     # A1, A2 ...


class PlaceMention(BaseModel):
    name: str
    role: Literal["offence_location", "residence", "other"] = "other"


class VehicleMention(BaseModel):
    as_written: str
    canonical: Optional[str] = None
    vehicle_type: Optional[str] = None


class PhoneMention(BaseModel):
    as_written: str
    canonical: Optional[str] = None


class SeizureMention(BaseModel):
    item: str
    quantity_as_written: str
    quantity: Optional[float] = None
    unit: Optional[str] = None             # L | kg | bottles | INR
    litres: Optional[float] = None         # for bottles with known ml
    ml_per_bottle: Optional[int] = None
    destroyed_on_spot: bool = False


class SectionMention(BaseModel):
    raw: str
    act: Optional[str] = None
    section: Optional[str] = None
    kind: Literal["offence", "procedural", "unknown"] = "unknown"


class DateMention(BaseModel):
    raw: str
    iso: Optional[str] = None
    event_type: EventType = "other"
    time_hhmm: Optional[str] = None


class CaseExtraction(BaseModel):
    case_id: str
    station: Optional[str] = None
    district: Optional[str] = None
    cr_no: Optional[str] = None
    facts: list[Fact] = Field(default_factory=list)

    def by_field(self, field: str) -> list[Fact]:
        return [f for f in self.facts if f.field == field]
