"""u-FIR dashboard, UI v2 (P17) - the demo's test-data screens, built beside v1.

    $env:UFIR_STORE = "demo"; streamlit run src/ui/app_v2.py --server.port 8501

v1 (src/ui/app.py) is unchanged and is the fallback. v2 uses the same service layer (src/service.py): no data, query, masking,
role-scoping or audit change. Person, Networks, Review queue, Search and the synthetic store stay on v1.
The same deep links as v1 work: ?user= ?lang= ?page= ?case= ?tab= ?ask=
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st  # noqa: E402

from src.ui import style as UI  # noqa: E402
from src.ui.v2 import core as C  # noqa: E402
from src.ui.v2 import insights as I  # noqa: E402
from src.ui.v2 import pages as P  # noqa: E402
from src.ui.v2 import patterns as PT  # noqa: E402
from src.ui.v2 import reports as RP  # noqa: E402

st.set_page_config(page_title="u-FIR", page_icon="📘", layout="wide", initial_sidebar_state="collapsed")
STORE = C.store()
C.init_state()
t = C.t
start = st.session_state["start_page"]


def _page(fn, name, title, icon):
    return st.Page(fn, title=title, icon=icon, url_path=name, default=(name == start))


pages = {"overview": _page(P.page_overview, "overview", t("nav_overview"), ":material/dashboard:"),
         "hotspots": _page(P.page_hotspots, "hotspots", t("nav_hotspots"), ":material/location_on:"),
         "cases": _page(P.page_cases, "cases", t("nav_cases"), ":material/folder_open:"),
         "ask": _page(P.page_ask, "ask", t("nav_ask"), ":material/forum:"),
         "forms": _page(P.page_forms, "forms", t("nav_forms"), ":material/description:"),
         "checks": _page(I.page_checks, "checks", t("nav_checks"), ":material/fact_check:"),
         "patterns": _page(PT.page_patterns, "patterns", t("nav_patterns"), ":material/insights:"),
         "reports": _page(RP.page_reports, "reports", t("nav_reports"), ":material/summarize:"),
         "components": _page(RP.page_components, "components", t("nav_ai"), ":material/science:"),
         "audit": _page(P.page_audit, "audit", t("nav_audit"), ":material/verified_user:")}
P.PAGES.clear()
P.PAGES.update(pages)
# Along the top, in the order of the three groups: Overview, Hotspots | Cases, Ask u-FIR, Forms | Audit log. A flat list keeps every
# screen one click away (named groups would fold into drop-down menus in the top bar).
order = [pages[k] for k in ("overview", "hotspots", "cases", "ask", "forms", "checks", "patterns", "reports", "components", "audit")]
top = True
try:
    nav = st.navigation(order, position="top")
except TypeError:                                   # a Streamlit without top navigation: the same pages in the sidebar
    top = False
    nav = st.navigation(order)
UI.inject_v2(st)
C.topbar()
if not STORE["register"]:
    st.warning(t("register_only"))
    st.stop()
if st.session_state.get("v1_only_page"):
    st.info(t("v1_only"))
    st.session_state["v1_only_page"] = None
nav.run()
C.footer()
