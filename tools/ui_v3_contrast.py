"""UI v3 theme: WCAG contrast of every text and control colour pair in web/src/theme.css, light and dark.

    python tools/ui_v3_contrast.py        -> a table, the lowest three pairs per theme, exit 1 if any pair is under its bar

Text pairs must reach 4.5:1 (AA, normal text). Control pairs (borders of controls, the focus ring, the marks' outlines,
chart series against their panel) must reach 3:1 (AA, non-text). The colours are read from the two :root blocks of the
style sheet, so the table follows the file. Reads no data."""
from __future__ import annotations

import re
import sys
from pathlib import Path

CSS = Path(__file__).resolve().parents[1] / "web" / "src" / "theme.css"
TEXT = [  # (text colour, background, where it is used)
    ("ink", "bg", "text on the page"), ("ink", "surface", "text on a card"), ("ink", "surface-2", "text on an even table row"),
    ("body", "bg", "sentence on the page"), ("body", "surface", "body text on a card, tab and chip labels"), ("body", "surface-2", "tag text"),
    ("body", "hover", "menu item under the pointer"), ("ink", "hover", "row under the pointer"),
    ("mute", "bg", "note on the page, footer"), ("mute", "surface", "note on a card"), ("mute", "surface-2", "note on an even table row"),
    ("mute", "wash-top", "breadcrumb on the header band"), ("body", "wash-top", "sentence on the header band"), ("ink", "wash-top", "title on the header band"),
    ("mute", "suggest-bg", "note inside a suggestion"), ("ink", "suggest-bg", "text inside a suggestion"),
    ("accent", "surface", "link, key number"), ("accent", "bg", "link on the page"), ("accent", "surface-2", "Cr. No. on an even row"),
    ("accent-ink", "accent", "primary button, selected tab, chip, menu item"), ("accent-ink", "accent-hover", "primary button under the pointer"),
    ("th-ink", "th-bg", "table header"),
    ("amber", "amber-bg", "sample and invented-data badge"), ("amber", "surface", "review count, 'check this one'"), ("amber", "surface-2", "'check this one' on an even row"),
    ("ink", "amber-bg", "alert text, next life-cycle step"),
    ("officer", "officer-bg", "officer's decision"), ("ink", "officer-bg", "done life-cycle step"), ("body", "officer-bg", "who and when on a decision"),
    ("suggest", "suggest-bg", "'for review' tag"),
    ("red", "red-bg", "outside-your-jurisdiction box"),
    ("bg", "ink", "chart tooltip"), ("ink", "mark-bg", "fact marked in the text"), ("mark-hot-ink", "mark-hot", "fact under the pointer"),
] + [p for i in range(1, 9) for p in (                    # jury round: the eight infographic colours
    (f"c{i}", "surface", f"infographic colour {i}: figure on a card"), (f"c{i}", "bg", f"infographic colour {i}: figure on the page"),
    (f"c{i}", f"c{i}-bg", f"infographic colour {i}: label on its soft fill"), ("ink", f"c{i}-bg", f"text on infographic fill {i}"))]
# The focus ring is drawn 2 px outside the control, so it touches the page or the card, never the control's own fill.
CONTROL = [
    ("control", "surface", "border of button, chip, select, input"), ("control", "bg", "control border on the page"),
    ("focus", "bg", "focus ring on the page"), ("focus", "surface", "focus ring on a card"),
    ("suggest", "surface", "dashed outline of a suggestion"), ("officer", "surface", "solid outline of a decision"),
    ("accent", "surface", "selected tile outline"), ("bar", "surface", "chart series"), ("bar-2", "surface", "chart series, selected"), ("sq", "surface-2", "station square on a map"),
] + [(f"c{i}", "surface", f"infographic colour {i}: bar or ring segment") for i in range(1, 9)]


def tokens() -> dict[str, dict[str, str]]:
    css = CSS.read_text(encoding="utf-8")
    light = re.search(r":root \{(.*?)\n\}", css, re.S).group(1)
    dark = re.search(r':root\[data-theme="dark"\] \{(.*?)\n\}', css, re.S).group(1)
    pick = lambda block: dict(re.findall(r"--([a-z0-9-]+):\s*(#[0-9A-Fa-f]{6})\s*;", block))
    lt = pick(light)
    return {"light": lt, "dark": {**lt, **pick(dark)}}


def lum(hexa: str) -> float:
    ch = [int(hexa[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in ch]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def ratio(a: str, b: str) -> float:
    x, y = sorted((lum(a), lum(b)), reverse=True)
    return (x + 0.05) / (y + 0.05)


def main() -> int:
    bad = 0
    for theme, tk in tokens().items():
        rows = [(ratio(tk[f], tk[b]), 4.5, f, b, why) for f, b, why in TEXT] + [(ratio(tk[f], tk[b]), 3.0, f, b, why) for f, b, why in CONTROL]
        print(f"\n{theme}: {len(rows)} pairs")
        for r, bar, f, b, why in rows:
            ok = r >= bar
            bad += not ok
            print(f"  {'ok  ' if ok else 'LOW '} {r:5.2f}:1 (needs {bar}) {f} {tk[f]} on {b} {tk[b]}  - {why}")
        text = sorted(x for x in rows if x[1] == 4.5)[:3]
        print(f"  lowest three text pairs in {theme}: " + "; ".join(f"{f} on {b} {r:.2f}:1 ({why})" for r, _, f, b, why in text))
        ctl = sorted(x for x in rows if x[1] == 3.0)[:1]
        print(f"  lowest control pair in {theme}: " + "; ".join(f"{f} on {b} {r:.2f}:1 ({why})" for r, _, f, b, why in ctl))
    print(f"\n{'ALL PAIRS MEET WCAG AA' if not bad else str(bad) + ' PAIRS UNDER THE BAR'}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
