"""UI v2, P18: review lists and register checks. One page, one section at a time; every list is role-scoped by the views
(src/insights/views.py) and shows only stored, masked text. Viewing a list writes nothing."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from src.insights import registry
from src.insights import views as V
from src.ui import style as UI
from src.ui.v2 import core as C
from src.ui.v2 import pages as P

t, ss, esc = C.t, C.ss, C.esc
SECTIONS = ["health", "pending", "leads", "habitual", "quantity", "substance", "coords", "charging"]


@st.cache_data(show_spinner=False, ttl=C.TTL)
def c_view(name: str, uid: str, path: str, station: str | None, district: str | None, extra=None):
    u = C.S.demo_user(uid)
    fn = getattr(V, name)
    return fn(u, station, district) if extra is None else fn(u, station, district, extra)


@st.cache_data(show_spinner=False, ttl=C.TTL)
def c_status(path: str) -> dict:
    return V.status()


def _args() -> tuple:
    d = P._drill()
    return ss()["user_id"], C.store()["path"], d["station"], d["district"]


def _case_df(rows: list[dict], extra: dict | None = None) -> pd.DataFrame:
    extra = extra or {}
    return pd.DataFrame([{t("c_crno"): r["cr_no"], t("c_date"): r["date"], t("c_station"): r["station"], t("c_offence"): r["nature"],
                          **{label: fn(r) for label, fn in extra.items()}, "ID": r["case_id"]} for r in rows])


def _open_button(case_id: str, came_from: str, key: str) -> None:
    if st.button(t("open_case_btn", c=case_id), key=key, icon=":material/folder_open:"):
        C.open_case(case_id, came_from)
        P.go("cases")


def _pick(rows: list[dict], df: pd.DataFrame, key: str, height: int = 320):
    if not rows:
        st.markdown(UI.empty(t("not_found")), unsafe_allow_html=True)
        return None
    sel = P._sel_rows(P._grid(df, key, height=height))
    return rows[sel[0]] if sel and sel[0] < len(rows) else None


def _marked(text: str, spans: list) -> str:
    out, pos = [], 0
    for a, b in sorted(spans):
        if a < pos:
            continue
        out += [esc(text[pos:a]), "<mark>", esc(text[a:b]), "</mark>"]
        pos = b
    out.append(esc(text[pos:]))
    return '<div class="v2-doc" style="white-space:pre-wrap">' + "".join(out) + "</div>"


def _description(case_id: str, spans: list) -> None:
    text = V.description(C.user(), case_id)
    if text is None:
        return
    st.caption(t("qt_desc"))
    st.markdown(_marked(text, [tuple(s) for s in spans]), unsafe_allow_html=True)


# ------------------------------------------------------------------------------------------------ sections
def sec_health() -> None:
    h = c_view("health", *_args())
    st.caption(t("ck_health_note"))
    cols = [("cases", "h_cases"), ("pending_named", "h_pending_named"), ("pending_placeholder", "h_pending_ph"), ("pending_over_365", "h_pending_365"),
            ("no_accused", "h_no_accused"), ("no_accused_with_lead", "h_with_lead")]
    cols += [("quantity", "h_quantity")] if registry.enabled("quantity") else []
    cols += [("substance", "h_substance"), ("shared_other_village", "h_shared"), ("heavy_points", "h_heavy"), ("section_spelling_ambiguous", "h_sec_amb"),
             ("section_not_in_index", "h_sec_idx"), ("rule_text_not_supplied", "h_rule")]
    rows = h["rows"]
    if not rows:
        st.markdown(UI.empty(t("not_found")), unsafe_allow_html=True)
        return
    data = [{t("c_station"): r["station"], t("c_district"): r["district"], **{t(lab): r[k] for k, lab in cols}} for r in rows]
    if len(rows) > 1:
        data.append({t("c_station"): t("h_total"), t("c_district"): "", **{t(lab): h["total"][k] if k != "heavy_points" else None for k, lab in cols}})
    P._grid(pd.DataFrame(data), "v2_ck_health", height=560, select=False)


def sec_pending() -> None:
    p = c_view("pending", *_args())
    n_all = len(p["rows"])
    n_ph = sum(1 for r in p["rows"] if r["placeholder_only"])
    st.markdown("**" + t("pd_head", n=f"{n_all:,}", p=f"{n_ph:,}", k=f"{n_all - n_ph:,}") + "**")
    st.caption(t("pd_note") + " " + t("ck_as_of", d=p["as_of"] or "—"))
    bands = p["bands"]
    name = lambda b: t("pd_over") if b == "over 365" else b
    st.dataframe(pd.DataFrame([{t("pd_band"): name(b), t("pd_named"): v["named"], t("pd_ph"): v["placeholder_only"]} for b, v in bands.items()]),
                 hide_index=True, width="stretch")
    st.caption(t("pd_ph_note"))
    a, b = st.columns([2, 3])
    opts = [None] + list(bands)
    band = a.selectbox(t("pd_band"), opts, format_func=lambda x: t("pd_all") if x is None else name(x), key="v2_pd_band")
    with_ph = b.checkbox(t("pd_show_ph"), key="v2_pd_ph")
    rows = [r for r in p["rows"] if (with_ph or not r["placeholder_only"]) and (band is None or r["band"] == band)][:2000]
    st.caption(t("open_case_hint"))
    r = _pick(rows, _case_df(rows, {t("pd_age"): lambda r: r["age_days"], t("pd_n"): lambda r: r["n_named"], t("pd_nph"): lambda r: r["n_placeholder"]}), "v2_pd_list")
    if r:
        C.open_case(r["case_id"], t("ck_pending"))
        P.go("cases")


def sec_leads() -> None:
    l = c_view("leads", *_args())
    st.markdown("**" + t("ld_head", n=f"{len(l['rows']):,}", k=f"{l['with_lead']:,}") + "**")
    st.caption(t("ld_note", d=f"{l['d_km']:g}", t=l["t_days"]) + " " + t("pseudo").capitalize() + ".")
    sc = V.leads_scores()
    if sc:
        st.info(t("ld_reach", a=sc["overall"], b=sc["overall_regulars"], c=sc["reachable"], d=sc["reachable_regulars"]))
    only = st.checkbox(t("ld_only"), value=True, key="v2_ld_only")
    rows = [r for r in l["rows"] if r["n_leads"] or not only]
    left, right = st.columns([3, 2])
    with left:
        st.caption(t("sel_hint"))
        r = _pick(rows, _case_df(rows, {t("ld_n"): lambda r: r["n_leads"]}), "v2_ld_list", height=420)
    with right:
        if not r:
            return
        st.markdown("**" + esc(t("ld_for", c=r["cr_no"] + " · " + r["station"])) + "**", unsafe_allow_html=True)
        d = V.leads_for(C.user(), r["case_id"])
        if not d["rows"]:
            st.info(t("ld_none"))
        else:
            df = pd.DataFrame([{t("c_rank"): i, t("c_person"): x["name"], t("ld_earlier"): x["n_cases"], t("ld_last"): x["last_date"], t("ld_km"): x["min_km"]}
                               for i, x in enumerate(d["rows"], 1)])
            lead = _pick(d["rows"], df, f"v2_ld_for_{r['case_id']}", height=260)
            if lead:
                st.caption(t("ld_cases_of", p=lead["name"]))
                refs = V.case_refs(C.user(), lead["cases"])
                c2 = _pick(refs, _case_df(refs), f"v2_ld_sup_{r['case_id']}_{lead['person_id']}", height=200)
                if c2:
                    C.open_case(c2["case_id"], t("ck_leads"))
                    P.go("cases")
        _open_button(r["case_id"], t("ck_leads"), f"v2_ld_open_{r['case_id']}")


def sec_habitual() -> None:
    h = c_view("habitual", *_args())
    st.markdown("**" + t("hb_head", n=f"{len(h['rows']):,}", k=h["min_cases"]) + "**")
    st.caption(t("hb_note") + " " + t("hb_limit"))
    with st.expander(t("hb_prov")):
        for pr in h["provisions"]:
            st.markdown(f"**{esc(pr['act'])}, s.{esc(pr['section'])} — {esc(pr['title'])}**", unsafe_allow_html=True)
            st.markdown(f'<div class="v2-doc" style="white-space:pre-wrap">{esc(pr["text"])}</div>', unsafe_allow_html=True)
        st.caption(t("hb_note"))
    rows = h["rows"]
    df = pd.DataFrame([{t("c_person"): p["name"], t("hb_span"): p["cases_in_span"], t("hb_total"): p["n_cases"], t("hb_first"): p["first"], t("hb_last"): p["last"],
                        t("hb_types"): ", ".join(p["natures"]), "ID": p["person_id"]} for p in rows])
    st.caption(t("sel_hint"))
    p = _pick(rows, df, "v2_hb_list")
    if p:
        refs = V.case_refs(C.user(), p["cases"])
        st.caption(t("open_case_hint"))
        c2 = _pick(refs, _case_df(refs), f"v2_hb_cases_{p['person_id']}", height=240)
        if c2:
            C.open_case(c2["case_id"], p["name"])
            P.go("cases")


def sec_quantity() -> None:
    q = c_view("quantity", *_args())
    st.markdown("**" + t("qt_head", n=f"{len(q['rows']):,}") + "**")
    st.caption(t("ck_for_station") + " " + t("qt_note"))
    n_pat = sum(1 for r in q["rows"] if r["count_as_litres"])
    st.markdown(t("qt_pattern", n=f"{n_pat:,}"))
    only = st.checkbox(t("qt_only_pattern"), key="v2_qt_only")
    rows = [r for r in q["rows"] if r["count_as_litres"] or not only]
    df = _case_df(rows, {t("qt_implied"): lambda r: r["implied_l"], t("qt_recorded"): lambda r: r["recorded_l"], t("qt_diff"): lambda r: r["diff_l"],
                         t("qt_count"): lambda r: t("yes") if r["count_as_litres"] else ""})
    st.caption(t("sel_hint"))
    r = _pick(rows, df, "v2_qt_list")
    if r:
        _description(r["case_id"], r["spans"])
        _open_button(r["case_id"], t("ck_quantity"), f"v2_qt_open_{r['case_id']}")


def sec_substance() -> None:
    s = c_view("substance", *_args())
    st.markdown("**" + t("sb_head", n=f"{len(s['rows']):,}") + "**")
    hc = V.substance_check()
    st.caption(t("ck_for_station") + " " + t("sb_note") + (" " + t("sb_check", r=hc["real_difference"], m=hc["misreading"]) if hc else ""))
    rows = s["rows"]
    df = _case_df(rows, {t("sb_listed"): lambda r: t("cls_" + r["listed"]), t("sb_extra"): lambda r: ", ".join(t("cls_" + x) for x in r["not_listed"])})
    st.caption(t("sel_hint"))
    r = _pick(rows, df, "v2_sb_list")
    if r:
        _description(r["case_id"], r["spans"])
        _open_button(r["case_id"], t("ck_substance"), f"v2_sb_open_{r['case_id']}")


def sec_coords() -> None:
    heavy = st.checkbox(t("co_heavy"), value=True, key="v2_co_heavy")
    c = c_view("shared_points", *_args(), heavy)
    st.markdown("**" + t("co_head", n=f"{len(c['rows']):,}", k=f"{c['cases']:,}") + "**")
    st.caption(t("co_note"))
    rows = c["rows"][:1000]
    kind = lambda p: t("co_partial") if p["kind"] is None else t("co_one") if p["kind"] == "one_village" else t("co_several")
    df = pd.DataFrame([{t("co_lat"): f"{p['lat']:.6f}", t("co_lon"): f"{p['lon']:.6f}", t("h_cases"): p["n_cases"], t("co_kind"): kind(p),
                        t("co_villages"): " · ".join(x.title() for x in p["localities"][:6]) + (" …" if len(p["localities"]) > 6 else ""),
                        t("co_period"): f"{p['first']} – {p['last']}"} for p in rows])
    st.caption(t("sel_hint"))
    p = _pick(rows, df, "v2_co_list")
    if p:
        st.caption(t("co_cases_at"))
        refs = V.case_refs(C.user(), p["cases"])
        c2 = _pick(refs, _case_df(refs), f"v2_co_cases_{p['point_id']}", height=240)
        if c2:
            C.open_case(c2["case_id"], t("ck_coords"))
            P.go("cases")


def sec_charging() -> None:
    from src.insights import views19 as W
    uid, path, station, district = _args()
    d = _c_charging(uid, path, station, district)
    sc = d["scores"]
    if not sc.get("shown"):
        st.info(t("not_found"))
        return
    st.markdown("**" + t("cp_list_head", n=f"{len(d['rows']):,}", m=f"{d['scored']:,}") + "**")
    st.caption(t("cp_list_note2", k=d["threshold_pct"], a=sc["core_model"], b=sc["core_baseline"], r=sc["core_recent_station"], c=sc["outside_dp_model"], d=sc["outside_dp_baseline"]))
    rows = d["rows"][:1000]
    df = _case_df(rows, {t("cp_charged"): lambda r: r["charged"], t("cp_usual"): lambda r: r["usual"][0], t("cp_share"): lambda r: round(100 * r["share_charged"], 1)})
    st.caption(t("open_case_hint"))
    r = _pick(rows, df, "v2_cp_list", height=420)
    if r:
        C.open_case(r["case_id"], t("ck_charging"), tab="legal")
        P.go("cases")


@st.cache_data(show_spinner=False, ttl=C.TTL)
def _c_charging(uid: str, path: str, station: str | None, district: str | None) -> dict:
    from src.insights import views19 as W
    return W.charging_unusual(C.S.demo_user(uid), station, district)


RENDER = {"health": sec_health, "pending": sec_pending, "leads": sec_leads, "habitual": sec_habitual, "quantity": sec_quantity, "substance": sec_substance,
          "coords": sec_coords, "charging": sec_charging}


def _sections() -> None:
    keys = [k for k in SECTIONS if registry.enabled(k)]
    if not keys:
        return
    labels = {k: t("ck_" + k) for k in keys}
    if "v2_ck_sec" not in ss() and st.query_params.get("sec") in keys:      # deep link: ?page=checks&sec=pending
        ss()["v2_ck_sec"] = st.query_params.get("sec")
    if ss().get("v2_ck_sec") not in keys:
        ss()["v2_ck_sec"] = keys[0]
    if hasattr(st, "segmented_control"):
        sec = st.segmented_control(t("nav_checks"), keys, format_func=lambda k: labels[k], key="v2_ck_sec", label_visibility="collapsed") or keys[0]
    else:
        sec = st.radio(t("nav_checks"), keys, format_func=lambda k: labels[k], key="v2_ck_sec", horizontal=True, label_visibility="collapsed")
    RENDER[sec]()
    from src.ui.v2 import reports as R                      # P22: masked export of the lists on this page (one audit entry per export)
    R.export_panel("v2_ck_ex", R.CHECK_LISTS)


def page_checks() -> None:
    st.markdown(UI.crumbs(P._crumb_parts([t("nav_checks")])), unsafe_allow_html=True)
    st.markdown(f'<div class="v2-h1">{esc(t("ck_title"))} — {esc(P._crumb_parts()[-1])}</div>', unsafe_allow_html=True)
    status = c_status(C.store()["path"])
    if not status.get("ok"):
        st.info(t("ck_stale") if status.get("reason") == "stale" else t("ck_missing"))
        return
    st.caption(t("ck_intro") + " " + t("ck_as_of", d=status.get("as_of") or "—"))
    P._drill_controls()
    C.fragment(_sections)()
