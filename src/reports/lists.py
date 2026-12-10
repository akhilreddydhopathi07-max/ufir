"""Every list on the Review lists and Patterns pages as plain rows: one definition used by the exports, the API and Ask u-FIR.

A list function takes the signed-in user and the same station / district filter as the screen and returns
(columns, rows): columns are label keys of src/ui/i18n.py V2, rows are lists of plain values, the same ones the screen shows.
Scope comes from the views (src/insights/views.py, views19.py); nothing here reads the store itself.
"""
from __future__ import annotations

from .. import service as S
from ..insights import registry
from ..insights import views as V
from ..insights import views19 as W
from ..ui.i18n import V2

REF = ["c_crno", "c_date", "c_station", "c_district", "c_offence"]


def _ref(r: dict) -> list:
    return [r["cr_no"], r["date"], r["station"], r.get("district"), r["nature"]]


def _yes(x) -> str:
    return "yes" if x else ""


def _ids(rows) -> list:
    return [r["case_id"] for r in rows]


def _pending(u, st, d):
    rows = V.pending(u, st, d)["rows"]
    return REF + ["pd_age", "pd_band", "pd_n", "pd_nph"], [_ref(r) + [r["age_days"], r["band"], r["n_named"], r["n_placeholder"]] for r in rows], _ids(rows)


def _no_accused(u, st, d):
    rows = V.leads(u, st, d)["rows"]
    return REF + ["ld_n"], [_ref(r) + [r["n_leads"]] for r in rows], _ids(rows)


def _habitual(u, st, d):
    return (["c_person", "hb_span", "hb_total", "hb_first", "hb_last", "hb_types"],
            [[p["name"], p["cases_in_span"], p["n_cases"], p["first"], p["last"], "; ".join(p["natures"])] for p in V.habitual(u, st, d)["rows"]])


def _quantity(u, st, d, only_pattern=False):
    rows = [r for r in V.quantity(u, st, d)["rows"] if r["count_as_litres"] or not only_pattern]
    return REF + ["qt_implied", "qt_recorded", "qt_diff", "qt_count"], [_ref(r) + [r["implied_l"], r["recorded_l"], r["diff_l"], _yes(r["count_as_litres"])] for r in rows], _ids(rows)


def _substance(u, st, d):
    rows = V.substance(u, st, d)["rows"]
    return REF + ["sb_listed", "sb_extra"], [_ref(r) + [r["listed"], "; ".join(r["not_listed"])] for r in rows], _ids(rows)


def _coords(u, st, d):
    return (["co_lat", "co_lon", "c_cases", "co_villages", "hb_first", "hb_last"],
            [[p["lat"], p["lon"], p["n_cases"], p["n_localities"], p["first"], p["last"]] for p in V.shared_points(u, st, d)["rows"]])


HEALTH = [("cases", "h_cases"), ("pending_named", "h_pending_named"), ("pending_placeholder", "h_pending_ph"), ("pending_over_365", "h_pending_365"),
          ("no_accused", "h_no_accused"), ("no_accused_with_lead", "h_with_lead"), ("quantity", "h_quantity"), ("substance", "h_substance"),
          ("shared_other_village", "h_shared"), ("heavy_points", "h_heavy"), ("section_spelling_ambiguous", "h_sec_amb"), ("section_not_in_index", "h_sec_idx"),
          ("rule_text_not_supplied", "h_rule")]


def _health(u, st, d):
    cols = [(k, lab) for k, lab in HEALTH if k != "quantity" or registry.enabled("quantity")]
    return ["c_station", "c_district"] + [lab for _, lab in cols], [[r["station"], r["district"]] + [r[k] for k, _ in cols] for r in V.health(u, st, d)["rows"]]


def _charging(u, st, d):
    rows = W.charging_unusual(u, st, d)["rows"]
    return REF + ["cp_charged", "cp_share", "cp_usual"], [_ref(r) + [r["charged"], round(100 * (r["share_charged"] or 0), 1), r["usual"][0]] for r in rows], _ids(rows)


def _next(kind):
    def fn(u, st, d):
        rows = W.where_next(u, st, d, kind)["rows"]
        return (["c_rank", "nx_area", "nx_score", "nx_90", "nx_prev90", "nx_risen", "nx_all", "nx_last", "nx_main"],
                [[r["rank"], r["label"].title(), r["score"], r["n_90"], r["n_prior_90"], _yes(r["emerging"]), r["n_cases"], r["last"], r["top_nature"]] for r in rows])
    return fn


def _belts(u, st, d):
    return (["bl_mandal", "bl_v3", "bl_v", "bl_cases", "bl_litres"],
            [[b["mandal"], b["villages_3_or_more"], b["villages"], b["cases"], b["wash_litres"]] for b in W.belts(u, st, d)["belts"]])


def _belt_villages(u, st, d):
    return (["bl_village", "bl_mandal", "bl_cases", "bl_litres", "bl_noacc", "hb_first", "hb_last"],
            [[v["village"], v["mandal"], v["cases"], v["wash_litres"], v["no_accused"], v["first"], v["last"]] for v in W.belts(u, st, d)["villages"]])


def _movement(u, st, d):
    m = W.movement(u, st, d)
    flows = [f for f in m["flows"] if f["entries"] >= m["min_flow"]]          # P19b: a route under 5 entries is never written, whatever the view returns
    return ["mv_from", "mv_to", "mv_n", "c_cases", "nx_main"], [[f["from"], f["to"], f["entries"], len(f["cases"]), f["top_nature"]] for f in flows]


def _groups(u, st, d):
    return (["gp_id", "gp_size", "gp_vis", "c_district", "gp_members"],
            [[n["network_id"], n["size"], n["n_visible"], ", ".join(x for x in n["visible_districts"] if x), "; ".join(n["members_preview"])] for n in W.groups(u)["rows"]])


def _words(kind):
    def fn(u, st, d):
        rows = W.word_flags(u, kind, st, d)["rows"]
        return REF + ["wd_name"], [_ref(r) + [r["name"]] for r in rows], _ids(rows)
    return fn


def _units(u, st, d):
    r = W.unit_yield(u, st, d)
    if r.get("restricted"):
        return None
    return (["un_unit", "c_offence", "h_cases", "un_med", "un_arrest", "un_veh", "un_noacc"],
            [[x["unit"], x["nature"], x["cases"], x["median_litres"], x["with_arrest_pct"], x["with_vehicle_pct"], x["no_accused_pct"]] for x in r["rows"]])


def _spikes_now(u, st, d):
    return ["c_station", "c_offence", "c_date", "sp_obs", "sp_exp"], [[r["station"], r["nature"], r["as_of"], r["observed"], r["expected"]] for r in W.spike_alerts(u, st, d)["current"]]


def _spike_starts(u, st, d):
    return (["sp_week", "c_station", "c_offence", "sp_obs", "sp_exp", "sp_next"],
            [[r["date"], r["station"], r["nature"], r["observed"], r["expected"], r["next_28_days"]] for r in W.spike_alerts(u, st, d)["starts"]])


def _digest(part):
    def fn(u, st, d):
        from . import digest as DG
        g = DG.digest(u, st, d)
        if part == "spikes":
            return ["sp_week", "c_station", "c_offence", "sp_obs", "sp_exp"], [[r["date"], r["station"], r["nature"], r["observed"], r["expected"]] for r in g.get("spikes") or []]
        if part == "entered":
            return ["c_rank", "bl_village", "nx_90", "nx_all", "nx_last"], [[r["rank"], r["village"], r["n_90"], r["n_cases"], r["last"]] for r in g.get("entered") or []]
        if part == "repeat":
            rows = (g.get("repeat") or {}).get("rows") or []
            return REF + ["c_person"], [_ref(r) + [r["name"]] for r in rows], _ids(rows)
        rows = (g.get("pending") or {}).get("rows") or []
        return REF + ["dg_mark", "pd_age"], [_ref(r) + [r["mark"], r["age_days"]] for r in rows], _ids(rows)
    return fn


# key: (feature switch, title key, HQ only, function, note key or None)
LISTS = {
    "pending": ("pending", "ck_pending", False, _pending, "pd_note"),
    "no_accused": ("leads", "ck_leads", False, _no_accused, "ld_note"),
    "habitual": ("habitual", "ck_habitual", False, _habitual, "hb_note"),
    "quantity": ("quantity", "ck_quantity", False, _quantity, None),
    "bottle_count": ("quantity", "qt_count", False, lambda u, st, d: _quantity(u, st, d, True), None),
    "substance": ("substance", "ck_substance", False, _substance, None),
    "shared_coordinates": ("coords", "ck_coords", False, _coords, "ck_for_station"),
    "register_health": ("health", "ck_health", False, _health, None),
    "charged_differently": ("charging", "ck_charging", False, _charging, "cp_list_note2"),
    "where_next_villages": ("forecast", "pt_next", False, _next("village"), None),
    "where_next_cells": ("forecast", "pt_next", False, _next("cell"), None),
    "belts": ("belts", "pt_belts", False, _belts, None),
    "belt_villages": ("belts", "pt_belts", False, _belt_villages, None),
    "movement": ("movement", "pt_movement", False, _movement, None),
    "groups": ("groups", "pt_groups", False, _groups, "gp_note"),
    "brand_words": ("brand", "wd_brand", False, _words("brand"), None),
    "hazard_words": ("hazard", "wd_hazard", False, _words("hazard"), None),
    "unit_yield": ("units", "pt_units", True, _units, "un_note"),
    "spikes_now": ("spikes", "pt_spikes", False, _spikes_now, None),
    "spike_starts": ("spikes", "pt_spikes", False, _spike_starts, None),
    "digest_spikes": ("digest", "rp_digest", False, _digest("spikes"), "dg_note"),
    "digest_entered": ("digest", "rp_digest", False, _digest("entered"), "dg_note"),
    "digest_repeat": ("digest", "rp_digest", False, _digest("repeat"), "dg_note"),
    "digest_pending": ("digest", "rp_digest", False, _digest("pending"), "dg_note"),
}


def tr(key: str, lang: str = "en", **kw) -> str:
    s = V2[key][1 if lang == "te" else 0]
    return s.format(**kw) if kw else s


def names() -> list[str]:
    return [k for k, v in LISTS.items() if registry.enabled(v[0])]


def guard(user, station: str | None = None, district: str | None = None) -> dict | None:
    """The restricted reply when the filter itself points outside the user's scope; None when the request may go on."""
    jur = S._jur()
    if station and station not in user.stations:
        return S.restricted((jur.get(station) or {}).get("district"), user)
    if district and not any((jur.get(c) or {}).get("district", "").lower() == district.lower() for c in user.stations):
        return S.restricted(district, user)
    return None


def get(user, name: str, station: str | None = None, district: str | None = None, lang: str = "en") -> dict:
    """{"name", "title", "columns" (labels), "keys", "rows", "note"} or a restricted / error reply. Reads only; writes nothing."""
    if name not in LISTS or not registry.enabled(LISTS[name][0]):
        return {"error": f"list must be one of {names()}"}
    feature, title, hq_only, fn, note = LISTS[name]
    st = V.status()
    if not st.get("ok"):
        return {"error": "the review lists are not built for this store (python -m src.insights.build)"}
    g = guard(user, station, district)
    if g:
        return g
    if hq_only and user.role != "HQ":
        return {"restricted": True, "district": "HQ", "message": "This view is shown to HQ only.", "message_te": "ఈ విభాగం ప్రధాన కార్యాలయానికి మాత్రమే కనిపిస్తుంది."}
    out = fn(user, station, district)
    if out is None:
        return {"restricted": True, "district": "HQ", "message": "This view is shown to HQ only.", "message_te": "ఈ విభాగం ప్రధాన కార్యాలయానికి మాత్రమే కనిపిస్తుంది."}
    keys, rows = out[0], out[1]
    return {"name": name, "case_ids": out[2] if len(out) > 2 else [], "title": tr(title, lang), "keys": keys, "columns": [tr(k, lang) for k in keys], "rows": rows, "note": tr(note, lang) if note else "",
            "as_of": st.get("as_of"), "scope": user.jurisdiction if not (station or district) else (station or district)}
