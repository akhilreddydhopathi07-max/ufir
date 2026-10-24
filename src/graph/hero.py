"""Hero visual for the proposal: one detected network, ≤ ~20 nodes, cases collapsed to district-coloured markers,
likely duplicate persons shown as ONE node with an "officer review" badge, edge types in a legend outside the plot,
one unconfirmed lead drawn as a dashed grey edge to illustrate the lead-vs-link rule.
"""
from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path

import networkx as nx

from ..ingest.jurisdiction import lookup_case
from ..ingest.translit import has_telugu
from .build import strong_projection

DISTRICT_COLORS = {"Guntur": "#e8a15a", "Krishna": "#5b8fc9", "East Godavari": "#5aa469"}
DISTRICT_SHORT = {"Guntur": "GNT", "Krishna": "KRS", "East Godavari": "EG"}
C_PERSON, C_VEHICLE, C_PHONE = "#f3c17a", "#2e7d32", "#7a5fbf"
C_COACC, C_ASSOC, C_LEAD, C_PENDING = "#2b3a4b", "#b5651d", "#9aa7b3", "#e07b00"


def possible_duplicate_groups(con, members: list[str], res, pid_of_root) -> list[list[str]]:
    """Group resolved persons of the component that are probably the same person: one name's phonetic token keys are a
    subset of the other's (initials compatible) and no cannot-link between any of their mentions (two people listed
    as A1 and A2 in one document stay apart).
    Union-find over those pairs. This is a display grouping; the officer review card is the decision."""
    from ..resolve.resolver import cannot_link
    root_of = {pid: r for r, pid in pid_of_root.items()}
    rep, allm = {}, {}
    for pid in members:
        r = root_of.get(pid)
        if r is None:
            continue
        ms = [res.mentions[i] for i in res.clusters[r]]
        allm[pid] = ms
        rep[pid] = max(ms, key=lambda m: (m.role == "accused", len(m.parts.tokens)))
    parent = {p: p for p in members}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]; x = parent[x]
        return x

    def name_subset(a, b) -> bool:
        """'Siva' / 'Sivudu' / 'Kakarla Sivaiah' all sit inside 'Kakarla Siva': one name's token keys are a subset of the
        other's and any initial is compatible."""
        ka, kb = set(rep[a].parts.keys), set(rep[b].parts.keys)
        if not ka or not kb or not (ka <= kb or kb <= ka):
            return False
        for ini, other in ((rep[a].parts.initials, rep[b].parts), (rep[b].parts.initials, rep[a].parts)):
            if any(i not in {t[0] for t in other.tokens} for i in ini):
                return False
        return True
    ms = sorted(members)
    for i in range(len(ms)):
        for j in range(i + 1, len(ms)):
            a, b = ms[i], ms[j]
            if a not in rep or b not in rep:
                continue
            # no cannot-link between ANY two mentions (e.g. listed as A1 and A2 in the same document → two people)
            if name_subset(a, b) and all(cannot_link(x, y) is None for x in allm[a] for y in allm[b]):
                parent[find(a)] = find(b)
    groups = defaultdict(list)
    for p in members:
        groups[find(p)].append(p)
    return list(groups.values())


def build_hero(con, G: nx.MultiGraph, P: nx.Graph, members: list[str], res, pid_of_root) -> tuple[nx.Graph, dict]:
    pids = [m.replace("person:", "") for m in members]
    groups = possible_duplicate_groups(con, pids, res, pid_of_root)
    persons = {r[0]: r for r in con.execute("SELECT person_id, canonical_name, other_spellings_json, n_mentions FROM resolved_persons")}
    group_of = {}
    H = nx.Graph()
    for g in groups:
        g = sorted(g, key=lambda p: -persons[p][3])
        gid = "grp:" + g[0]
        for p in g:
            group_of[p] = gid
        spellings = set()
        for p in g:
            spellings.add(persons[p][1]); spellings.update(json.loads(persons[p][2]))
        telugu = sorted((s for s in spellings if has_telugu(s)), key=lambda t: (-len(t.replace(".", "").split()), -len(t)))
        # accused cases by district
        dist = Counter()
        for p in g:
            for (cid,) in con.execute("SELECT DISTINCT case_id FROM mention_links WHERE person_id=? AND role='accused'", (p,)):
                j = lookup_case(cid)
                if j:
                    dist[j["district"]] += 1
        H.add_node(gid, type="person", label=persons[g[0]][1], n_spellings=len(spellings), n_persons=len(g), review=len(g) > 1,
                   telugu=telugu[0] if telugu else None, cases_by_district=dict(dist))
    # person-person edges from the full projection, aggregated by group
    S = strong_projection(P)
    agg = defaultdict(lambda: {"types": set(), "refs": set()})
    for u, v, d in P.edges(data=True):
        gu, gv = group_of.get(u.replace("person:", "")), group_of.get(v.replace("person:", ""))
        if gu and gv and gu != gv:
            key = tuple(sorted((gu, gv)))
            agg[key]["types"].update(d["types"]); agg[key]["refs"].update(d["refs"])
            agg[key]["strong"] = agg[key].get("strong", False) or S.has_edge(u, v)
    # shared vehicles / phones as nodes when they link >= 2 groups
    for n, d in G.nodes(data=True):
        if d.get("type") in ("vehicle", "phone"):
            owners = {group_of[nb.replace("person:", "")] for nb in G.neighbors(n) if nb.replace("person:", "") in group_of}
            if len(owners) >= 2:
                H.add_node(n, type=d["type"], label=d["label"])
                for o in owners:
                    H.add_edge(o, n, kind="shared_" + d["type"])
    lead_shown = False
    for (gu, gv), d in agg.items():
        hard = d["types"] - {"disclosed_associate"}
        if "co_accused" in hard:
            H.add_edge(gu, gv, kind="co_accused", refs=len(d["refs"]))
        elif "disclosed_associate" in d["types"] and (d["strong"] or len(d["refs"]) >= 2):
            H.add_edge(gu, gv, kind="confirmed_associate", refs=len(d["refs"]))
        # shared vehicle/phone already drawn through asset nodes
    # one unconfirmed lead to a person outside the network
    for u, v, d in P.edges(data=True):
        if d["types"] == ["disclosed_associate"] and d["weight"] == 1 and not S.has_edge(u, v):
            pu, pv = u.replace("person:", ""), v.replace("person:", "")
            inside, outside = (pu, pv) if (pu in group_of and pv not in group_of) else ((pv, pu) if (pv in group_of and pu not in group_of) else (None, None))
            if inside:
                H.add_node("lead:" + outside, type="lead_person", label=persons[outside][1])
                H.add_edge(group_of[inside], "lead:" + outside, kind="lead", refs=1)
                lead_shown = True
                break
    info = {"groups": len(groups), "review_groups": sum(1 for g in groups if len(g) > 1), "persons": len(pids), "lead_shown": lead_shown,
            "spellings": sum(H.nodes[n]["n_spellings"] for n in H if H.nodes[n]["type"] == "person"),
            "districts": sorted({d for n in H for d in H.nodes[n].get("cases_by_district", {})})}
    return H, info


def _ring_layout(H: nx.Graph) -> dict:
    """Deterministic layout: persons on a ring (ordered to keep linked persons adjacent), shared vehicles/phones placed
    between the persons they connect (inside the ring when the persons are far apart, outside when adjacent), lead
    persons outside the ring next to the person who named them."""
    import math
    persons = [n for n, d in H.nodes(data=True) if d["type"] == "person"]
    # order persons around the ring by a kamada-kawai angle so linked persons sit near each other
    sub = H.subgraph(persons)
    kk = nx.spring_layout(sub, seed=3, iterations=300) if len(persons) > 2 else {n: (i, 0) for i, n in enumerate(persons)}   # numpy only, no scipy
    cx = sum(p[0] for p in kk.values()) / len(kk); cy = sum(p[1] for p in kk.values()) / len(kk)
    order = sorted(persons, key=lambda n: math.atan2(kk[n][1] - cy, kk[n][0] - cx))
    pos = {}
    R = 1.0
    for i, n in enumerate(order):
        a = 2 * math.pi * i / len(order) + math.pi / 2
        pos[n] = (R * math.cos(a), R * math.sin(a))
    idx = {n: i for i, n in enumerate(order)}
    for n, d in H.nodes(data=True):
        if d["type"] in ("vehicle", "phone"):
            nb = [m for m in H.neighbors(n) if m in pos]
            mx = sum(pos[m][0] for m in nb) / len(nb); my = sum(pos[m][1] for m in nb) / len(nb)
            dist = math.hypot(mx, my)
            if len(nb) == 2 and (abs(idx[nb[0]] - idx[nb[1]]) in (1, len(order) - 1)):
                f = 1.45 / max(dist, 1e-6)          # adjacent persons: put the asset outside the ring
            else:
                f = 0.5 / max(dist, 1e-6) if dist > 0.15 else 0.0
            pos[n] = (mx * f, my * f)
    for n, d in H.nodes(data=True):
        if d["type"] == "lead_person":
            nb = next(iter(H.neighbors(n)))
            x, y = pos[nb]
            # outside the ring, rotated a little so it does not sit on the neighbour's badge/label
            a = math.atan2(y, x) + 0.55
            pos[n] = (1.7 * math.cos(a), 1.7 * math.sin(a))
    # spread assets that landed on top of each other
    nodes = list(pos)
    for _ in range(30):
        moved = False
        for i in range(len(nodes)):
            for j in range(i + 1, len(nodes)):
                a, b = nodes[i], nodes[j]
                dx, dy = pos[a][0] - pos[b][0], pos[a][1] - pos[b][1]
                dd = math.hypot(dx, dy)
                if dd < 0.32:
                    push = (0.32 - dd) / 2 + 0.01
                    ux, uy = (dx / dd, dy / dd) if dd > 1e-6 else (1.0, 0.0)
                    if H.nodes[a]["type"] != "person":
                        pos[a] = (pos[a][0] + ux * push, pos[a][1] + uy * push); moved = True
                    if H.nodes[b]["type"] != "person":
                        pos[b] = (pos[b][0] - ux * push, pos[b][1] - uy * push); moved = True
        if not moved:
            break
    return pos


def draw_hero(H: nx.Graph, path: Path, title: str, telugu: bool = False, font_family: str | None = None) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch
    if font_family:
        plt.rcParams["font.family"] = font_family
    pos = _ring_layout(H)
    fig = plt.figure(figsize=(16, 9), dpi=150)
    ax = fig.add_axes([0.02, 0.04, 0.72, 0.88])
    lax = fig.add_axes([0.76, 0.06, 0.23, 0.84]); lax.set_axis_off()
    # edges
    for u, v, d in H.edges(data=True):
        k = d["kind"]
        style = {"co_accused": (C_COACC, 2.6, "-"), "confirmed_associate": (C_ASSOC, 2.6, "-"), "shared_vehicle": (C_VEHICLE, 1.8, "-"),
                 "shared_phone": (C_PHONE, 1.8, "-"), "lead": (C_LEAD, 2.0, "--")}[k]
        ax.plot([pos[u][0], pos[v][0]], [pos[u][1], pos[v][1]], color=style[0], linewidth=style[1], linestyle=style[2], zorder=1, alpha=0.9)
        if k == "lead":
            mx, my = (pos[u][0] + pos[v][0]) / 2, (pos[u][1] + pos[v][1]) / 2
            ax.text(mx, my + 0.04, "lead (1 statement)", fontsize=8.5, color="#555", ha="center", style="italic",
                    bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="none", alpha=0.9), zorder=5)
    # nodes
    for n, d in H.nodes(data=True):
        x, y = pos[n]
        t = d["type"]
        if t == "person":
            ax.scatter([x], [y], s=1900, c=C_PERSON, edgecolors=(C_PENDING if d["review"] else "#6b4a12"), linewidths=(3.2 if d["review"] else 1.6),
                       linestyle=("--" if d["review"] else "-"), zorder=3)
            name = d["label"] + (f"\n({d['telugu']})" if telugu and d.get("telugu") else "")
            ax.text(x, y - 0.11, name, ha="center", va="top", fontsize=10.5, fontweight="bold", zorder=6,
                    bbox=dict(boxstyle="round,pad=0.25", fc="white", ec="none", alpha=0.9))
            # district markers with counts
            cbd = d["cases_by_district"]
            if cbd:
                items = sorted(cbd.items(), key=lambda kv: -kv[1])
                w = 0.07
                x0 = x - w * (len(items) - 1) / 2
                yy = y - 0.11 - (0.15 if (telugu and d.get("telugu")) else 0.1)
                for i, (dist, cnt) in enumerate(items):
                    ax.scatter([x0 + i * w], [yy], s=170, marker="s", c=DISTRICT_COLORS.get(dist, "#999"), edgecolors="#333", linewidths=0.6, zorder=6)
                    ax.text(x0 + i * w, yy, str(cnt), ha="center", va="center", fontsize=7.5, color="white", fontweight="bold", zorder=7)
            if d["review"]:
                # badge placed on the outside of the ring so it never crosses an edge
                import math
                ang = math.atan2(y, x)
                txt = f"officer review:\npossible same person ({d['n_spellings']} spellings)"
                if -math.pi / 4 <= ang <= math.pi / 4:          # right
                    bx, by, ha, va = x + 0.13, y, "left", "center"
                elif math.pi / 4 < ang < 3 * math.pi / 4:        # top
                    bx, by, ha, va = x, y + 0.11, "center", "bottom"
                elif -3 * math.pi / 4 < ang < -math.pi / 4:      # bottom: below the district markers
                    bx, by, ha, va = x, y - 0.3, "center", "top"
                else:                                            # left
                    bx, by, ha, va = x - 0.13, y, "right", "center"
                ax.text(bx, by, txt, ha=ha, va=va, fontsize=8, color=C_PENDING, fontweight="bold", zorder=8,
                        bbox=dict(boxstyle="round,pad=0.25", fc="#fff4e6", ec=C_PENDING, lw=0.8))
        elif t == "vehicle":
            ax.scatter([x], [y], s=520, marker="^", c=C_VEHICLE, edgecolors="#1b4d1e", zorder=3)
            ax.text(x, y - 0.07, d["label"], ha="center", va="top", fontsize=8.5, color="#1b4d1e", zorder=6, bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.85))
        elif t == "phone":
            ax.scatter([x], [y], s=460, marker="D", c=C_PHONE, edgecolors="#3b2a6b", zorder=3)
            ax.text(x, y - 0.07, d["label"], ha="center", va="top", fontsize=8.5, color="#3b2a6b", zorder=6, bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.85))
        elif t == "lead_person":
            ax.scatter([x], [y], s=700, c="#e6e9ec", edgecolors="#9aa7b3", linewidths=1.2, linestyle="--", zorder=3)
            ax.text(x, y - 0.08, d["label"] + "\n(named in 1 statement)", ha="center", va="top", fontsize=8.5, color="#555", zorder=6,
                    bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="none", alpha=0.9))
    ax.set_axis_off()
    xs = [p[0] for p in pos.values()]; ys = [p[1] for p in pos.values()]
    ax.set_xlim(min(xs) - 0.9, max(xs) + 0.9); ax.set_ylim(min(ys) - 0.55, max(ys) + 0.3)
    fig.suptitle(title, x=0.02, y=0.965, ha="left", fontsize=16, fontweight="bold")
    handles = [Patch(facecolor=C_PERSON, edgecolor="#6b4a12", label="Person (resolved across spellings)"),
               Patch(facecolor=C_PERSON, edgecolor=C_PENDING, linestyle="--", linewidth=2, label="Possible same person — officer review pending"),
               Line2D([0], [0], marker="s", color="w", markerfacecolor=DISTRICT_COLORS["East Godavari"], markersize=11, label="Cases as accused — East Godavari (count)"),
               Line2D([0], [0], marker="s", color="w", markerfacecolor=DISTRICT_COLORS["Krishna"], markersize=11, label="Cases as accused — Krishna"),
               Line2D([0], [0], marker="s", color="w", markerfacecolor=DISTRICT_COLORS["Guntur"], markersize=11, label="Cases as accused — Guntur"),
               Line2D([0], [0], marker="^", color="w", markerfacecolor=C_VEHICLE, markersize=12, label="Vehicle shared by two or more people"),
               Line2D([0], [0], marker="D", color="w", markerfacecolor=C_PHONE, markersize=10, label="Phone shared by two or more people"),
               Line2D([0], [0], color=C_COACC, lw=2.6, label="Co-accused in the same case"),
               Line2D([0], [0], color=C_ASSOC, lw=2.6, label="Confirmed associate (disclosure corroborated)"),
               Line2D([0], [0], color=C_VEHICLE, lw=1.8, label="Link through a shared vehicle"),
               Line2D([0], [0], color=C_PHONE, lw=1.8, label="Link through a shared phone"),
               Line2D([0], [0], color=C_LEAD, lw=2, ls="--", label="Lead: one uncorroborated statement — not a link")]
    lax.legend(handles=handles, loc="upper left", fontsize=9.5, frameon=False, title="How to read this", title_fontsize=11, labelspacing=1.1)
    lax.text(0.0, 0.02, "Every edge and badge is backed by an evidence\nspan in the case file. AI suggests, the officer decides.",
             fontsize=9, color="#444", transform=lax.transAxes, va="bottom")
    fig.savefig(path, facecolor="white")
    plt.close(fig)
