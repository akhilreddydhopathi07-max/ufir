"""P17 UI v2: the demo's test-data screens - overview, hotspots, cases, Ask u-FIR, forms, audit log.

Every screen reads through src/service.py with the signed-in user (see core.py). For HQ and district officers the drill-down
levels (district, station, hotspot) are FILTERS on what that user may already see; nothing is fetched for another role.
"""
from __future__ import annotations

import calendar
import datetime as dt
import html
import json

import pandas as pd
import streamlit as st

from src import service as S
from src.ui import register_pages as RP
from src.ui import style as UI
from src.ui.v2 import core as C
from src.ui.v2.core import esc, ss, t

PAGES: dict = {}          # name -> st.Page, filled by app_v2.py; used for moving between screens
DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
FORM_KEYS = {"fir": "form_fir", "chargesheet": "form_chargesheet", "vehicle": "form_vehicle", "destruction": "form_destruction"}


def go(page: str) -> None:
    if page in PAGES:
        st.switch_page(PAGES[page])
    st.rerun()


def _sel_rows(event) -> list[int]:
    try:
        return list(event.selection.rows)
    except Exception:
        return []


def _grid(df: pd.DataFrame, key: str, height: int | None = None, select: bool = True):
    """A table that scrolls inside its frame; with `select`, clicking a row selects it (the drill-down)."""
    kw = dict(hide_index=True, width="stretch", key=key)
    if height:
        kw["height"] = min(height, 38 * (len(df) + 1) + 4)          # no empty filler rows under a short table
    if select:
        try:
            return st.dataframe(df, on_select="rerun", selection_mode="single-row", **kw)
        except TypeError:                                   # an older Streamlit without row selection: a plain table
            pass
    st.dataframe(df, **kw)
    return None


# ================================================================================================ drill-down state
def _drill() -> dict:
    """The current filter, forced to what the role may see: an SI is always at the own station, a district officer in the own district."""
    u, d = C.user(), ss()["drill"]
    if u.role == "SI":
        d["district"], d["station"] = u.district, u.station
    elif u.role == "DS":
        d["district"] = u.district
    return d


def _station_name(code: str | None) -> str | None:
    return next((s["station"] for s in C.c_stations(ss()["user_id"], C.store()["path"]) if s["code"] == code), code)


def _crumb_parts(extra: list[str] | None = None) -> list[str]:
    u, d = C.user(), _drill()
    parts = [C.scope_label(u)] if u.role == "HQ" else []
    if d["district"]:
        parts.append(d["district"])
    if d["station"]:
        parts.append(_station_name(d["station"]))
    return (parts or [C.scope_label(u)]) + (extra or [])


def _drill_controls() -> None:
    """HQ: district pills and a station box. District officer: a station box. SI: nothing to choose."""
    u, d = C.user(), _drill()
    if u.role == "SI":
        return
    sts = C.c_stations(ss()["user_id"], C.store()["path"])
    a, b = st.columns([3, 2])
    if u.role == "HQ":
        dists = sorted({s["district"] for s in sts if s["district"]})
        opts = [None] + dists
        cur = d["district"] if d["district"] in dists else None
        pick = a.radio(t("district"), opts, index=opts.index(cur), horizontal=True, format_func=lambda x: x or t("all_districts"), key="v2_dist")
        if pick != d["district"]:
            d.update(district=pick, station=None, hotspot=None)
            st.rerun()
    in_d = [s for s in sts if not d["district"] or s["district"] == d["district"]]
    codes = [None] + [s["code"] for s in sorted(in_d, key=lambda s: s["station"])]
    cur = d["station"] if d["station"] in codes else None
    pick = b.selectbox(t("station"), codes, index=codes.index(cur), format_func=lambda c: t("all") if c is None else _station_name(c), key=f"v2_st_{d['district']}")
    if pick != d["station"]:
        d.update(station=pick, hotspot=None)
        if pick and not d["district"]:
            d["district"] = next((s["district"] for s in sts if s["code"] == pick), None)
        st.rerun()


# ================================================================================================ overview
def _kpis() -> None:
    d, uid, path = _drill(), ss()["user_id"], C.store()["path"]
    u = C.user()
    st_f = d["station"] if u.role != "SI" else None                 # an SI's reads are already limited to the own station
    di_f = d["district"] if u.role == "HQ" and not d["station"] else None
    m = C.c_summary(uid, path, "month", st_f, di_f)
    tot, rows = m["total"], sorted(m["rows"], key=lambda r: r["key"])
    cap = t("per_month")
    st.markdown(UI.kpis([(t("kpi_cases"), f"{tot['cases']:,.0f}", [r["cases"] for r in rows], cap),
                         (t("kpi_litres"), f"{tot['litres']:,.0f}", [r["litres"] for r in rows], cap),
                         (t("kpi_kg"), f"{tot['kgs']:,.0f}", [r["kgs"] for r in rows], cap),
                         (t("kpi_vehicles"), f"{tot['vehicles']:,.0f}", [r["vehicles"] for r in rows], cap),
                         (t("kpi_arrested"), f"{tot['arrested']:,.0f} / {tot['to_be_arrested']:,.0f}", None, "")]), unsafe_allow_html=True)


def _clusters(offence: str | None) -> tuple[list[dict], int]:
    d = _drill()
    h = C.c_hotspots(ss()["user_id"], C.store()["path"], offence)
    cl = h["clusters"]
    u = C.user()
    if u.role != "SI":
        if d["station"]:
            cl = [c for c in cl if d["station"] in c["stations"]]
        elif d["district"]:
            cl = [c for c in cl if d["district"] in c["districts"]]
    return cl, len(cl)


def _map_chart(clusters: list[dict], stations: list[dict]):
    import altair as alt
    df = pd.DataFrame([{"cluster_id": c["cluster_id"], "rank": i, "offence": c["offence"], "cases": c["n_cases"], "recent": c["n_recent"], "lat": c["lat"], "lon": c["lon"],
                        "locality": ", ".join(c["localities"][:2]), "station": ", ".join(_station_name(s) or s for s in c["stations"])} for i, c in enumerate(clusters, 1)])
    dom = list(dict.fromkeys(df["offence"]))
    pick = alt.selection_point(name="pick", fields=["cluster_id"], on="click", clear="dblclick")
    x = alt.X("lon:Q", scale=alt.Scale(zero=False, padding=28), title="Longitude")
    y = alt.Y("lat:Q", scale=alt.Scale(zero=False, padding=28), title="Latitude")
    layers = []
    if stations:
        sdf = pd.DataFrame(stations)
        layers.append(alt.Chart(sdf).mark_point(shape="square", size=40, color="#98A2B3", filled=True).encode(x=alt.X("lon:Q", scale=alt.Scale(zero=False, padding=28)), y=alt.Y("lat:Q", scale=alt.Scale(zero=False, padding=28)), tooltip=[alt.Tooltip("station:N", title=t("station"))]))
        layers.append(alt.Chart(sdf).mark_text(dy=-11, fontSize=12, fontStyle="italic", color="#667085").encode(x="lon:Q", y="lat:Q", text="station:N"))
    pts = (alt.Chart(df).mark_point(filled=True, stroke="#ffffff", strokeWidth=1.2)
           .encode(x=x, y=y, size=alt.Size("cases:Q", scale=alt.Scale(range=[220, 1900]), legend=None),
                   color=alt.Color("offence:N", scale=alt.Scale(domain=dom, range=[UI.offence_colour(o) for o in dom]),
                                   legend=alt.Legend(orient="top", title=None, labelFontSize=14, symbolSize=160, columns=2, labelLimit=320)),
                   shape=alt.Shape("offence:N", scale=alt.Scale(domain=dom, range=[UI.offence_vega_shape(o) for o in dom]), legend=None),
                   opacity=alt.condition(pick, alt.value(0.9), alt.value(0.3)),
                   tooltip=[alt.Tooltip("rank:Q", title=t("c_rank")), alt.Tooltip("offence:N", title=t("c_offence")), alt.Tooltip("cases:Q", title=t("c_cases")),
                            alt.Tooltip("recent:Q", title=t("c_recent")), alt.Tooltip("station:N", title=t("c_station")), alt.Tooltip("locality:N", title=t("c_locality"))])
           .add_params(pick))
    nums = alt.Chart(df[df["rank"] <= 12]).mark_text(fontSize=12, fontWeight="bold", color="#ffffff").encode(x="lon:Q", y="lat:Q", text="rank:Q")
    return (alt.layer(*layers, pts, nums).resolve_scale(color="independent", shape="independent").properties(height=430)
            .configure_view(stroke="#D0D7DE").configure_axis(gridColor="#EEF1F5", labelFontSize=12, titleFontSize=12, labelColor="#4B5563", titleColor="#4B5563"))


def hot_panel(limit: int, key: str) -> None:
    """Offence filter, offline map, ranked table and the selected hotspot's cases. A fragment: only this part re-runs."""
    uid, path, d = ss()["user_id"], C.store()["path"], _drill()
    u = C.user()
    off_rows = C.c_summary(uid, path, "offence", d["station"] if u.role != "SI" else None, d["district"] if u.role == "HQ" and not d["station"] else None)["rows"]
    offs = [r["key"] for r in sorted(off_rows, key=lambda r: -r["cases"])][:8]
    off = None
    if offs:
        if hasattr(st, "pills"):
            off = st.pills(t("offence_filter"), offs, key=f"{key}_off", label_visibility="collapsed", format_func=lambda o: f"{UI.OFFENCE.get(o, UI.OTHER)[1]} {o}")
        else:
            off = st.selectbox(t("offence_filter"), [None] + offs, key=f"{key}_off", format_func=lambda o: o or t("all_offences"))
    cl, total = _clusters(off)
    shown = cl[:limit]
    if not shown:
        st.markdown(UI.empty(t("no_hotspot")), unsafe_allow_html=True)
        return
    st.markdown(f"**{t('hs_table', a=len(shown), b=total)}**")
    st.caption(t("hs_rule"))
    left, right = st.columns([5, 6])
    picked = None
    with left:
        try:
            ev = st.altair_chart(_map_chart(shown, C.c_stations(uid, path) if not d["station"] else [s for s in C.c_stations(uid, path) if s["code"] == d["station"]]),
                                 width="stretch", on_select="rerun", selection_mode="pick", key=f"{key}_map")
            sel = (ev.selection.get("pick") if hasattr(ev, "selection") else None) or []
            if sel:
                picked = sel[0].get("cluster_id")
        except TypeError:
            st.altair_chart(_map_chart(shown, []), use_container_width=True)
        st.caption(t("map_hint"))
    with right:
        df = pd.DataFrame([{t("c_rank"): i, t("c_offence"): f"{UI.OFFENCE.get(c['offence'], UI.OTHER)[1]} {c['offence']}", t("c_station"): ", ".join(_station_name(s) or s for s in c["stations"]),
                            t("c_cases"): c["n_cases"], t("c_recent"): c["n_recent"], t("c_priority"): round(c["priority"], 1), t("c_locality"): ", ".join(c["localities"][:2]),
                            "#": c["rank"]} for i, c in enumerate(shown, 1)])
        ev2 = _grid(df, f"{key}_tbl", height=300 if limit <= 20 else 420)
        rows = _sel_rows(ev2)
        if rows:
            picked = shown[rows[0]]["cluster_id"]
        c = next((x for x in shown if x["cluster_id"] == picked), None) if picked else None
        if c:                                                    # the next level down, right under the table that was clicked
            d["hotspot"] = picked
            rank = shown.index(c) + 1
            st.markdown(UI.section(t("hs_cases", r=rank, o=c["offence"], n=len(c["case_ids"]))), unsafe_allow_html=True)
            ids = set(c["case_ids"])
            _case_table([x for x in C.c_cases(uid, path) if x["case_id"] in ids], f"{key}_hc_{picked}", came_from=f"{t('hotspot')} {rank}", height=230)


def _case_table(cases: list[dict], key: str, came_from: str | None = None, height: int = 300) -> None:
    if not cases:
        st.markdown(UI.empty(t("not_found")), unsafe_allow_html=True)
        return
    cases = sorted(cases, key=lambda x: x["fir_date"], reverse=True)
    df = pd.DataFrame([{t("c_crno"): x["cr_no"], t("c_date"): x["fir_date"], t("c_station"): x["station"], t("c_accused"): x["n_accused"],
                        t("c_vehicle"): t("yes") if x.get("vehicle") else "", "ID": x["case_id"]} for x in cases])
    st.caption(t("open_case_hint"))
    ev = _grid(df, key, height=height)
    rows = _sel_rows(ev)
    if rows:
        C.open_case(cases[rows[0]]["case_id"], came_from)
        go("cases")


def _seizure_tab() -> None:
    uid, path, d, u = ss()["user_id"], C.store()["path"], _drill(), C.user()
    st_f = d["station"] if u.role != "SI" else None
    di_f = d["district"] if u.role == "HQ" and not d["station"] else None
    l, r = st.columns(2)
    with l:
        rows = C.c_summary(uid, path, "station", st_f, di_f)["rows"]
        st.markdown(f"**{t('by_station')}**")
        df = pd.DataFrame([{t("c_station"): x["key"], t("c_cases"): x["cases"], t("c_litres"): round(x["litres"]), t("c_kg"): round(x["kgs"]), t("kpi_vehicles"): x["vehicles"],
                            t("c_arrested"): x["arrested"], t("c_to_arrest"): x["to_be_arrested"]} for x in rows])
        ev = _grid(df, "v2_bystation", height=330, select=u.role != "SI" and not d["station"])
        sel = _sel_rows(ev)
        if sel:
            name = rows[sel[0]]["key"]
            stn = next((s for s in C.c_stations(uid, path) if s["station"] == name), None)
            if stn:
                d.update(station=stn["code"], district=stn["district"], hotspot=None)
                st.rerun()
    with r:
        st.markdown(f"**{t('by_offence')}**")
        rows = C.c_summary(uid, path, "offence", st_f, di_f)["rows"]
        df = pd.DataFrame([{t("c_offence"): UI.offence_chip(x["key"]), t("c_cases"): x["cases"], t("c_litres"): round(x["litres"]), t("c_kg"): round(x["kgs"])} for x in rows])
        st.markdown(UI.table(df, html_cols=(t("c_offence"),), height=330), unsafe_allow_html=True)
    st.markdown(f"**{t('by_month')}**")
    import altair as alt
    m = pd.DataFrame([{"month": x["key"], "cases": x["cases"]} for x in C.c_summary(uid, path, "month", st_f, di_f)["rows"]])
    if len(m):
        st.altair_chart(alt.Chart(m).mark_bar(color=UI.NAVY).encode(x=alt.X("month:N", title=t("c_month")), y=alt.Y("cases:Q", title=t("c_cases")),
                                                                    tooltip=[alt.Tooltip("month:N", title=t("c_month")), alt.Tooltip("cases:Q", title=t("c_cases"))]).properties(height=240), width="stretch")


def _consistency_tab() -> None:
    lang, d, u = C.lang(), _drill(), C.user()
    cv = C.c_overview(ss()["user_id"], C.store()["path"])["consistency"]
    L = RP.L
    stations = [s for s in cv["stations"] if (not d["station"] or s["station_code"] == d["station"]) and (not d["district"] or s["district"] == d["district"])]
    own = pd.DataFrame([{L("c_station", lang): s["station"], L("offence", lang): UI.offence_chip(s["offence_type"]), L("c_cases", lang): s["cases"], L("c_st_mostly", lang): s["top_pattern"],
                         L("c_sh", lang): f"{100 * s['top_share']:.0f}%", L("c_most", lang): s["overall_pattern"]} for s in sorted(stations, key=lambda s: (s["station"], -s["cases"]))])
    if len(own) and (u.role != "HQ" or d["station"] or d["district"]):
        st.markdown("**" + L("own_practice", lang, j=_crumb_parts()[-1]) + "**")
        st.markdown(UI.table(own, html_cols=(L("offence", lang),), height=320), unsafe_allow_html=True)
    st.markdown(f"**{L('how_charged', lang)}**")
    st.caption(L("review_note", lang))
    pr = pd.DataFrame([{L("offence", lang): UI.offence_chip(p["offence_type"]), L("c_sections", lang): p["pattern"], L("c_2025", lang): p["cases_2025"],
                        L("c_share", lang): f"{100 * p['share_2025']:.0f}%", L("c_all", lang): p["cases_all"]} for p in cv["practice"] if p["cases_2025"] >= 10 or len(cv["practice"]) < 12])
    st.markdown(UI.table(pr, html_cols=(L("offence", lang),), height=330), unsafe_allow_html=True)
    diff = [s for s in stations if s["differs"]]
    st.markdown("**" + L("differs", lang, n=len(diff)) + "**")
    if diff:
        st.markdown(UI.table(pd.DataFrame([{L("c_station", lang): s["station"], L("offence", lang): UI.offence_chip(s["offence_type"]), L("c_cases", lang): s["cases"],
                                            L("c_st_mostly", lang): s["top_pattern"], L("c_sh", lang): f"{100 * s['top_share']:.0f}%", L("c_most", lang): s["overall_pattern"],
                                            L("c_st_share", lang): f"{100 * s['share_of_overall_pattern']:.0f}%"} for s in diff]), html_cols=(L("offence", lang),)), unsafe_allow_html=True)


def _repeat_tab() -> None:
    uid, path, d, u = ss()["user_id"], C.store()["path"], _drill(), C.user()
    people = C.c_repeat(uid, path)
    if u.role != "SI" and (d["station"] or d["district"]):
        keep = {x["case_id"] for x in C.c_cases(uid, path) if (not d["station"] or x["station_code"] == d["station"]) and (not d["district"] or x["district"] == d["district"])}
        people = [p for p in people if sum(1 for c in p["cases_in_scope"] if c in keep) >= 2]
    st.markdown("**" + t("repeat_head", n=f"{len(people):,}") + "**")
    st.caption(t("repeat_note"))
    if people:
        top = sorted(people, key=lambda p: -len(p["cases_in_scope"]))[:200]
        df = pd.DataFrame([{t("c_person"): p["name"], t("c_ncases"): len(p["cases_in_scope"]), "ID": p["person_id"]} for p in top])
        ev = _grid(df, "v2_rep", height=300)
        sel = _sel_rows(ev)
        if sel:
            ids = set(top[sel[0]]["cases_in_scope"])
            _case_table([x for x in C.c_cases(uid, path) if x["case_id"] in ids], f"v2_rep_cases_{top[sel[0]]['person_id']}", came_from=top[sel[0]]["name"], height=220)
    br = C.c_overview(uid, path).get("base_rate") or {}
    if br:
        st.info(t("risk_none", p=br["base_rate_pct"], a=br["flag_no_one_accuracy_pct"]))


def _overview_sections() -> None:
    """Only the chosen section is built, and choosing one re-runs only this part of the page."""
    keys = ["hot", "seiz", "cons", "rep"] + (["des"] if C.user().role == "SI" else [])
    labels = {"hot": t("tab_hot"), "seiz": t("tab_seiz"), "cons": t("tab_cons"), "rep": t("tab_rep"), "des": t("form_destruction")}
    if ss().get("v2_ov_sec") not in keys:
        ss()["v2_ov_sec"] = "hot"
    if hasattr(st, "segmented_control"):
        sec = st.segmented_control(t("nav_overview"), keys, format_func=lambda k: labels[k], key="v2_ov_sec", label_visibility="collapsed") or "hot"
    else:
        sec = st.radio(t("nav_overview"), keys, format_func=lambda k: labels[k], key="v2_ov_sec", horizontal=True, label_visibility="collapsed")
    if sec == "hot":
        hot_panel(20, "ov")
    elif sec == "seiz":
        _seizure_tab()
    elif sec == "cons":
        _consistency_tab()
    elif sec == "rep":
        _repeat_tab()
    else:
        destruction_panel()


def page_overview() -> None:
    st.markdown(UI.crumbs(_crumb_parts()), unsafe_allow_html=True)
    st.markdown(f'<div class="v2-h1">{esc(t("nav_overview"))} — {esc(_crumb_parts()[-1])}</div>', unsafe_allow_html=True)
    _drill_controls()
    with st.spinner(t("loading")):
        _kpis()
    C.fragment(_overview_sections)()


def page_hotspots() -> None:
    st.markdown(UI.crumbs(_crumb_parts([t("nav_hotspots")])), unsafe_allow_html=True)
    st.markdown(f'<div class="v2-h1">{esc(t("map_title"))}</div>', unsafe_allow_html=True)
    _drill_controls()
    C.fragment(hot_panel)(50, "hs")


# ================================================================================================ cases
def _case_list() -> None:
    uid, path, d, u = ss()["user_id"], C.store()["path"], _drill(), C.user()
    st.markdown(UI.crumbs(_crumb_parts([t("nav_cases")])), unsafe_allow_html=True)
    st.markdown(f'<div class="v2-h1">{esc(t("cases_head"))}</div>', unsafe_allow_html=True)
    _drill_controls()
    with st.spinner(t("loading")):
        cases = C.c_cases(uid, path)
    if u.role != "SI":
        cases = [x for x in cases if (not d["station"] or x["station_code"] == d["station"]) and (not d["district"] or x["district"] == d["district"])]
    a, b = st.columns([3, 2])
    q = (a.text_input(t("find_case"), key="v2_case_q") or "").strip().lower()
    years = sorted({x["fir_date"][:4] for x in cases}, reverse=True)
    yr = b.radio(t("year"), [None] + years, horizontal=True, format_func=lambda y: y or t("all"), key="v2_case_year")
    if q:
        cases = [x for x in cases if q in x["cr_no"].lower() or q in x["case_id"].lower()]
    if yr:
        cases = [x for x in cases if x["fir_date"].startswith(yr)]
    cases = sorted(cases, key=lambda x: x["fir_date"], reverse=True)
    cap = 2000                                                       # the grid shows the newest 2,000; narrow by station, year or Cr. No. for the rest
    st.caption(t("cases_n", n=f"{min(len(cases), cap):,}") + (f" / {len(cases):,}" if len(cases) > cap else ""))
    _case_table(cases[:cap], f"v2_cases_{d['station']}_{yr}", came_from=None, height=520)


def _highlight(text: str, spans: list[dict]) -> str:
    out, pos = [], 0
    for sp in sorted(spans, key=lambda s: s["start"]):
        if sp["start"] < pos:
            continue
        out.append(esc(text[pos:sp["start"]]))
        out.append(f'<mark title="{esc(sp["field"])} · {esc(sp["fact_id"])}">{esc(text[sp["start"]:sp["end"]])}</mark>')
        pos = sp["end"]
    out.append(esc(text[pos:]))
    return "".join(out)


def _fact_value(f: dict) -> str:
    v = f["value"] if isinstance(f["value"], dict) else {"value": f["value"]}
    keep = [str(x) for k, x in v.items() if x not in (None, "", [], {}) and k not in ("lat", "lon", "role", "event_type", "placeholder_id", "pseudonymised_id", "class", "family", "status", "rules", "quantity", "item")]
    return " · ".join(keep)[:220]


def _sec_facts(c: dict) -> None:
    u, cid = C.user(), c["case_id"]
    facts = S.get_facts(u, cid)["facts"]
    left, right = st.columns([5, 6])
    with left:
        st.markdown(f"**{t('doc_head')}**")
        for doc in c["meta"]["documents"]:
            dd = S.get_document(u, doc["doc_id"])
            st.caption(doc["doc_id"].split("/")[-1])
            st.markdown(f'<div class="v2-doc">{_highlight(dd["text"], dd.get("spans", []))}</div>', unsafe_allow_html=True)
    with right:
        st.markdown("**" + t("facts_n", n=len(facts)) + "**")
        df = pd.DataFrame([{t("f_field"): f["field"], t("f_value"): _fact_value(f), t("f_source"): (f.get("rule") or "").replace("register:", "register column: "),
                            t("f_conf"): f"{f['confidence']:.2f}"} for f in facts])
        st.markdown(UI.table(df, height=520), unsafe_allow_html=True)


def _sec_summary(c: dict) -> None:
    body = "".join(f'<div class="al">{esc(s["text"])} <span class="v2-audit">[{len(s["fact_ids"])} {esc(t("f_source").lower())}]</span></div>' for s in c["summary"])
    st.markdown(f'<div class="v2-card">{body}</div>', unsafe_allow_html=True)
    if c.get("timeline"):
        st.markdown(f"**{t('timeline')}**")
        st.markdown(UI.table(pd.DataFrame([{t("c_date"): x["date"], t("a_event"): x["text"]} for x in c["timeline"]])), unsafe_allow_html=True)


def _statute_dialog(s: dict) -> None:
    def body():
        st.markdown(f'<div class="v2-doc">{esc(s.get("statute_passage") or "")}</div>', unsafe_allow_html=True)
        st.caption(t("statute_src", u=s.get("source_url") or "—", d=s.get("fetched") or "—", h=(s.get("sha256_text") or "")[:12]))
    if hasattr(st, "dialog"):
        st.dialog(f"{s['citation']} — {s.get('title') or ''}", width="large")(body)()
    else:
        with st.expander(s["citation"], expanded=True):
            body()


def _sec_legal(c: dict) -> None:
    u, cid = C.user(), c["case_id"]
    lg = S.get_legal(u, cid)
    st.caption(t("officer_decides"))
    left, right = st.columns([3, 2])
    with left:
        st.markdown(f"**{t('sugg_head')}**")
        shown = lg["suggestions"]
        charging = [s for s in shown if s["tier"] == "core" and s["role"] in ("prohibition", "penalty")]
        show_all = st.toggle(t("show_all"), key=f"v2_lg_all_{cid}")
        st.caption(t("sugg_counts", c=len(charging), o=len(shown) - len(charging)))
        for s in (shown if show_all else charging):
            reason = s.get("reason_te") if C.lang() == "te" and s.get("reason_te") else s.get("reason_en")
            st.markdown(f'<div class="v2-sec"><span class="c">{esc(s["citation"])}</span><span class="v2-tag">{esc(s["tier"])}</span><span class="v2-tag">{esc(s["role"])}</span>'
                        f'<div>{esc(s.get("title") or "")}</div><div class="v2-note"><b>{esc(t("why"))}:</b> {esc(reason)}</div></div>', unsafe_allow_html=True)
            if st.button(f"{t('statute_btn')} ⧉", key=f"v2_st_{s['suggestion_id']}"):
                _statute_dialog(s)
    with right:
        ch = lg.get("charged") or {}
        st.markdown(f"**{t('charged_head')}**")
        if ch:
            st.markdown(f'<div class="v2-charged">{esc(ch["charged"])}<small>{UI.offence_chip(ch["offence_type"])}</small></div>', unsafe_allow_html=True)
            if ch.get("practice_2025"):
                st.caption(t("practice_case_section" if ch.get("level") == "section" else "practice_case") + " " + "; ".join(f"{p['pattern']} — {100 * p['share_2025']:.0f}%" for p in ch["practice_2025"]))
        from src.ui.v2 import forms20                        # P20: charging practice for cases like this
        forms20.charging_block(cid)
        for f in lg.get("flags", []):
            st.markdown(f'<div class="flag">{esc(f.get("message_te") if C.lang() == "te" and f.get("message_te") else f.get("message", f.get("type", "")))}</div>', unsafe_allow_html=True)


def _sec_persons(c: dict) -> None:
    for p in c["persons"]:
        st.markdown(f'<div class="v2-card"><h4>{esc(p["name"])}</h4><span class="v2-note">{esc(", ".join(p["roles"]))} · {esc(p["person_id"])}</span></div>', unsafe_allow_html=True)
        others = p.get("other_cases_in_scope") or []
        if others:
            st.caption(t("other_cases"))
            cols = st.columns(min(6, max(3, len(others[:12]))))
            for i, oc in enumerate(others[:12]):
                if cols[i % len(cols)].button(oc, key=f"v2_oc_{p['person_id']}_{oc}"):
                    C.open_case(oc, p["name"])
                    st.rerun()
        else:
            st.caption(t("no_other"))
        for stub in p.get("linked_elsewhere") or []:
            C.restricted_box(stub)


# ------------------------------------------------------------------------------------------------ Department forms
def _form_body(form: str, key: str, kw: dict) -> None:
    """Preview with the source of every field, the .docx, and a toast with the audit entry. Generating writes ONE audit entry
    (counts only) through the service; opening the preview writes none."""
    u = C.user()
    pv = S.form_preview(u, form, **kw)
    if pv.get("restricted"):
        C.restricted_box(pv)
        return
    if "fields" not in pv:
        st.markdown(UI.empty(str(pv.get("error") or t("not_found"))), unsafe_allow_html=True)
        return
    cn = pv["counts"]
    if form == "destruction":
        if not pv["n_rows"]:
            st.markdown(UI.empty(t("des_none")), unsafe_allow_html=True)
            return
        total = next(f["value"] for f in pv["fields"] if f["key"] == "total.litres")
        st.markdown("**" + t("des_rows", n=pv["n_rows"], l=total) + "**")
    st.caption(t("form_counts", n=cn["fields"], a=cn["filled"], b=cn["blank"], c=cn["never"]) + " · " + t("src_hover"))
    skey = f"v2_form_{key}"
    a, b = st.columns([1, 1])
    if a.button(t("generate"), key=f"v2_fg_{key}", type="primary", width="stretch"):
        with st.spinner(t("loading")):
            ss()[skey] = S.generate_form(u, form, **kw)
        out = ss()[skey]
        if out.get("docx"):
            C.toast(t("generated_toast", f=t(FORM_KEYS[form]), n=f"{out['audit_seq']:,}"))
    out = ss().get(skey)
    if out and out.get("docx"):
        b.download_button(t("download"), out["docx"], file_name=out["filename"], mime=DOCX_MIME, key=f"v2_fd_{key}", width="stretch")
        st.success(t("generated_line", n=f"{out['audit_seq']:,}") + " " + t("layout_dept" if out["layout"] == "department" else "layout_rebuilt"))
    pill = {"blank": f'<span class="pill">{esc(t("blank"))}</span>', "never": f'<span class="pill">{esc(t("never"))}</span>'}
    df = pd.DataFrame([{t("f_field"): f["label"], t("f_value"): (f'<span title="{esc(f["source"])}">{esc(f["value"])}</span>' if f["status"] == "filled" else pill[f["status"]]),
                        t("f_source"): f["source"] or "—"} for f in pv["fields"]])
    st.markdown('<div class="v2-src">' + UI.table(df, html_cols=(t("f_value"),), height=430) + "</div>", unsafe_allow_html=True)


def open_form(form: str, key: str, **kw) -> None:
    title = t(FORM_KEYS[form])
    if hasattr(st, "dialog"):
        st.dialog(title, width="large")(_form_body)(form, key, kw)
    else:
        with st.expander(title, expanded=True):
            _form_body(form, key, kw)


def _sec_forms(c: dict) -> None:
    u, cid = C.user(), c["case_id"]
    forms = S.case_forms(u, cid).get("forms") or []
    st.caption(t("forms_note"))
    if not forms:
        st.markdown(UI.empty(t("not_found")), unsafe_allow_html=True)
        from src.ui.v2 import forms20
        forms20.panel(c)
        return
    cols = st.columns(len(forms))
    for col, f in zip(cols, forms):
        cn = S.form_preview(u, f, case_id=cid).get("counts") or {"fields": 0, "filled": 0}
        pct = 100 * cn["filled"] / cn["fields"] if cn["fields"] else 0
        with col:
            st.markdown(f'<div class="v2-card"><h4>{esc(t(FORM_KEYS[f]))}</h4><div class="v2-bar"><i style="width:{pct:.0f}%"></i></div>'
                        f'<span class="v2-note">{esc(t("prefilled", a=cn["filled"], n=cn["fields"]))}</span></div>', unsafe_allow_html=True)
            if st.button(f"{t('preview')} ⧉", key=f"v2_pv_{f}_{cid}", type="primary"):
                open_form(f, f"{f}_{cid}", case_id=cid)
    from src.ui.v2 import forms20                            # P20: six more forms, the case file, the checklist
    forms20.panel(c)


def destruction_panel() -> None:
    """The I.D. liquor destruction proposal for one station and period. An SI gets the own station only."""
    u, uid, path = C.user(), ss()["user_id"], C.store()["path"]
    st.caption(t("forms_note"))
    sts = sorted(C.c_stations(uid, path), key=lambda s: s["station"])
    cols = st.columns([2, 1, 1, 1])
    if u.role == "SI":
        code = u.station
        cols[0].markdown(f"**{t('station')}:** {esc(_station_name(code))}")
    else:
        d = _drill()
        codes = [s["code"] for s in sts]
        code = cols[0].selectbox(t("station"), codes, index=codes.index(d["station"]) if d["station"] in codes else 0, format_func=_station_name, key="v2_des_station")
    months = sorted(r["key"] for r in C.c_summary(uid, path, "month", code if u.role != "SI" else None, None)["rows"])
    last = months[-1] if months else dt.date.today().strftime("%Y-%m")
    y, m = int(last[:4]), int(last[5:7])
    start = cols[1].date_input(t("period_from"), dt.date(y, m, 1), key=f"v2_des_from_{code}", format="DD-MM-YYYY")
    end = cols[2].date_input(t("period_to"), dt.date(y, m, calendar.monthrange(y, m)[1]), key=f"v2_des_to_{code}", format="DD-MM-YYYY")
    if start > end:
        st.markdown(UI.empty(t("period_bad")), unsafe_allow_html=True)
        return
    kw = dict(station=code, start=start.isoformat(), end=end.isoformat())
    pv = S.form_preview(u, "destruction", **kw)
    if pv.get("restricted"):
        C.restricted_box(pv)
        return
    if not pv.get("n_rows"):
        st.markdown(UI.empty(t("des_none")), unsafe_allow_html=True)
        return
    total = next(f["value"] for f in pv["fields"] if f["key"] == "total.litres")
    cn = pv["counts"]
    st.markdown(f'<div class="v2-card"><h4>{esc(t("form_destruction"))} — {esc(_station_name(code))}</h4><b>{esc(t("des_rows", n=pv["n_rows"], l=total))}</b>'
                f'<div class="v2-bar"><i style="width:{100 * cn["filled"] / cn["fields"]:.0f}%"></i></div><span class="v2-note">{esc(t("prefilled", a=cn["filled"], n=cn["fields"]))}</span></div>', unsafe_allow_html=True)
    cols[3].write("")
    if st.button(f"{t('des_open')} ⧉", key=f"v2_des_open_{code}", type="primary"):
        open_form("destruction", f"destruction_{code}_{start}_{end}", **kw)


def page_forms() -> None:
    st.markdown(UI.crumbs(_crumb_parts([t("nav_forms")])), unsafe_allow_html=True)
    st.markdown(f'<div class="v2-h1">{esc(t("sec_forms"))}</div>', unsafe_allow_html=True)
    C.fragment(destruction_panel)()
    st.info(t("case_forms_hint"))


SECTIONS = ["facts", "summary", "legal", "persons", "forms"]


def _case_sections(c: dict) -> None:
    labels = {"facts": t("sec_facts"), "summary": t("sec_summary"), "legal": f"{t('sec_legal')} ({c['legal']['suggestions']})", "persons": t("sec_persons"), "forms": t("sec_forms")}
    cur = ss().get("case_tab") if ss().get("case_tab") in SECTIONS else "facts"
    key = f"v2_sec_{c['case_id']}"
    if key not in ss():
        ss()[key] = cur
    if hasattr(st, "segmented_control"):
        sec = st.segmented_control(t("case"), SECTIONS, format_func=lambda k: labels[k], key=key, label_visibility="collapsed") or cur
    else:
        sec = st.radio(t("case"), SECTIONS, format_func=lambda k: labels[k], key=key, horizontal=True, label_visibility="collapsed")
    ss()["case_tab"] = sec
    {"facts": _sec_facts, "summary": _sec_summary, "legal": _sec_legal, "persons": _sec_persons, "forms": _sec_forms}[sec](c)


def page_cases() -> None:
    s = ss()
    cid = s.get("case_id")
    if not cid:
        _case_list()
        return
    u = C.user()
    c = S.get_case(u, cid, C.lang())
    back = s.get("case_from")
    if st.button("‹ " + (t("back_to", x=back) if back else t("back_to", x=t("cases_head"))), key="v2_back"):
        s["case_id"] = None
        if back and back.startswith(t("hotspot")):
            go("overview")
        st.rerun()
    if c.get("restricted"):
        st.markdown(f'<div class="v2-h1">{esc(cid)}</div>', unsafe_allow_html=True)
        C.restricted_box(c)
        return
    if c.get("error"):
        st.markdown(UI.empty(t("not_found")), unsafe_allow_html=True)
        return
    m = c["meta"]
    st.markdown(UI.crumbs([C.scope_label(u)] + ([m["district"]] if u.role == "HQ" else []) + ([m["station"]] if u.role != "SI" else []) + ([back] if back else []) + [t("case")]), unsafe_allow_html=True)
    st.markdown(f'<div class="v2-h1">{esc(t("c_crno"))} {esc(m["cr_no"])} — {esc(m["station"])}, {esc(m["district"])}</div>', unsafe_allow_html=True)
    st.caption(f"{cid} · {t('c_date')} {m['fir_date']} · " + t("facts_n", n=c["info"]["facts_total"]))
    C.fragment(_case_sections)(c)


# ================================================================================================ Ask u-FIR
def _answer_block(q: str, ans: dict) -> None:
    with st.chat_message("user"):
        st.markdown(esc(q))
    with st.chat_message("assistant"):
        if ans.get("title"):
            st.markdown(f"**{esc(ans['title'])}**")
        items = ans.get("items") or []
        if not ans.get("recognised"):
            st.markdown(UI.empty(t("ask_unknown")), unsafe_allow_html=True)
            for ln in ans.get("lines", []):
                st.caption(ln)
        elif items and isinstance(items[0], dict) and "cases" in items[0] and "key" in items[0]:
            df = pd.DataFrame([{t("c_offence") if ans.get("slots", {}).get("group_by") == "offence" else " ": (UI.offence_chip(x["key"]) if x["key"] in UI.OFFENCE else esc(x["key"])),
                                t("c_cases"): x["cases"], t("c_litres"): round(x.get("litres") or 0, 1), t("c_kg"): round(x.get("kgs") or 0, 1)} for x in items])
            st.markdown(UI.table(df, html_cols=(df.columns[0],)), unsafe_allow_html=True)
            for ln in ans.get("lines", [])[len(items):]:
                st.caption(ln)
        elif items and isinstance(items[0], dict) and "passage" in items[0]:          # P20: the rules assistant - the text itself, word for word
            for x in items:
                st.markdown(f"**{esc(x['ref'])}**")
                st.caption(x["label"] + (f" · {x['file']}, page {x['page']}" if x.get("file") else "") + (f" · {x['note']}" if x.get("note") else ""))
                st.markdown(f'<div class="v2-doc" style="white-space:pre-wrap;max-height:340px;overflow:auto">{esc(x["passage"])}</div>', unsafe_allow_html=True)
            for ln in ans.get("lines", []):
                if not ln.endswith("]"):                                # a notice (index not built, nothing found), not a reference
                    st.caption(ln)
        elif items and isinstance(items[0], dict) and "table" in items[0]:            # P22: a list answer - count lines, then the rows as on the screen
            for ln in ans.get("lines", []):
                st.caption(ln)
            for x in items:
                tb = x["table"]
                cols = [c if c.strip() else " " * (i + 1) for i, c in enumerate(tb["columns"])]
                st.dataframe(pd.DataFrame(tb["rows"], columns=cols), hide_index=True, width="stretch", height=min(360, 38 * (len(tb["rows"]) + 1) + 4))
                if tb["total"] > len(tb["rows"]):
                    st.caption(t("ask_rows", a=len(tb["rows"]), n=f"{tb['total']:,}"))
        elif items and isinstance(items[0], dict) and "cases_in_scope" in items[0]:
            df = pd.DataFrame([{t("c_person"): x["name"], t("c_ncases"): len(x["cases_in_scope"]), "ID": x["person_id"]} for x in items[:200]])
            st.markdown(UI.table(df, height=320), unsafe_allow_html=True)
        else:
            body = "".join(f'<div class="al">{esc(ln)}</div>' for ln in ans.get("lines", []))
            if body:
                st.markdown(f'<div class="answer">{body}</div>', unsafe_allow_html=True)
        for stub in ans.get("restricted") or []:
            C.restricted_box(stub)
        cases = (ans.get("sources") or {}).get("cases") or []
        if cases:
            pick = st.selectbox(t("ask_open"), [None] + cases[:200], format_func=lambda x: x or "—", key=f"v2_askc_{ans.get('audit_seq')}_{len(cases)}")
            if pick:
                C.open_case(pick, t("nav_ask"))
                go("cases")
        if ans.get("audit_seq"):
            key = "ask_logged_rules" if ans.get("intent") == "rule_lookup" else "ask_logged"      # P20b: a rules answer is not "from the register"
            st.markdown(f'<div class="v2-audit">{esc(t(key, n=format(ans["audit_seq"], ",")))}</div>', unsafe_allow_html=True)


def _ask(q: str) -> None:
    from src.chat import assistant as A
    with st.spinner(t("loading")):
        ans = A.answer(C.user(), q, C.lang())
    ss()["chat"].append((q, ans))
    if ans.get("audit_seq"):
        C.toast(t("ask_toast", n=f"{ans['audit_seq']:,}"))


def page_ask() -> None:
    from src.chat import assistant as A
    s = ss()
    st.markdown(f'<div class="v2-h1">{esc(t("nav_ask"))} <span class="v2-scope">{esc(t("ask_scope", s=C.role_label() + " · " + C.scope_label()))}</span></div>', unsafe_allow_html=True)
    st.caption(t("ask_intro"))
    from src.insights import registry as _reg
    if _reg.enabled("rules"):
        st.caption(t("rl_hint"))                       # P20: the rules assistant answers with the text itself
    if _reg.enabled("ask_insights"):
        st.caption(t("ask_p22_hint"))                  # P22: question types for the review lists, patterns, reports
    if s.get("ask_pending"):
        q, s["ask_pending"] = s["ask_pending"], None
        _ask(q)
    if "ask" in st.query_params:                       # P17b: once the answer is shown the question leaves the address,
        del st.query_params["ask"]                     # so a reload or the back button never logs it again
    ex = [e for exs in A.examples().values() for e in exs[:1]][:6]
    chip = None
    if hasattr(st, "pills"):
        chip = st.pills(t("ask_try"), ex, key=f"v2_chip_{len(s['chat'])}")
    else:
        cols = st.columns(len(ex))
        for col, e in zip(cols, ex):
            if col.button(e, key=f"v2_chip_{e}"):
                chip = e
    if chip:
        _ask(chip)
        st.rerun()
    if not s["chat"]:
        st.markdown(UI.empty(t("ask_empty")), unsafe_allow_html=True)
    for q, ans in s["chat"]:
        _answer_block(q, ans)
    typed = st.chat_input(t("ask_placeholder"), key="v2_ask_in") if hasattr(st, "chat_input") else None
    if typed and typed.strip():
        _ask(typed.strip())
        st.rerun()


# ================================================================================================ audit log
def _audit_panel() -> None:
    uid, path = ss()["user_id"], C.store()["path"]
    a, b, c = st.columns([3, 2, 1])
    evs = [None, "officer_action", "ai_output", "query"]
    ev = a.radio(t("a_event"), evs, horizontal=True, key="v2_au_ev", format_func=lambda x: {None: t("ev_all"), "officer_action": t("ev_officer"), "ai_output": t("ev_ai"), "query": t("ev_query")}[x])
    ots = [None, "query", "department_form", "legal_suggestion", "fact", "draft", "identity_merge", "consistency_flag"]
    ot = b.selectbox(t("a_object"), ots, key="v2_au_ot", format_func=lambda x: x or t("ev_all"))
    c.write("")
    if c.button(t_verify(), key="v2_verify", type="primary", width="stretch"):
        with st.spinner(t("loading")):
            r = S.verify_audit(C.user())
        ss()["v2_chain"] = r
        C.toast(t("verify_ok", n=f"{r['rows_checked']:,}") if r["ok"] else t("verify_bad", n=r.get("first_bad_seq")))
    r = ss().get("v2_chain")
    if r:
        (st.success if r["ok"] else st.error)(t("verify_ok", n=f"{r['rows_checked']:,}") + f" · {r['head_hash'][:16]}…" if r["ok"] else t("verify_bad", n=r.get("first_bad_seq")))
    with st.spinner(t("loading")):
        log = C.c_audit(uid, path, C.mtime(), ot, ev)
    st.caption(t("audit_n", n=f"{log['total_visible']:,}"))

    def detail(row: dict) -> str:
        try:
            after = json.loads(row.get("after_json") or "null")
        except Exception:
            after = None
        if isinstance(after, dict):
            keep = {k: v for k, v in after.items() if isinstance(v, (int, float, str)) and k in ("form", "layout", "fields", "filled", "blank", "never", "cases", "intent", "n_cases", "recognised", "decision", "action")}
            return ", ".join(f"{k}: {v}" for k, v in keep.items())[:160]
        return ""
    df = pd.DataFrame([{t("a_seq"): f"{x['seq']:,}", t("a_time"): (x["ts"] or "")[:19].replace("T", " "), t("a_actor"): x["actor_id"], t("a_role"): x["role"], t("a_event"): x["event_type"],
                        t("a_object"): x["object_type"], t("a_action"): x["action"], t("a_detail"): detail(x)} for x in log["rows"]])
    st.markdown(UI.table(df, height=560), unsafe_allow_html=True)


def t_verify() -> str:
    from src.ui.i18n import T
    return T["verify"][1 if C.lang() == "te" else 0]


def page_audit() -> None:
    from src.ui.i18n import T
    st.markdown(f'<div class="v2-h1">{esc(t("audit_head"))}</div>', unsafe_allow_html=True)
    st.caption(T["audit_note"][1 if C.lang() == "te" else 0])
    C.fragment(_audit_panel)()
