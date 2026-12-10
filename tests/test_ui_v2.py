"""P17: UI v2 (src/ui/app_v2.py) - every v2 screen runs on an INVENTED register (the test_forms fixture), in English and Telugu,
through the same deep links as v1; v2 writes to the audit log only where v1 does."""
import os
import re
import sqlite3

import pytest

pytest.importorskip("openpyxl")
st = pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402

from test_forms import store  # noqa: E402,F401  (the invented register store)

from src.ui import style as UI  # noqa: E402
from src.ui.i18n import V2  # noqa: E402

APP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src", "ui", "app_v2.py")


@pytest.fixture()
def v2(store, monkeypatch):  # noqa: F811
    monkeypatch.setenv("UFIR_STORE", str(store["db"]))
    st.cache_resource.clear()
    st.cache_data.clear()
    store["S"]._SELECTED.clear()

    def run(**qp):
        at = AppTest.from_file(APP, default_timeout=120)
        for k, v in qp.items():
            at.query_params[k] = v
        at.run()
        return at, " ".join(m.value for m in at.markdown)
    yield run
    st.cache_resource.clear()
    st.cache_data.clear()
    store["S"]._SELECTED.clear()


def _head(store):  # noqa: F811
    con = sqlite3.connect(store["db"])
    n = con.execute("SELECT MAX(seq) FROM audit_log").fetchone()[0]
    con.close()
    return n


def test_every_v2_screen_runs_in_both_languages_and_views_log_nothing(store, v2):  # noqa: F811
    case = store["ids"][7]
    before = _head(store)
    pages = [dict(user="hq"), dict(user="hq", page="overview"), dict(user="hq", page="hotspots"), dict(user="hq", page="case"), dict(user="hq", page="forms"), dict(user="hq", page="audit"),
             dict(user="si_elr", page="overview"), dict(user="si_elr", page="hotspots"), dict(user="si_elr", page="ask"), dict(user="si_elr", page="forms"),
             *[dict(user="si_elr", page="case", case=case, tab=tab) for tab in ("evidence", "summary", "legal", "persons", "draft")]]
    for qp in pages:
        for lang in ("en", "te"):
            at, md = v2(**qp, lang=lang)
            assert not at.exception, (qp, lang, [str(e.value)[:200] for e in at.exception])
            assert "v2-top" in md and "ufir-footer" in md, (qp, lang)
            if lang == "te":
                assert re.search("[ఀ-౿]", md), qp
    assert _head(store) == before                                    # opening screens and form previews writes nothing


def test_v2_case_page_shows_charged_sections_and_forms(store, v2):  # noqa: F811
    case = store["ids"][7]                                           # the invented case with a vehicle
    at, md = v2(user="si_elr", page="case", case=case, tab="legal")
    assert "v2-charged" in md and "PA 7B r/w 8B" in md and "v2-sec" in md
    at, md = v2(user="si_elr", page="case", case=case, tab="draft")
    labels = [b.label for b in at.button]
    assert sum("Preview" in x for x in labels) == 3                  # FIR, charge sheet, vehicle confiscation
    at, md = v2(user="si_elr", page="case", case=store["ids"][1], tab="draft")
    assert sum("Preview" in b.label for b in at.button) == 2         # no vehicle: no vehicle form


def test_v2_scope_and_restricted(store, v2):  # noqa: F811
    at, md = v2(user="si_elr", page="case", case=store["ids"][8])     # Nuzvid's case, asked for by the Eluru SI
    assert not at.exception and "v2-restricted" in md and "Test Accused" not in md
    at, md = v2(user="si_elr", page="overview")
    assert not any("District" == r.label for r in at.radio)          # an SI gets no district or station filter


def test_v2_ask_logs_one_entry_per_question(store, v2):  # noqa: F811
    before = _head(store)
    at, md = v2(user="si_elr", page="ask", ask="how many cases by offence type in 2026")
    assert not at.exception and _head(store) == before + 1
    assert f"audit entry {before + 1:,}" in md and "Illicitly Distilled - Liquor" in md
    assert "ask" not in at.query_params                              # P17b: the question has left the address ...
    at.run()
    assert not at.exception and _head(store) == before + 1           # ... and running the page again logs nothing
    reload_, _ = v2(**{k: v[0] if isinstance(v, list) else v for k, v in at.query_params.items()})
    assert not reload_.exception and _head(store) == before + 1      # a reload of the address as it now stands logs nothing either
    at, md = v2(user="si_elr", page="ask", ask=f"sections suggested for {store['ids'][8]}")
    assert _head(store) == before + 2 and "v2-restricted" in md


def test_v2_strings_have_telugu_and_the_v2_styles_are_offline():
    for k, (en, te) in V2.items():
        assert re.search("[ఀ-౿]", te), k
        assert set(re.findall(r"\{(\w+)\}", en)) == set(re.findall(r"\{(\w+)\}", te)), k
    assert not re.search(r"@import|url\(\s*['\"]?https?:|fonts\.googleapis", UI.CSS_V2)
    assert "prefers-reduced-motion" in UI.CSS_V2 and "max-width: 1000px" in UI.CSS_V2
    for f in ("src/ui/app_v2.py", "src/ui/v2/core.py", "src/ui/v2/pages.py"):
        with open(os.path.join(os.path.dirname(APP), "..", "..", f), encoding="utf-8") as fh:
            src = fh.read()
        assert not re.search(r"https?://(?!localhost)", src.replace("https://indiacode", "")), f     # no CDN, no tiles
        assert "folium" not in src and "components.html" not in src, f
