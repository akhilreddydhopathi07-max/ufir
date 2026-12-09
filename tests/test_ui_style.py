"""P15: the shared style layer. Visual only; these checks keep it offline, bilingual and safe."""
import re
from pathlib import Path

import pandas as pd

from src.ui import style as UI
from src.ui.i18n import T

ROOT = Path(__file__).resolve().parents[1]
NEW_KEYS = ("badge_register", "badge_register_sub", "badge_synthetic", "badge_synthetic_sub",
            "synthetic_footer", "offline_map", "jur_all_test_stations")


def test_new_labels_have_telugu_with_the_same_placeholders():
    for k in NEW_KEYS:
        en, te = T[k]
        assert re.search("[ఀ-౿]", te), k
        assert set(re.findall(r"\{(\w+)\}", en)) == set(re.findall(r"\{(\w+)\}", te)), k


def test_style_layer_is_offline_and_uses_system_fonts():
    for f in ("src/ui/style.py", "src/ui/app.py", "src/ui/register_pages.py", ".streamlit/config.toml"):
        src = (ROOT / f).read_text(encoding="utf-8")
        assert not re.search(r"@import|fonts\.googleapis|url\(\s*['\"]?https?:|<link[^>]+href=['\"]https?:", src), f
    assert "Nirmala UI" in UI.FONT and "Noto Sans Telugu" in UI.FONT


def test_base_text_is_at_least_16px():
    sizes = [float(x) for x in re.findall(r"font-size:\s*([0-9.]+)rem", UI.CSS)]
    assert sizes and min(sizes) >= 0.75         # badges and pills only; nothing under 12 px
    body = re.search(r'\[data-testid="stMarkdownContainer"\] p[^{]*\{[^}]*font-size:\s*([0-9.]+)rem', UI.CSS)
    assert body and float(body.group(1)) >= 1.0


def test_table_escapes_cells_and_right_aligns_numbers():
    df = pd.DataFrame([{"name": "<script>x</script>", "n": 12, "chip": UI.offence_chip("Dry Ganja")}])
    html = UI.table(df, numeric=("n",), html_cols=("chip",))
    assert "<script>" not in html and "&lt;script&gt;" in html
    assert 'class="r"' in html and "utbl" in html
    assert UI.offence_chip("Dry Ganja") in html                # our own markup is kept


def test_offence_types_differ_by_symbol_not_only_colour():
    syms = [v[1] for v in UI.OFFENCE.values()]
    assert len(set(syms)) >= 6
    chip = UI.offence_chip("Dry Ganja")
    assert UI.OFFENCE["Dry Ganja"][1] in chip and "Dry Ganja" in chip


def test_banner_names_the_store_in_words():
    reg = UI.banner("u-FIR", "Dept", True, "DEPARTMENT TEST DATA", "masked", "Officer", "HQ", "English")
    syn = UI.banner("u-FIR", "Dept", False, "SYNTHETIC DATA", "prototype", "Officer", "HQ", "తెలుగు")
    assert "DEPARTMENT TEST DATA" in reg and "register" in reg
    assert "SYNTHETIC DATA" in syn and "synthetic" in syn and "తెలుగు" in syn
    assert "<b>x</b>" not in UI.banner("<b>x</b>", "d", True, "a", "b", "c", "d", "e")


def test_offline_map_draws_without_network():
    clusters = [{"rank_in_scope": 1, "lat": 16.9, "lon": 81.7, "n_cases": 12, "offence": "Illicitly Distilled - Liquor"},
                {"rank_in_scope": 2, "lat": 17.0, "lon": 81.8, "n_cases": 5, "offence": "Dry Ganja"}]
    fig = UI.offline_map(clusters, [{"station": "Korukonda", "lat": 17.01, "lon": 81.82}], None, "t")
    assert fig.axes and fig.axes[0].collections


def test_offline_map_is_the_default_on_both_stores():
    for f in ("src/ui/app.py", "src/ui/register_pages.py"):
        src = (ROOT / f).read_text(encoding="utf-8")
        assert re.search(r'UFIR_OFFLINE_MAP",\s*"1"\)', src), f
