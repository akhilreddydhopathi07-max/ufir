"""UI v2, P19: patterns in the register. One page, one section at a time; every figure is role-scoped by src/insights/views19.py.
Viewing a section writes nothing."""
from __future__ import annotations

import altair as alt
import pandas as pd
import streamlit as st

from src.insights import registry
from src.insights import views19 as W
from src.ui import style as UI
from src.ui.v2 import core as C
from src.ui.v2 import insights as I
from src.ui.v2 import pages as P

t, ss, esc = C.t, C.ss, C.esc
SECTIONS = ["next", "belts", "movement", "groups", "words", "units", "spikes"]
FEATURE = {"next": "forecast", "belts": "belts", "movement": "movement", "groups": "groups", "units": "units", "spikes": "spikes"}


@st.cache_data(show_spinner=False, ttl=C.TTL)
def c_view(name: str, uid: str, path: str, station: str | None, district: str | None, extra=None):
    u = C.S.demo_user(uid)
    fn = getattr(W, name)
    return fn(u, station, district) if extra is None else fn(u, extra, station, district) if name == "word_flags" else fn(u, station, district, extra)


@st.cache_data(show_spinner=False, ttl=C.TTL)
def c_groups(uid: str, path: str) -> dict:
    return W.groups(C.S.demo_user(uid))


def _open_cases(case_ids: list[str], key: str, came_from: str, height: int = 240) -> None:
    refs = W.case_refs(C.user(), case_ids)
    st.caption(t("open_case_hint"))
    r = I._pick(refs, I._case_df(refs), key, height=height)
    if r:
        C.open_case(r["case_id"], came_from)
        P.go("cases")


# ------------------------------------------------------------------------------------------------ where next
def _next_table(kind: str) -> None:
    d = c_view("where_next", *I._args(), kind)
    sc = d["scores"]
    st.markdown("**" + (t("nx_village") if kind == "village" else t("nx_cell", k=f"{d['size_km']:g}")) + "**")
    st.caption(t("nx_m_" + d["method"], h=d["h"]) if d["method"] == "decay" else t("nx_m_" + d["method"]))
    if sc.get("score"):
        shown = sc[{"decay": "score", "last3": "last3", "all": "all"}[d["method"]]]
        other = max(sc["last3"]["hit"], sc["all"]["hit"]) if d["method"] == "decay" else sc["score"]["hit"]       # the best plain count, or the weighted ranking
        st.caption(t("nx_test" if d["method"] == "decay" else "nx_test_count", u=t("nx_u_" + kind), a=shown["hit"], x=round(shown["hit"] / sc["random"]) if sc["random"] else "—",
                     b=other, s=shown["sd"]))
    only = st.checkbox(t("nx_risen_only", n=d["recently_risen"]), key=f"v2_nx_only_{kind}")
    rows = [r for r in d["rows"] if r["emerging"] or not only][:100]
    df = pd.DataFrame([{t("c_rank"): r["rank"], t("nx_area"): r["label"].title(), t("nx_score"): r["score"], t("nx_90"): r["n_90"], t("nx_prev90"): r["n_prior_90"],
                        t("nx_risen"): t("yes") if r["emerging"] else "", t("nx_all"): r["n_cases"], t("nx_last"): r["last"], t("nx_main"): r["top_nature"],
                        **({t("nx_nv"): r["n_villages"]} if kind == "cell" else {})} for r in rows])
    st.caption(t("sel_hint"))
    r = I._pick(rows, df, f"v2_nx_{kind}", height=420)
    if r:
        st.caption(t("nx_cases_in", a=r["label"].title()))
        _open_cases(r["case_ids"], f"v2_nx_cases_{kind}_{r['area']}", t("pt_next"))


def sec_next() -> None:
    d = c_view("where_next", *I._args(), "village")
    st.caption(t("nx_note", d=d["as_of"]))
    a, b = st.columns(2)
    with a:
        _next_table("village")
    with b:
        _next_table("cell")
    em = (d["scores"].get("emerging") or {})
    if em:
        st.caption(t("nx_risen_note", a=em["flagged"], b=em["busy"]))
    if registry.enabled("next_drawing"):                    # P22: a drawing of the village table, beside it - not a new ranking
        ch = _next_chart(d["rows"][:20], C.c_stations(ss()["user_id"], C.store()["path"]))
        if ch is not None:
            with st.expander(t("nx_draw"), expanded=True):
                st.altair_chart(ch, use_container_width=True)
                st.caption(t("nx_draw_note"))


def _next_chart(rows: list[dict], stations: list[dict]):
    """The first 20 villages of the where-next table at the mean coordinates of their cases; dot size = cases in the last 90 days."""
    pts = [{"village": r["label"].title(), "rank": r["rank"], "name": f"{r['rank']}. {r['label'].split(',')[0].title()}", "lat": r["lat"], "lon": r["lon"], "last_90_days": r["n_90"], "all_cases": r["n_cases"]} for r in rows if r.get("lat") and r.get("lon")]
    if not pts:
        return None
    lo = lambda k: min(p[k] for p in pts)                   # noqa: E731
    hi = lambda k: max(p[k] for p in pts)                   # noqa: E731
    pad = 0.08
    near = [{"station": s["station"], "lat": s["lat"], "lon": s["lon"]} for s in stations
            if s.get("lat") and lo("lat") - pad <= s["lat"] <= hi("lat") + pad and lo("lon") - pad <= s["lon"] <= hi("lon") + pad]
    x = alt.X("lon:Q", scale=alt.Scale(zero=False), axis=alt.Axis(title=None, labels=False, ticks=False, grid=False))
    y = alt.Y("lat:Q", scale=alt.Scale(zero=False), axis=alt.Axis(title=None, labels=False, ticks=False, grid=False))
    df = pd.DataFrame(pts)
    dots = alt.Chart(df).mark_circle(opacity=0.6, color=UI.NAVY).encode(x=x, y=y, size=alt.Size("last_90_days:Q", legend=None, scale=alt.Scale(range=[60, 700])),
                                                                         tooltip=["rank:Q", "village:N", "last_90_days:Q", "all_cases:Q"])
    text = alt.Chart(df).mark_text(align="left", dx=15, fontSize=11).encode(x=x, y=y, text="name:N")
    layers = dots + text
    if near:
        sd = pd.DataFrame(near)
        layers = layers + alt.Chart(sd).mark_square(size=70, color="#9a6b00").encode(x=x, y=y, tooltip=["station:N"]) \
            + alt.Chart(sd).mark_text(dy=13, fontSize=10, color="#9a6b00").encode(x=x, y=y, text="station:N")
    return layers.properties(height=380).configure_view(stroke=None)


# ------------------------------------------------------------------------------------------------ belts
def sec_belts() -> None:
    d = c_view("belts", *I._args())
    st.caption(t("bl_note", d=d["window_end"]))
    p = d["persistence"]
    if p.get("cases_2026") is not None:
        st.caption(t("bl_persist", a=p["cases_2025"], b=p["cases_2026"], c=p["litres_2025"], d=p["litres_2026"]))
    st.markdown("**" + t("bl_belts", n=len(d["belts"])) + "**")
    if d["belts"]:
        P._grid(pd.DataFrame([{t("bl_mandal"): b["mandal"], t("bl_v3"): b["villages_3_or_more"], t("bl_v"): b["villages"], t("bl_cases"): b["cases"],
                               t("bl_litres"): b["wash_litres"], t("c_station"): ", ".join(b["stations"])} for b in d["belts"]]), "v2_bl_belts", height=300, select=False)
    st.markdown("**" + t("bl_villages", d=d["window_end"]) + "**")
    rows = d["villages"]
    df = pd.DataFrame([{t("bl_village"): v["village"].title(), t("bl_cases"): v["cases"], t("bl_litres"): v["wash_litres"], t("bl_noacc"): v["no_accused"],
                        t("hb_first"): v["first"], t("hb_last"): v["last"]} for v in rows])
    st.caption(t("sel_hint"))
    v = I._pick(rows, df, "v2_bl_villages", height=360)
    if v:
        _open_cases(v["case_ids"], f"v2_bl_cases_{v['village_key']}", t("pt_belts"))


# ------------------------------------------------------------------------------------------------ movement
def _flow_chart(flows: list[dict]):
    seg, pts = [], {}
    for i, f in enumerate(flows):
        if f["from_pt"] and f["to_pt"]:
            for end, name, pt in (("from", f["from"], f["from_pt"]), ("to", f["to"], f["to_pt"])):
                seg.append({"flow": i, "lat": pt[0], "lon": pt[1], "entries": f["entries"], "label": f"{f['from']} → {f['to']}"})
                pts[name] = {"mandal": name, "lat": pt[0], "lon": pt[1]}
    if not seg:
        return None
    x = alt.X("lon:Q", scale=alt.Scale(zero=False), axis=alt.Axis(title=None, labels=False, ticks=False, grid=False))
    y = alt.Y("lat:Q", scale=alt.Scale(zero=False), axis=alt.Axis(title=None, labels=False, ticks=False, grid=False))
    lines = alt.Chart(pd.DataFrame(seg)).mark_line(opacity=0.55, color=UI.NAVY).encode(x=x, y=y, detail="flow:N", strokeWidth=alt.StrokeWidth("entries:Q", legend=None, scale=alt.Scale(range=[1, 7])),
                                                                                         tooltip=["label:N", "entries:Q"])
    dots = alt.Chart(pd.DataFrame(list(pts.values()))).mark_circle(size=55, color=UI.NAVY).encode(x=x, y=y, tooltip=["mandal:N"])
    text = alt.Chart(pd.DataFrame(list(pts.values()))).mark_text(dy=-9, fontSize=11).encode(x=x, y=y, text="mandal:N")
    return (lines + dots + text).properties(height=430).configure_view(stroke=None)


def sec_movement() -> None:
    d = c_view("movement", *I._args())
    st.markdown("**" + t("mv_head", m=f"{d['moved']:,}", n=f"{d['entries']:,}", p=d["moved_pct"] if d["moved_pct"] is not None else "—", f=len(d["flows"])) + "**")
    st.caption(t("mv_note", k=d["min_flow"]))
    rows = d["flows"]
    a, b = st.columns([2, 3])
    with a:
        df = pd.DataFrame([{t("mv_from"): f["from"], t("mv_to"): f["to"], t("mv_n"): f["entries"], t("nx_main"): f["top_nature"]} for f in rows])
        st.caption(t("sel_hint"))
        f = I._pick(rows, df, "v2_mv_flows", height=430)
    with b:
        ch = _flow_chart(rows)
        if ch is not None:
            st.altair_chart(ch, use_container_width=True)
            st.caption(t("mv_draw"))
    if f:
        _open_cases(f["cases"], f"v2_mv_cases_{f['from_key']}_{f['to_key']}", t("pt_movement"))


# ------------------------------------------------------------------------------------------------ co-accused groups
def _dot(g: dict) -> str:
    q = lambda s: '"' + str(s).replace('"', "'") + '"'
    out = ["graph G {", "  rankdir=LR; bgcolor=transparent;", '  node [shape=ellipse, style=filled, fillcolor="#E8EEF5", color="#12355B", fontname="Helvetica", fontsize=11];',
           '  edge [color="#12355B", fontname="Helvetica", fontsize=10];']
    for m in g["visible_members"]:
        out.append(f"  {q(m['person_id'])} [label={q(m['name'])}];")
    for e in g["links"] + g["leads"]:
        out.append(f"  {q(e['a'])} -- {q(e['b'])} [label={q(len(e['cases']))}{', style=dashed' if e['kind'] == 'lead' else ''}];")
    out.append("}")
    return "\n".join(out)


def sec_groups() -> None:
    d = c_groups(ss()["user_id"], C.store()["path"])
    rows = d["rows"]
    st.markdown("**" + t("gp_head", n=len(rows)) + "**")
    st.caption(t("gp_note"))
    df = pd.DataFrame([{t("gp_id"): n["network_id"], t("gp_size"): n["size"], t("gp_vis"): n["n_visible"], t("c_district"): ", ".join(x for x in n["visible_districts"] if x),
                        t("gp_members"): "; ".join(n["members_preview"])} for n in rows])
    a, b = st.columns([2, 3])
    with a:
        st.caption(t("sel_hint"))
        n = I._pick(rows, df, "v2_gp_list", height=430)
    if not n:
        return
    g = W.group(C.user(), n["network_id"])
    if "visible_members" not in g:
        return
    with b:
        st.graphviz_chart(_dot(g), use_container_width=True)
        st.caption(t("gp_draw"))
        hidden = n["size"] - len(g["visible_members"])
        if hidden > 0:
            st.caption(t("gp_hidden", n=hidden))
    ids = sorted({c for e in g["links"] + g["leads"] for c in e["cases"]})
    _open_cases(ids, f"v2_gp_cases_{n['network_id']}", t("pt_groups"))


# ------------------------------------------------------------------------------------------------ words
def sec_words() -> None:
    kinds = [k for k in ("brand", "hazard", "source") if registry.enabled(k)]
    hb, hh = c_view("word_flags", *I._args(), "brand")["hand_check"], c_view("word_flags", *I._args(), "hazard")["hand_check"]
    st.caption(t("wd_note", b=hb.get("right", "—"), bn=hb.get("read", "—"), h=hh.get("right", "—"), hn=hh.get("read", "—"))
               + ("" if registry.enabled("source") else " " + t("wd_source_off")))
    if not kinds:
        return
    kind = st.radio(t("wd_kind"), kinds, horizontal=True, format_func=lambda k: t("wd_" + k), key="v2_wd_kind") if len(kinds) > 1 else kinds[0]
    d = c_view("word_flags", *I._args(), kind)
    st.markdown("**" + t("wd_cases", k=t("wd_" + kind).lower(), n=f"{d['cases']:,}") + "**")
    names = d["names"]
    df = pd.DataFrame([{t("wd_name"): n["name"], t("h_cases"): n["cases"], "2025": n["y2025"], "2026": n["y2026"], t("wd_st"): n["stations"]} for n in names])
    st.caption(t("sel_hint"))
    n = I._pick(names, df, f"v2_wd_names_{kind}", height=330)
    if n:
        rows = [r for r in d["rows"] if r["name"] == n["name"]][:500]
        st.caption(t("wd_cases_of", w=n["name"]))
        r = I._pick(rows, I._case_df(rows), f"v2_wd_cases_{kind}_{n['name']}", height=240)
        if r:
            if kind != "brand":
                I._description(r["case_id"], r["spans"])
            I._open_button(r["case_id"], t("pt_words"), f"v2_wd_open_{r['case_id']}")


# ------------------------------------------------------------------------------------------------ detecting units
def sec_units() -> None:
    st.caption(t("un_note"))
    if C.user().role != "HQ":
        st.info(t("un_hq"))
        return
    d = c_view("unit_yield", *I._args())
    only = st.checkbox(t("un_alltypes"), value=True, key="v2_un_all")
    rows = [r for r in d["rows"] if r["nature"] == "All offence types" or not only]
    P._grid(pd.DataFrame([{t("un_unit"): r["unit"], t("c_offence"): r["nature"], t("h_cases"): r["cases"], t("un_med"): r["median_litres"], t("un_arrest"): r["with_arrest_pct"],
                           t("un_veh"): r["with_vehicle_pct"], t("un_noacc"): r["no_accused_pct"]} for r in rows]), "v2_un_table", height=520, select=False)


# ------------------------------------------------------------------------------------------------ spikes
def sec_spikes() -> None:
    d = c_view("spike_alerts", *I._args())
    st.caption(t("sp_note", w=d["window"], b=d["base"]))
    cur = d["current"]
    st.markdown("**" + t("sp_now", d=cur[0]["as_of"] if cur else "—", n=len(cur)) + "**")
    if cur:
        df = pd.DataFrame([{t("c_station"): r["station"], t("c_offence"): r["nature"], t("sp_obs"): r["observed"], t("sp_exp"): r["expected"]} for r in cur])
        r = I._pick(cur, df, "v2_sp_now", height=200)
        if r:
            st.caption(t("sp_cases"))
            refs = W.spike_cases(C.user(), r["station_code"], r["nature"], r["as_of"])
            c2 = I._pick(refs, I._case_df(refs), f"v2_sp_now_cases_{r['station_code']}_{r['nature']}", height=220)
            if c2:
                C.open_case(c2["case_id"], t("pt_spikes"))
                P.go("cases")
    st.markdown("**" + t("sp_hist", n=len(d["starts"])) + "**")
    rows = d["starts"][:300]
    df = pd.DataFrame([{t("sp_week"): r["date"], t("c_station"): r["station"], t("c_offence"): r["nature"], t("sp_obs"): r["observed"], t("sp_exp"): r["expected"],
                        t("sp_next"): r["next_28_days"]} for r in rows])
    st.caption(t("sel_hint"))
    r = I._pick(rows, df, "v2_sp_hist", height=320) if rows else None
    if r:
        st.caption(t("sp_cases"))
        refs = W.spike_cases(C.user(), r["station_code"], r["nature"], r["date"])
        c2 = I._pick(refs, I._case_df(refs), f"v2_sp_cases_{r['station_code']}_{r['date']}_{r['nature']}", height=220)
        if c2:
            C.open_case(c2["case_id"], t("pt_spikes"))
            P.go("cases")


RENDER = {"next": sec_next, "belts": sec_belts, "movement": sec_movement, "groups": sec_groups, "words": sec_words, "units": sec_units, "spikes": sec_spikes}


def _on(k: str) -> bool:
    return any(registry.enabled(x) for x in ("brand", "hazard", "source")) if k == "words" else registry.enabled(FEATURE[k])


def _sections() -> None:
    keys = [k for k in SECTIONS if _on(k)]
    if not keys:
        return
    labels = {k: t("pt_" + k) for k in keys}
    if "v2_pt_sec" not in ss() and st.query_params.get("sec") in keys:       # deep link: ?page=patterns&sec=belts
        ss()["v2_pt_sec"] = st.query_params.get("sec")
    if ss().get("v2_pt_sec") not in keys:
        ss()["v2_pt_sec"] = keys[0]
    if hasattr(st, "segmented_control"):
        sec = st.segmented_control(t("nav_patterns"), keys, format_func=lambda k: labels[k], key="v2_pt_sec", label_visibility="collapsed") or keys[0]
    else:
        sec = st.radio(t("nav_patterns"), keys, format_func=lambda k: labels[k], key="v2_pt_sec", horizontal=True, label_visibility="collapsed")
    RENDER[sec]()
    from src.reports import lists as L                      # P22: masked export of the lists on this page (one audit entry per export)
    from src.ui.v2 import reports as R
    R.export_panel("v2_pt_ex", [n for n in L.names() if n not in R.CHECK_LISTS + R.DIGEST_LISTS])


def page_patterns() -> None:
    st.markdown(UI.crumbs(P._crumb_parts([t("nav_patterns")])), unsafe_allow_html=True)
    st.markdown(f'<div class="v2-h1">{esc(t("pt_title"))} — {esc(P._crumb_parts()[-1])}</div>', unsafe_allow_html=True)
    status = I.c_status(C.store()["path"])
    if not status.get("ok"):
        st.info(t("ck_stale") if status.get("reason") == "stale" else t("ck_missing"))
        return
    st.caption(t("pt_intro") + " " + t("ck_as_of", d=status.get("as_of") or "—"))
    P._drill_controls()
    C.fragment(_sections)()
