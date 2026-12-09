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

COLOURS = {"Illicitly Distilled - Liquor": "#b42318", "Fermented Jaggery Wash": "#b54708", "Duty Paid - Liquor": "#175cd3",
           "Public Consumption": "#667085", "Non-Duty Paid - Liquor": "#6941c6", "Dry Ganja": "#067647"}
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
}


def L(key: str, lang: str, **kw) -> str:
    s = T[key][1 if lang == "te" else 0]
    return s.format(**kw) if kw else s


@st.cache_data(show_spinner=False)
def _overview(user_id: str, store: str, mtime: float):
    from src import service as S
    return S.overview(S.demo_user(user_id))


def offline_figure(clusters: list[dict], stations: list[dict] | None = None, title: str | None = None):
    """The ranked hotspots drawn with no network: numbered circles at the cluster centres, station names for orientation."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(10, 6.2), dpi=110)
    for s in stations or []:
        ax.plot(s["lon"], s["lat"], marker="s", ms=5, color="#98a2b3", zorder=1)
        ax.annotate(s["station"], (s["lon"], s["lat"]), xytext=(0, -11), textcoords="offset points", ha="center", fontsize=7, style="italic", color="#667085", zorder=1)
    for c in sorted(clusters, key=lambda c: -c["n_cases"]):
        col = COLOURS.get(c["offence"], "#344054")
        ax.scatter(c["lon"], c["lat"], s=70 + 6 * min(c["n_cases"], 100), color=col, alpha=0.25, edgecolor=col, linewidth=1.2, zorder=2)
    placed = []
    for c in sorted(clusters, key=lambda c: c.get("rank_in_scope", c["rank"])):
        col = COLOURS.get(c["offence"], "#344054")
        # two hotspots of different offence types can share a spot: nudge the later number so both ranks stay readable
        k = sum(1 for (x, y) in placed if abs(x - c["lon"]) < 0.012 and abs(y - c["lat"]) < 0.012)
        placed.append((c["lon"], c["lat"]))
        ax.annotate(str(c.get("rank_in_scope", c["rank"])), (c["lon"], c["lat"]), xytext=(13 * k, 9 * k), textcoords="offset points", ha="center", va="center",
                    fontsize=8, fontweight="bold", color=col, zorder=4, bbox=dict(boxstyle="round,pad=0.15", fc="white", ec=col, lw=0.6, alpha=0.9))
    seen = sorted({c["offence"] for c in clusters})
    ax.legend(handles=[plt.Line2D([], [], marker="o", ls="", color=COLOURS.get(o, "#344054"), label=o) for o in seen], loc="upper left", fontsize=8, frameon=False)
    ax.set_xlabel("Longitude"); ax.set_ylabel("Latitude"); ax.grid(True, color="#eaecf0", linewidth=0.6); ax.set_aspect(1.04)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    if title:
        ax.set_title(title, fontsize=10, loc="left")
    fig.tight_layout()
    return fig


def _stations_in_scope(S, user) -> list[dict]:
    return [{"station": v["station"], "lat": v["lat"], "lon": v["lon"]} for k, v in S._jur().items() if k in user.stations]


def _map(S, user, clusters: list[dict], lang: str, height: int = 480, key: str = "m"):
    if not clusters:
        st.info(L("no_hotspot", lang))
        return
    offline = st.toggle(L("offline", lang), value=os.environ.get("UFIR_OFFLINE_MAP", "") == "1", key=f"off_{key}")
    if offline:
        st.pyplot(offline_figure(clusters, _stations_in_scope(S, user)), width="stretch")
        return
    import folium
    lat = sum(c["lat"] for c in clusters) / len(clusters)
    lon = sum(c["lon"] for c in clusters) / len(clusters)
    m = folium.Map(location=[lat, lon], zoom_start=10, control_scale=True)
    for c in clusters:
        col = COLOURS.get(c["offence"], "#344054")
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


def _hotspot_table(clusters: list[dict], lang: str) -> pd.DataFrame:
    return pd.DataFrame([{L("c_rank", lang): c.get("rank_in_scope", c["rank"]), L("c_hotspot", lang): c["cluster_id"], L("offence", lang): c["offence"],
                          L("c_cases", lang): c["n_cases"], L("c_recent", lang): c["n_recent"], L("c_priority", lang): c["priority"],
                          L("c_locality", lang): ", ".join(c["localities"][:2]), L("c_stations", lang): ", ".join(c["stations"]),
                          L("c_first", lang): c["first"], L("c_last", lang): c["last"], L("c_note", lang): L("wide", lang) if c["wide_area"] else ""} for c in clusters])


def page_overview(S, user, store_path: str, lang: str = "en"):
    o = _overview(user.user_id, store_path, os.path.getmtime(store_path))
    st.subheader(f"{L('overview', lang)} — {o['scope']}")
    st.caption(L("footer", lang))
    t = o["total"]
    a, b, c, d, e = st.columns(5)
    a.metric(L("cases", lang), f"{t['cases']:,.0f}")
    b.metric(L("litres", lang), f"{t['litres']:,.0f}")
    c.metric(L("kg", lang), f"{t['kgs']:,.0f}")
    d.metric(L("vehicles", lang), f"{t['vehicles']:,.0f}")
    e.metric(L("arrested", lang), f"{t['arrested']:,.0f} / {t['to_be_arrested']:,.0f}")
    tab_h, tab_s, tab_c, tab_p = st.tabs([L("tab_h", lang), L("tab_s", lang), L("tab_c", lang), L("tab_p", lang)])
    with tab_h:
        h = o["hotspots"]
        st.markdown("**" + L("top_of", lang, a=len(h["clusters"]), b=h["total"], d=h["as_of"] or "—") + "**")
        st.caption(L("rank_note", lang))
        _map(S, user, h["clusters"], lang, key="ov")
        if h["clusters"]:
            st.dataframe(_hotspot_table(h["clusters"], lang), hide_index=True, width="stretch")
    with tab_s:
        l, r = st.columns(2)
        ds = pd.DataFrame([{L("c_station", lang): x["key"], L("c_cases", lang): x["cases"], L("c_litres", lang): x["litres"], L("c_kg", lang): x["kgs"],
                            L("vehicles", lang): x["vehicles"], L("c_arr", lang): x["arrested"], L("c_toarr", lang): x["to_be_arrested"]} for x in o["by_station"]])
        l.markdown(f"**{L('by_station', lang)}**")
        l.dataframe(ds, hide_index=True, width="stretch")
        do = pd.DataFrame([{L("offence", lang): x["key"], L("c_cases", lang): x["cases"], L("c_litres", lang): x["litres"], L("c_kg", lang): x["kgs"]} for x in o["by_offence"]])
        r.markdown(f"**{L('by_offence', lang)}**")
        r.dataframe(do, hide_index=True, width="stretch", height=320)
        dm = pd.DataFrame([{L("c_month", lang): x["key"], L("c_cases", lang): x["cases"]} for x in o["by_month"]])
        if len(dm):
            st.markdown(f"**{L('per_month', lang)}**")
            st.bar_chart(dm, x=L("c_month", lang), y=L("c_cases", lang), height=220)
    with tab_c:
        cv = o["consistency"]
        st.markdown(f"**{L('how_charged', lang)}**")
        st.caption(L("review_note", lang))
        pr = pd.DataFrame([{L("offence", lang): p["offence_type"], L("c_sections", lang): p["pattern"], L("c_2025", lang): p["cases_2025"],
                            L("c_share", lang): f"{100 * p['share_2025']:.0f}%", L("c_all", lang): p["cases_all"]}
                           for p in cv["practice"] if p["cases_2025"] >= 10])
        st.dataframe(pr, hide_index=True, width="stretch", height=280)
        # how the stations in scope charged each offence type (all rows, not only the ones that differ)
        own = pd.DataFrame([{L("c_station", lang): s["station"], L("offence", lang): s["offence_type"], L("c_cases", lang): s["cases"],
                             L("c_st_mostly", lang): s["top_pattern"], L("c_sh", lang): f"{100 * s['top_share']:.0f}%",
                             L("c_most", lang): s["overall_pattern"]} for s in sorted(cv["stations"], key=lambda s: (s["station"], -s["cases"]))])
        if user.role == "HQ":
            with st.expander(L("own_practice", lang, j=o["scope"])):
                st.dataframe(own, hide_index=True, width="stretch")
        elif len(own):
            st.markdown("**" + L("own_practice", lang, j=o["scope"]) + "**")
            st.dataframe(own, hide_index=True, width="stretch")
        diff = [s for s in cv["stations"] if s["differs"]]
        st.markdown("**" + L("differs", lang, n=len(diff)) + "**")
        if diff:
            st.dataframe(pd.DataFrame([{L("c_station", lang): s["station"], L("offence", lang): s["offence_type"], L("c_cases", lang): s["cases"],
                                        L("c_st_mostly", lang): s["top_pattern"], L("c_sh", lang): f"{100 * s['top_share']:.0f}%",
                                        L("c_most", lang): s["overall_pattern"], L("c_st_share", lang): f"{100 * s['share_of_overall_pattern']:.0f}%"} for s in diff]),
                         hide_index=True, width="stretch")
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


def page_hotspots(S, user, store_path: str, lang: str = "en"):
    st.subheader(L("ranked", lang))
    st.caption(L("footer", lang))
    allr = _ranked(user.user_id, store_path, os.path.getmtime(store_path), None)
    types = sorted({c["offence"] for c in allr["clusters"]})
    a, b = st.columns([2, 1])
    off = a.selectbox(L("offence", lang), [None] + types, format_func=lambda o: L("all_types", lang) if o is None else o)
    top = b.selectbox(L("show", lang), [10, 20, 50, "all"], index=1, format_func=lambda v: L("all", lang) if v == "all" else str(v))
    cl = [c for c in allr["clusters"] if off is None or c["offence"] == off]
    shown = cl if top == "all" else cl[:top]
    st.markdown("**" + L("n_in", lang, n=len(cl), j=user.jurisdiction) + "**")
    st.caption(L("hs_note", lang))
    _map(S, user, shown, lang, height=540, key="hs")
    if shown:
        st.dataframe(_hotspot_table(shown, lang), hide_index=True, width="stretch")
