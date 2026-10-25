"""u-FIR dashboard (P9a) — Streamlit, importing the shared service layer directly (no business logic here).

    streamlit run src/ui/app.py

Deep links (used for demos and screenshots): ?user=si_mtm&page=case&case=MTM_2024_004&tab=legal&lang=te
    user: si_mtm | ci_mtm | ds_krishna | hq      page: search | case | person | networks | hotspots | review | audit
"""
from __future__ import annotations

import html
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402
import streamlit.components.v1 as components  # noqa: E402

from src import service as S  # noqa: E402
from src.ui.i18n import FIELD_TE, ROLE_LABEL, ROLE_TE, T  # noqa: E402

st.set_page_config(page_title="u-FIR", layout="wide", initial_sidebar_state="expanded")
ss = st.session_state
PAGES = ["search", "case", "person", "networks", "hotspots", "review", "audit"]
FIELD_COLOR = {"person": "#dbeafe", "seizure": "#fde68a", "place": "#d1fae5", "date": "#ede9fe", "section": "#fee2e2", "vehicle": "#fce7f3",
               "phone": "#fce7f3", "station": "#e5e7eb", "district": "#e5e7eb", "cr_no": "#e5e7eb", "event": "#e0f2fe"}

# ------------------------------------------------------------------------------------------------ state, deep links
if "init" not in ss:
    qp = st.query_params
    ss.user_id = qp.get("user") if qp.get("user") in S.DEMO_USERS else "si_mtm"
    ss.lang = qp.get("lang") if qp.get("lang") in ("en", "te") else "en"
    ss.nav = qp.get("page") if qp.get("page") in PAGES else "search"
    ss.case_id = qp.get("case")
    ss.person_id = qp.get("person")
    ss.network_id = qp.get("network") or "NET003"
    ss.q = qp.get("q", "")
    ss.case_tab = qp.get("tab")
    ss.card_idx = int(qp.get("card", 1)) if str(qp.get("card", "1")).isdigit() else 1
    ss.flash = None
    ss.init = True


def te() -> bool:
    return ss.lang == "te"


def tr(key: str, **kw) -> str:
    en, tel = T[key]
    s = tel if te() else en
    return s.format(**kw) if kw else s


def fld(f: str) -> str:
    return FIELD_TE.get(f, f) if te() else f.replace("_", " ")


def rol(r: str) -> str:
    return ROLE_TE.get(r, r) if te() else r.replace("_", " ")


def esc(s) -> str:
    return html.escape("" if s is None else str(s))


def goto(page: str, **kw):
    ss.nav = page
    for k, v in kw.items():
        ss[k] = v


def flash(msg: str, kind: str = "success"):
    ss.flash = (kind, msg)


def show_decision_result(r: dict):
    if r.get("ok"):
        flash(tr("recorded", seq=r["audit_seq"]))
    elif r.get("restricted"):
        flash(r["message_te"] if te() else r["message"], "warning")
    else:
        flash(r.get("error", "error"), "error")


# ------------------------------------------------------------------------------------------------ look
st.markdown("""
<style>
.block-container {padding-top: 3.2rem; max-width: 1500px;}
[data-testid="stSidebar"] {background: #f2f4f7;}
.ufir-banner {background: #12355b; color: #fff; padding: 12px 18px; border-radius: 4px; margin-bottom: 14px; display: flex;
              justify-content: space-between; align-items: center; gap: 16px; flex-wrap: wrap;}
.ufir-banner .t {font-size: 1.25rem; font-weight: 600; letter-spacing: .2px;}
.ufir-banner .s {font-size: .82rem; opacity: .85;}
.ufir-banner .u {font-size: .85rem; background: rgba(255,255,255,.12); padding: 6px 10px; border-radius: 4px; text-align: right;}
.restricted {border-left: 5px solid #9a3412; background: #fff7ed; padding: 14px 18px; border-radius: 4px; margin: 6px 0 10px 0;}
.restricted .rt {font-weight: 700; color: #9a3412; text-transform: uppercase; font-size: .78rem; letter-spacing: .6px;}
.restricted .rm {font-size: 1.05rem; margin: 4px 0; color: #1f2937;}
.restricted .rn {font-size: .82rem; color: #57534e;}
.doc {font-family: ui-monospace, Menlo, Consolas, monospace; white-space: pre-wrap; border: 1px solid #d0d7de; padding: 12px 14px;
      height: 540px; overflow: auto; background: #fff; font-size: .82rem; line-height: 1.55; border-radius: 4px;}
.doc mark {padding: 0 1px; border-radius: 2px; color: inherit;}
.doc mark.rv {outline: 1.5px dashed #b91c1c;}
.chip {display: inline-block; padding: 1px 9px; border: 1px solid #c8d1dc; border-radius: 10px; margin: 2px 3px 2px 0; font-size: .8rem; background: #f6f8fa;}
.risk {border-radius: 6px; padding: 12px 16px; margin-bottom: 8px; border: 1px solid;}
.risk .rb {font-size: 1.35rem; font-weight: 700;}
.risk .rs {font-size: .85rem; color: #374151;}
.band-high {background: #fdecea; border-color: #e5a29b;} .band-high .rb {color: #9b1c1c;}
.band-medium {background: #fff6e0; border-color: #e8c77a;} .band-medium .rb {color: #8a5a00;}
.band-low {background: #eef4ee; border-color: #a9c7a9;} .band-low .rb {color: #2f5d34;}
.guard {border: 1px solid #9fb3c8; background: #f4f7fb; padding: 9px 12px; border-radius: 4px; font-size: .84rem; color: #1e3a5f;}
.cite {font-size: 1.05rem; font-weight: 650; color: #12355b;}
.tier {font-size: .72rem; text-transform: uppercase; letter-spacing: .5px; padding: 1px 7px; border-radius: 3px; background: #e3ebf5; color: #12355b; margin-left: 6px;}
.passage {border-left: 3px solid #12355b; background: #f7f9fc; padding: 6px 10px; margin: 6px 0; font-size: .86rem; font-family: Georgia, serif;}
.small {font-size: .8rem; color: #4b5563;}
.flag {border-left: 4px solid #b45309; background: #fffbeb; padding: 8px 12px; border-radius: 3px; margin-bottom: 4px; font-size: .9rem;}
.ctx {font-family: ui-monospace, Menlo, Consolas, monospace; font-size: .82rem; background: #fff; border: 1px solid #e5e7eb; padding: 6px 9px; border-radius: 3px;}
.ctx mark {background: #fde68a; outline: 1.5px dashed #b91c1c;}
</style>""", unsafe_allow_html=True)


def show_restricted(r: dict, compact: bool = False):
    msg = r.get("message_te") if te() else r.get("message")
    note = "" if compact else f'<div class="rn">{esc(tr("restricted_note"))}</div>'
    st.markdown(f'<div class="restricted"><div class="rt">{esc(tr("restricted_title"))}</div><div class="rm">{esc(msg)}</div>{note}</div>',
                unsafe_allow_html=True)


# ------------------------------------------------------------------------------------------------ sidebar: sign-in, language, navigation
with st.sidebar:
    st.markdown("### u-FIR")
    st.radio(tr("language"), ["en", "te"], key="lang", format_func=lambda x: {"en": "English", "te": "తెలుగు"}[x], horizontal=True)
    st.selectbox(tr("sign_in"), list(S.DEMO_USERS), key="user_id", format_func=lambda u: S.DEMO_USERS[u][2])
    user = S.demo_user(ss.user_id)
    rl = ROLE_LABEL[user.role][1 if te() else 0]
    st.caption(f"{rl} · {tr('jurisdiction')}: **{user.jurisdiction}**  \n{tr('stations')}: {len(user.stations)}")
    st.divider()
    st.radio(tr("go_to"), PAGES, key="nav", format_func=lambda p: tr("p_" + p))

st.markdown(f'<div class="ufir-banner"><div><div class="t">{esc(tr("app_title"))}</div><div class="s">{esc(tr("dept"))}</div></div>'
            f'<div class="u">{esc(S.DEMO_USERS[ss.user_id][2])}<br>{esc(rl)} · {esc(user.jurisdiction)}</div></div>', unsafe_allow_html=True)
if ss.flash:
    kind, msg = ss.flash
    getattr(st, kind)(msg)
    ss.flash = None


# ------------------------------------------------------------------------------------------------ helpers
def fact_text(field: str, v: dict, n: dict) -> str:
    v, n = v or {}, n or {}
    if field == "person":
        return f'{v.get("name_as_written")} ({rol(v.get("role") or "?")})'
    if field == "seizure":
        q = v.get("quantity_as_written") or ("పరిమాణం పేర్కొనలేదు" if te() else "quantity not stated")
        return f'{v.get("item")}: {q}'
    if field == "place":
        return f'{v.get("name")} ({(v.get("role") or "").replace("_", " ")})'
    if field == "date":
        return f'{n.get("iso") or v.get("raw")} ({(v.get("event_type") or "").replace("_", " ")})'
    if field == "section":
        return f'{n["act"]} s.{n["section"]}' if n.get("act") else (v.get("raw") or "")
    if field in ("vehicle", "phone"):
        return n.get("canonical") or v.get("as_written") or ""
    if field in ("station", "district"):
        return v.get("name") or ""
    if field == "cr_no":
        return v.get("cr_no") or ""
    if field == "event":
        return (v.get("event_type") or "").replace("_", " ")
    return str(v)


def highlight(text: str, spans: list[dict]) -> str:
    out, pos = [], 0
    for sp in sorted(spans, key=lambda s: (s["start"], -s["end"])):
        if sp["start"] < pos:
            continue
        out.append(esc(text[pos:sp["start"]]))
        title = f'{sp["fact_id"]} · {sp["field"]} · {tr("confidence")} {sp["confidence"]:.2f} · {sp["status"].replace("_", " ")}'
        cls = ' class="rv"' if sp["status"] == "needs_review" else ""
        out.append(f'<mark{cls} style="background:{FIELD_COLOR.get(sp["field"], "#eee")}" title="{esc(title)}">{esc(text[sp["start"]:sp["end"]])}</mark>')
        pos = sp["end"]
    out.append(esc(text[pos:]))
    return "".join(out)


def decision_text(d: dict | None) -> str:
    if not d:
        return ""
    return f'{tr("decided")}: **{d["action"]}** — {d["by"]} ({d["role"]}), {d["at"][:16].replace("T", " ")}'


def dot_network(net: dict, focus: str | None = None) -> str:
    L = ['graph G {', 'graph [layout=neato, overlap=false, splines=true, bgcolor="transparent", pad=0.2, size="10,5.5"];',
         'node [shape=box, style="rounded,filled", fillcolor="#eef3fa", color="#5b7aa6", fontname="Helvetica", fontsize=10, margin="0.08,0.03"];',
         'edge [color="#33507a"];']
    for m in net["visible_members"]:
        extra = ', fillcolor="#fde68a", color="#8a5a00", penwidth=2' if m["person_id"] == focus else ""
        L.append(f'"{m["person_id"]}" [label="{m["name"]}\\n{m["person_id"]}"{extra}];')
    for e in net["links"]:
        L.append(f'"{e["a"]}" -- "{e["b"]}" [penwidth=2, tooltip="{", ".join(e["types"])}"];')
    for e in net["leads"]:
        L.append(f'"{e["a"]}" -- "{e["b"]}" [style=dashed, color="#b45309", tooltip="lead: {", ".join(e["types"])}"];')
    L.append("}")
    return "\n".join(L)


def name_of(net: dict, pid: str) -> str:
    return next((m["name"] for m in net["visible_members"] if m["person_id"] == pid), pid)


def edge_table(net: dict, edges: list[dict]) -> pd.DataFrame:
    return pd.DataFrame([{"A": name_of(net, e["a"]), "B": name_of(net, e["b"]), "evidence": ", ".join(t.replace("_", " ") for t in e["types"]),
                          "cases": ", ".join(e["cases"])} for e in edges])


# ------------------------------------------------------------------------------------------------ pages
def page_search():
    st.subheader(tr("p_search"))
    st.text_input(tr("search_box"), key="q", help=tr("search_help"))
    ex = ["చ. భాస్కర్", "Kakarla Siva", "Gopi Madala", "AP16", "MTM_2024_004", "Kolakaluru"]
    cols = st.columns([1] + [1.3] * len(ex))
    cols[0].caption(tr("try"))
    for c, e in zip(cols[1:], ex):
        c.button(e, key=f"ex_{e}", on_click=lambda e=e: ss.__setitem__("q", e), width="stretch")
    q = (ss.q or "").strip()
    if not q:
        return
    r = S.search(user, q)
    for stub in r["restricted"]:
        show_restricted(stub, compact=True)
    c1, c2 = st.columns(2)
    with c1:
        st.markdown(f"**{tr('persons')}** ({len(r['persons'])})")
        for p in r["persons"]:
            with st.container(border=True):
                a, b = st.columns([3, 1])
                a.markdown(f"**{esc(p['name'])}** · `{p['person_id']}`  \n"
                           f"<span class='small'>{tr('matched_spellings')}: {' · '.join(esc(s) for s in p['matched_spellings'])}<br>"
                           f"{', '.join(rol(x) for x in p['roles'])} · {p['n_cases_in_scope']} {tr('cases').lower()}</span>", unsafe_allow_html=True)
                b.button(tr("open"), key=f"sp_{p['person_id']}", on_click=goto, args=("person",), kwargs={"person_id": p["person_id"]})
                for stub in p["linked_elsewhere"]:
                    st.caption("↳ " + (stub["message_te"] if te() else stub["message"]))
    with c2:
        st.markdown(f"**{tr('cases')}** ({len(r['cases'])})")
        for c in r["cases"]:
            with st.container(border=True):
                a, b = st.columns([3, 1])
                a.markdown(f"**{c['case_id']}** · {esc(c['station'])}, {esc(c['district'])}  \n"
                           f"<span class='small'>{tr('fir_date')} {c['fir_date']} · {tr('cr_no')} {esc(c['cr_no'])} · {', '.join(c['substances'])}</span>",
                           unsafe_allow_html=True)
                b.button(tr("open"), key=f"sc_{c['case_id']}", on_click=goto, args=("case",), kwargs={"case_id": c["case_id"]})
    if not (r["persons"] or r["cases"] or r["restricted"]):
        st.info(tr("no_results"))


def _case_picker() -> str | None:
    items = S.list_cases(user, limit=1000)["items"]
    ids = [c["case_id"] for c in items]
    if not ss.case_id and ids:
        ss.case_id = ids[0]
    opts = ids + ([ss.case_id] if ss.case_id and ss.case_id not in ids else [])
    a, b = st.columns([2, 1])
    sel = a.selectbox(tr("case_pick"), opts, index=opts.index(ss.case_id) if ss.case_id in opts else 0)
    if sel != ss.case_id:
        ss.case_id = sel
    b.text_input(tr("case_type"), key="case_typed", on_change=lambda: ss.__setitem__("case_id", (ss.case_typed or "").strip().upper() or ss.case_id))
    return ss.case_id


def page_case():
    st.subheader(tr("p_case"))
    cid = _case_picker()
    if not cid:
        return
    c = S.get_case(user, cid, ss.lang)
    if c.get("restricted"):
        st.markdown(f"#### {esc(cid)}")
        show_restricted(c)
        return
    if c.get("error"):
        st.warning(tr("not_found"))
        return
    m, j = c["meta"], c["jurisdiction"]
    stn = j["station_te"] if te() else j["station"]
    dist = j["district_te"] if te() else j["district"]
    st.markdown(f"#### {cid} — {esc(stn)}, {esc(dist)}")
    st.caption(f"{tr('cr_no')} {m['cr_no']} · {tr('fir_date')} {m['fir_date']} · {m['n_documents']} {tr('documents').lower()} · "
               f"{c['info']['facts_total']} facts, {c['info']['needs_review']} {tr('needs_review')}")
    tabs_keys = ["evidence", "summary", "legal", "persons"]
    labels = [tr("document") + " & " + tr("facts").lower(), tr("summary_tl"), f"{tr('legal')} ({c['legal']['suggestions']}) · {tr('flags').split(' —')[0]} ({c['legal']['flags']})",
              tr("persons_in_case")]
    default = labels[tabs_keys.index(ss.case_tab)] if ss.case_tab in tabs_keys else labels[0]     # deep link ?tab=legal
    tabs = dict(zip(tabs_keys, st.tabs(labels, default=default)))

    with tabs["evidence"]:
        docs = m["documents"]
        dsel = st.radio(tr("document"), [d["doc_id"] for d in docs], horizontal=True, format_func=lambda d: d.split("/")[-1])
        d = S.get_document(user, dsel)
        left, right = st.columns([3, 2])
        with left:
            st.caption(tr("doc_hint"))
            st.markdown(f'<div class="doc">{highlight(d["text"], d["spans"])}</div>', unsafe_allow_html=True)
        with right:
            facts = S.get_facts(user, cid)["facts"]
            st.markdown(f"**{tr('facts')}** ({len(facts)})")
            df = pd.DataFrame([{"id": f["fact_id"].split(":")[-1], "field": fld(f["field"]), "value": fact_text(f["field"], f["value"], f["normalized"]),
                                tr("confidence"): round(f["confidence"], 2),
                                "status": (f["officer_decision"] or {}).get("action") or (tr("needs_review") if f["status"] == "needs_review" else tr("auto_accepted"))}
                               for f in sorted(facts, key=lambda f: (f["status"] != "needs_review", f["fact_id"]))])
            st.dataframe(df, hide_index=True, width="stretch", height=330,
                         column_config={"id": st.column_config.TextColumn(width="small"), "field": st.column_config.TextColumn(width="small"),
                                        tr("confidence"): st.column_config.NumberColumn(width="small"), "value": st.column_config.TextColumn(width="medium")})
            with st.expander(tr("decide_fact"), expanded=False):
                with st.form(f"factform_{cid}"):
                    fid = st.selectbox(tr("fact"), [f["fact_id"] for f in facts],
                                       format_func=lambda x: next(f"{x.split(':')[-1]} · {fld(f['field'])} · {fact_text(f['field'], f['value'], f['normalized'])}" for f in facts if f["fact_id"] == x))
                    act = st.radio(tr("action"), ["accept", "edit", "reject"], horizontal=True, format_func=tr)
                    nv = st.text_input(tr("new_value"))
                    rsn = st.text_input(tr("reason"))
                    if st.form_submit_button(tr("record")):
                        show_decision_result(S.decide_fact(user, fid, act, nv or None, rsn))
                        st.rerun()

    with tabs["summary"]:
        st.markdown(f"**{tr('summary')}**")
        st.markdown("\n".join(f"- {esc(s['text'])}" for s in c["summary"]))
        st.markdown(f"**{tr('timeline')}**")
        st.dataframe(pd.DataFrame([{"date": e["date"], "event": e["text"]} for e in c["timeline"]]), hide_index=True, width="stretch")

    with tabs["legal"]:
        lg = S.get_legal(user, cid)
        st.caption(tr("legal_note"))
        for n in lg["notes"]:
            st.caption("• " + (n.get("text_te") if te() else n.get("text")))
        lc, rc = st.columns([3, 2])
        with lc:
            for s in lg["suggestions"]:
                with st.container(border=True):
                    st.markdown(f'<span class="cite">{esc(s["citation"])}</span><span class="tier">{esc(s["tier"])}</span><span class="tier">{esc(s["role"])}</span>'
                                f'<div class="small">{esc(s["title"])}</div>', unsafe_allow_html=True)
                    st.markdown(f'**{tr("why")}:** {esc(s["reason_te"] if te() else s["reason_en"])}')
                    st.markdown(f'<div class="small">{tr("statute_text")}</div><div class="passage">{esc(s["statute_passage"])}</div>', unsafe_allow_html=True)
                    trig = "; ".join(f'{t["summary"]} — “{t["evidence"]["text"]}” ({t["fact_id"].split(":")[-1]})' for t in s["triggering_facts"])
                    st.markdown(f'<div class="small">{tr("based_on")}: {esc(trig)}<br>{tr("source")}: <a href="{esc(s["source_url"])}" target="_blank">{esc(s["source_url"])}</a> '
                                f'· fetched {esc(s["fetched"])} · text sha256 {esc(s["sha256_text"][:12])}…</div>', unsafe_allow_html=True)
                    if s["officer_decision"]:
                        st.markdown(decision_text(s["officer_decision"]))
                    with st.expander(tr("record")):
                        with st.form(f"lg_{s['suggestion_id']}"):
                            act = st.radio(tr("action"), ["accept", "edit", "reject"], horizontal=True, format_func=tr)
                            ec = st.text_input(tr("edited_citation"))
                            rsn = st.text_input(tr("reason"))
                            if st.form_submit_button(tr("record")):
                                show_decision_result(S.decide_legal_suggestion(user, s["suggestion_id"], act, rsn, ec or None))
                                st.rerun()
        with rc:
            st.markdown(f"**{tr('flags')}**")
            if not lg["flags"]:
                st.caption(tr("no_flags"))
            for f in lg["flags"]:
                st.markdown(f'<div class="flag">{esc(f["text_te"] if te() else f["text_en"])}</div>', unsafe_allow_html=True)
                if f["officer_decision"]:
                    st.markdown(decision_text(f["officer_decision"]))
                with st.expander(tr("record")):
                    with st.form(f"fl_{f['flag_id']}"):
                        act = st.radio(tr("action"), ["acknowledge", "dismiss", "corrected"], horizontal=True, format_func=tr)
                        rsn = st.text_input(tr("reason"))
                        if st.form_submit_button(tr("record")):
                            show_decision_result(S.decide_consistency_flag(user, f["flag_id"], act, rsn))
                            st.rerun()

    with tabs["persons"]:
        for p in c["persons"]:
            with st.container(border=True):
                a, b = st.columns([4, 1])
                a.markdown(f"**{esc(p['name'])}** · `{p['person_id']}` · {', '.join(rol(r) for r in p['roles'])}  \n"
                           f"<span class='small'>{len(p['other_cases_in_scope'])} {tr('other_cases')}</span>", unsafe_allow_html=True)
                b.button(tr("open"), key=f"cp_{p['person_id']}", on_click=goto, args=("person",), kwargs={"person_id": p["person_id"]})
                for stub in p["linked_elsewhere"]:
                    st.caption("↳ " + (stub["message_te"] if te() else stub["message"]))


def risk_card(rc: dict | None):
    st.markdown(f"**{tr('risk_title')}**")
    if rc is None:
        st.caption(tr("not_scored"))
        return
    if rc.get("restricted") and "band" not in rc:
        show_restricted(rc, compact=True)
        return
    band_txt = rc["band_text_te"] if te() else rc["band_text_en"]
    st.markdown(f'<div class="risk band-{rc["band"]}"><div class="rb">{esc(band_txt)}</div>'
                f'<div class="rs">{tr("score")} {rc["score"]:.2f} · {tr("rank", r=rc["district_rank"], n=rc["district_n"])} · {tr("as_of")} {rc["as_of"]}</div></div>',
                unsafe_allow_html=True)
    if rc.get("factors") is None:
        st.caption(tr("factors_hidden"))
        for stub in rc.get("factors_restricted", []):
            show_restricted(stub, compact=True)
    else:
        st.markdown(f"<span class='small'>{tr('top_factors')}</span>", unsafe_allow_html=True)
        if not rc["factors"]:
            st.caption("—")
        for i, f in enumerate(rc["factors"][:3], 1):
            st.markdown(f"{i}. {esc(f['text_te'] if te() else f['text_en'])} <span class='small'>(+{f['contribution_logodds']:.2f} log-odds)</span>",
                        unsafe_allow_html=True)
    st.markdown(f'<div class="guard">{esc(rc["guardrail_te"] if te() else rc["guardrail_en"])}</div>', unsafe_allow_html=True)
    st.caption(f"model {rc['model_version']} · score record #{rc['score_id']}")


def page_person():
    st.subheader(tr("p_person"))
    ps = S.list_persons(user)["persons"]
    ids = [p["person_id"] for p in ps]
    names = {p["person_id"]: p["name"] for p in ps}
    if not ss.person_id and ids:
        ss.person_id = ids[0]
    opts = ids + ([ss.person_id] if ss.person_id and ss.person_id not in ids else [])
    sel = st.selectbox(tr("person_pick"), opts, index=opts.index(ss.person_id) if ss.person_id in opts else 0,
                       format_func=lambda x: f"{names.get(x, '—')} · {x}")
    if sel != ss.person_id:
        ss.person_id = sel
    p = S.get_person(user, ss.person_id)
    if p.get("restricted"):
        show_restricted(p)
        return
    if p.get("error"):
        st.warning(tr("not_found"))
        return
    st.markdown(f"#### {esc(p['name'])} · `{p['person_id']}`")
    left, right = st.columns([3, 2])
    with left:
        st.markdown(f"<span class='small'>{tr('spellings')}</span><br>" + "".join(f"<span class='chip'>{esc(s)}</span>" for s in p["spellings"]),
                    unsafe_allow_html=True)
        st.markdown(f"<span class='small'>{tr('roles')}</span><br>" + "".join(f"<span class='chip'>{esc(rol(r))}</span>" for r in p["roles"]),
                    unsafe_allow_html=True)
        if p["attributes"]:
            lab = {"relation_name": "relation", "village": "village", "age": "age", "alias": "alias"}
            st.markdown(f"<span class='small'>{tr('attributes')}</span><br>" + " ".join(
                f"<span class='chip'>{lab.get(k, k)}: {esc(', '.join(v))}</span>" for k, v in p["attributes"].items()), unsafe_allow_html=True)
        st.markdown(f"**{tr('cases_by_district')}**")
        for dname, cids in p["cases_by_district"].items():
            st.markdown(f"<span class='small'>{esc(dname)} ({len(cids)})</span>", unsafe_allow_html=True)
            cols = st.columns(4)
            for i, cid in enumerate(cids):
                roles = next(c["roles"] for c in p["cases"] if c["case_id"] == cid)
                cols[i % 4].button(cid, key=f"pc_{cid}", help=", ".join(rol(r) for r in roles), on_click=goto, args=("case",), kwargs={"case_id": cid},
                                   width="stretch")
        if p["linked_elsewhere"]:
            st.markdown(f"**{tr('linked_elsewhere')}**")
            for stub in p["linked_elsewhere"]:
                show_restricted(stub, compact=True)
    with right:
        risk_card(p["risk"])
    st.markdown(f"**{tr('network')}**")
    net = p["network"]
    if not net:
        st.caption(tr("no_network"))
        return
    st.caption(f"{net['network_id']} · {net['size']} · " + ("solid = link, dashed = lead" if not te() else "గీత = లింక్, చుక్కల గీత = సూచన"))
    st.graphviz_chart(dot_network(net, p["person_id"]), width="content")
    for stub in net["restricted_members"]:
        st.caption("↳ " + (stub["message_te"] if te() else stub["message"]))


def page_networks():
    st.subheader(tr("p_networks"))
    nl = S.list_networks(user)["networks"]
    st.markdown(f"**{tr('networks_list')}**")
    if not nl:
        st.info(tr("no_results"))
        return
    st.dataframe(pd.DataFrame([{"network": n["network_id"], "size": n["size"], "visible": n["n_visible"], "districts": ", ".join(n["visible_districts"]),
                                "members": ", ".join(n["members_preview"])} for n in nl]), hide_index=True, width="stretch")
    ids = [n["network_id"] for n in nl]
    if ss.network_id not in ids:
        ss.network_id = ids[0]
    sel = st.selectbox(tr("network_pick"), ids, index=ids.index(ss.network_id))
    ss.network_id = sel
    net = S.get_network(user, sel)
    if net.get("restricted"):
        show_restricted(net)
        return
    full = not net["restricted_members"]
    hero = ROOT / "proposal" / "assets" / "network_N5.png"
    if sel == "NET003" and full and hero.exists():
        st.image(str(hero), caption=tr("hero_caption"), width="stretch")
    st.caption("solid = link, dashed = lead" if not te() else "గీత = లింక్, చుక్కల గీత = సూచన")
    st.graphviz_chart(dot_network(net), width="content")
    a, b = st.columns(2)
    with a:
        st.markdown(f"**{tr('links')}** ({len(net['links'])})")
        if net["links"]:
            st.dataframe(edge_table(net, net["links"]), hide_index=True, width="stretch")
    with b:
        st.markdown(f"**{tr('leads')}** ({len(net['leads'])})")
        if net["leads"]:
            st.dataframe(edge_table(net, net["leads"]), hide_index=True, width="stretch")
    if net["restricted_members"]:
        st.markdown(f"**{tr('members_hidden')}**")
        for stub in net["restricted_members"]:
            show_restricted(stub, compact=True)


@st.cache_data(show_spinner=False)
def _hotspots(stations: tuple, role: str, offence, start, end):
    return S.hotspots(user, offence, start, end)


def page_hotspots():
    from src.hotspots.hotspots import OFFENCE_LABEL, OFFENCE_LABEL_TE, folium_map
    st.subheader(tr("p_hotspots"))
    labels = OFFENCE_LABEL_TE if te() else OFFENCE_LABEL
    a, b = st.columns(2)
    off = a.selectbox(tr("offence"), [None, "arrack", "wash", "liquor", "ganja", "decoy_sale"], format_func=lambda o: tr("all_types") if o is None else labels[o])
    windows = {"all": (None, None), "2021–2023": ("2021-01-01", "2023-12-31"), "2024–2026": ("2024-01-01", "2026-12-31")}
    w = b.selectbox(tr("period"), list(windows), format_func=lambda k: tr("all_years") if k == "all" else k)
    h = _hotspots(tuple(sorted(user.stations)), user.role, off, *windows[w])
    clusters = {k: v for k, v in h["clusters"].items() if k != "all"}
    n = sum(len(v) for v in clusters.values())
    st.markdown(f"**{tr('hotspots_found', n=n)}**")
    st.caption(tr("hotspot_note"))
    m = folium_map(h["points"], clusters, None, ss.lang)
    map_html = m.get_root().render()          # our own map of our own records (not user-supplied HTML)
    if hasattr(st, "iframe"):
        st.iframe(map_html, height=560)
    else:
        components.html(map_html, height=560)
    rows = [{"hotspot": c["cluster_id"], "offence": labels.get(k, k), "cases": c["n_cases"], "places": ", ".join(f"{p} ({k2})" for p, k2 in c["places"]),
             "districts": ", ".join(c["districts"]), "first": c["first"], "last": c["last"]} for k, v in clusters.items() for c in v]
    if rows:
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")


def _card_evidence(card: dict):
    ev = card["evidence"]
    if len(ev) <= 4:
        cols = st.columns(len(ev))
        for col, e in zip(cols, ev):
            with col:
                with st.container(border=True):
                    if not e.get("person_id"):
                        show_restricted(e, compact=True)
                        continue
                    st.markdown(f"`{e['person_id']}`" + ("" if e["fully_in_scope"] else " ·  *" + tr("linked_elsewhere").lower() + "*"))
                    st.markdown("".join(f"<span class='chip'>{esc(s)}</span>" for s in e["spellings"]), unsafe_allow_html=True)
                    st.markdown(f"<span class='small'>{tr('roles')}: {', '.join(rol(r) for r in e['roles'])}<br>{tr('cases')}: {', '.join(e['cases'])}<br>"
                                f"relation: {esc(', '.join(e['relation_names']) or '—')}<br>village: {esc(', '.join(e['villages']) or '—')}<br>"
                                f"age: {esc(', '.join(e['ages']) or '—')}<br>vehicle: {esc(', '.join(e['vehicles']) or '—')}</span>", unsafe_allow_html=True)
    else:
        table = {}
        for i, e in enumerate(ev, 1):
            colname = e.get("person_id") or f"#{i}"
            if not e.get("person_id"):
                table[colname] = {"spellings": e["message_te"] if te() else e["message"]}
                continue
            table[colname] = {"spellings": " · ".join(e["spellings"]), "roles": ", ".join(e["roles"]), "cases": ", ".join(e["cases"]),
                              "relation": ", ".join(e["relation_names"]), "village": ", ".join(e["villages"]), "age": ", ".join(e["ages"]),
                              "vehicle": ", ".join(e["vehicles"])}
        st.dataframe(pd.DataFrame(table), width="stretch")


def page_review():
    st.subheader(tr("p_review"))
    t1, t2 = st.tabs([tr("r_cards"), tr("r_facts")])
    with t1:
        total = S.identity_review_cards(user, limit=0)["total"]
        st.markdown(f"**{tr('cards_open', n=total)}**")
        if total:
            ss.card_idx = min(max(1, ss.card_idx), total)
            i = st.number_input(tr("card_no"), 1, total, key="card_idx") - 1
            card = S.identity_review_cards(user, limit=1, offset=int(i))["cards"][0]
            with st.container(border=True):
                st.markdown(f"#### {card['card_id']} — {tr('card_q', n=card['n_persons'])}")
                st.markdown(f"<span class='small'>{tr('card_why')}:</span> " + "".join(f"<span class='chip'>{esc(r)}</span>" for r in card["reasons"])
                            + f" <span class='small'>· max score {card['max_score']:.2f}</span>", unsafe_allow_html=True)
                _card_evidence(card)
                if not card["can_decide"]:
                    st.info(tr("cannot_decide"))
                else:
                    with st.form(f"card_{card['card_id']}"):
                        dec = st.radio(tr("action"), ["same_person", "different_people", "unsure"], horizontal=True, format_func=tr)
                        rsn = st.text_input(tr("reason"))
                        if st.form_submit_button(tr("record")):
                            show_decision_result(S.decide_identity_card(user, card["card_id"], dec, rsn))
                            st.rerun()
    with t2:
        lf = S.low_confidence_facts(user, limit=0)
        st.markdown(f"**{tr('facts_open', n=lf['total'])}**")
        per = 8
        pages = max(1, -(-lf["total"] // per))
        pg = st.number_input("page", 1, pages, 1, key="lf_page") - 1
        for f in S.low_confidence_facts(user, limit=per, offset=int(pg) * per)["facts"]:
            with st.container(border=True):
                st.markdown(f"**{f['case_id']}** · {fld(f['field'])} · {esc(fact_text(f['field'], f['value'], f['normalized']))} · "
                            f"{tr('confidence')} {f['confidence']:.2f} <span class='small'>({esc(f['rule'])})</span>", unsafe_allow_html=True)
                st.markdown(f'<div class="ctx">…{esc(f["context_before"])}<mark>{esc(f["evidence"]["text"])}</mark>{esc(f["context_after"])}…</div>',
                            unsafe_allow_html=True)
                with st.form(f"lf_{f['fact_id']}"):
                    a, b, c = st.columns([2, 2, 3])
                    act = a.radio(tr("action"), ["accept", "edit", "reject"], horizontal=True, format_func=tr)
                    nv = b.text_input(tr("new_value"))
                    rsn = c.text_input(tr("reason"))
                    if st.form_submit_button(tr("record")):
                        show_decision_result(S.decide_fact(user, f["fact_id"], act, nv or None, rsn))
                        st.rerun()


def page_audit():
    st.subheader(tr("p_audit"))
    st.caption(tr("audit_note"))
    if st.button(tr("verify"), type="primary"):
        ss.chain = S.verify_audit(user)
    if ss.get("chain"):
        r = ss.chain
        if r["ok"]:
            st.success(tr("chain_ok", n=f"{r['rows_checked']:,}", h=r["head_hash"][:16]))
        else:
            st.error(tr("chain_bad", seq=r["first_bad_seq"], reason=r["reason"]))
    a, b = st.columns(2)
    ev = a.radio(tr("event"), [None, "officer_action", "ai_output"], horizontal=True,
                 format_func=lambda x: {None: tr("ev_all"), "officer_action": tr("ev_officer"), "ai_output": tr("ev_ai")}[x])
    ot = b.selectbox(tr("object_type"), [None, "fact", "identity_merge", "identity_review_card", "network", "legal_suggestion", "consistency_flag", "risk_score"],
                     format_func=lambda x: tr("ev_all") if x is None else x)
    r = S.audit_log(user, limit=300, object_type=ot, event_type=ev)
    st.caption(tr("visible_rows", v=f"{r['total_visible']:,}", h=f"{r['not_in_your_jurisdiction']:,}"))
    st.dataframe(pd.DataFrame([{"#": x["seq"], "time (UTC)": x["ts"][:19].replace("T", " "), "actor": x["actor_id"], "role": x["role"] or "",
                                "event": x["event_type"], "object": f"{x['object_type']} {x['object_id']}", "action": x["action"], "reason": x["reason"] or "",
                                "model": x["model_version"] or "", "hash": x["row_hash"][:12] + "…", "prev": x["prev_hash"][:12] + "…"} for x in r["rows"]]),
                 hide_index=True, width="stretch", height=520)


{"search": page_search, "case": page_case, "person": page_person, "networks": page_networks, "hotspots": page_hotspots,
 "review": page_review, "audit": page_audit}[ss.nav]()
