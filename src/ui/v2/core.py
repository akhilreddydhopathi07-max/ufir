"""P17 UI v2: shared pieces - store selection (once per process), cached reads, session state, labels, the top bar.

Nothing here changes data, queries, masking, role scoping or audit writes: every read goes through src/service.py with the
signed-in user, exactly as v1 does. The caches hold what the service returned for one user and one store.
"""
from __future__ import annotations

import html
import os

import streamlit as st

from src import service as S
from src.ui import style as UI
from src.ui.i18n import ROLE_LABEL, V2

TTL = 600          # seconds; register aggregates do not change while the dashboard runs
V1_PAGE = {"overview": "overview", "hotspots": "hotspots", "case": "cases", "cases": "cases", "ask": "ask", "forms": "forms", "audit": "audit",
           "checks": "checks", "patterns": "patterns", "reports": "reports", "components": "components"}
V1_TAB = {"evidence": "facts", "summary": "summary", "legal": "legal", "persons": "persons", "draft": "forms",
          "facts": "facts", "forms": "forms"}


@st.cache_resource(show_spinner=False)
def store() -> dict:
    """Select the store once per process (UFIR_STORE=demo or testdata for the register)."""
    info = S.select_store()
    return {"mode": info["mode"], "path": str(info["path"]), "register": S.is_register(), "label": S.store_info().get("label", "")}


def ss():
    return st.session_state


def lang() -> str:
    return ss().get("lang", "en")


def t(key: str, **kw) -> str:
    s = V2[key][1 if lang() == "te" else 0]
    return s.format(**kw) if kw else s


def esc(x) -> str:
    return html.escape("" if x is None else str(x))


def user():
    return S.demo_user(ss()["user_id"])


def mtime() -> float:
    return os.path.getmtime(store()["path"])


def scope_label(u=None) -> str:
    u = u or user()
    if u.role == "HQ":
        return t("all_stations", n=len(u.stations))
    if u.role == "SI":
        return (S._jur().get(u.station) or {}).get("station") or u.jurisdiction
    return u.jurisdiction


def role_label(u=None) -> str:
    u = u or user()
    pair = ROLE_LABEL.get(u.role)
    return pair[1 if lang() == "te" else 0] if pair else u.role


def init_state() -> None:
    """Session defaults, and the same deep links as v1: ?user= ?lang= ?page= ?case= ?tab= ?ask=."""
    s, qp = ss(), st.query_params
    if "v2_init" in s:
        return
    s["v2_init"] = True
    uid = qp.get("user")
    s["user_id"] = uid if uid in S.DEMO_USERS else S.default_user()
    s["lang"] = "te" if qp.get("lang") == "te" else "en"
    s["drill"] = {"district": None, "station": None, "hotspot": None}
    s["case_id"] = qp.get("case") or None
    s["case_tab"] = V1_TAB.get(qp.get("tab") or "", "facts")
    s["case_from"] = None
    s["chat"] = []
    s["ask_pending"] = qp.get("ask") or None
    page = qp.get("page")
    s["start_page"] = V1_PAGE.get(page or "", "overview")
    s["v1_only_page"] = page if page and page not in V1_PAGE else None


# ------------------------------------------------------------------------------------------------ cached reads (per user, per store)
@st.cache_data(show_spinner=False, ttl=TTL)
def c_overview(uid: str, path: str) -> dict:
    return S.overview(S.demo_user(uid))


@st.cache_data(show_spinner=False, ttl=TTL)
def c_hotspots(uid: str, path: str, offence: str | None) -> dict:
    return S.ranked_hotspots(S.demo_user(uid), offence=offence)


@st.cache_data(show_spinner=False, ttl=TTL)
def c_summary(uid: str, path: str, group_by: str, station: str | None, district: str | None) -> dict:
    return S.register_summary(S.demo_user(uid), group_by, station=station, district=district)


@st.cache_data(show_spinner=False, ttl=TTL)
def c_cases(uid: str, path: str) -> list[dict]:
    return S.list_cases(S.demo_user(uid), limit=100000)["items"]


@st.cache_data(show_spinner=False, ttl=TTL)
def c_repeat(uid: str, path: str) -> list[dict]:
    return S.repeat_offenders(S.demo_user(uid))["persons"]


@st.cache_data(show_spinner=False, ttl=60, max_entries=32)
def c_audit(uid: str, path: str, mt: float, ot: str | None, ev: str | None) -> dict:
    """Keyed on the store file's modification time: any new entry changes it, so the list is never stale."""
    return S.audit_log(S.demo_user(uid), limit=300, object_type=ot, event_type=ev)


@st.cache_data(show_spinner=False, ttl=TTL)
def c_stations(uid: str, path: str) -> list[dict]:
    u = S.demo_user(uid)
    return [{"code": k, "station": v["station"], "district": v.get("district"), "lat": v["lat"], "lon": v["lon"]} for k, v in S._jur().items() if k in u.stations]


# ------------------------------------------------------------------------------------------------ chrome
def topbar() -> None:
    s, st_ = ss(), store()
    u = user()
    st.markdown(UI.topbar("u-FIR", "Prohibition & Excise Department, Andhra Pradesh" if lang() == "en" else "ప్రొహిబిషన్ & ఎక్సైజ్ శాఖ, ఆంధ్రప్రదేశ్",
                          st_["register"], ("DEPARTMENT TEST DATA" if lang() == "en" else "శాఖ పరీక్షా డేటా") if st_["register"] else ("SYNTHETIC DATA" if lang() == "en" else "కృత్రిమ డేటా"),
                          S.DEMO_USERS[s["user_id"]][2], f"{role_label(u)} · {scope_label(u)}", "తెలుగు" if lang() == "te" else "English"), unsafe_allow_html=True)
    with st.container(key="v2ctl"):
        a, b, c = st.columns([6, 3, 2])
        ids = list(S.DEMO_USERS)
        b.selectbox(t("signin"), ids, key="user_id", format_func=lambda k: S.DEMO_USERS[k][2], label_visibility="collapsed", on_change=_user_changed)
        c.radio(t("language"), ["en", "te"], key="lang", horizontal=True, format_func=lambda k: {"en": "English", "te": "తెలుగు"}[k], label_visibility="collapsed")
    return a


def _user_changed() -> None:
    s = ss()
    s["drill"] = {"district": None, "station": None, "hotspot": None}
    s["case_id"], s["case_from"], s["chat"] = None, None, []


def footer() -> None:
    reg = store()["register"]
    txt = ("Department test data: accused pseudonymised, personal details masked" if lang() == "en" else "శాఖ పరీక్షా డేటా: నిందితుల పేర్లు మారుపేర్లతో, వ్యక్తిగత వివరాలు మరుగుపరచబడ్డాయి") if reg else "Prototype on synthetic data — no real case records used"
    st.markdown(UI.footer(txt, reg), unsafe_allow_html=True)


def restricted_box(r: dict) -> None:
    msg = r.get("message_te") if lang() == "te" and r.get("message_te") else r.get("message", "")
    st.markdown(f'<div class="v2-restricted">⛔ {esc(t("restricted"))} — {esc(msg)}</div>', unsafe_allow_html=True)


def open_case(case_id: str, came_from: str | None = None, tab: str = "facts") -> None:
    s = ss()
    s["case_id"], s["case_from"], s["case_tab"] = case_id, came_from, tab


def fragment(fn):
    """st.fragment where it exists (Streamlit 1.37+); otherwise the function runs as part of the page."""
    return st.fragment(fn) if hasattr(st, "fragment") else fn


def toast(msg: str) -> None:
    (st.toast(msg, icon="✅") if hasattr(st, "toast") else st.success(msg))
