"""UI v2, P20: six more Department forms, the case file and the document checklist (in a case's Forms section), and the
charging-practice block (in a case's Sections section). Previews and the checklist write nothing; generating one form or one
case file writes ONE audit entry through the service."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from src import service as S
from src.insights import registry
from src.ui import style as UI
from src.ui.v2 import core as C

t, ss, esc = C.t, C.ss, C.esc
DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
WHY = {"needs a seized vehicle": "ckl_why_vehicle", "needs an accused listed as arrested": "ckl_why_arrest", "needs a named accused": "ckl_why_named",
       "needs an accused listed as to be arrested": "ckl_why_toarrest",
       "prepared per station and month, not per case": "ckl_why_station"}


def _title(form: str) -> str:
    key = "form_" + form
    from src.ui.i18n import V2
    return t(key) if key in V2 else form


def _body(form: str, cid: str, idx: int | None) -> None:
    u = C.user()
    pv = S.more_form_preview(u, form, cid, idx)
    if pv.get("restricted"):
        C.restricted_box(pv)
        return
    if "fields" not in pv:
        st.markdown(UI.empty(str(pv.get("error") or t("not_found"))), unsafe_allow_html=True)
        return
    cn = pv["counts"]
    st.caption(t("form_counts", n=cn["fields"], a=cn["filled"], b=cn["blank"], c=cn["never"]) + " · " + t("src_hover"))
    for note in pv.get("notes", []):
        st.caption(note)
    skey = f"v2_f20_{form}_{cid}_{idx}"
    a, b = st.columns(2)
    if a.button(t("generate"), key=skey + "_g", type="primary", width="stretch"):
        with st.spinner(t("loading")):
            ss()[skey] = S.more_generate_form(u, form, cid, idx)
        if ss()[skey].get("docx"):
            C.toast(t("generated_toast", f=_title(form), n=f"{ss()[skey]['audit_seq']:,}"))
    out = ss().get(skey)
    if out and out.get("docx"):
        b.download_button(t("download"), out["docx"], file_name=out["filename"], mime=DOCX_MIME, key=skey + "_d", width="stretch")
        st.success(t("generated_line", n=f"{out['audit_seq']:,}") + " " + t("layout_dept" if out["layout"] == "department" else "layout_rebuilt"))
    pill = {"blank": f'<span class="pill">{esc(t("blank"))}</span>', "never": f'<span class="pill">{esc(t("never"))}</span>',
            "write": f'<span class="pill">{esc(t("never_officer"))}</span>'}          # P20b: a narrative the officer writes is not "sensitive"
    kind = lambda f: "write" if f["status"] == "never" and "officer writes this" in f["label"] else f["status"]  # noqa: E731
    df = pd.DataFrame([{t("f_field"): f["label"], t("f_value"): (f'<span title="{esc(f["source"])}">{esc(f["value"])}</span>' if f["status"] == "filled" else pill[kind(f)]),
                        t("f_source"): f["source"] or "—"} for f in pv["fields"]])
    st.markdown('<div class="v2-src">' + UI.table(df, html_cols=(t("f_value"),), height=400) + "</div>", unsafe_allow_html=True)


def _open(form: str, cid: str, idx: int | None) -> None:
    if hasattr(st, "dialog"):
        st.dialog(_title(form), width="large")(_body)(form, cid, idx)
    else:
        with st.expander(_title(form), expanded=True):
            _body(form, cid, idx)


def panel(c: dict) -> None:
    u, cid = C.user(), c["case_id"]
    mf = S.more_forms(u, cid).get("forms") or []
    if mf:
        st.divider()
        st.markdown(f"**{esc(t('f20_head'))}**", unsafe_allow_html=True)
        st.caption(t("f20_note2"))
        a, b, d = st.columns([3, 3, 2])
        form = a.selectbox(t("f20_form"), [m["form"] for m in mf], format_func=_title, key=f"v2_f20_form_{cid}")
        m = next(x for x in mf if x["form"] == form)
        idx = None
        if m["accused"]:
            idx = b.selectbox(t("f20_accused"), [x["index"] for x in m["accused"]], format_func=lambda i: next(f"A-{x['index']} {x['name']}" for x in m["accused"] if x["index"] == i),
                              key=f"v2_f20_acc_{cid}_{form}")
        d.markdown("<div style='height:1.75rem'></div>", unsafe_allow_html=True)
        if d.button(f"{t('f20_open')} ⧉", key=f"v2_f20_open_{cid}", type="primary"):
            _open(form, cid, idx)
    if registry.enabled("case_file"):
        st.divider()
        st.markdown(f"**{esc(t('cf_head'))}**", unsafe_allow_html=True)
        st.caption(t("cf_note"))
        key = f"v2_cf_{cid}"
        a, b = st.columns(2)
        if a.button(t("cf_make"), key=key + "_g"):
            with st.spinner(t("loading")):
                ss()[key] = S.case_file(u, cid)
            if ss()[key].get("zip"):
                C.toast(t("cf_done", n=ss()[key]["forms"], s=f"{ss()[key]['audit_seq']:,}"))
        out = ss().get(key)
        if out and out.get("zip"):
            b.download_button(t("cf_download"), out["zip"], file_name=out["filename"], mime="application/zip", key=key + "_d")
            st.success(t("cf_done", n=out["forms"], s=f"{out['audit_seq']:,}"))
    if registry.enabled("checklist"):
        ck = S.document_checklist(u, cid)
        rows = ck.get("rows") or []
        if rows:
            st.divider()
            st.markdown(f"**{esc(t('ckl_head'))}**", unsafe_allow_html=True)
            st.caption(t("ckl_note"))

            def gen(r):
                if r["generated_seq"]:
                    return f"{r['generated_seq']:,}"
                return t("ckl_in_file", s=f"{ck['case_file_seq']:,}") if ck.get("case_file_seq") and r["applies"] else ""
            df = pd.DataFrame([{t("ckl_doc"): _title(r["form"]) + (f" — A-{r['accused_index']} {r['accused']}" if r["accused"] else ""),
                                t("ckl_applies"): t("yes") if r["applies"] else t("ckl_no") + (": " + t(WHY[r["why_not"]]) if r["why_not"] in WHY else ""),
                                t("ckl_filled"): r["counts"]["filled"] if r["counts"] else None, t("ckl_officer"): r["counts"]["blank"] if r["counts"] else None,
                                t("ckl_never"): r["counts"]["never"] if r["counts"] else None, t("ckl_gen"): gen(r)} for r in rows])
            st.dataframe(df, hide_index=True, width="stretch")


def charging_block(cid: str) -> None:
    if not registry.enabled("charging"):
        return
    from src.insights import views as V
    from src.insights import views19 as W
    if not V.status().get("ok"):
        return
    sc = W.charging_scores()
    if not sc.get("shown"):
        return                                                # the model missed its bar: only the plain practice line above is shown
    r = W.charging_for(C.user(), cid)
    if not r.get("top"):
        return
    st.markdown(f"**{esc(t('cp_head'))}**", unsafe_allow_html=True)
    line = lambda xs: "; ".join(f"{k} — {100 * s:.0f}%" for k, s in xs if s >= 0.005)  # noqa: E731
    st.markdown(f'<div class="v2-note">{esc(t("cp_across"))}: {esc(line(r["top"]))}</div>', unsafe_allow_html=True)
    if sc.get("shown_station") and r.get("top_station"):
        st.markdown(f'<div class="v2-note">{esc(t("cp_station"))}: {esc(line(r["top_station"]))}</div>', unsafe_allow_html=True)
    st.caption(t("cp_this", c=r["charged"], p=f"{100 * r['share_charged']:.0f}") + " " + t("cp_note2"))
