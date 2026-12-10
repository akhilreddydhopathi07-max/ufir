"""UI v2, P22: Reports (station scorecard, monthly report, weekly digest), the export panel and the AI components page.
Every read goes through src/service.py with the signed-in user. Viewing writes nothing; a generated report or export writes
one audit entry (counts only)."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from src import service as S
from src.insights import registry
from src.ui import style as UI
from src.ui.v2 import core as C
from src.ui.v2 import insights as I
from src.ui.v2 import pages as P

t, ss, esc = C.t, C.ss, C.esc
SECTIONS = ["scorecard", "monthly", "digest"]
FEATURE = {"scorecard": "scorecard", "monthly": "monthly_report", "digest": "digest"}
DIGEST_LISTS = ["digest_spikes", "digest_entered", "digest_repeat", "digest_pending"]
CHECK_LISTS = ["pending", "no_accused", "habitual", "quantity", "bottle_count", "substance", "shared_coordinates", "register_health", "charged_differently"]
DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


@st.cache_data(show_spinner=False, ttl=C.TTL)
def c_scorecard(uid: str, path: str, station: str) -> dict:
    return S.station_scorecard(S.demo_user(uid), station)


@st.cache_data(show_spinner=False, ttl=C.TTL)
def c_digest(uid: str, path: str, station: str | None, district: str | None) -> dict:
    return S.weekly_digest(S.demo_user(uid), station, district)


@st.cache_data(show_spinner=False, ttl=C.TTL)
def c_monthly(uid: str, path: str, month: str, station: str | None, district: str | None) -> dict:
    return S.monthly_report_preview(S.demo_user(uid), month, station, district)


def _plain(df: pd.DataFrame, key: str, height: int | None = None) -> None:
    P._grid(df, key, height=height, select=False)


# ------------------------------------------------------------------------------------------------ station scorecard
def sec_scorecard() -> None:
    u = C.user()
    sts = S.scorecard_stations(u)
    if not sts:
        st.markdown(UI.empty(t("not_found")), unsafe_allow_html=True)
        return
    codes = [s["code"] for s in sts]
    drill = P._drill().get("station")
    if ss().get("v2_sc_station") not in codes:
        ss()["v2_sc_station"] = drill if drill in codes else codes[0]
    name = {s["code"]: f"{s['station']} — {s['district']}" for s in sts}
    code = st.selectbox(t("station"), codes, format_func=lambda c: name[c], key="v2_sc_station") if len(codes) > 1 else codes[0]
    d = c_scorecard(ss()["user_id"], C.store()["path"], code)
    if d.get("restricted"):
        C.restricted_box(d)
        return
    if "cases" not in d:
        st.info(d.get("error", ""))
        return
    st.markdown(f"**{esc(d['station'])} — {esc(d['district'])}** · {esc(t('ck_as_of', d=d['as_of'] or '—'))}", unsafe_allow_html=True)
    st.caption(t("sc_note"))
    c, sz, ar, p, na, k = d["cases"], d["seizures"], d["arrests"], d["pending"], d["no_accused"], d["checks"]
    st.markdown(UI.kpis([(t("kpi_cases"), f"{c['total']:,.0f}", None, ""), (t("kpi_litres"), f"{sz['litres']:,.0f}", None, ""), (t("kpi_kg"), f"{sz['kgs']:,.1f}", None, ""),
                         (t("kpi_vehicles"), f"{sz['vehicles']:,.0f}", None, ""), (t("kpi_arrested"), f"{ar['arrested']:,.0f} / {ar['to_be_arrested']:,.0f}", None, "")]),
                unsafe_allow_html=True)
    a, b = st.columns(2)
    with a:
        st.markdown(f"**{esc(t('sc_by_year'))}**", unsafe_allow_html=True)
        _plain(pd.DataFrame([{t("year"): r["year"], t("c_cases"): r["cases"]} for r in c["by_year"]]), "v2_sc_year")
        if c["latest_month"]:
            st.caption(t("sc_latest", m=c["latest_month"]["key"], a=c["latest_month"]["cases"], b=(c["month_before"] or {}).get("cases", "—")))
        st.markdown(f"**{esc(t('by_offence'))}**", unsafe_allow_html=True)
        _plain(pd.DataFrame([{t("c_offence"): r["offence_type"], t("c_cases"): r["cases"], t("c_litres"): r["litres"], t("c_kg"): r["kgs"]} for r in c["by_offence"]]), "v2_sc_off", 300)
    with b:
        st.markdown(f"**{esc(t('ck_pending'))} · {esc(t('ck_leads'))} · {esc(t('sc_checks'))}**", unsafe_allow_html=True)
        rows = [(t("h_pending_named"), p["named"]), (t("h_pending_ph"), p["placeholder_only"]), (t("h_pending_365"), p["over_365"]),
                (t("h_no_accused"), na["cases"]), (t("h_with_lead"), na["with_lead"])]
        rows += [(t("h_quantity"), k["quantity"]), (t("qt_count"), k["litres_equal_bottle_count"])] if k["quantity_shown"] else []
        rows += [(t("h_substance"), k["substance"]), (t("h_shared"), k["shared_other_village"]), (t("h_heavy"), k["heavy_points"])]
        _plain(pd.DataFrame([{t("sc_measure"): x, t("sc_count"): y} for x, y in rows]), "v2_sc_checks", 420)
        st.caption(t("pd_note"))
    st.markdown(f"**{esc(t('sc_charging'))}**", unsafe_allow_html=True)
    ch = d["charging"]
    _plain(pd.DataFrame([{t("c_offence"): o["offence_type"], t("c_cases"): o["cases"],
                          t("c_pattern"): " · ".join(f"{x['pattern']} ({x['cases']})" for x in o["patterns"])} for o in ch["by_offence"]]), "v2_sc_charge", 300)
    if ch["charged_differently"] is not None:
        st.caption(t("sc_differently", n=ch["charged_differently"]))
    a, b = st.columns(2)
    if d["belts"] is not None:
        with a:
            st.markdown("**" + esc(t("sc_belts", d=d["belts"]["window_end"], n=len(d["belts"]["belts"]))) + "**", unsafe_allow_html=True)
            v = d["belts"]["villages"]
            if v:
                _plain(pd.DataFrame([{t("bl_village"): x["village"], t("bl_mandal"): x["mandal"], t("bl_cases"): x["cases"], t("bl_litres"): x["wash_litres"], t("hb_last"): x["last"]} for x in v]),
                       "v2_sc_belts")
            else:
                st.caption(t("sc_none"))
    if d["where_next"] is not None:
        with b:
            st.markdown("**" + esc(t("sc_next")) + "**", unsafe_allow_html=True)
            v = d["where_next"]["rows"]
            if v:
                _plain(pd.DataFrame([{t("c_rank"): x["rank"], t("bl_village"): x["village"], t("nx_90"): x["n_90"], t("nx_all"): x["n_cases"], t("nx_last"): x["last"]} for x in v]), "v2_sc_next")
            else:
                st.caption(t("sc_none"))


# ------------------------------------------------------------------------------------------------ monthly report
def _months() -> list[str]:
    rows = C.c_summary(ss()["user_id"], C.store()["path"], "month", None, None).get("rows", [])
    return [r["key"] for r in rows][::-1]


def sec_monthly() -> None:
    u = C.user()
    st.caption(t("mr_note"))
    months = _months()
    if not months:
        st.info(t("mr_bad"))
        return
    sts = S.scorecard_stations(u)
    dists = sorted({s["district"] for s in sts if s["district"]})
    kinds = ["one"] + (["district"] if u.role in ("HQ", "DS") else []) + (["all"] if u.role == "HQ" else [])
    a, b, c, d = st.columns([2, 2, 3, 2])
    month = a.selectbox(t("c_month"), months, key="v2_mr_month")
    kind = b.selectbox(t("mr_for"), kinds, format_func=lambda k: t("mr_" + k), key="v2_mr_kind") if len(kinds) > 1 else "one"
    station = district = None
    if kind == "one":
        codes = [s["code"] for s in sts]
        name = {s["code"]: s["station"] for s in sts}
        station = c.selectbox(t("station"), codes, format_func=lambda x: name[x], key="v2_mr_station") if len(codes) > 1 else codes[0]
    elif kind == "district":
        district = c.selectbox(t("district"), dists, key="v2_mr_district") if len(dists) > 1 else dists[0]
    lang = d.selectbox(t("mr_lang"), ["en", "te"], format_func=lambda k: {"en": "English", "te": "తెలుగు"}[k], key="v2_mr_lang")
    p = c_monthly(ss()["user_id"], C.store()["path"], month, station, district)
    if p.get("restricted"):
        C.restricted_box(p)
        return
    if "offence" not in p:
        st.info(p.get("error", ""))
        return
    st.markdown(f"**{esc(t('mr_preview'))} — {esc(p['scope'])}, {esc(month)}**", unsafe_allow_html=True)
    rows = [{t("c_offence"): r["offence_type"], t("mr_this"): r["this"], t("mr_prev"): r["prev"], t("mr_year_ago"): r["year_ago"]} for r in p["offence"]]
    rows.append({t("c_offence"): t("h_total"), t("mr_this"): int(p["total"]["this"]), t("mr_prev"): int(p["total"]["prev"]), t("mr_year_ago"): int(p["total"]["year_ago"])})
    _plain(pd.DataFrame(rows), "v2_mr_prev", 320)
    key = f"v2_mr_{month}_{station}_{district}_{lang}"
    a, b = st.columns(2)
    if a.button(t("mr_generate"), key=key + "_g", type="primary"):
        with st.spinner(t("loading")):
            ss()[key] = S.monthly_report(u, month, station, district, lang)
        if ss()[key].get("docx"):
            C.toast(t("mr_done", n=f"{ss()[key]['audit_seq']:,}"))
    out = ss().get(key)
    if out and out.get("docx"):
        b.download_button(t("download"), out["docx"], file_name=out["filename"], mime=DOCX_MIME, key=key + "_d")
        st.success(t("mr_done", n=f"{out['audit_seq']:,}"))


# ------------------------------------------------------------------------------------------------ weekly digest
def sec_digest() -> None:
    dr = P._drill()
    d = c_digest(ss()["user_id"], C.store()["path"], dr["station"], dr["district"])
    if d.get("restricted"):
        C.restricted_box(d)
        return
    if "counts" not in d:
        st.info(d.get("error", ""))
        return
    st.markdown("**" + esc(t("dg_week", a=d["week"]["from"], b=d["week"]["to"])) + "**", unsafe_allow_html=True)
    st.caption(t("dg_note"))
    c = d["counts"]

    def block(title, rows, make, key, came_from=None):
        st.markdown("**" + esc(title) + "**", unsafe_allow_html=True)
        if not rows:
            st.caption(t("dg_none"))
            return
        if came_from:
            r = I._pick(rows, make(rows), key, height=240)
            if r:
                C.open_case(r["case_id"], came_from)
                P.go("cases")
        else:
            _plain(make(rows), key, 240)
    a, b = st.columns(2)
    with a:
        if d["spikes"] is not None:
            block(t("dg_spikes", n=c["spikes"]), d["spikes"], lambda rs: pd.DataFrame([{t("sp_week"): r["date"], t("c_station"): r["station"], t("c_offence"): r["nature"],
                                                                                         t("sp_obs"): r["observed"], t("sp_exp"): r["expected"]} for r in rs]), "v2_dg_spikes")
        if d["repeat"] is not None:
            block(t("dg_repeat", n=c["repeat_cases"]), d["repeat"]["rows"],
                  lambda rs: I._case_df(rs, {t("c_person"): lambda r: r["name"]}), "v2_dg_repeat", t("rp_digest"))
            st.caption(t("dg_joined", n=c["repeat_joined"]) + " " + t("hb_note"))
    with b:
        if d["entered"] is not None:
            block(t("dg_entered", n=c["entered"]), d["entered"], lambda rs: pd.DataFrame([{t("c_rank"): r["rank"], t("bl_village"): r["village"], t("nx_90"): r["n_90"],
                                                                                           t("nx_all"): r["n_cases"], t("nx_last"): r["last"]} for r in rs]), "v2_dg_entered")
        if d["pending"] is not None:
            block(t("dg_pending", n=c["pending_crossed"]), d["pending"]["rows"],
                  lambda rs: I._case_df(rs, {t("dg_mark"): lambda r: r["mark"], t("pd_age"): lambda r: r["age_days"]}), "v2_dg_pending", t("rp_digest"))
            st.caption(t("pd_note"))


RENDER = {"scorecard": sec_scorecard, "monthly": sec_monthly, "digest": sec_digest}


def _sections() -> None:
    keys = [k for k in SECTIONS if registry.enabled(FEATURE[k])]
    if not keys:
        return
    labels = {k: t("rp_" + k) for k in keys}
    if "v2_rp_sec" not in ss() and st.query_params.get("sec") in keys:       # deep link: ?page=reports&sec=digest
        ss()["v2_rp_sec"] = st.query_params.get("sec")
    if ss().get("v2_rp_sec") not in keys:
        ss()["v2_rp_sec"] = keys[0]
    if hasattr(st, "segmented_control"):
        sec = st.segmented_control(t("nav_reports"), keys, format_func=lambda k: labels[k], key="v2_rp_sec", label_visibility="collapsed") or keys[0]
    else:
        sec = st.radio(t("nav_reports"), keys, format_func=lambda k: labels[k], key="v2_rp_sec", horizontal=True, label_visibility="collapsed")
    RENDER[sec]()
    if sec == "digest":
        export_panel("v2_rp_ex", DIGEST_LISTS)


def page_reports() -> None:
    st.markdown(UI.crumbs(P._crumb_parts([t("nav_reports")])), unsafe_allow_html=True)
    st.markdown(f'<div class="v2-h1">{esc(t("rp_title"))} — {esc(P._crumb_parts()[-1])}</div>', unsafe_allow_html=True)
    status = I.c_status(C.store()["path"])
    if not status.get("ok"):
        st.info(t("ck_stale") if status.get("reason") == "stale" else t("ck_missing"))
        return
    st.caption(t("rp_intro") + " " + t("ck_as_of", d=status.get("as_of") or "—"))
    P._drill_controls()
    C.fragment(_sections)()


# ------------------------------------------------------------------------------------------------ exports (used on three pages)
def export_panel(key: str, only: list[str] | None = None) -> None:
    """Pick a list and a format; "Prepare" builds the file and writes ONE audit entry; then the download button appears."""
    if not registry.enabled("exports"):
        return
    from src.reports import lists as L
    u = C.user()
    names = [n for n in L.names() if (only is None or n in only) and (u.role == "HQ" or not L.LISTS[n][2])]
    if not names:
        return
    with st.expander(t("ex_head"), icon=":material/download:"):
        st.caption(t("ex_note"))
        a, b, c = st.columns([4, 2, 2])
        label = lambda n: L.tr(L.LISTS[n][1], C.lang()) + f" ({n.replace('_', ' ')})"                 # noqa: E731
        name = a.selectbox(t("ex_list"), names, format_func=label, key=key + "_n")
        fmt = b.selectbox(t("ex_format"), ["xlsx", "csv"], format_func=lambda f: {"xlsx": "Excel (.xlsx)", "csv": "CSV"}[f], key=key + "_f")
        dr = P._drill()
        slot = f"{key}_{name}_{fmt}_{dr['station']}_{dr['district']}_{C.lang()}"
        c.markdown("<div style='height:1.75rem'></div>", unsafe_allow_html=True)
        if c.button(t("ex_make"), key=key + "_go"):
            with st.spinner(t("loading")):
                ss()[slot] = S.export_list(u, name, fmt, dr["station"], dr["district"], C.lang())
        out = ss().get(slot)
        if out and out.get("restricted"):
            C.restricted_box(out)
        elif out and out.get("data"):
            st.download_button(t("ex_download", f=out["filename"]), out["data"], file_name=out["filename"], mime=out["mime"], key=key + "_d")
            st.success(t("ex_done", r=f"{out['rows']:,}", n=f"{out['audit_seq']:,}"))


# ------------------------------------------------------------------------------------------------ AI components
@st.cache_data(show_spinner=False, ttl=C.TTL)
def c_components() -> dict:
    return S.ai_components()


def page_components() -> None:
    st.markdown(UI.crumbs([t("nav_ai")]), unsafe_allow_html=True)
    st.markdown(f'<div class="v2-h1">{esc(t("ai_title"))}</div>', unsafe_allow_html=True)
    if not registry.enabled("ai_components"):
        return
    d, lg = c_components(), C.lang()
    st.markdown(f'<div class="answer"><div class="al">{esc(d["statement"][lg])}</div></div>', unsafe_allow_html=True)
    comps = d["components"]
    st.caption(t("ai_not_shown", n=len(d["not_shown"]), m=len(comps)))
    only = st.checkbox(t("ai_only"), key="v2_ai_only")
    rows = [c for c in comps if c["key"] in d["not_shown"] or not only]
    df = pd.DataFrame([{t("ai_component"): c["name"][lg], t("ai_status"): c["status_label"][lg], t("ai_2026"): c["result_2026"][lg]} for c in rows])
    st.caption(t("sel_hint"))
    c = I._pick(rows, df, "v2_ai_list", height=420) or rows[0]
    st.markdown(f"### {esc(c['name'][lg])}")
    st.markdown(f"**{esc(t('ai_status'))}:** {esc(c['status_label'][lg])}", unsafe_allow_html=True)
    for lab, f in (("ai_method", "method"), ("ai_inputs", "inputs"), ("ai_2025", "result_2025"), ("ai_2026", "result_2026"), ("ai_limits", "limits"), ("ai_never", "never_uses")):
        st.markdown(f"**{esc(t(lab))}:** {esc(c[f][lg])}", unsafe_allow_html=True)
