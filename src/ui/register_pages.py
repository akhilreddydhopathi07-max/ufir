"""Dashboard pages for the Department's test register (P13 items 5, 8 and 9): overview and ranked hotspots.

Used only when the service layer is on a register store (UFIR_STORE=testdata). Everything shown comes from src/service.py,
so the role filter has already been applied; text is already masked in the store.
"""
from __future__ import annotations

import html

import pandas as pd
import streamlit as st

COLOURS = {"Illicitly Distilled - Liquor": "#b42318", "Fermented Jaggery Wash": "#b54708", "Duty Paid - Liquor": "#175cd3",
           "Public Consumption": "#667085", "Non-Duty Paid - Liquor": "#6941c6", "Dry Ganja": "#067647"}


def footer(S):
    st.caption(f"{S.store_info()['label']}")


@st.cache_data(show_spinner=False)
def _overview(user_id: str, store: str, mtime: float):
    from src import service as S
    return S.overview(S.demo_user(user_id))


def _map(clusters: list[dict], height: int = 480, key: str = "m"):
    import folium
    if not clusters:
        st.info("No hotspot lies wholly inside this jurisdiction.")
        return
    lat = sum(c["lat"] for c in clusters) / len(clusters)
    lon = sum(c["lon"] for c in clusters) / len(clusters)
    m = folium.Map(location=[lat, lon], zoom_start=10, control_scale=True)
    for c in clusters:
        col = COLOURS.get(c["offence"], "#344054")
        tip = (f"#{c.get('rank_in_scope', c['rank'])} {c['cluster_id']} · {c['offence']} · {c['n_cases']} cases, {c['n_recent']} in the last 90 days · "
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


def _hotspot_table(clusters: list[dict]) -> pd.DataFrame:
    return pd.DataFrame([{"Rank": c.get("rank_in_scope", c["rank"]), "Hotspot": c["cluster_id"], "Offence type": c["offence"], "Cases": c["n_cases"],
                          "Last 90 days": c["n_recent"], "Priority": c["priority"], "Locality": ", ".join(c["localities"][:2]),
                          "Stations": ", ".join(c["stations"]), "First case": c["first"], "Last case": c["last"],
                          "Note": "wide area" if c["wide_area"] else ""} for c in clusters])


def page_overview(S, user, store_path: str):
    import os
    o = _overview(user.user_id, store_path, os.path.getmtime(store_path))
    st.subheader(f"Overview — {o['scope']}")
    st.caption(o["label"])
    t = o["total"]
    a, b, c, d, e = st.columns(5)
    a.metric("Cases", f"{t['cases']:,.0f}")
    b.metric("Litres seized", f"{t['litres']:,.0f}")
    c.metric("Kg seized", f"{t['kgs']:,.0f}")
    d.metric("Vehicles", f"{t['vehicles']:,.0f}")
    e.metric("Arrested / to be arrested", f"{t['arrested']:,.0f} / {t['to_be_arrested']:,.0f}")
    tab_h, tab_s, tab_c, tab_p = st.tabs(["Ranked hotspots", "Cases and seizures", "Section consistency", "Repeat accused and risk"])
    with tab_h:
        h = o["hotspots"]
        st.markdown(f"**Top {len(h['clusters'])} of {h['total']} hotspots** — at least 5 cases of one offence type within 1 km, as of {h['as_of'] or '—'}")
        st.caption("Ranked by recency (half-life 180 days) and offence type. A hotspot is a prompt for patrol planning, not evidence. "
                   "The numbered circles are the ranks in the table.")
        _map(h["clusters"], key="ov")
        if h["clusters"]:
            st.dataframe(_hotspot_table(h["clusters"]), hide_index=True, width="stretch")
    with tab_s:
        l, r = st.columns(2)
        ds = pd.DataFrame([{"Station": x["key"], "Cases": x["cases"], "Litres": x["litres"], "Kg": x["kgs"], "Vehicles": x["vehicles"],
                            "Arrested": x["arrested"], "To be arrested": x["to_be_arrested"]} for x in o["by_station"]])
        l.markdown("**By station**")
        l.dataframe(ds, hide_index=True, width="stretch")
        do = pd.DataFrame([{"Offence type": x["key"], "Cases": x["cases"], "Litres": x["litres"], "Kg": x["kgs"]} for x in o["by_offence"]])
        r.markdown("**By offence type**")
        r.dataframe(do, hide_index=True, width="stretch", height=320)
        dm = pd.DataFrame([{"Month": x["key"], "Cases": x["cases"]} for x in o["by_month"]])
        if len(dm):
            st.markdown("**Cases per month**")
            st.bar_chart(dm, x="Month", y="Cases", height=220)
    with tab_c:
        cv = o["consistency"]
        st.markdown("**How each offence type was charged** — what officers charged in 2025, after normalising how sections are written")
        st.caption(cv["note"])
        pr = pd.DataFrame([{"Offence type": p["offence_type"], "Sections charged (section level)": p["pattern"], "Cases 2025": p["cases_2025"],
                            "Share 2025": f"{100 * p['share_2025']:.0f}%", "Cases, all dates": p["cases_all"]}
                           for p in cv["practice"] if p["cases_2025"] >= 10])
        st.dataframe(pr, hide_index=True, width="stretch", height=280)
        diff = [s for s in cv["stations"] if s["differs"]]
        st.markdown(f"**Stations whose usual charge differs from the common one: {len(diff)}** — for legal-cell review")
        if diff:
            st.dataframe(pd.DataFrame([{"Station": s["station"], "Offence type": s["offence_type"], "Cases": s["cases"], "Station mostly charges": s["top_pattern"],
                                        "Share": f"{100 * s['top_share']:.0f}%", "Most stations charge": s["overall_pattern"],
                                        "Station's share of that": f"{100 * s['share_of_overall_pattern']:.0f}%"} for s in diff]),
                         hide_index=True, width="stretch")
        st.caption(f"{cv['cases_flagged_in_scope']:,} cases in this jurisdiction carry a charge used in fewer than 10% of 2025 cases of the same offence type.")
    with tab_p:
        st.markdown(f"**Repeat accused in this jurisdiction: {o['repeat_accused_in_scope']:,}** — {o['persons_label']}")
        st.caption("Accused are pseudonymised by the Department (\"Test Accused-N\"). Two entries count as one person only when the id, village and mandal "
                   f"are all the same. {o['cases_with_placeholder_id']:,} cases carry a placeholder id (4, 7 or 23); those entries are never linked.")
        br = o.get("base_rate") or {}
        if br:
            x, y, z = st.columns(3)
            x.metric("In another case within 12 months", f"{br['base_rate_pct']}%", help="of people whose first case leaves 12 full months of follow-up")
            y.metric("People counted", f"{br['persons_first_seen_with_12_months_follow_up']:,}")
            z.metric("Accuracy of flagging no one", f"{br['flag_no_one_accuracy_pct']}%")
            st.warning("Risk guardrail: because about 9 in 10 people do not reappear within 12 months, a model that flags no one is already about 90% accurate. "
                       "Accuracy alone would mislead; risk must be reported with recall and ROC-AUC. No risk score is shown on the test data: "
                       "only first cases up to " + html.escape(br["last_first_case_date_counted"]) + " have 12 months of follow-up.")


@st.cache_data(show_spinner=False)
def _ranked(user_id: str, store: str, mtime: float, offence):
    from src import service as S
    return S.ranked_hotspots(S.demo_user(user_id), offence)


def page_hotspots(S, user, store_path: str):
    import os
    st.subheader("Ranked hotspots")
    st.caption(S.store_info()["label"])
    allr = _ranked(user.user_id, store_path, os.path.getmtime(store_path), None)
    types = sorted({c["offence"] for c in allr["clusters"]})
    a, b = st.columns([2, 1])
    off = a.selectbox("Offence type", [None] + types, format_func=lambda o: "All offence types" if o is None else o)
    top = b.selectbox("Show", [10, 20, 50, "all"], index=1)
    cl = [c for c in allr["clusters"] if off is None or c["offence"] == off]
    shown = cl if top == "all" else cl[:top]
    st.markdown(f"**{len(cl)} hotspots in {user.jurisdiction}** — at least 5 cases of one offence type within 1 km (rule fixed in advance)")
    st.caption("Ranked by recency (half-life 180 days) and offence type; parameters fixed before the 2026 cases were scored. "
               "Points are the register's own coordinates. A hotspot is a prompt for patrol planning, not evidence.")
    _map(shown, height=540, key="hs")
    if shown:
        st.dataframe(_hotspot_table(shown), hide_index=True, width="stretch")
