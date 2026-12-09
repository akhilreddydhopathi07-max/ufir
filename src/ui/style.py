"""One shared look for every dashboard page (P15). Visual layer only: colours, type, spacing, cards, tables, badges.

Loaded once by src/ui/app.py (`inject()`), so both stores and every page get the same styling. Matches the presentation
deck: navy #12355B, amber #B45309, soft yellow #FDE68A, panel grey #F2F4F7, border #D0D7DE, ink #1F2937.

Offline by design: no external fonts, CDNs or images. Fonts are system fonts only - Segoe UI for Latin, Nirmala UI (Windows) or
Noto Sans Telugu for Telugu. Sizes are set in CSS so they do not depend on the Streamlit version; `.streamlit/config.toml`
also sets theme.baseFontSize where the installed Streamlit knows that option (it sizes the text inside data grids).
Nothing here carries meaning by colour alone: badges have words and an icon, offence types have a marker shape and a name.
"""
from __future__ import annotations

import html

NAVY, AMBER, YELLOW, PANEL, BORDER, INK, MUTE, GREEN, RED = "#12355B", "#B45309", "#FDE68A", "#F2F4F7", "#D0D7DE", "#1F2937", "#4B5563", "#067647", "#9A3412"
FONT = '"Segoe UI", "Nirmala UI", "Noto Sans Telugu", "Noto Sans", "Liberation Sans", Arial, sans-serif'
MONO = 'Consolas, "Cascadia Mono", "Nirmala UI", "Noto Sans Telugu", "Liberation Mono", monospace'

# One colour AND one marker shape per offence type, used on maps, charts and tables of both stores.
# key: register offence type, or the synthetic store's offence class.
OFFENCE = {
    "Illicitly Distilled - Liquor": ("#B42318", "●", "o"), "arrack": ("#B42318", "●", "o"),
    "Fermented Jaggery Wash": ("#B54708", "■", "s"), "wash": ("#B54708", "■", "s"),
    "Duty Paid - Liquor": ("#175CD3", "◆", "D"), "liquor": ("#175CD3", "◆", "D"), "Duty Paid - Beer": ("#175CD3", "◆", "D"),
    "Public Consumption": ("#475467", "▲", "^"),
    "Non-Duty Paid - Liquor": ("#6941C6", "▼", "v"), "Non-Duty Paid - Beer": ("#6941C6", "▼", "v"),
    "Dry Ganja": ("#067647", "✚", "P"), "ganja": ("#067647", "✚", "P"), "Narcotics Drugs & Psychotropic Substances": ("#067647", "✚", "P"),
    "decoy_sale": ("#C11574", "★", "*"),
}
OTHER = ("#344054", "○", "X")


def offence_colour(o) -> str:
    return OFFENCE.get(o, OTHER)[0]


def offence_marker(o) -> str:
    return OFFENCE.get(o, OTHER)[2]


def esc(s) -> str:
    return html.escape("" if s is None else str(s))


def offence_chip(o, label: str | None = None) -> str:
    """Coloured shape + the offence name in words."""
    c, sym, _ = OFFENCE.get(o, OTHER)
    return f'<span class="off"><span class="os" style="color:{c}">{sym}</span>{esc(label or o)}</span>'


def legend(offences, labels: dict | None = None) -> str:
    return '<div class="legend">' + "".join(offence_chip(o, (labels or {}).get(o)) for o in offences) + "</div>"


CSS = f"""
<style>
/* ---------- base type: nothing below 16 px ---------- */
/* 1rem = 17 px on every Streamlit version (no theme option needed) */
html {{font-size: 17px !important;}}
html, body, [data-testid="stAppViewContainer"], [data-testid="stSidebar"] {{font-family: {FONT};}}
[data-testid="stAppViewContainer"] {{color: {INK};}}
[data-testid="stMarkdownContainer"] p, [data-testid="stMarkdownContainer"] li, [data-testid="stText"] {{font-size: 1.0625rem; line-height: 1.5;}}
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p {{font-size: 1rem !important; color: {MUTE} !important; opacity: 1 !important;}}
[data-testid="stWidgetLabel"] p, label[data-testid="stWidgetLabel"] {{font-size: 1rem !important; font-weight: 600; color: {INK};}}
[data-testid="stRadio"] label p, [data-testid="stCheckbox"] label p, [data-testid="stToggle"] label p {{font-size: 1.0625rem !important;}}
[data-baseweb="select"] div, [data-baseweb="input"] input, [data-baseweb="textarea"] textarea {{font-size: 1.0625rem !important;}}
[data-testid="stExpander"] summary p {{font-size: 1.0625rem !important; font-weight: 600;}}
.stButton button p, [data-testid="stFormSubmitButton"] button p {{font-size: 1.0625rem !important;}}
h1, h2, h3, h4 {{color: {NAVY} !important; font-family: {FONT} !important; letter-spacing: 0;}}
h2 {{font-size: 1.9rem !important;}} h3 {{font-size: 1.55rem !important; padding-top: .2rem !important;}}
.block-container {{padding-top: 2.6rem; padding-left: 2.2rem; padding-right: 2.2rem; max-width: 1760px;}}
a {{color: {NAVY};}}

/* ---------- sidebar: larger controls, navigation as a list ---------- */
[data-testid="stSidebar"] {{background: {PANEL}; border-right: 1px solid {BORDER};}}
[data-testid="stSidebar"] h3 {{font-size: 1.6rem !important; margin-bottom: .2rem;}}
[data-testid="stSidebar"] [data-testid="stRadio"] label p {{font-size: 1.0625rem !important;}}
.st-key-lang [role="radiogroup"] {{gap: .4rem;}}
.st-key-lang [role="radiogroup"] label {{border: 1px solid {BORDER}; background: #fff; border-radius: 6px; padding: 6px 14px; margin: 0;}}
.st-key-lang [role="radiogroup"] label:has(input:checked) {{background: {NAVY}; border-color: {NAVY};}}
.st-key-lang [role="radiogroup"] label:has(input:checked) p {{color: #fff !important; font-weight: 700;}}
.st-key-lang label[data-testid="stRadioOption"] > div > div:first-child, .st-key-lang label[data-baseweb="radio"] > div:first-child {{display: none;}}
.st-key-nav [role="radiogroup"] {{gap: 2px; align-items: stretch;}}
.st-key-nav [role="radiogroup"] label {{width: 100%; padding: 8px 12px; border-radius: 6px; margin: 0;}}
.st-key-nav [role="radiogroup"] label:hover {{background: #E4E9F0;}}
.st-key-nav [role="radiogroup"] label:has(input:checked) {{background: {NAVY};}}
.st-key-nav [role="radiogroup"] label:has(input:checked) p {{color: #fff !important; font-weight: 700;}}
.st-key-nav [role="radiogroup"] label:has(input:checked) p::before {{content: "▸ ";}}
.st-key-nav label[data-testid="stRadioOption"] > div > div:first-child, .st-key-nav label[data-baseweb="radio"] > div:first-child {{display: none;}}

/* ---------- banner ---------- */
.ufir-banner {{background: {NAVY}; color: #fff; padding: 14px 22px; border-radius: 8px; margin-bottom: 14px; display: flex; align-items: center;
              gap: 20px; flex-wrap: nowrap;}}
.ufir-banner > div:first-child {{min-width: 0; flex: 1 1 auto;}}
.ufir-banner .ufir-badge, .ufir-banner .u, .ufir-banner .lg {{flex: none;}}
@media (max-width: 1700px) {{.ufir-banner {{flex-wrap: wrap; row-gap: 10px;}} .ufir-banner > div:first-child {{flex: 1 1 100%;}}
  .ufir-banner .u {{margin-left: auto;}}}}
.ufir-banner .t {{font-size: 1.55rem; font-weight: 700; line-height: 1.2;}}
.ufir-banner .s {{font-size: 1rem; opacity: .92;}}
.ufir-banner .sp {{display: none;}}
.ufir-badge {{display: flex; align-items: center; gap: 10px; background: #fff; border-radius: 8px; padding: 6px 14px; font-weight: 700; font-size: 1rem; line-height: 1.25;}}
.ufir-badge small {{display: block; font-weight: 500; font-size: .95rem; color: {INK};}}
.ufir-badge .ic {{width: 28px; height: 28px; display: grid; place-items: center; color: #fff; font-size: 1rem; flex: none;}}
.ufir-badge.register {{color: {AMBER}; border: 3px solid {AMBER};}} .ufir-badge.register .ic {{background: {AMBER}; border-radius: 50%;}}
.ufir-badge.synthetic {{color: {NAVY}; border: 3px dashed #9FB3C8;}} .ufir-badge.synthetic .ic {{background: {NAVY}; border-radius: 4px;}}
.ufir-banner .u {{font-size: 1rem; text-align: right; line-height: 1.3;}} .ufir-banner .u b {{display: block; font-size: 1.0625rem;}}
.ufir-banner .lg {{border: 1px solid rgba(255,255,255,.7); border-radius: 6px; padding: 6px 12px; font-size: 1rem; font-weight: 700; white-space: nowrap;}}
.ufir-footer {{font-size: 1rem; color: {MUTE}; border-top: 1px solid {BORDER}; padding-top: 8px; margin-top: 18px;}}
.demo-note {{font-size: 1rem; color: #5b4a12; background: #FFFBEB; border: 1px solid {YELLOW}; border-radius: 6px; padding: 7px 12px; margin: -4px 0 12px 0;}}

/* ---------- KPI cards (st.metric) ---------- */
[data-testid="stMetric"] {{background: {PANEL}; border: 1px solid {BORDER}; border-radius: 8px; padding: 12px 16px;}}
[data-testid="stMetricValue"], [data-testid="stMetricValue"] p, [data-testid="stMetricValue"] div {{font-size: 2.35rem !important; font-weight: 700 !important; color: {NAVY} !important; line-height: 1.15 !important;}}
[data-testid="stMetricLabel"], [data-testid="stMetricLabel"] p, [data-testid="stMetricLabel"] div, [data-testid="stMetricLabel"] label {{font-size: 1rem !important; color: {MUTE} !important; font-weight: 600;}}

/* ---------- tabs ---------- */
button[data-baseweb="tab"] p {{font-size: 1.0625rem !important;}}
button[data-baseweb="tab"][aria-selected="true"] p {{font-weight: 700; color: {NAVY};}}
[data-baseweb="tab-highlight"] {{background-color: {NAVY} !important; height: 4px !important;}}

/* ---------- tables rendered by style.table() ---------- */
.utbl-wrap {{border: 1px solid {BORDER}; border-radius: 8px; overflow: auto; margin: 4px 0 12px 0; max-height: var(--h, none);}}
table.utbl {{border-collapse: collapse; width: 100%; font-size: 1rem;}}
table.utbl th {{background: {NAVY}; color: #fff; text-align: left; padding: 8px 12px; font-weight: 600; position: sticky; top: 0; white-space: nowrap;}}
table.utbl td {{padding: 7px 12px; border-bottom: 1px solid {BORDER}; vertical-align: top;}}
table.utbl tr:nth-child(even) td {{background: {PANEL};}}
table.utbl .r {{text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap;}}
table.utbl .rk {{display: inline-grid; place-items: center; min-width: 28px; height: 28px; border-radius: 14px; background: {NAVY}; color: #fff; font-weight: 700; font-size: .95rem; padding: 0 6px;}}
.off {{white-space: nowrap;}} .off .os {{display: inline-block; width: 1.3em; font-size: 1.05em;}}
.legend {{display: flex; gap: 18px; flex-wrap: wrap; font-size: 1rem; margin: 2px 0 8px 0;}}
.pill {{font-size: .95rem; border: 1px solid {AMBER}; color: {AMBER}; border-radius: 10px; padding: 1px 9px; font-weight: 600; white-space: nowrap;}}
.sec {{font-size: 1.25rem; font-weight: 700; color: {NAVY}; margin: 6px 0 2px 0;}}
.empty {{border: 1px dashed {BORDER}; background: {PANEL}; border-radius: 8px; padding: 16px 18px; color: {MUTE}; font-size: 1.0625rem;}}

/* ---------- restricted stub, flags, guardrails ---------- */
.restricted {{border: 1px solid #F3C6A5; border-left: 6px solid {RED}; background: #FFF7ED; padding: 14px 18px; border-radius: 8px; margin: 6px 0 10px 0;}}
.restricted .rt {{font-weight: 700; color: {RED}; text-transform: uppercase; font-size: 1rem; letter-spacing: .5px;}}
.restricted .rt::before {{content: "⛔ ";}}
.restricted .rm {{font-size: 1.2rem; margin: 4px 0; color: {INK};}}
.restricted .rn {{font-size: 1rem; color: {MUTE};}}
.flag {{border-left: 5px solid {AMBER}; background: #FFFBEB; padding: 9px 13px; border-radius: 6px; margin-bottom: 6px; font-size: 1.0625rem;}}
.guard {{border: 1px solid #9FB3C8; background: #F4F7FB; padding: 10px 13px; border-radius: 6px; font-size: 1rem; color: #1E3A5F;}}
[data-testid="stAlert"] p {{font-size: 1.0625rem !important;}}

/* ---------- documents, evidence, drafts ---------- */
.doc {{font-family: {MONO}; white-space: pre-wrap; border: 1px solid {BORDER}; padding: 14px 16px; height: 560px; overflow: auto; background: #fff;
      font-size: 1rem; line-height: 1.6; border-radius: 8px;}}
.doc mark {{padding: 0 1px; border-radius: 2px; color: inherit;}}
.doc mark.rv {{outline: 2px dashed #B91C1C;}}
.ctx {{font-family: {MONO}; font-size: 1rem; background: #fff; border: 1px solid {BORDER}; padding: 7px 10px; border-radius: 6px;}}
.ctx mark {{background: {YELLOW}; outline: 2px dashed #B91C1C;}}
.chip {{display: inline-block; padding: 2px 10px; border: 1px solid #C8D1DC; border-radius: 10px; margin: 2px 3px 2px 0; font-size: 1rem; background: #F6F8FA;}}
.small {{font-size: 1rem; color: {MUTE};}}
.cite {{font-size: 1.2rem; font-weight: 700; color: {NAVY};}}
.tier {{font-size: .95rem; text-transform: uppercase; letter-spacing: .4px; padding: 2px 8px; border-radius: 4px; background: #E3EBF5; color: {NAVY}; margin-left: 8px; font-weight: 600;}}
.passage {{border-left: 4px solid {NAVY}; background: #F7F9FC; padding: 8px 12px; margin: 6px 0; font-size: 1.0625rem; font-family: Georgia, "Nirmala UI", "Noto Sans Telugu", serif;}}
.draft {{background: #fff; border: 1px solid {BORDER}; border-radius: 8px; padding: 16px 20px; font-size: 1.0625rem; line-height: 1.6; max-height: 760px; overflow: auto;}}
.draft .dt {{font-weight: 700; font-size: 1.2rem; color: {NAVY}; margin-bottom: 6px;}}
.draft .dh {{font-weight: 700; margin: 12px 0 4px 0; color: {NAVY};}}
.draft .dl {{margin: 1px 0; white-space: pre-wrap;}}
.draft .dl.banner {{color: {MUTE}; font-size: 1rem;}}
.draft sup {{color: {NAVY}; font-size: .75rem; cursor: help; margin-left: 1px;}}
.draft .ph {{background: {YELLOW}; padding: 0 4px; border-radius: 3px; border-bottom: 2px solid {AMBER};}}

/* ---------- Ask u-FIR answer: one line per row ---------- */
.answer {{background: #fff; border: 1px solid {BORDER}; border-left: 6px solid {NAVY}; border-radius: 8px; padding: 14px 18px; margin: 8px 0;}}
.answer .at {{font-weight: 700; color: {NAVY}; margin-bottom: 8px; font-size: 1.2rem;}}
.answer .al {{font-size: 1.0625rem; padding: 3px 0; border-bottom: 1px solid #EEF1F4; white-space: pre-wrap;}}
.answer .al:last-child {{border-bottom: 0;}}
.answer pre {{white-space: pre-wrap; font-family: inherit; margin: 0; font-size: 1.0625rem;}}
.cmp {{font-size: 1.0625rem; margin: 2px 0 6px 0;}}

/* ---------- risk bands and match badges: words + colour ---------- */
.risk {{border-radius: 8px; padding: 12px 16px; margin-bottom: 8px; border: 1px solid;}}
.risk .rb {{font-size: 1.5rem; font-weight: 700;}} .risk .rs {{font-size: 1rem; color: #374151;}}
.band-high {{background: #FDECEA; border-color: #E5A29B;}} .band-high .rb {{color: #9B1C1C;}}
.band-medium {{background: #FFF6E0; border-color: #E8C77A;}} .band-medium .rb {{color: #8A5A00;}}
.band-low {{background: #EEF4EE; border-color: #A9C7A9;}} .band-low .rb {{color: #2F5D34;}}
.match {{display: inline-block; font-size: 1rem; font-weight: 600; padding: 2px 10px; border-radius: 10px; margin-left: 8px;}}
.match-strong {{background: #E6F0E6; color: #2F5D34; border: 1px solid #A9C7A9;}}
.match-moderate {{background: #FFF6E0; color: #8A5A00; border: 1px solid #E8C77A;}}
.match-mixed {{background: #FDECEA; color: #9B1C1C; border: 1px solid #E5A29B;}}
</style>"""


def inject(st) -> None:
    st.markdown(CSS, unsafe_allow_html=True)


def banner(title: str, dept: str, register: bool, badge_title: str, badge_sub: str, who: str, where: str, language: str) -> str:
    """Top banner: product, store badge (icon + words, different shape per store), signed-in officer, current language."""
    kind, icon = ("register", "▲") if register else ("synthetic", "■")
    return (f'<div class="ufir-banner"><div><div class="t">{esc(title)}</div><div class="s">{esc(dept)}</div></div><div class="sp"></div>'
            f'<div class="ufir-badge {kind}"><div class="ic">{icon}</div><div>{esc(badge_title)}<small>{esc(badge_sub)}</small></div></div>'
            f'<div class="u"><b>{esc(who)}</b>{esc(where)}</div><div class="lg">{esc(language)}</div></div>')


def footer(text: str, register: bool) -> str:
    return f'<div class="ufir-footer">{"▲" if register else "■"} {esc(text)}</div>'


def section(text: str) -> str:
    return f'<div class="sec">{esc(text)}</div>'


def empty(text: str) -> str:
    return f'<div class="empty">{esc(text)}</div>'


def table(df, numeric: tuple = (), html_cols: tuple = (), rank_col: str | None = None, height: int | None = None) -> str:
    """A small table as HTML: navy header, zebra rows, right-aligned numbers. Cell text is escaped unless the column is in
    `html_cols` (cells this module built itself, e.g. offence chips). For big tables keep st.dataframe."""
    cols = list(df.columns)
    num = set(numeric) | {c for c in cols if str(df[c].dtype).startswith(("int", "float"))}
    head = "".join(f'<th class="{"r" if c in num and c != rank_col else ""}">{esc(c)}</th>' for c in cols)
    body = []
    for _, row in df.iterrows():
        tds = []
        for c in cols:
            v = row[c]
            if c == rank_col:
                tds.append(f'<td><span class="rk">{esc(v)}</span></td>')
            elif c in html_cols:
                tds.append(f"<td>{v}</td>")
            elif c in num:
                txt = f"{v:,.0f}" if isinstance(v, (int,)) or (isinstance(v, float) and float(v).is_integer()) else (f"{v:,.1f}" if isinstance(v, float) else esc(v))
                try:
                    import numpy as np
                    if isinstance(v, np.integer):
                        txt = f"{int(v):,}"
                    elif isinstance(v, np.floating):
                        txt = f"{float(v):,.0f}" if float(v).is_integer() else f"{float(v):,.1f}"
                except Exception:
                    pass
                tds.append(f'<td class="r">{txt}</td>')
            else:
                tds.append(f"<td>{esc(v)}</td>")
        body.append("<tr>" + "".join(tds) + "</tr>")
    style = f' style="--h:{height}px"' if height else ""
    return f'<div class="utbl-wrap"{style}><table class="utbl"><thead><tr>{head}</tr></thead><tbody>{"".join(body)}</tbody></table></div>'


def offline_map(clusters: list[dict], stations: list[dict] | None = None, points: list[dict] | None = None, title: str | None = None,
                rank_key: str = "rank_in_scope", figsize: tuple = (11, 6.4), fs: float = 1.0):
    """Hotspots drawn with no network at all (matplotlib): one colour and one marker shape per offence type, numbered by rank
    where the clusters carry one, station names for orientation. `points` (optional) are single cases, drawn small.
    `figsize`/`fs` fit the figure to its column so the labels stay readable on a projector."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=figsize, dpi=110)
    for p in points or []:
        if p.get("lat") is None:
            continue
        ax.scatter(p["lon"], p["lat"], s=14, marker=offence_marker(p.get("offence")), color=offence_colour(p.get("offence")), alpha=0.55, linewidths=0, zorder=1)
    for s in stations or []:
        ax.plot(s["lon"], s["lat"], marker="s", ms=5, color="#98A2B3", zorder=1)
        ax.annotate(s["station"], (s["lon"], s["lat"]), xytext=(0, -12), textcoords="offset points", ha="center", fontsize=8.5 * fs, style="italic", color="#475467", zorder=1)
    for c in sorted(clusters, key=lambda c: -c["n_cases"]):
        col = offence_colour(c["offence"])
        ax.scatter(c["lon"], c["lat"], s=110 + 7 * min(c["n_cases"], 100), marker=offence_marker(c["offence"]), color=col, alpha=0.25, edgecolor=col, linewidth=1.4, zorder=2)
    placed = []
    for i, c in enumerate(sorted(clusters, key=lambda c: c.get(rank_key, c.get("rank", 0)) or 0), 1):
        col = offence_colour(c["offence"])
        label = c.get(rank_key, c.get("rank")) or c.get("cluster_id") or i
        k = sum(1 for (x, y) in placed if abs(x - c["lon"]) < 0.012 and abs(y - c["lat"]) < 0.012)
        placed.append((c["lon"], c["lat"]))
        ax.annotate(str(label), (c["lon"], c["lat"]), xytext=(14 * k, 10 * k), textcoords="offset points", ha="center", va="center", fontsize=9 * fs,
                    fontweight="bold", color=col, zorder=4, bbox=dict(boxstyle="round,pad=0.18", fc="white", ec=col, lw=0.8, alpha=0.92))
    seen = list(dict.fromkeys(c["offence"] for c in clusters)) or list(dict.fromkeys(p.get("offence") for p in points or []))
    if seen:
        ax.legend(handles=[plt.Line2D([], [], marker=offence_marker(o), ls="", ms=8 * fs, color=offence_colour(o), label=str(o)) for o in seen if o],
                  loc="upper left", fontsize=9 * fs, frameon=True, framealpha=0.9, edgecolor=BORDER)
    ax.set_xlabel("Longitude", fontsize=9 * fs); ax.set_ylabel("Latitude", fontsize=9 * fs); ax.grid(True, color="#EAECF0", linewidth=0.6); ax.set_aspect(1.04)
    ax.tick_params(labelsize=9 * fs)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    if title:
        ax.set_title(title, fontsize=10 * fs, loc="left")
    fig.tight_layout()
    return fig
