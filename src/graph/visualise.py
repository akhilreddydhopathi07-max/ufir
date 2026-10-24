"""Network visuals: interactive pyvis HTML and a static matplotlib PNG for one detected network."""
from __future__ import annotations

import json
from pathlib import Path

import networkx as nx

from ..ingest.jurisdiction import lookup_case

COLORS = {"person": "#c77d00", "case": "#4a6a8a", "vehicle": "#2e7d32", "phone": "#7a5fbf", "place": "#9fb3c8"}
DISTRICT_COLORS = {"Guntur": "#f4c7a1", "Krishna": "#a9cbe8", "East Godavari": "#b7e0b5"}


def network_subgraph(G: nx.MultiGraph, members: list[str]) -> nx.Graph:
    """Persons of the network plus the cases, vehicles and phones that connect them (places omitted — hotspots, not links)."""
    keep = set(members)
    for m in members:
        for nb in G.neighbors(m):
            t = G.nodes[nb].get("type")
            if t in ("case", "vehicle", "phone"):
                keep.add(nb)
    H = nx.Graph()
    for n in keep:
        H.add_node(n, **G.nodes[n])
    for u, v, d in G.edges(data=True):
        if u in keep and v in keep and d["type"] != "found_at":
            if H.has_edge(u, v):
                H[u][v]["types"] = sorted(set(H[u][v]["types"]) | {d["type"]})
            else:
                H.add_edge(u, v, types=[d["type"]], case_id=d.get("case_id"))
    return H


def _label(n: str, d: dict) -> str:
    t = d.get("type")
    if t == "person":
        k = d.get("n_other_spellings", 0)
        return d["label"] + (f"\n(+{k} other spellings)" if k else "")
    if t == "case":
        return f"{d['label']}\n{d.get('district') or ''}"
    if t == "vehicle":
        return "🚚 " + d["label"]
    if t == "phone":
        return "☎ " + d["label"]
    return d.get("label", n)


def cross_district_edges(H: nx.Graph) -> list[tuple]:
    """Edges whose two endpoints carry different districts (person district = districts of their accused cases)."""
    pd = {}
    for n, d in H.nodes(data=True):
        if d["type"] == "person":
            pd[n] = {H.nodes[c]["district"] for c in H.neighbors(n) if H.nodes[c]["type"] == "case"}
    out = []
    for u, v, d in H.edges(data=True):
        du = pd.get(u) or ({H.nodes[u].get("district")} if H.nodes[u]["type"] == "case" else set())
        dv = pd.get(v) or ({H.nodes[v].get("district")} if H.nodes[v]["type"] == "case" else set())
        if du and dv and not (du & dv):
            out.append((u, v))
    return out


def to_pyvis(H: nx.Graph, path: Path, title: str) -> None:
    from pyvis.network import Network
    net = Network(height="800px", width="100%", bgcolor="#ffffff", font_color="#111", heading=title, notebook=False, directed=False)
    net.barnes_hut(gravity=-6000, spring_length=160)
    cross = set(cross_district_edges(H))
    for n, d in H.nodes(data=True):
        t = d["type"]
        color = COLORS[t]
        if t == "case" and d.get("district") in DISTRICT_COLORS:
            color = DISTRICT_COLORS[d["district"]]
        shape = {"person": "dot", "case": "box", "vehicle": "triangle", "phone": "diamond"}.get(t, "dot")
        size = 28 if t == "person" else 16
        tip = json.dumps({k: v for k, v in d.items() if k not in ("label",)}, ensure_ascii=False)
        net.add_node(n, label=_label(n, d), color=color, shape=shape, size=size, title=f"{n}<br>{tip}", borderWidth=2)
    for u, v, d in H.edges(data=True):
        is_cross = (u, v) in cross or (v, u) in cross
        net.add_edge(u, v, title=", ".join(d["types"]) + (f" · {d.get('case_id')}" if d.get("case_id") else ""),
                     color="#b71c1c" if is_cross else "#8899aa", width=4 if is_cross else 1.5, dashes=is_cross)
    net.set_options('{"physics": {"stabilization": {"iterations": 250}}, "interaction": {"hover": true, "tooltipDelay": 100}}')
    net.save_graph(str(path))
    html = path.read_text(encoding="utf-8")
    legend = ("<div style='font-family:sans-serif;font-size:14px;padding:8px 14px;border-bottom:1px solid #ddd'>"
              "<b>Legend</b> · ● person (orange) · ■ case (coloured by district: Guntur peach, Krishna blue, East Godavari green) · "
              "▲ vehicle · ◆ phone · <span style='color:#b71c1c'>red dashed edge = cross-district link</span> · hover for evidence</div>")
    path.write_text(html.replace("<body>", "<body>" + legend, 1), encoding="utf-8")


def to_png(H: nx.Graph, path: Path, title: str) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch
    pos = nx.spring_layout(H, k=1.6, seed=7, iterations=300)
    fig, ax = plt.subplots(figsize=(16, 9), dpi=150)
    cross = set(cross_district_edges(H))
    for u, v, d in H.edges(data=True):
        is_cross = (u, v) in cross or (v, u) in cross
        ax.plot([pos[u][0], pos[v][0]], [pos[u][1], pos[v][1]], color="#b71c1c" if is_cross else "#9aa7b3",
                linewidth=3.2 if is_cross else 1.4, linestyle="--" if is_cross else "-", zorder=1, alpha=0.95)
    for n, d in H.nodes(data=True):
        t = d["type"]
        x, y = pos[n]
        if t == "person":
            ax.scatter([x], [y], s=1500, c=COLORS["person"], edgecolors="#4a2e00", linewidths=1.5, zorder=3)
            ax.text(x, y - 0.075, _label(n, d), ha="center", va="top", fontsize=10, fontweight="bold", zorder=4,
                    bbox=dict(boxstyle="round,pad=0.25", fc="white", ec="none", alpha=0.85))
        elif t == "case":
            ax.scatter([x], [y], s=700, marker="s", c=DISTRICT_COLORS.get(d.get("district"), COLORS["case"]), edgecolors="#2b3a4b", linewidths=1.2, zorder=3)
            ax.text(x, y, d["label"].replace("_", "\n", 1), ha="center", va="center", fontsize=6.5, zorder=4)
        elif t == "vehicle":
            ax.scatter([x], [y], s=650, marker="^", c=COLORS["vehicle"], edgecolors="#1b4d1e", zorder=3)
            ax.text(x, y - 0.06, d["label"], ha="center", va="top", fontsize=8.5, zorder=4, color="#1b4d1e")
        elif t == "phone":
            ax.scatter([x], [y], s=550, marker="D", c=COLORS["phone"], edgecolors="#3b2a6b", zorder=3)
            ax.text(x, y - 0.06, d["label"], ha="center", va="top", fontsize=8.5, zorder=4, color="#3b2a6b")
    handles = [Patch(color=COLORS["person"], label="Resolved person (label = canonical name, +N other spellings)"),
               Patch(color=DISTRICT_COLORS["East Godavari"], label="Case — East Godavari"), Patch(color=DISTRICT_COLORS["Krishna"], label="Case — Krishna"),
               Patch(color=DISTRICT_COLORS["Guntur"], label="Case — Guntur"),
               Line2D([0], [0], marker="^", color="w", markerfacecolor=COLORS["vehicle"], markersize=12, label="Vehicle"),
               Line2D([0], [0], marker="D", color="w", markerfacecolor=COLORS["phone"], markersize=10, label="Phone"),
               Line2D([0], [0], color="#b71c1c", lw=3, ls="--", label="Cross-district link")]
    ax.legend(handles=handles, loc="lower left", fontsize=9, frameon=True)
    ax.set_title(title, fontsize=15, fontweight="bold", loc="left")
    ax.set_axis_off()
    fig.tight_layout()
    fig.savefig(path, facecolor="white")
    plt.close(fig)
