"""One switch per feature. Turn a feature off here (or with UFIR_FEATURES_OFF="leads,quantity") and its screen section,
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
}


def enabled(key: str) -> bool:
    off = {k.strip() for k in os.environ.get("UFIR_FEATURES_OFF", "").split(",") if k.strip()}
    return key in FEATURES and FEATURES[key][0] and key not in off


def active() -> list[str]:
    return [k for k in FEATURES if enabled(k)]
