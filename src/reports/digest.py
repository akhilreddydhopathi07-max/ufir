"""P22 item 3: the weekly "what changed" digest for the latest week in the register. Descriptive only: nothing here is a forecast.
Design: reports/testdata/designs/p22_reports_questions_platform.md. Viewing writes nothing."""
from __future__ import annotations

import datetime as dt

from .. import service as S
from ..insights import forecast as F
from ..insights import habitual as H
from ..insights import registry
from ..insights import views as V
from ..insights import views19 as W
from ..insights.params import FORECAST_VILLAGE_H
from . import lists as L

MARKS = (90, 180, 365)
TOP = 20
DAYS = 7


def crossed(age_days: int, days: int = DAYS) -> int | None:
    """The mark (90, 180 or 365 days) the case passed during the last `days` days, if any."""
    for m in reversed(MARKS):
        if age_days >= m > age_days - days:
            return m
    return None


def entered(cases, week_start: dt.date, as_of: dt.date, method: str, top: int = TOP) -> list[dict]:
    """Villages in the first `top` as of `as_of` that were not in the first `top` as of the first day of the week."""
    now = F.build(cases, "village", method, FORECAST_VILLAGE_H, 1.0, as_of)[:top] if cases else []
    before_cases = [c for c in cases if c.date < week_start]
    before = {r["area"] for r in (F.build(before_cases, "village", method, FORECAST_VILLAGE_H, 1.0, week_start)[:top] if before_cases else [])}
    return [r for r in now if r["area"] not in before]


def repeat_news(rows: list[dict], week_start: dt.date) -> tuple[list[dict], int]:
    """(new cases in the week for people already on the 3-in-365 list before the week, number of people who joined the list in the week)."""
    ws = week_start.isoformat()
    before = {p["person_id"] for p in H.people([r for r in rows if r["date"] < ws])}
    now = {p["person_id"] for p in H.people(rows)}
    new = [r for r in rows if r["date"] >= ws and r["person_id"] in before]
    return sorted(new, key=lambda r: (r["date"], r["case_id"])), len(now - before)


def digest(user, station: str | None = None, district: str | None = None) -> dict:
    if not S.is_register() or not registry.enabled("digest"):
        return {"error": "the weekly digest needs the test-data store"}
    g = L.guard(user, station, district)
    if g:
        return g
    if not V.status().get("ok"):
        return {"error": "the review lists are not built for this store (python -m src.insights.build)"}
    as_of = W._as_of()                                        # the day after the register's last date
    last, week_start = as_of - dt.timedelta(days=1), as_of - dt.timedelta(days=DAYS)
    out = {"week": {"from": week_start.isoformat(), "to": last.isoformat()}, "scope": (S._jur()[station]["station"] if station else None) or district or user.jurisdiction,
           "spikes": None, "entered": None, "repeat": None, "pending": None}
    if registry.enabled("spikes"):
        out["spikes"] = [r for r in W.spike_alerts(user, station, district)["starts"] if week_start.isoformat() <= r["date"] <= last.isoformat()]
    if registry.enabled("forecast"):
        method = W.forecast_scores().get("village", {}).get("shown", "decay")
        rows = entered(W._cases(user, station, district), week_start, as_of, method)
        out["entered"] = [{"rank": r["rank"], "village": r["label"].title(), "n_90": r["n_90"], "n_cases": r["n_cases"], "last": r["last"]} for r in rows]
    if registry.enabled("habitual"):
        cond, args = V._scope(user, station, district)
        con = V._con()
        pc = [{"person_id": r[0], "case_id": r[1], "date": r[2], "nature": r[3], "station_code": r[4]}
              for r in con.execute(f"SELECT pc.person_id, pc.case_id, pc.date, pc.nature, pc.station_code FROM person_cases pc JOIN case_ref r USING (case_id) WHERE {cond}", args)]
        con.close()
        new, joined = repeat_news(pc, week_start)
        refs = {r["case_id"]: r for r in V.case_refs(user, [r["case_id"] for r in new])}
        out["repeat"] = {"rows": [refs[r["case_id"]] | {"person_id": r["person_id"], "name": S._display_name(user, r["person_id"])} for r in new if r["case_id"] in refs],
                         "joined": joined, "label": V.LABEL}
    if registry.enabled("pending"):
        rows = [r | {"mark": crossed(r["age_days"])} for r in V.pending(user, station, district)["rows"]]
        rows = [r for r in rows if r["mark"]]
        out["pending"] = {"rows": rows, "by_mark": {m: sum(1 for r in rows if r["mark"] == m) for m in MARKS}}
    out["counts"] = {"spikes": len(out["spikes"] or []), "entered": len(out["entered"] or []), "repeat_cases": len((out["repeat"] or {}).get("rows", [])),
                     "repeat_joined": (out["repeat"] or {}).get("joined", 0), "pending_crossed": len((out["pending"] or {}).get("rows", []))}
    return out
