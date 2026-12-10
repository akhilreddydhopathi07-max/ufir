"""P22 item 1: station scorecard. One station, counts only. No score, no grade and no ranking of stations.
Design: reports/testdata/designs/p22_reports_questions_platform.md. Viewing writes nothing."""
from __future__ import annotations

from collections import defaultdict

from .. import service as S
from ..insights import registry
from ..insights import views as V
from ..insights import views19 as W
from . import lists as L

NOTE = "Counts for review. Stations differ in size and offence mix; this page does not compare them."


def stations(user) -> list[dict]:
    """The stations the user may open a scorecard for, in name order (never ordered by a measure)."""
    jur = S._jur()
    return sorted(({"code": c, "station": jur[c]["station"], "district": jur[c].get("district")} for c in user.stations if c in jur), key=lambda s: s["station"])


def scorecard(user, station: str) -> dict:
    if not S.is_register() or not registry.enabled("scorecard"):
        return {"error": "the station scorecard needs the test-data store"}
    jur = S._jur()
    if station not in jur:
        return {"error": "not found"}
    g = L.guard(user, station)
    if g:
        return g
    if not V.status().get("ok"):
        return {"error": "the review lists are not built for this store (python -m src.insights.build)"}
    h = (V.health(user, station)["rows"] or [{}])[0]
    summ = lambda by: S.register_summary(user, by, station=station)                       # noqa: E731
    tot, months = summ("year")["total"], summ("month")["rows"]
    qty = V.quantity(user, station)["rows"] if registry.enabled("quantity") else []
    con = S._con()                                            # the register's own section-level pattern (P13): what the officer charged
    by = defaultdict(list)
    for nature, charged, n in con.execute("SELECT nature, charge_base, count(*) FROM register_cases WHERE station_code = ? AND charge_base != '' "
                                          "GROUP BY 1, 2 ORDER BY 1, 3 DESC, 2", (station,)):
        by[nature].append({"pattern": charged, "cases": n})
    con.close()
    charging = [{"offence_type": k, "cases": sum(x["cases"] for x in v), "patterns": v[:3]} for k, v in sorted(by.items(), key=lambda kv: kv[0])]
    out = {"station_code": station, "station": jur[station]["station"], "district": jur[station].get("district"), "as_of": V.status().get("as_of"), "note": NOTE,
           "cases": {"total": tot["cases"], "by_year": [{"year": r["key"], "cases": r["cases"]} for r in summ("year")["rows"]],
                     "by_offence": [{"offence_type": r["key"], "cases": r["cases"], "litres": r["litres"], "kgs": r["kgs"]} for r in summ("offence")["rows"]],
                     "latest_month": months[-1] if months else None, "month_before": months[-2] if len(months) > 1 else None},
           "seizures": {k: tot[k] for k in ("litres", "kgs", "vehicles")}, "arrests": {k: tot[k] for k in ("arrested", "to_be_arrested")},
           "pending": {"named": h.get("pending_named", 0), "placeholder_only": h.get("pending_placeholder", 0), "over_365": h.get("pending_over_365", 0),
                       "bands": V.pending(user, station)["bands"] if registry.enabled("pending") else {}},
           "no_accused": {"cases": h.get("no_accused", 0), "with_lead": h.get("no_accused_with_lead", 0)},
           "checks": {"quantity": len(qty), "litres_equal_bottle_count": sum(1 for r in qty if r["count_as_litres"]), "substance": h.get("substance", 0),
                      "shared_other_village": h.get("shared_other_village", 0), "heavy_points": h.get("heavy_points", 0), "quantity_shown": registry.enabled("quantity")},
           "charging": {"by_offence": charging, "charged_differently": len(W.charging_unusual(user, station)["rows"]) if registry.enabled("charging") else None},
           "belts": None, "where_next": None}
    if registry.enabled("belts"):
        b = W.belts(user, station)
        out["belts"] = {"belts": b["belts"], "villages": [{k: v[k] for k in ("village", "mandal", "cases", "wash_litres", "last")} for v in b["villages"][:5]],
                        "window_end": b["window_end"]}
    if registry.enabled("forecast"):
        n = W.where_next(user, station, None, "village", 5)
        out["where_next"] = {"method": n["method"], "areas": n["areas"], "as_of": n["as_of"],
                             "rows": [{"rank": r["rank"], "village": r["label"].title(), "n_90": r["n_90"], "n_cases": r["n_cases"], "last": r["last"]} for r in n["rows"]]}
    return out
