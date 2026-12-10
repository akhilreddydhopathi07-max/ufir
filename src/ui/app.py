"""u-FIR dashboard (P9a, polished in P9b) — Streamlit, importing the shared service layer directly (no business logic here).

    streamlit run src/ui/app.py

Store: data/ufir.db when it exists (local pipeline); otherwise the prebuilt demo store demo/ufir_demo.db.gz (fresh clone,
Streamlit Community Cloud) — see src/demo_db.py. In demo mode decisions work but the copy resets every 24 hours.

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

import os

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402
import streamlit.components.v1 as components  # noqa: E402

from src import service as S  # noqa: E402
from src.ingest.jurisdiction import load_jurisdictions, station_code_from_case_id  # noqa: E402
from src.ui import explain as X  # noqa: E402
from src.ui import style as UI  # noqa: E402
from src.ui.i18n import (ACTION_TEXT, EDGE_TEXT, FIELD_TE, LEGAL_ROLE_TE, OBJECT_TEXT, ROLE_LABEL, ROLE_TE, SUBSTANCE_TE, T,  # noqa: E402
                         TIER_TE)

st.set_page_config(page_title="u-FIR", layout="wide", initial_sidebar_state="expanded")
ss = st.session_state
PAGES = ["search", "ask", "case", "person", "networks", "hotspots", "review", "audit"]
FIELD_COLOR = {"person": "#dbeafe", "seizure": "#fde68a", "place": "#d1fae5", "date": "#ede9fe", "section": "#fee2e2", "vehicle": "#fce7f3",
               "phone": "#fce7f3", "station": "#e5e7eb", "district": "#e5e7eb", "cr_no": "#e5e7eb", "event": "#e0f2fe"}
STORE = S.select_store()          # local data/ufir.db, the demo store (fresh clone / hosted), or UFIR_STORE=testdata (P13)
IS_REGISTER = S.is_register()     # the Department's test register: overview page first, ranked hotspots, test-data sign-ins
if IS_REGISTER:
    PAGES = ["overview"] + PAGES

# ------------------------------------------------------------------------------------------------ state, deep links
if "init" not in ss:
    qp = st.query_params
    ss.user_id = qp.get("user") if qp.get("user") in S.DEMO_USERS else S.default_user()
    ss.lang = qp.get("lang") if qp.get("lang") in ("en", "te") else "en"
    ss.nav = qp.get("page") if qp.get("page") in PAGES else PAGES[0]
    ss.case_id = qp.get("case")
    ss.person_id = qp.get("person")
    ss.network_id = qp.get("network") or "NET003"
    ss.q = qp.get("q", "")
    ss.case_tab = qp.get("tab")
    ss.card_idx = int(qp.get("card", 1)) if str(qp.get("card", "1")).isdigit() else 1
    ss.draft_auto = (qp.get("draft"), qp.get("dlang") or ss.lang) if qp.get("draft") in ("chargesheet", "diary") else None
    ss.ask_q = qp.get("ask", "")
    ss.ask_go = bool(qp.get("ask"))
    ss.flash = None
    ss.init = True


def te() -> bool:
    return ss.lang == "te"


def tr(key: str, **kw) -> str:
    en, tel = T[key]
    s = tel if te() else en
    return s.format(**kw) if kw else s


def pick(pair: tuple[str, str]) -> str:
    return pair[1] if te() else pair[0]


def fld(f: str) -> str:
    return FIELD_TE.get(f, f) if te() else f.replace("_", " ")


def rol(r: str) -> str:
    return ROLE_TE.get(r, r) if te() else r.replace("_", " ")


def act(a: str) -> str:
    return pick(ACTION_TEXT[a]) if a in ACTION_TEXT else a.replace("_", " ")


def esc(s) -> str:
    return html.escape("" if s is None else str(s))


def jur_names(case_id: str) -> tuple[str, str]:
    j = load_jurisdictions()["by_code"].get(station_code_from_case_id(case_id) or "", {})
    if te():
        return j.get("station_te") or j.get("station", ""), j.get("district_te") or j.get("district", "")
    return j.get("station", ""), j.get("district", "")


def dist(d: str | None) -> str:
    return (S.district_te(d) or d or "") if te() else (d or "")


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
UI.inject(st)                     # P15: one shared style module (src/ui/style.py) for every page and both stores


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
    st.caption(f"{rl} · {tr('jurisdiction')}: **{user.jurisdiction if not (IS_REGISTER and user.role == 'HQ') else tr('jur_all_test_stations', n=len(user.stations))}**  \n{tr('stations')}: {len(user.stations)}")
    st.divider()
    st.radio(tr("go_to"), PAGES, key="nav", format_func=lambda p: tr("p_" + p))

_dept = tr("dept_register") if IS_REGISTER else tr("dept")


def jur_label(u) -> str:
    """The jurisdiction as shown on screen. The service layer's English label for HQ on the test register gets its Telugu form here."""
    if IS_REGISTER and u.role == "HQ":
        return tr("jur_all_test_stations", n=len(u.stations))
    return u.jurisdiction


# the banner names the department only: the store statement is in the badge beside it and in the footer
st.markdown(UI.banner(tr("app_title"), _dept.split(" · ")[0], IS_REGISTER, tr("badge_register" if IS_REGISTER else "badge_synthetic"),
                      tr("badge_register_sub" if IS_REGISTER else "badge_synthetic_sub"), S.DEMO_USERS[ss.user_id][2], f"{rl} · {jur_label(user)}",
                      "తెలుగు" if te() else "English"), unsafe_allow_html=True)
if STORE["mode"] == "demo":
    st.markdown(f'<div class="demo-note">{esc(tr("demo_note"))}</div>', unsafe_allow_html=True)
if ss.flash:
    kind, msg = ss.flash
    getattr(st, kind)(msg)
    ss.flash = None


# ------------------------------------------------------------------------------------------------ helpers

def show_table(df, height: int | None = None, index: bool = False):
    """P15: small tables as styled HTML (navy header, zebra rows, right-aligned numbers, 16 px text)."""
    if index:
        df = df.reset_index().rename(columns={"index": ""})
    st.markdown(UI.table(df, height=height or (560 if len(df) > 14 else None)), unsafe_allow_html=True)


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
        status = tr("needs_review") if sp["status"] == "needs_review" else tr("auto_accepted")
        title = f'{sp["fact_id"]} · {fld(sp["field"])} · {tr("confidence")} {sp["confidence"]:.2f} · {status}'
        cls = ' class="rv"' if sp["status"] == "needs_review" else ""
        out.append(f'<mark{cls} style="background:{FIELD_COLOR.get(sp["field"], "#eee")}" title="{esc(title)}">{esc(text[sp["start"]:sp["end"]])}</mark>')
        pos = sp["end"]
    out.append(esc(text[pos:]))
    return "".join(out)


def decision_text(d: dict | None) -> str:
    if not d:
        return ""
    return f'{tr("decided")}: **{act(d["action"])}** — {d["by"]} ({d["role"]}), {d["at"][:16].replace("T", " ")}'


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
    return pd.DataFrame([{tr("col_a"): name_of(net, e["a"]), tr("col_b"): name_of(net, e["b"]),
                          tr("col_evidence"): ", ".join(pick(EDGE_TEXT[t]) if t in EDGE_TEXT else t.replace("_", " ") for t in e["types"]),
                          tr("col_cases"): ", ".join(e["cases"])} for e in edges])


def substances(xs: list[str]) -> str:
    return ", ".join(SUBSTANCE_TE.get(x, x) if te() else x for x in xs)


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
                           f"{', '.join(rol(x) for x in p['roles'])} · {p['n_cases_in_scope']} {tr('col_cases')}</span>", unsafe_allow_html=True)
                b.button(tr("open"), key=f"sp_{p['person_id']}", on_click=goto, args=("person",), kwargs={"person_id": p["person_id"]})
                for stub in p["linked_elsewhere"]:
                    st.caption("↳ " + (stub["message_te"] if te() else stub["message"]))
    with c2:
        st.markdown(f"**{tr('cases')}** ({len(r['cases'])})")
        for c in r["cases"]:
            stn, dst = jur_names(c["case_id"])
            with st.container(border=True):
                a, b = st.columns([3, 1])
                a.markdown(f"**{c['case_id']}** · {esc(stn)}, {esc(dst)}  \n"
                           f"<span class='small'>{tr('fir_date')} {c['fir_date']} · {tr('cr_no')} {esc(c['cr_no'])} · {esc(substances(c['substances']))}</span>",
                           unsafe_allow_html=True)
                b.button(tr("open"), key=f"sc_{c['case_id']}", on_click=goto, args=("case",), kwargs={"case_id": c["case_id"]})
    if not (r["persons"] or r["cases"] or r["restricted"]):
        st.info(tr("no_results"))


def _set_case_from_box():
    ss.case_id = (ss.case_typed or "").strip().upper() or ss.case_id


def _case_picker() -> str | None:
    """In-scope cases in the list; any other id can be typed — then the list shows no selection and the page shows only the
    blocked message (the label never claims an out-of-jurisdiction case is 'in your jurisdiction')."""
    items = S.list_cases(user, limit=1000)["items"]
    ids = [c["case_id"] for c in items]
    if not ss.case_id and ids:
        ss.case_id = ids[0]
    a, b = st.columns([2, 1])
    sel = a.selectbox(tr("cases_pick"), ids, index=ids.index(ss.case_id) if ss.case_id in ids else None, placeholder=tr("case_choose"))
    if sel is not None and sel != ss.case_id:
        ss.case_id = sel
    b.text_input(tr("case_type"), key="case_typed", on_change=_set_case_from_box)
    return ss.case_id


def page_case():
    st.subheader(tr("p_case"))
    cid = _case_picker()
    if not cid:
        return
    c = S.get_case(user, cid, ss.lang)
    if c.get("restricted"):
        st.markdown(f"#### {esc(tr('case_typed_head', c=cid))}")
        show_restricted(c)
        return
    if c.get("error"):
        st.warning(tr("not_found"))
        return
    m, j = c["meta"], c["jurisdiction"]
    stn = j["station_te"] if te() else j["station"]
    dname = j["district_te"] if te() else j["district"]
    st.markdown(f"#### {cid} — {esc(stn)}, {esc(dname)}")
    st.caption(f"{tr('cr_no')} {m['cr_no']} · {tr('fir_date')} {m['fir_date']} · {m['n_documents']} {tr('documents').lower()} · "
               f"{c['info']['facts_total']} {tr('facts_word')}, {c['info']['needs_review']} {tr('needs_review')}")
    tabs_keys = ["evidence", "summary", "legal", "persons", "draft"]
    labels = [tr("document") + " & " + tr("facts").lower(), tr("summary_tl"),
              f"{tr('legal')} ({c['legal']['suggestions']}) · {tr('flags').split(' —')[0]} ({c['legal']['flags']})", tr("persons_in_case"), tr("draft_tab")]
    default = labels[tabs_keys.index(ss.case_tab)] if ss.case_tab in tabs_keys else labels[0]     # deep link ?tab=legal
    tabs = dict(zip(tabs_keys, st.tabs(labels, default=default)))

    with tabs["evidence"]:
        docs = m["documents"]
        dsel = st.radio(tr("document"), [d["doc_id"] for d in docs], horizontal=True, format_func=lambda d: d.split("/")[-1])
        d = S.get_document(user, dsel)
        left, right = st.columns([11, 9])
        with left:
            st.caption(tr("doc_hint"))
            st.markdown(f'<div class="doc">{highlight(d["text"], d["spans"])}</div>', unsafe_allow_html=True)
        with right:
            facts = S.get_facts(user, cid)["facts"]
            dorder = {x["doc_id"]: i for i, x in enumerate(docs)}
            ordered = sorted(facts, key=lambda f: (dorder.get(f["doc_id"], 99), f["evidence"]["start"]))      # reading order
            all_docs = st.checkbox(tr("facts_all_docs"), key=f"fa_{cid}")
            shown = ordered if all_docs else [f for f in ordered if f["doc_id"] == dsel]
            n_rev = sum(1 for f in shown if f["status"] == "needs_review" and not f["officer_decision"])
            st.markdown(f"**{tr('facts')}**")
            st.caption(tr("facts_all", n=len(shown), r=n_rev) if all_docs else tr("facts_this_doc", n=len(shown), r=n_rev, t=len(facts)))
            rev_label = "● " + tr("needs_review")
            df = pd.DataFrame([{tr("col_field"): fld(f["field"]),
                                tr("col_value"): fact_text(f["field"], f["value"], f["normalized"]), tr("confidence"): round(f["confidence"], 2),
                                tr("col_status"): act((f["officer_decision"] or {}).get("action")) if f["officer_decision"]
                                else (rev_label if f["status"] == "needs_review" else tr("auto_accepted"))}
                               for f in shown])
            if len(df):
                df[tr("confidence")] = [f"{v:.2f}" for v in df[tr("confidence")]]
                df[tr("col_status")] = [f'<span class="pill">{esc(v)}</span>' if v == rev_label else esc(v) for v in df[tr("col_status")]]
            st.markdown(UI.table(df, numeric=(tr("confidence"),), html_cols=(tr("col_status"),), height=360), unsafe_allow_html=True)
            with st.expander(tr("decide_fact"), expanded=False):
                with st.form(f"factform_{cid}"):
                    fid = st.selectbox(tr("fact"), [f["fact_id"] for f in facts],
                                       format_func=lambda x: next(f"{x.split(':')[-1]} · {fld(f['field'])} · {fact_text(f['field'], f['value'], f['normalized'])}" for f in facts if f["fact_id"] == x))
                    a_ = st.radio(tr("action"), ["accept", "edit", "reject"], horizontal=True, format_func=tr)
                    nv = st.text_input(tr("new_value"))
                    rsn = st.text_input(tr("reason"))
                    if st.form_submit_button(tr("record")):
                        show_decision_result(S.decide_fact(user, fid, a_, nv or None, rsn))
                        st.rerun()

    with tabs["summary"]:
        st.markdown(f"**{tr('summary')}**")
        st.markdown("\n".join(f"- {esc(s['text'])}" for s in c["summary"]))
        st.markdown(f"**{tr('timeline')}**")
        show_table(pd.DataFrame([{tr("col_date"): e["date"], tr("col_event"): e["text"]} for e in c["timeline"]]))

    with tabs["legal"]:
        lg = S.get_legal(user, cid)
        st.caption(tr("legal_note"))
        for n in lg["notes"]:
            st.caption("• " + (n.get("text_te") if te() else n.get("text")))
        lc, rc = st.columns([3, 2])
        with lc:
            shown = lg["suggestions"]
            if IS_REGISTER:
                # P14: charging sections first; procedure, confiscation and conditional sections behind a toggle
                charging = [s for s in shown if s["tier"] == "core" and s["role"] in ("prohibition", "penalty")]
                show_all = st.toggle(tr("legal_show_all"), key=f"lg_all_{cid}")
                st.caption(tr("legal_counts", c=len(charging), o=len(shown) - len(charging)))
                shown = shown if show_all else charging
            for s in shown:
                tier = TIER_TE.get(s["tier"], s["tier"]) if te() else s["tier"]
                lrole = LEGAL_ROLE_TE.get(s["role"], s["role"]) if te() else s["role"]
                with st.container(border=True):
                    st.markdown(f'<span class="cite">{esc(s["citation"])}</span><span class="tier">{esc(tier)}</span><span class="tier">{esc(lrole)}</span>'
                                f'<div class="small">{esc(s["title"])}</div>', unsafe_allow_html=True)
                    st.markdown(f'**{tr("why")}:** {esc(s["reason_te"] if te() else s["reason_en"])}')
                    st.markdown(f'<div class="small">{tr("statute_text")}</div><div class="passage">{esc(s["statute_passage"])}</div>', unsafe_allow_html=True)
                    trig = "; ".join(f'{t["summary"]} — “{t["evidence"]["text"]}” ({t["fact_id"].split(":")[-1]})' for t in s["triggering_facts"])
                    st.markdown(f'<div class="small">{tr("based_on")}: {esc(trig)}<br>{tr("source")}: <a href="{esc(s["source_url"])}" target="_blank">{esc(s["source_url"])}</a> '
                                f'· {tr("fetched")} {esc(s["fetched"])} · {tr("text_hash")} {esc(s["sha256_text"][:12])}…</div>', unsafe_allow_html=True)
                    if s["officer_decision"]:
                        st.markdown(decision_text(s["officer_decision"]))
                    with st.expander(tr("record")):
                        with st.form(f"lg_{s['suggestion_id']}"):
                            a_ = st.radio(tr("action"), ["accept", "edit", "reject"], horizontal=True, format_func=tr)
                            ec = st.text_input(tr("edited_citation"))
                            rsn = st.text_input(tr("reason"))
                            if st.form_submit_button(tr("record")):
                                show_decision_result(S.decide_legal_suggestion(user, s["suggestion_id"], a_, rsn, ec or None))
                                st.rerun()
        with rc:
            ch = lg.get("charged") or {}
            if ch:                              # P13, register store: what officers charged + common practice (for legal-cell review)
                st.markdown(f"**{tr('charged_title')}**")
                st.markdown(f'<div class="flag">{esc(ch["charged"])}<br><span class="small">{esc(ch["offence_type"])}</span></div>', unsafe_allow_html=True)
                if ch.get("practice_2025"):
                    st.caption(tr("charged_practice") + " "
                               + "; ".join(f"{p['pattern']} — {100 * p['share_2025']:.0f}%" for p in ch["practice_2025"]))
            st.markdown(f"**{tr('flags')}**")
            if not lg["flags"]:
                st.caption(tr("no_flags"))
            for f in lg["flags"]:
                st.markdown(f'<div class="flag">{esc(f["text_te"] if te() else f["text_en"])}</div>', unsafe_allow_html=True)
                if f["officer_decision"]:
                    st.markdown(decision_text(f["officer_decision"]))
                with st.expander(tr("record")):
                    with st.form(f"fl_{f['flag_id']}"):
                        a_ = st.radio(tr("action"), ["acknowledge", "dismiss", "corrected"], horizontal=True, format_func=tr)
                        rsn = st.text_input(tr("reason"))
                        if st.form_submit_button(tr("record")):
                            show_decision_result(S.decide_consistency_flag(user, f["flag_id"], a_, rsn))
                            st.rerun()

    with tabs["draft"]:
        if IS_REGISTER:                                                     # P16: the Department's own forms, from the register
            RP.case_forms_panel(S, user, cid, ss.lang)
            st.divider()
        draft_tab(cid)

    with tabs["persons"]:
        for p in c["persons"]:
            with st.container(border=True):
                a, b = st.columns([4, 1])
                a.markdown(f"**{esc(p['name'])}** · `{p['person_id']}` · {', '.join(rol(r) for r in p['roles'])}  \n"
                           f"<span class='small'>{len(p['other_cases_in_scope'])} {tr('other_cases')}</span>", unsafe_allow_html=True)
                b.button(tr("open"), key=f"cp_{p['person_id']}", on_click=goto, args=("person",), kwargs={"person_id": p["person_id"]})
                for stub in p["linked_elsewhere"]:
                    st.caption("↳ " + (stub["message_te"] if te() else stub["message"]))


def _draft_html(d: dict) -> tuple[str, dict]:
    """Rendered draft: every line with numbered sources (hover shows each source), placeholders highlighted."""
    from src.draft.templates import PH
    num, out = {}, [f'<div class="dt">{esc(d["title"])}</div>']
    for s_ in d["sections"]:
        if s_["heading"]:
            out.append(f'<div class="dh">{esc(s_["heading"])}</div>')
        for ln in s_["lines"]:
            text = esc(ln["text"]).replace(esc(PH[d["lang"]]), f'<span class="ph">{esc(PH[d["lang"]])}</span>')
            sups = []
            for ref in ln["sources"]:
                num.setdefault(ref, len(num) + 1)
                info = d["sources"].get(ref, {})
                tip = f'{ref} · {info.get("field") or info.get("type", "")}: {info.get("evidence", "")}' + (f' ({info["doc_id"].split("/")[-1]})' if info.get("doc_id") else "")
                sups.append(f'<sup title="{esc(tip)}">{num[ref]}</sup>')
            cls = "dl banner" if ln["tid"] in ("banner", "basis_cs", "basis_cd") else "dl"
            out.append(f'<div class="{cls}">{text}{"".join(sups)}</div>')
    return '<div class="draft">' + "".join(out) + "</div>", num


def draft_tab(cid: str):
    a, b, c = st.columns([3, 2, 1.4])
    auto = ss.get("draft_auto")
    kinds = ["chargesheet", "diary"]
    kind = a.radio(tr("draft_kind"), kinds, horizontal=True, format_func=lambda k: tr("draft_" + k), key=f"dk_{cid}",
                   index=kinds.index(auto[0]) if auto else 0)
    langs = ["en", "te"]
    dlang = b.radio(tr("draft_lang"), langs, horizontal=True, format_func=lambda x: {"en": "English", "te": "తెలుగు"}[x], key=f"dl_{cid}",
                    index=langs.index(auto[1]) if auto else langs.index(ss.lang))
    key = f"draft_{cid}_{kind}_{dlang}"
    c.write("")
    if c.button(tr("draft_generate"), type="primary", key=f"dg_{cid}", width="stretch") or (auto and auto == (kind, dlang)):
        ss[key] = S.get_draft(user, cid, kind, dlang)
        ss.draft_auto = None
    d = ss.get(key)
    if not d:
        st.caption(tr("draft_none"))
        return
    if d.get("restricted"):
        show_restricted(d)
        return
    st.caption(tr("draft_hint") + " · " + tr("draft_stats", lines=d["n_lines"], facts=d["n_fact_lines"], ph=d["n_placeholders"], docs=len(d["basis_documents"])))
    left, right = st.columns([3, 2])
    with left:
        html_, num = _draft_html(d)
        st.markdown(html_, unsafe_allow_html=True)
        with st.expander(tr("draft_sources", n=len(num))):
            show_table(pd.DataFrame([{"#": n, "id": ref, tr("col_field"): (d["sources"].get(ref) or {}).get("field") or (d["sources"].get(ref) or {}).get("type"),
                                        tr("col_evidence"): (d["sources"].get(ref) or {}).get("evidence"), tr("document"): ((d["sources"].get(ref) or {}).get("doc_id") or "").split("/")[-1]}
                                       for ref, n in num.items()]))
    with right:
        with st.form(f"draftform_{key}"):
            txt = st.text_area(tr("draft_edit"), value=d["text"], height=640)
            rsn = st.text_input(tr("reason"))
            if st.form_submit_button(tr("draft_accept"), type="primary"):
                r = S.accept_draft(user, cid, kind, dlang, txt, rsn)
                if r.get("ok"):
                    flash(tr("draft_saved", seq=r["audit_seq"]))
                    ss[key] = S.get_draft(user, cid, kind, dlang)
                else:
                    show_decision_result(r)
                st.rerun()
        if d.get("accepted"):
            with st.expander(tr("draft_accepted") + f" ({len(d['accepted'])})"):
                for v in d["accepted"]:
                    st.caption(f"#{v['draft_id']} · {tr('draft_' + v['kind'])} · {v['lang']} · {act('accept_edited' if v['edited'] else 'accept')} — "
                               f"{v['by']} ({v['role']}), {v['at'][:16].replace('T', ' ')} · {tr('blanks_left', n=v['placeholders_left'])}")


def page_ask():
    from src.chat import assistant as A
    st.subheader(tr("p_ask"))
    st.caption(tr("ask_intro"))
    a, b = st.columns([6, 1])
    a.text_input(tr("ask_box"), key="ask_q", label_visibility="collapsed", placeholder=tr("ask_box"))
    b.button(tr("ask_btn"), type="primary", width="stretch", on_click=lambda: ss.__setitem__("ask_go", True))
    if ss.get("ask_go") and (ss.ask_q or "").strip():
        ss.ask_answer = (ss.user_id, A.answer(user, ss.ask_q, ss.lang))
        ss.ask_go = False
    res = ss.get("ask_answer")
    if res and res[0] == ss.user_id:
        ans = res[1]
        body = "".join(f'<div class="al">{esc(ln)}</div>' for ln in ans["lines"])
        st.markdown(f'<div class="answer"><div class="at">{esc(ans.get("title", ""))}</div>{body}</div>', unsafe_allow_html=True)
        for stub in ans["restricted"]:
            show_restricted(stub, compact=True)
        if ans["recognised"]:
            srcs = ans["sources"]
            st.markdown(f"**{tr('ask_sources')}:** {len(srcs['cases'])} {tr('ask_cases')} · {len(srcs['facts'])} {tr('ask_facts')}")
            if srcs["cases"]:
                cols = st.columns(6)
                for i, cid in enumerate(srcs["cases"][:30]):
                    cols[i % 6].button(cid, key=f"askc_{cid}", on_click=goto, args=("case",), kwargs={"case_id": cid}, width="stretch")
            st.caption(tr("ask_logged", seq=ans.get("audit_seq", "—")))
    st.markdown(f"**{tr('ask_examples')}**")
    for intent, exs in A.examples().items():
        cols = st.columns([2.2] + [1.6] * 3)
        cols[0].caption(A.label(intent)[1 if te() else 0])
        for col, e in zip(cols[1:], exs):
            col.button(e, key=f"askx_{e}", on_click=lambda e=e: (ss.__setitem__("ask_q", e), ss.__setitem__("ask_go", True)), width="stretch")
    st.divider()
    st.caption(tr("ask_footer"))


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
        st.markdown("\n".join(f"{i}. {esc(f['text_te'] if te() else f['text_en'])}" for i, f in enumerate(rc["factors"][:3], 1)))
    st.markdown(f'<div class="guard">{esc(rc["guardrail_te"] if te() else rc["guardrail_en"])}</div>', unsafe_allow_html=True)
    with st.expander(tr("risk_details")):
        st.caption(tr("risk_details_note"))
        if rc.get("factors"):
            show_table(pd.DataFrame([{tr("col_factor"): f["text_te"] if te() else f["text_en"], tr("col_weight"): f"+{f['contribution_logodds']:.2f}",
                                        tr("col_fvalue"): f.get("value")} for f in rc["factors"]]))
        st.caption(f"{tr('model_word')} {rc['model_version']} · {tr('score_record', n=rc['score_id'])}")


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
            lab = {"relation_name": tr("attr_relation"), "village": tr("attr_village"), "age": tr("attr_age"), "alias": tr("attr_alias")}
            st.markdown(f"<span class='small'>{tr('attributes')}</span><br>" + " ".join(
                f"<span class='chip'>{lab.get(k, k)}: {esc(', '.join(v))}</span>" for k, v in p["attributes"].items()), unsafe_allow_html=True)
        st.markdown(f"**{tr('cases_by_district')}**")
        for dname, cids in p["cases_by_district"].items():
            st.markdown(f"<span class='small'>{esc(dist(dname))} ({len(cids)})</span>", unsafe_allow_html=True)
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
    st.caption(f"{net['network_id']} · {tr('people_count', n=net['size'])} · {tr('legend_graph')}")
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
    show_table(pd.DataFrame([{tr("col_network"): n["network_id"], tr("col_size"): n["size"], tr("col_visible"): n["n_visible"],
                                tr("col_districts"): ", ".join(dist(d) for d in n["visible_districts"]), tr("col_members"): ", ".join(n["members_preview"])}
                               for n in nl]))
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
    st.caption(tr("legend_graph"))
    st.graphviz_chart(dot_network(net), width="content")
    a, b = st.columns(2)
    with a:
        st.markdown(f"**{tr('links')}** ({len(net['links'])})")
        if net["links"]:
            show_table(edge_table(net, net["links"]))
    with b:
        st.markdown(f"**{tr('leads')}** ({len(net['leads'])})")
        if net["leads"]:
            show_table(edge_table(net, net["leads"]))
    if net["restricted_members"]:
        st.markdown(f"**{tr('members_hidden')}**")
        for stub in net["restricted_members"]:
            show_restricted(stub, compact=True)


@st.cache_data(show_spinner=False)
def _hotspots(stations: tuple, role: str, store: str, offence, start, end):
    return S.hotspots(user, offence, start, end)


def page_hotspots():
    from src.hotspots.hotspots import OFFENCE_LABEL, OFFENCE_LABEL_TE, folium_map
    st.subheader(tr("p_hotspots"))
    labels = OFFENCE_LABEL_TE if te() else OFFENCE_LABEL
    a, b = st.columns(2)
    off = a.selectbox(tr("offence"), [None, "arrack", "wash", "liquor", "ganja", "decoy_sale"], format_func=lambda o: tr("all_types") if o is None else labels[o])
    windows = {"all": (None, None), "2021–2023": ("2021-01-01", "2023-12-31"), "2024–2026": ("2024-01-01", "2026-12-31")}
    w = b.selectbox(tr("period"), list(windows), format_func=lambda k: tr("all_years") if k == "all" else k)
    h = _hotspots(tuple(sorted(user.stations)), user.role, str(STORE["path"]), off, *windows[w])
    clusters = {k: v for k, v in h["clusters"].items() if k != "all"}
    n = sum(len(v) for v in clusters.values())
    st.markdown(f"**{tr('hotspots_found', n=n)}**")
    st.caption(tr("hotspot_note"))
    shown = [k for k in clusters if clusters[k]] or sorted({p["offence"] for p in h["points"] if p["offence"]})
    st.markdown(UI.legend(shown, labels), unsafe_allow_html=True)
    if st.toggle(tr("offline_map"), value=os.environ.get("UFIR_OFFLINE_MAP", "1") != "0", key="off_syn"):
        flat = [dict(c, offence=k) for k, v in clusters.items() for c in v]
        mc, _ = st.columns([3, 1])
        mc.pyplot(UI.offline_map(flat, None, h["points"], rank_key="cluster_id", fs=1.15), width="stretch")
    else:                                   # interactive map: needs internet (Leaflet scripts and map tiles are fetched online)
        m = folium_map(h["points"], clusters, None, ss.lang)
        map_html = m.get_root().render()          # our own map of our own records (not user-supplied HTML)
        if hasattr(st, "iframe"):
            st.iframe(map_html, height=560)
        else:
            components.html(map_html, height=560)
    rows = [{tr("col_hotspot"): c["cluster_id"], tr("col_offence"): labels.get(k, k), tr("col_cases"): c["n_cases"],
             tr("col_places"): ", ".join(f"{p} ({k2})" for p, k2 in c["places"]), tr("col_districts"): ", ".join(dist(d) for d in c["districts"]),
             tr("col_first"): c["first"], tr("col_last"): c["last"]} for k, v in clusters.items() for c in v]
    if rows:
        show_table(pd.DataFrame(rows))


def _person_lines(e: dict) -> str:
    return (f"<span class='small'>{tr('roles')}: {', '.join(rol(r) for r in e['roles'])}<br>{tr('col_cases')}: {', '.join(e['cases'])}<br>"
            f"{tr('attr_relation')}: {esc(', '.join(e['relation_names']) or '—')}<br>{tr('attr_village')}: {esc(', '.join(e['villages']) or '—')}<br>"
            f"{tr('attr_age')}: {esc(', '.join(e['ages']) or '—')}<br>{tr('attr_vehicle')}: {esc(', '.join(e['vehicles']) or '—')}</span>")


def _card_evidence(card: dict):
    ev = card["evidence"]
    vis = [e for e in ev if e.get("person_id")]
    # plain-language comparison of every other record with the first one (the anchor: the record with most mentions)
    if len(vis) >= 2:
        st.markdown(f"**{tr('card_compare')}**")
        anchor = vis[0]
        st.markdown("\n".join(f"- **{esc(tr('card_vs', a=anchor['person_id'], b=e['person_id']))}:** {esc(X.pair_sentence(anchor, e, ss.lang))}"
                              for e in vis[1:]))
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
                    st.markdown(_person_lines(e), unsafe_allow_html=True)
    else:
        table = {}
        for i, e in enumerate(ev, 1):
            colname = e.get("person_id") or f"#{i}"
            if not e.get("person_id"):
                table[colname] = {tr("spellings"): e["message_te"] if te() else e["message"]}
                continue
            table[colname] = {tr("spellings"): " · ".join(e["spellings"]), tr("roles"): ", ".join(rol(r) for r in e["roles"]),
                              tr("col_cases"): ", ".join(e["cases"]), tr("attr_relation"): ", ".join(e["relation_names"]),
                              tr("attr_village"): ", ".join(e["villages"]), tr("attr_age"): ", ".join(e["ages"]), tr("attr_vehicle"): ", ".join(e["vehicles"])}
        show_table(pd.DataFrame(table), index=True)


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
            badge = X.card_badge(card)
            strength = X.BADGE_TEXT[badge][1 if te() else 0]
            with st.container(border=True):
                st.markdown(f"#### {card['card_id']} — {tr('card_q', n=card['n_persons'])}"
                            f"<span class='match match-{badge}'>{esc(strength)}</span>",
                            unsafe_allow_html=True)
                st.markdown(f"<span class='small'>{tr('card_why')}:</span><br>" +
                            "".join(f"<span class='chip'>{esc(X.reason_text(r, ss.lang))}</span>" for r in card["reasons"]), unsafe_allow_html=True)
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
        pg = st.number_input(tr("page_no"), 1, pages, 1, key="lf_page") - 1
        for f in S.low_confidence_facts(user, limit=per, offset=int(pg) * per)["facts"]:
            pens = (f["value"] or {}).get("confidence_penalties") or {}
            found = X.rule_text(f["rule"], ss.lang)
            with st.container(border=True):
                st.markdown(f"**{f['case_id']}** · {fld(f['field'])} · {esc(fact_text(f['field'], f['value'], f['normalized']))} · "
                            f"{tr('confidence')} {f['confidence']:.2f}", unsafe_allow_html=True)
                why = "; ".join(X.penalty_text(k, ss.lang) for k in pens)
                st.markdown(f"<span class='small'>{(tr('found_as') + ': ' + esc(found)) if found else ''}"
                            f"{' · ' if found and why else ''}{(tr('why_low') + ': ' + esc(why)) if why else ''}</span>", unsafe_allow_html=True)
                st.markdown(f'<div class="ctx">…{esc(f["context_before"])}<mark>{esc(f["evidence"]["text"])}</mark>{esc(f["context_after"])}…</div>',
                            unsafe_allow_html=True)
                with st.form(f"lf_{f['fact_id']}"):
                    a, b, c = st.columns([2, 2, 3])
                    a_ = a.radio(tr("action"), ["accept", "edit", "reject"], horizontal=True, format_func=tr)
                    nv = b.text_input(tr("new_value"))
                    rsn = c.text_input(tr("reason"))
                    if st.form_submit_button(tr("record")):
                        show_decision_result(S.decide_fact(user, f["fact_id"], a_, nv or None, rsn))
                        st.rerun()


@st.cache_data(show_spinner=False, ttl=60, max_entries=32)
def _audit_rows(user_id: str, store: str, mtime: float, ot, ev):
    """P17a: the audit-log read, cached on the signed-in user, the store file's modification time and the two filters -
    any new entry changes the file time, so the list is never stale."""
    return S.audit_log(S.demo_user(user_id), limit=300, object_type=ot, event_type=ev)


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
    ev = a.radio(tr("event"), [None, "officer_action", "ai_output", "query"], horizontal=True,
                 format_func=lambda x: {None: tr("ev_all"), "officer_action": tr("ev_officer"), "ai_output": tr("ev_ai"), "query": tr("ev_query")}[x])
    ot = b.selectbox(tr("object_type"), [None, "fact", "identity_merge", "identity_review_card", "network", "legal_suggestion", "consistency_flag",
                                         "risk_score", "draft", "query"],
                     format_func=lambda x: tr("ev_all") if x is None else pick(OBJECT_TEXT[x]))
    r = _audit_rows(ss.user_id, str(STORE["path"]), os.path.getmtime(STORE["path"]), ot, ev)
    st.caption(tr("visible_rows", v=f"{r['total_visible']:,}", h=f"{r['not_in_your_jurisdiction']:,}"))
    show_table(pd.DataFrame([{tr("col_seq"): x["seq"], tr("col_time"): x["ts"][:19].replace("T", " "), tr("col_actor"): x["actor_id"],
                                tr("col_role"): x["role"] or "", tr("col_kind"): tr("ev_" + x["event_type"]) if ("ev_" + x["event_type"]) in T else x["event_type"],
                                tr("col_object"): f"{pick(OBJECT_TEXT[x['object_type']]) if x['object_type'] in OBJECT_TEXT else x['object_type']} {x['object_id']}",
                                tr("col_action"): act(x["action"]), tr("col_reason"): x["reason"] or "", tr("col_model"): x["model_version"] or "",
                                tr("col_hash"): x["row_hash"][:12] + "…", tr("col_prev"): x["prev_hash"][:12] + "…"} for x in r["rows"]]),
                 height=520)


_PAGES = {"search": page_search, "ask": page_ask, "case": page_case, "person": page_person, "networks": page_networks, "hotspots": page_hotspots,
          "review": page_review, "audit": page_audit}
if IS_REGISTER:
    from src.ui import register_pages as RP
    _PAGES["overview"] = lambda: RP.page_overview(S, user, str(STORE["path"]), ss.lang, jur_label(user))
    _PAGES["hotspots"] = lambda: RP.page_hotspots(S, user, str(STORE["path"]), ss.lang, jur_label(user))
_PAGES[ss.nav]()
st.markdown(UI.footer(tr("register_footer") if IS_REGISTER else tr("synthetic_footer"), IS_REGISTER), unsafe_allow_html=True)
