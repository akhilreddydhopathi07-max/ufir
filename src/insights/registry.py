"""One switch per feature. Turn a feature off here (or with UFIR_FEATURES_OFF="leads,quantity"; UFIR_FEATURES_ON="source" turns on one that is off) and its screen section,
its build step and its count on the register-health page disappear; nothing else changes."""
from __future__ import annotations

import os

FEATURES = {
    # key:        (on, phase, what it is)
    "pending":   (True, "P18", "Pending-arrest list, by age band"),
    "leads":     (True, "P18", "Leads for cases with no named accused (lead for review, not evidence)"),
    "habitual":  (True, "P18", "Accused in 3 or more cases within 12 months"),
    "quantity":  (True, "P18", "Bottle count x size against recorded litres"),
    "substance": (True, "P18", "Description names more substances than the itemised cell"),
    "coords":    (True, "P18", "Shared coordinates for the station to review"),
    "health":    (True, "P18", "Register health page per station"),
    "forecast":  (True, "P19", "Where next: areas ranked for the coming month, villages beside map cells; emerging areas"),
    "movement":  (True, "P19", "Where the accused live and where the cases are (mandal to mandal)"),
    "belts":     (True, "P19", "Manufacturing belts: villages and mandals with repeated wash or jaggery cases"),
    "groups":    (True, "P19", "Co-accused groups: a table and one drawing"),
    "brand":     (True, "P19", "Brand words in the description"),
    "source":    (False, "P19", "Source words (NDPL, another State). OFF and staying off (P19b): 4 of 17 hand-checked flags were misread, above the 20% bar, "
                         "and the register's offence type already marks non-duty-paid liquor"),
    "hazard":    (True, "P19", "Hazard words in the description (urea, ammonia ...)"),
    "units":     (True, "P19", "Yield by detecting unit (HQ only; descriptive, not a performance appraisal)"),
    "spikes":    (True, "P19", "Spike alerts per station and offence type"),
    "charging":  (True, "P20", "Charging practice: what cases like this were charged as (for legal-cell review)"),
    "rules":     (True, "P20", "Rules assistant: the text of a section, rule or order, word for word"),
    "form_notice35":     (True, "P20", "Form: notice for appearance, s.35(3) BNSS"),
    "form_grounds47":    (True, "P20", "Form: information of grounds of arrest, s.47(1) BNSS"),
    "form_intimation48": (True, "P20", "Form: intimation of arrest, s.48(1) BNSS"),
    "form_remand":       (True, "P20", "Form: remand report"),
    "form_advice":       (True, "P20", "Form: letter of advice (forwarding material object to an expert)"),
    "form_casediary":    (True, "P20", "Form: case diary, part I"),
    "case_file": (True, "P20", "Case file: every form for a case in one zip (one audit entry)"),
    "checklist": (True, "P20", "Document checklist for a case"),
    "scorecard":      (True, "P22", "Station scorecard: counts for one station, no ranking of stations"),
    "monthly_report": (True, "P22", "Monthly review report (.docx, u-FIR's own layout, not a Department form; one audit entry)"),
    "digest":         (True, "P22", "Weekly digest: what changed in the latest week of the register"),
    "ask_insights":   (True, "P22", "Ask u-FIR question types for the P18 to P20 features (English, Telugu, Telugu in English letters)"),
    "exports":        (True, "P22", "Masked CSV and Excel for every list (one audit entry per export)"),
    "incremental_import": (True, "P22", "Incremental import of a newer register file (never a demo store)"),
    "ai_components":  (True, "P22", "AI components page: method, inputs, results, limits and what each component never uses"),
    "next_drawing":   (True, "P22", "Drawing of the where-next villages beside the table"),
    "new_fir":        (False, "UI v3", "New FIR intake flow in UI v3 (upload, facts, already known?, station and officer, register and life cycle). OFF by default; "
                               "UFIR_FEATURES_ON=new_fir turns it on. Its cases go to their own store, data/intake/ufir_intake.db"),
}


def enabled(key: str) -> bool:
    off = {k.strip() for k in os.environ.get("UFIR_FEATURES_OFF", "").split(",") if k.strip()}
    on = {k.strip() for k in os.environ.get("UFIR_FEATURES_ON", "").split(",") if k.strip()}      # turns on a feature that is off by default
    return key in FEATURES and (FEATURES[key][0] or key in on) and key not in off


def active() -> list[str]:
    return [k for k in FEATURES if enabled(k)]
