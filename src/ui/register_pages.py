"""Dashboard pages for the Department's test register (P13 items 5, 8, 9; P14 Telugu labels and offline map).

Used only when the service layer is on a register store (UFIR_STORE=testdata or demo). Everything shown comes from
src/service.py, so the role filter has already been applied; text is already masked in the store.
Labels are in English and Telugu; the data itself (station names, offence types, sections) is shown as recorded, in English.

Maps: the interactive map needs internet for its background tiles. "Offline map" draws the same ranked hotspots with no
network at all (UFIR_OFFLINE_MAP=1 makes it the default) - see proposal/rehearsal-checklist.md.
"""
from __future__ import annotations

import html
import os

import pandas as pd
import streamlit as st

from src.ui import style as UI

COLOURS = {k: v[0] for k, v in UI.OFFENCE.items()}        # P15: one palette for every screen (src/ui/style.py)
T = {
    "overview": ("Overview", "అవలోకనం"),
    "footer": ("Department test data: accused pseudonymised, personal details masked", "శాఖ పరీక్షా డేటా: నిందితుల పేర్లు మారుపేర్లతో, వ్యక్తిగత వివరాలు మరుగుపరచబడ్డాయి"),
    "cases": ("Cases", "కేసులు"), "litres": ("Litres seized", "స్వాధీనం చేసిన లీటర్లు"), "kg": ("Kg seized", "స్వాధీనం చేసిన కిలోలు"),
    "vehicles": ("Vehicles", "వాహనాలు"), "arrested": ("Arrested / to be arrested", "అరెస్టు / అరెస్టు చేయాల్సినవారు"),
    "tab_h": ("Ranked hotspots", "ర్యాంక్ చేసిన హాట్‌స్పాట్‌లు"), "tab_s": ("Cases and seizures", "కేసులు, స్వాధీనాలు"),
    "tab_c": ("Section consistency", "సెక్షన్ల ఏకరూపత"), "tab_p": ("Repeat accused and risk", "పునరావృత నిందితులు, రిస్క్"),
    "top_of": ("Top {a} of {b} hotspots — at least 5 cases of one offence type within 1 km, as of {d}",
               "{b} హాట్‌స్పాట్‌లలో మొదటి {a} — 1 కి.మీ. లోపు ఒకే నేర రకానికి కనీసం 5 కేసులు, {d} నాటికి"),
    "rank_note": ("Ranked by recency (half-life 180 days) and offence type. A hotspot is a prompt for patrol planning, not evidence. The numbered circles are the ranks in the table.",
                  "ఇటీవలి కేసులు (అర్ధ-జీవితం 180 రోజులు), నేర రకం ఆధారంగా ర్యాంక్ చేయబడ్డాయి. హాట్‌స్పాట్ గస్తీ ప్రణాళికకు సూచన మాత్రమే, సాక్ష్యం కాదు. వృత్తాల్లోని సంఖ్యలు పట్టికలోని ర్యాంకులు."),
    "offline": ("Offline map (no internet needed)", "ఆఫ్‌లైన్ మ్యాప్ (ఇంటర్నెట్ అవసరం లేదు)"),
    "no_hotspot": ("No hotspot lies wholly inside this jurisdiction.", "ఈ పరిధిలో పూర్తిగా ఉన్న హాట్‌స్పాట్ లేదు."),
    "by_station": ("By station", "స్టేషన్ వారీగా"), "by_offence": ("By offence type", "నేర రకం వారీగా"), "per_month": ("Cases per month", "నెలవారీ కేసులు"),
    "how_charged": ("How each offence type was charged — what officers charged in 2025, after normalising how sections are written",
                    "ప్రతి నేర రకానికి నమోదైన అభియోగాలు — 2025లో అధికారులు నమోదు చేసినవి, సెక్షన్ల రాత పద్ధతిని ఏకరూపం చేసిన తర్వాత"),
    "review_note": ("Patterns are what officers charged, after normalising the spelling of sections. A difference is for legal-cell review, not an error.",
                    "ఇవి అధికారులు నమోదు చేసిన అభియోగాలు (సెక్షన్ల రాతను ఏకరూపం చేసిన తర్వాత). తేడా న్యాయ విభాగం సమీక్ష కోసం మాత్రమే, తప్పు కాదు."),
    "own_practice": ("How {j} charged each offence type — what officers charged, all dates",
                     "{j} లో ప్రతి నేర రకానికి నమోదైన అభియోగాలు — అధికారులు నమోదు చేసినవి, అన్ని తేదీలు"),
    "differs": ("Stations whose usual charge differs from the common one: {n} — for legal-cell review",
                "సాధారణ అభియోగానికి భిన్నంగా నమోదు చేసే స్టేషన్లు: {n} — న్యాయ విభాగం సమీక్ష కోసం"),
    "rare": ("{n} cases in this jurisdiction carry a charge used in fewer than 10% of 2025 cases of the same offence type.",
             "ఈ పరిధిలో {n} కేసుల్లో, అదే నేర రకానికి 2025 కేసుల్లో 10% కంటే తక్కువగా వాడిన అభియోగం ఉంది."),
    "repeat": ("Repeat accused in this jurisdiction: {n} — pseudonymised records", "ఈ పరిధిలో పునరావృత నిందితులు: {n} — మారుపేర్లతో ఉన్న రికార్డులు"),
    "repeat_note": ("Accused are pseudonymised by the Department (\"Test Accused-N\"). Two entries count as one person only when the id, village and mandal are all the same. "
                    "{n} cases carry a placeholder id (4, 7 or 23); those entries are never linked.",
                    "నిందితుల పేర్లను శాఖ మారుపేర్లతో మార్చింది (\"Test Accused-N\"). ఐడీ, గ్రామం, మండలం మూడూ ఒకటైతేనే రెండు నమోదులను ఒకే వ్యక్తిగా లెక్కిస్తాం. "
                    "{n} కేసుల్లో ప్లేస్‌హోల్డర్ ఐడీ (4, 7 లేదా 23) ఉంది; వాటిని ఎప్పుడూ అనుసంధానించం."),
    "m_again": ("In another case within 12 months", "12 నెలల్లో మరో కేసులో"), "m_people": ("People counted", "లెక్కించిన వ్యక్తులు"),
    "m_none": ("Accuracy of flagging no one", "ఎవరినీ గుర్తించకపోతే వచ్చే ఖచ్చితత్వం"),
    "guardrail": ("Risk guardrail: because about 9 in 10 people do not reappear within 12 months, a model that flags no one is already about 90% accurate. "
                  "Accuracy alone would mislead; risk must be reported with recall and ROC-AUC. No risk score is shown on the test data: only first cases up to {d} have 12 months of follow-up.",
                  "రిస్క్ జాగ్రత్త: దాదాపు 10 మందిలో 9 మంది 12 నెలల్లో మళ్లీ కనిపించరు కాబట్టి, ఎవరినీ గుర్తించని నమూనా కూడా సుమారు 90% ఖచ్చితత్వం చూపుతుంది. "
                  "ఖచ్చితత్వం ఒక్కటే తప్పుదారి పట్టిస్తుంది; రిస్క్‌ను రీకాల్, ROC-AUC తో నివేదించాలి. పరీక్షా డేటాపై రిస్క్ స్కోరు చూపడం లేదు: {d} వరకు నమోదైన మొదటి కేసులకే 12 నెలల పరిశీలన ఉంది."),
    "ranked": ("Ranked hotspots", "ర్యాంక్ చేసిన హాట్‌స్పాట్‌లు"), "offence": ("Offence type", "నేర రకం"), "all_types": ("All offence types", "అన్ని నేర రకాలు"),
    "show": ("Show", "చూపించు"), "all": ("all", "అన్నీ"),
    "n_in": ("{n} hotspots in {j} — at least 5 cases of one offence type within 1 km (rule fixed in advance)",
             "{j} లో {n} హాట్‌స్పాట్‌లు — 1 కి.మీ. లోపు ఒకే నేర రకానికి కనీసం 5 కేసులు (నియమం ముందే నిర్ణయించబడింది)"),
    "hs_note": ("Ranked by recency (half-life 180 days) and offence type; parameters fixed before the 2026 cases were scored. Points are the register's own coordinates. "
                "A hotspot is a prompt for patrol planning, not evidence.",
                "ఇటీవలి కేసులు (అర్ధ-జీవితం 180 రోజులు), నేర రకం ఆధారంగా ర్యాంక్; పరామితులు 2026 కేసులను లెక్కించక ముందే నిర్ణయించబడ్డాయి. బిందువులు రిజిస్టర్‌లోని అక్షాంశ, రేఖాంశాలు. "
                "హాట్‌స్పాట్ గస్తీ ప్రణాళికకు సూచన మాత్రమే, సాక్ష్యం కాదు."),
    # table columns
    "c_rank": ("Rank", "ర్యాంక్"), "c_hotspot": ("Hotspot", "హాట్‌స్పాట్"), "c_cases": ("Cases", "కేసులు"), "c_recent": ("Last 90 days", "గత 90 రోజులు"),
    "c_priority": ("Priority", "ప్రాధాన్యత"), "c_locality": ("Locality", "ప్రాంతం"), "c_stations": ("Stations", "స్టేషన్లు"), "c_first": ("First case", "మొదటి కేసు"),
    "c_last": ("Last case", "చివరి కేసు"), "c_note": ("Note", "గమనిక"), "wide": ("wide area", "విస్తృత ప్రాంతం"), "c_station": ("Station", "స్టేషన్"),
    "c_litres": ("Litres", "లీటర్లు"), "c_kg": ("Kg", "కిలోలు"), "c_arr": ("Arrested", "అరెస్టు"), "c_toarr": ("To be arrested", "అరెస్టు చేయాల్సినవారు"),
    "c_month": ("Month", "నెల"), "c_sections": ("Sections charged (section level)", "నమోదైన సెక్షన్లు (సెక్షన్ స్థాయి)"), "c_2025": ("Cases 2025", "2025 కేసులు"),
    "c_share": ("Share 2025", "2025 వాటా"), "c_all": ("Cases, all dates", "మొత్తం కేసులు"), "c_st_mostly": ("Station mostly charges", "స్టేషన్ ఎక్కువగా నమోదు చేసేది"),
    "c_sh": ("Share", "వాటా"), "c_most": ("Most stations charge", "ఎక్కువ స్టేషన్లు నమోదు చేసేది"), "c_st_share": ("Station's share of that", "దానిలో స్టేషన్ వాటా"),
    "last90": ("in the last 90 days", "గత 90 రోజుల్లో"),
    # P16: the Department's own forms, pre-filled from the register
    "f_head": ("Department forms — pre-filled from the register", "శాఖ ఫారాలు — రిజిస్టర్ నుండి ముందుగా నింపబడినవి"),
    "f_note": ("Only what the register holds is filled, each value with its source. Everything else is left for the officer. Sections are the ones the officer charged.",
               "రిజిస్టర్‌లో ఉన్నవి మాత్రమే నింపబడతాయి; ప్రతి విలువకు మూలం చూపబడుతుంది. మిగతావి అధికారి నింపాలి. సెక్షన్లు అధికారి నమోదు చేసినవే."),
    "f_pick": ("Form", "ఫారం"),
    "f_fir": ("FIR (s.173 BNSS)", "ఎఫ్‌ఐఆర్ (సె.173 బీఎన్‌ఎస్‌ఎస్)"), "f_chargesheet": ("Charge sheet", "ఛార్జ్ షీట్"),
    "f_vehicle": ("Vehicle confiscation proposal", "వాహన జప్తు ప్రతిపాదన"),
    "f_destruction": ("I.D. liquor destruction proposal", "నాటు సారా ధ్వంస ప్రతిపాదన"),
    "f_tab": ("I.D. liquor destruction proposal", "నాటు సారా ధ్వంస ప్రతిపాదన"),
    "f_from": ("Period — from", "కాలం — నుండి"), "f_to": ("Period — to", "కాలం — వరకు"),
    "f_counts": ("{n} fields · {a} pre-filled · {b} for the officer · {c} never pre-filled (sensitive)",
                 "{n} ఫీల్డులు · {a} ముందుగా నింపినవి · {b} అధికారి నింపాల్సినవి · {c} ఎప్పుడూ నింపనివి (సున్నితమైనవి)"),
    "f_generate": ("Generate the form (.docx)", "ఫారం తయారు చేయి (.docx)"), "f_download": ("Download .docx", ".docx డౌన్‌లోడ్"),
    "f_logged": ("Generated and recorded as audit entry {n} (counts only, no content).", "తయారైంది; ఆడిట్ ఎంట్రీ {n}గా నమోదైంది (సంఖ్యలు మాత్రమే, విషయం కాదు)."),
    "f_layout_dept": ("Layout: the Department's own form, filled in place.", "రూపం: శాఖ సొంత ఫారం, అందులోనే నింపబడింది."),
    "f_layout_rebuilt": ("Layout: rebuilt with the form's items in order (the Department's blank form is not on this computer).",
                         "రూపం: ఫారంలోని అంశాల క్రమంలో తిరిగి నిర్మించబడింది (శాఖ ఖాళీ ఫారం ఈ కంప్యూటర్‌లో లేదు)."),
    "f_field": ("Field", "ఫీల్డ్"), "f_value": ("Value", "విలువ"), "f_source": ("Source", "మూలం"),
    "f_blank": ("to be filled by officer", "అధికారి నింపాలి"), "f_never": ("not pre-filled: sensitive", "ముందుగా నింపబడదు: సున్నితం"),
    "f_none": ("No I.D. liquor case of this station falls in this period.", "ఈ కాలంలో ఈ స్టేషన్‌కు నాటు సారా కేసులు లేవు."),
    "f_rows": ("{n} I.D. liquor cases · {l} litres in total (the sum of the rows)", "{n} నాటు సారా కేసులు · మొత్తం {l} లీటర్లు (వరుసల మొత్తం)"),
    "f_period_bad": ("Choose a period: the start date must not be after the end date.", "కాలాన్ని ఎంచుకోండి: ప్రారంభ తేదీ ముగింపు తేదీ తర్వాత ఉండకూడదు."),
}


def L(key: str, lang: str, **kw) -> str:
    s = T[key][1 if lang == "te" else 0]
    return s.format(**kw) if kw else s


@st.cache_data(show_spinner=False)
def _overview(user_id: str, store: str, mtime: float):
    from src import service as S
    return S.overview(S.demo_user(user_id))


def offline_figure(clusters: list[dict], stations: list[dict] | None = None, title: str | None = None, wide: bool = False):
    """The ranked hotspots drawn with no network (shared implementation in src/ui/style.py)."""
    return UI.offline_map(clusters, stations, None, title, figsize=(14, 5.6) if wide else (7.6, 5.8), fs=1.2 if wide else 1.25)


@st.cache_data(show_spinner=False, ttl=600, max_entries=64)
def _offline_png(clusters: list[dict], stations: list[dict], wide: bool) -> bytes:
    """P17a: the offline map as a PNG, cached on what it draws. Same figure and same rendering as st.pyplot used (dpi 200, tight box)."""
    import io

    import matplotlib.pyplot as plt
    fig = offline_figure(clusters, stations, wide=wide)
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=200, bbox_inches="tight")
    plt.close(fig)
    return buf.getvalue()


def _stations_in_scope(S, user) -> list[dict]:
    return [{"station": v["station"], "lat": v["lat"], "lon": v["lon"]} for k, v in S._jur().items() if k in user.stations]


def _map(S, user, clusters: list[dict], lang: str, height: int = 480, key: str = "m", wide: bool = False):
    if not clusters:
        st.markdown(UI.empty(L("no_hotspot", lang)), unsafe_allow_html=True)
        return
    st.markdown(UI.legend(list(dict.fromkeys(c["offence"] for c in clusters))), unsafe_allow_html=True)
    # P15: the offline map is the default; the interactive map needs internet (its scripts and tiles are fetched online)
    offline = st.toggle(L("offline", lang), value=os.environ.get("UFIR_OFFLINE_MAP", "1") != "0", key=f"off_{key}")
    if offline:
        st.image(_offline_png(clusters, _stations_in_scope(S, user), wide), width="stretch")      # P17a: drawn once, then served from the cache
        return
    import folium
    lat = sum(c["lat"] for c in clusters) / len(clusters)
    lon = sum(c["lon"] for c in clusters) / len(clusters)
    m = folium.Map(location=[lat, lon], zoom_start=10, control_scale=True)
    for c in clusters:
        col = UI.offence_colour(c["offence"])
        tip = (f"#{c.get('rank_in_scope', c['rank'])} {c['cluster_id']} · {c['offence']} · {c['n_cases']} {L('cases', lang)}, {c['n_recent']} {L('last90', lang)} · "
               f"{', '.join(c['localities'][:2])} · {c['first']} → {c['last']}")
        folium.Circle([c["lat"], c["lon"]], radius=max(600, min(c["radius_km"], 2.0) * 1000 + 300), color=col, weight=2, fill=True, fill_opacity=0.15,
                      tooltip=tip).add_to(m)
        folium.Marker([c["lat"], c["lon"]], tooltip=tip, icon=folium.DivIcon(html=(
            f'<div style="background:{col};color:#fff;border-radius:11px;width:22px;height:22px;line-height:22px;text-align:center;'
            f'font-size:11px;font-weight:700;margin:-11px 0 0 -11px">{c.get("rank_in_scope", c["rank"])}</div>'))).add_to(m)
    m.fit_bounds([[min(c["lat"] for c in clusters), min(c["lon"] for c in clusters)], [max(c["lat"] for c in clusters), max(c["lon"] for c in clusters)]])
    page = m.get_root().render()        # our own map of our own aggregates (not user-supplied HTML)
    if hasattr(st, "iframe"):
        st.iframe(page, height=height)
    else:
        import streamlit.components.v1 as components
        components.html(page, height=height)


def _hotspot_table(clusters: list[dict], lang: str) -> str:
    df = pd.DataFrame([{L("c_rank", lang): c.get("rank_in_scope", c["rank"]), L("c_hotspot", lang): c["cluster_id"], L("offence", lang): UI.offence_chip(c["offence"]),
                        L("c_cases", lang): c["n_cases"], L("c_recent", lang): c["n_recent"], L("c_priority", lang): round(c["priority"], 1),
                        L("c_locality", lang): ", ".join(c["localities"][:2]), L("c_stations", lang): ", ".join(c["stations"]),
                        L("c_first", lang): c["first"], L("c_last", lang): c["last"],
                        L("c_note", lang): f'<span class="pill">{L("wide", lang)}</span>' if c["wide_area"] else ""} for c in clusters])
    return UI.table(df, numeric=(L("c_cases", lang), L("c_recent", lang), L("c_priority", lang)), html_cols=(L("offence", lang), L("c_note", lang)),
                    rank_col=L("c_rank", lang), height=560)


def _tbl(df, lang: str, offence_col: bool = True, height: int | None = None) -> None:
    """Small table as styled HTML; the offence-type column gets its colour + shape chip."""
    oc = L("offence", lang)
    html_cols = ()
    if offence_col and oc in df.columns:
        df = df.copy(); df[oc] = [UI.offence_chip(v) for v in df[oc]]; html_cols = (oc,)
    st.markdown(UI.table(df, html_cols=html_cols, height=height), unsafe_allow_html=True)


def page_overview(S, user, store_path: str, lang: str = "en", scope_label: str | None = None):
    o = _overview(user.user_id, store_path, os.path.getmtime(store_path))
    scope = scope_label or o["scope"]
    st.subheader(f"{L('overview', lang)} — {scope}")
    t = o["total"]
    a, b, c, d, e = st.columns(5)
    a.metric(L("cases", lang), f"{t['cases']:,.0f}")
    b.metric(L("litres", lang), f"{t['litres']:,.0f}")
    c.metric(L("kg", lang), f"{t['kgs']:,.0f}")
    d.metric(L("vehicles", lang), f"{t['vehicles']:,.0f}")
    e.metric(L("arrested", lang), f"{t['arrested']:,.0f} / {t['to_be_arrested']:,.0f}")
    si = user.role == "SI"                                              # P16: an SI also gets the destruction proposal for the own station
    tab_h, tab_s, tab_c, tab_p, *tab_f = st.tabs([L("tab_h", lang), L("tab_s", lang), L("tab_c", lang), L("tab_p", lang)] + ([L("f_tab", lang)] if si else []))
    if si:
        with tab_f[0]:
            destruction_panel(S, user, [x["key"] for x in o["by_month"]], lang)
    with tab_h:
        h = o["hotspots"]
        st.markdown("**" + L("top_of", lang, a=len(h["clusters"]), b=h["total"], d=h["as_of"] or "—") + "**")
        st.caption(L("rank_note", lang))
        left, right = st.columns([5, 6])
        with left:
            _map(S, user, h["clusters"], lang, key="ov")
        if h["clusters"]:
            right.markdown(_hotspot_table(h["clusters"], lang), unsafe_allow_html=True)
    with tab_s:
        l, r = st.columns(2)
        ds = pd.DataFrame([{L("c_station", lang): x["key"], L("c_cases", lang): x["cases"], L("c_litres", lang): x["litres"], L("c_kg", lang): x["kgs"],
                            L("vehicles", lang): x["vehicles"], L("c_arr", lang): x["arrested"], L("c_toarr", lang): x["to_be_arrested"]} for x in o["by_station"]])
        l.markdown(f"**{L('by_station', lang)}**")
        with l:
            _tbl(ds, lang)
        do = pd.DataFrame([{L("offence", lang): x["key"], L("c_cases", lang): x["cases"], L("c_litres", lang): x["litres"], L("c_kg", lang): x["kgs"]} for x in o["by_offence"]])
        r.markdown(f"**{L('by_offence', lang)}**")
        with r:
            _tbl(do, lang, height=420)
        dm = pd.DataFrame([{L("c_month", lang): x["key"], L("c_cases", lang): x["cases"]} for x in o["by_month"]])
        if len(dm):
            st.markdown(f"**{L('per_month', lang)}**")
            st.bar_chart(dm, x=L("c_month", lang), y=L("c_cases", lang), height=240, color=UI.NAVY)
    with tab_c:
        cv = o["consistency"]
        st.markdown(f"**{L('how_charged', lang)}**")
        st.caption(L("review_note", lang))
        pr = pd.DataFrame([{L("offence", lang): p["offence_type"], L("c_sections", lang): p["pattern"], L("c_2025", lang): p["cases_2025"],
                            L("c_share", lang): f"{100 * p['share_2025']:.0f}%", L("c_all", lang): p["cases_all"]}
                           for p in cv["practice"] if p["cases_2025"] >= 10])
        _tbl(pr, lang, height=330)
        # how the stations in scope charged each offence type (all rows, not only the ones that differ)
        own = pd.DataFrame([{L("c_station", lang): s["station"], L("offence", lang): s["offence_type"], L("c_cases", lang): s["cases"],
                             L("c_st_mostly", lang): s["top_pattern"], L("c_sh", lang): f"{100 * s['top_share']:.0f}%",
                             L("c_most", lang): s["overall_pattern"]} for s in sorted(cv["stations"], key=lambda s: (s["station"], -s["cases"]))])
        if user.role == "HQ":
            with st.expander(L("own_practice", lang, j=scope)):
                _tbl(own, lang, height=420)
        elif len(own):
            st.markdown("**" + L("own_practice", lang, j=scope) + "**")
            _tbl(own, lang)
        diff = [s for s in cv["stations"] if s["differs"]]
        st.markdown("**" + L("differs", lang, n=len(diff)) + "**")
        if diff:
            _tbl(pd.DataFrame([{L("c_station", lang): s["station"], L("offence", lang): s["offence_type"], L("c_cases", lang): s["cases"],
                                        L("c_st_mostly", lang): s["top_pattern"], L("c_sh", lang): f"{100 * s['top_share']:.0f}%",
                                        L("c_most", lang): s["overall_pattern"], L("c_st_share", lang): f"{100 * s['share_of_overall_pattern']:.0f}%"} for s in diff]), lang)
        st.caption(L("rare", lang, n=f"{cv['cases_flagged_in_scope']:,}"))
    with tab_p:
        st.markdown("**" + L("repeat", lang, n=f"{o['repeat_accused_in_scope']:,}") + "**")
        st.caption(L("repeat_note", lang, n=f"{o['cases_with_placeholder_id']:,}"))
        br = o.get("base_rate") or {}
        if br:
            x, y, z = st.columns(3)
            x.metric(L("m_again", lang), f"{br['base_rate_pct']}%")
            y.metric(L("m_people", lang), f"{br['persons_first_seen_with_12_months_follow_up']:,}")
            z.metric(L("m_none", lang), f"{br['flag_no_one_accuracy_pct']}%")
            st.warning(L("guardrail", lang, d=html.escape(br["last_first_case_date_counted"])))


@st.cache_data(show_spinner=False)
def _ranked(user_id: str, store: str, mtime: float, offence):
    from src import service as S
    return S.ranked_hotspots(S.demo_user(user_id), offence)


def page_hotspots(S, user, store_path: str, lang: str = "en", scope_label: str | None = None):
    st.subheader(L("ranked", lang))
    allr = _ranked(user.user_id, store_path, os.path.getmtime(store_path), None)
    types = sorted({c["offence"] for c in allr["clusters"]})
    a, b = st.columns([2, 1])
    off = a.selectbox(L("offence", lang), [None] + types, format_func=lambda o: L("all_types", lang) if o is None else o)
    top = b.selectbox(L("show", lang), [10, 20, 50, "all"], index=1, format_func=lambda v: L("all", lang) if v == "all" else str(v))
    cl = [c for c in allr["clusters"] if off is None or c["offence"] == off]
    shown = cl if top == "all" else cl[:top]
    st.markdown("**" + L("n_in", lang, n=len(cl), j=scope_label or user.jurisdiction) + "**")
    st.caption(L("hs_note", lang))
    left, right = st.columns([5, 7])
    with left:
        _map(S, user, shown, lang, height=540, key="hs")
    if shown:
        right.markdown(_hotspot_table(shown, lang), unsafe_allow_html=True)      # eleven columns: scrolls sideways inside its frame


# ------------------------------------------------------------------------------------------------ P16: Department forms
DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def _form_panel(S, user, lang: str, form: str, key: str, **kw):
    """Preview (every field, its value or blank, its source) and the .docx. Generating writes one audit entry; the preview none."""
    pv = S.form_preview(user, form, **kw)
    if pv.get("restricted") or pv.get("error") or "fields" not in pv:
        st.markdown(UI.empty(str(pv.get("error") or pv.get("message") or L("f_none", lang))), unsafe_allow_html=True)
        return
    c = pv["counts"]
    if form == "destruction":
        if not pv["n_rows"]:
            st.markdown(UI.empty(L("f_none", lang)), unsafe_allow_html=True)
            return
        total = next(f["value"] for f in pv["fields"] if f["key"] == "total.litres")
        st.markdown("**" + L("f_rows", lang, n=pv["n_rows"], l=total) + "**")
    st.caption(L("f_counts", lang, n=c["fields"], a=c["filled"], b=c["blank"], c=c["never"]))
    a, b = st.columns([1, 3])
    skey = f"form_{key}"
    if a.button(L("f_generate", lang), key=f"fg_{key}", type="primary", width="stretch"):
        st.session_state[skey] = S.generate_form(user, form, **kw)
    out = st.session_state.get(skey)
    if out and out.get("docx"):
        a.download_button(L("f_download", lang), out["docx"], file_name=out["filename"], mime=DOCX_MIME, key=f"fd_{key}", width="stretch")
        b.success(L("f_logged", lang, n=f"{out['audit_seq']:,}") + " " + L("f_layout_dept" if out["layout"] == "department" else "f_layout_rebuilt", lang))
    pill = {"blank": f'<span class="pill">{html.escape(L("f_blank", lang))}</span>', "never": f'<span class="pill">{html.escape(L("f_never", lang))}</span>'}
    df = pd.DataFrame([{L("f_field", lang): f["label"], L("f_value", lang): html.escape(f["value"]) if f["status"] == "filled" else pill[f["status"]],
                        L("f_source", lang): f["source"] or "—"} for f in pv["fields"]])
    st.markdown(UI.table(df, html_cols=(L("f_value", lang),), height=520), unsafe_allow_html=True)


def case_forms_panel(S, user, case_id: str, lang: str = "en"):
    """Case page: FIR, charge sheet, and vehicle confiscation when the case has a vehicle."""
    forms = S.case_forms(user, case_id).get("forms") or []
    if not forms:
        return
    st.markdown(UI.section(L("f_head", lang)), unsafe_allow_html=True)
    st.caption(L("f_note", lang))
    form = st.radio(L("f_pick", lang), forms, horizontal=True, format_func=lambda k: L("f_" + k, lang), key=f"fp_{case_id}") if len(forms) > 1 else forms[0]
    _form_panel(S, user, lang, form, f"{form}_{case_id}", case_id=case_id)


def destruction_panel(S, user, months: list[str], lang: str = "en"):
    """SI overview: the I.D. liquor destruction proposal for the SI's own station and a chosen period."""
    import calendar
    import datetime as dt
    st.caption(L("f_note", lang))
    last = max(months) if months else dt.date.today().strftime("%Y-%m")
    y, m = int(last[:4]), int(last[5:7])
    a, b, _ = st.columns([1, 1, 2])
    start = a.date_input(L("f_from", lang), dt.date(y, m, 1), key="fd_from", format="DD-MM-YYYY")
    end = b.date_input(L("f_to", lang), dt.date(y, m, calendar.monthrange(y, m)[1]), key="fd_to", format="DD-MM-YYYY")
    if start > end:
        st.markdown(UI.empty(L("f_period_bad", lang)), unsafe_allow_html=True)
        return
    _form_panel(S, user, lang, "destruction", f"destruction_{user.station}_{start}_{end}", station=user.station, start=start.isoformat(), end=end.isoformat())
