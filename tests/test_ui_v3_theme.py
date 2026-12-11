"""UI v3 theme: the landing page's look in the app (web/src/theme.css). Checks on the source and the built app only; no data is read."""
import importlib.util
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSS = (ROOT / "web" / "src" / "theme.css").read_text(encoding="utf-8")


def test_fonts_are_the_landing_pages_files_and_stored_in_the_app():
    names = sorted(p.name for p in (ROOT / "web" / "src" / "fonts").glob("*.woff2"))
    assert names == ["manrope-latin-ext-wght-normal.woff2", "manrope-latin-wght-normal.woff2", "noto-sans-telugu-telugu-wght-normal.woff2"]
    for n in names:
        assert (ROOT / "web" / "src" / "fonts" / n).read_bytes() == (ROOT / "landing" / "dist" / "assets" / "fonts" / n).read_bytes(), n
    assert '--font: "Manrope", "Noto Sans Telugu", "Nirmala UI", "Segoe UI", system-ui, sans-serif;' in CSS
    built = sorted(p.name for p in (ROOT / "web" / "dist" / "assets").glob("*.woff2"))
    assert len(built) == 3 and all(b.split("-wght")[0] in " ".join(names) for b in built)


def test_nothing_is_asked_of_another_host_and_no_new_dependency():
    assert not re.search(r"https?://|@import", CSS)
    built = "".join(p.read_text(encoding="utf-8") for p in (ROOT / "web" / "dist" / "assets").glob("*.css"))
    assert not re.search(r"url\((?!\s*['\"]?(?:/app/assets/|data:))", built)
    pkg = json.loads((ROOT / "web" / "package.json").read_text(encoding="utf-8"))
    assert sorted(pkg["dependencies"]) == ["react", "react-dom", "react-router-dom"]
    assert not [d for d in pkg.get("devDependencies", {}) if "tailwind" in d]


def test_the_landing_pages_colours_are_the_tokens():
    light = re.search(r":root \{(.*?)\n\}", CSS, re.S).group(1)
    tk = dict(re.findall(r"--([a-z0-9-]+):\s*(#[0-9A-Fa-f]{6})\s*;", light))
    want = {"ink": "#0A1F38", "body": "#44505F", "mute": "#56616F", "border": "#E1E6ED", "border-strong": "#C9D1DC", "control": "#74808F", "bg": "#F3F6FA",
            "accent": "#12355B", "accent-hover": "#0D2A4A", "amber": "#B45309", "amber-bg": "#FDF3E7", "amber-line": "#F0D2AE",
            "officer": "#046A38", "officer-bg": "#E7F3EC", "suggest": "#2457B3", "suggest-bg": "#EBF1FB", "focus": "#2457B3"}
    assert {k: tk.get(k) for k in want} == want
    assert ":focus-visible { outline: 3px solid var(--focus);" in CSS


def test_no_text_below_16_px_and_telugu_has_no_negative_tracking():
    sizes = [float(x) for x in re.findall(r"font-size:\s*([0-9.]+)rem", CSS)]
    assert sizes and sorted({x for x in sizes if x < 1.0}) == [0.8]      # 0.8rem is the offence symbol (a shape in a square), not text
    assert CSS.count("font-size: .8rem") == 1 and ".sym {" in CSS
    assert not re.findall(r"font-size:\s*(?:[0-9]|1[0-5])(?:\.[0-9]+)?px", CSS)
    assert ":root:lang(te) * { letter-spacing: 0; }" in CSS and ":root:lang(te) body { line-height: 1.75; }" in CSS


def test_every_colour_pair_meets_wcag_aa_in_light_and_dark():
    spec = importlib.util.spec_from_file_location("ui_v3_contrast", ROOT / "tools" / "ui_v3_contrast.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    for theme, tk in mod.tokens().items():
        for bar, pairs in ((4.5, mod.TEXT), (3.0, mod.CONTROL)):
            for fg, bg, why in pairs:
                assert mod.ratio(tk[fg], tk[bg]) >= bar, (theme, fg, bg, why)


def test_the_one_new_string_has_both_languages():
    v3 = json.loads((ROOT / "web" / "src" / "strings" / "v3.json").read_text(encoding="utf-8"))
    assert v3["about_ufir"][0] == "About u-FIR" and v3["about_ufir"][1]
