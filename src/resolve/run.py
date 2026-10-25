"""P6 pipeline: resolve → store → graph → networks → stock witnesses → evaluation → reports → visuals.

    python3 -m src.resolve.run

Resolution and graph building read only data/ufir.db. Evaluation (and only evaluation) reads persons.json /
ground_truth.json. The N5 visual is chosen as the detected component with the best overlap with planted network N5.
"""
from __future__ import annotations

import csv
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.extract.store import connect  # noqa: E402
from src.graph.build import build_graph, detect_networks, person_projection, repeat_offender_table, save_graph, stock_witnesses  # noqa: E402
from src.graph.evaluate import cluster_majority_labels, evaluate_networks, evaluate_stock_witnesses  # noqa: E402
from src.graph.visualise import network_subgraph, to_png, to_pyvis  # noqa: E402
from src.graph.hero import build_hero, draw_hero  # noqa: E402
from src.resolve.evaluate import evaluate, render_markdown  # noqa: E402
from src.resolve.resolver import load_mentions, resolve, save_resolution  # noqa: E402
from src.resolve.triage import apply_pooled_merges, save_triage, triage  # noqa: E402
from src.graph.build import strong_projection  # noqa: E402

STOCK_MIN_CASES = 5


def resolve_pipeline(con) -> dict:
    """Resolution → graph → networks → P6b triage with pooled-evidence merges, written to `con` (P6 tables).

    Shared by main() and by src/risk/snapshot.py, which runs the SAME pipeline on an as-of-cutoff copy of the store so that
    risk features never see a case, document or merge that did not exist at the cutoff."""
    mentions = load_mentions(con)
    res = resolve(mentions)
    pid_of_root = save_resolution(con, res)
    resolution_stats = dict(res.stats)

    def graph_pass():
        G = build_graph(con)
        P = person_projection(G)
        return G, P, detect_networks(P)

    G, P, nets = graph_pass()
    # ---- P6b triage: network membership per cluster, tiers, pooled-evidence reconsideration, cards
    root_of_pid = {pid: root for root, pid in pid_of_root.items()}
    network_of = {root_of_pid[m.replace("person:", "")]: n["network_id"] for n in nets for m in n["members"] if m.replace("person:", "") in root_of_pid}
    tri = triage(res, network_of, pid_of_root)
    if tri["merges"]:
        merged = {(a, b) for a, b, _ in tri["merges"]}
        res.review_queue = [q for q in res.review_queue if (q["cluster_a"], q["cluster_b"]) not in merged]
        res = apply_pooled_merges(res, tri["merges"])
        pid_of_root = save_resolution(con, res)
        G, P, nets = graph_pass()
    # cluster roots in tri refer to the pre-merge roots; map through mention_cluster to current roots → person ids
    pid_now = {root: pid_of_root[res.mention_cluster[root]] for root in list(res.mention_cluster)}
    save_triage(con, tri, pid_now)
    pid_of_fact = {m.fact_id: pid_of_root[res.mention_cluster[i]] for i, m in enumerate(mentions)}
    return {"mentions": mentions, "res": res, "pid_of_root": pid_of_root, "pid_of_fact": pid_of_fact, "G": G, "P": P, "nets": nets,
            "tri": tri, "resolution_stats": resolution_stats}


def main():
    con = connect()
    st = resolve_pipeline(con)
    mentions, res, pid_of_root, pid_of_fact = st["mentions"], st["res"], st["pid_of_root"], st["pid_of_fact"]
    G, P, nets, tri = st["G"], st["P"], st["nets"], st["tri"]
    print("resolution:", json.dumps(st["resolution_stats"]))
    print("triage:", json.dumps(tri["stats"]))
    stock = stock_witnesses(G, con, STOCK_MIN_CASES)
    save_graph(con, G, nets, stock)
    print(f"graph: {G.number_of_nodes()} nodes, {G.number_of_edges()} edges; projection {P.number_of_nodes()} persons, {P.number_of_edges()} edges; "
          f"{len(nets)} components (size>=2), {sum(1 for n in nets if n['size'] >= 3)} of size>=3; stock-witness flags {len(stock)}")

    # ---- evaluation (ground truth read here only)
    ev = evaluate(res)
    maj = cluster_majority_labels(con, mentions, pid_of_fact)
    net_ev = evaluate_networks(nets, maj)
    stock_ev = evaluate_stock_witnesses(stock, maj, STOCK_MIN_CASES)
    rep = ROOT / "reports"
    rep.mkdir(exist_ok=True)
    (rep / "resolution_eval.json").write_text(json.dumps({"resolution": ev, "networks": net_ev, "stock_witnesses": stock_ev, "triage": tri["stats"]}, indent=1, ensure_ascii=False), encoding="utf-8")
    md = render_markdown(ev, net_ev, stock_ev, tri)
    (rep / "resolution_eval.md").write_text(md, encoding="utf-8")
    print(md)

    # ---- repeat offenders CSV
    rows = repeat_offender_table(con)
    with (rep / "repeat_offenders.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)

    # ---- N5 visuals
    n5 = net_ev["networks"]["N5"]["component"]
    comp = next(n for n in nets if n["network_id"] == n5)
    H = network_subgraph(G, comp["members"])
    title = f"Detected network {n5} — best match to planted N5 (Amalapuram–Machilipatnam coastal ring): {H.number_of_nodes()} nodes, spans " + \
            ", ".join(sorted({d.get('district') for _, d in H.nodes(data=True) if d['type'] == 'case' and d.get('district')}))
    to_pyvis(H, rep / "network_N5.html", title)
    assets = ROOT / "proposal" / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    to_png(H, rep / "network_N5_detailed.png", title)
    # P6b hero visual: collapsed, review-aware, legend outside
    HH, hinfo = build_hero(con, G, P, comp["members"], res, pid_of_root)
    hero_title = "One coastal network, three districts, 20+ spellings — connected automatically"
    draw_hero(HH, assets / "network_N5.png", hero_title)
    te_font = os.environ.get("UFIR_TELUGU_FONT")      # e.g. "Nirmala UI" on Windows, "Noto Sans Telugu" where installed
    if te_font:
        draw_hero(HH, assets / "network_N5_telugu.png", hero_title, telugu=True, font_family=te_font)
    else:
        print("telugu variant skipped: set UFIR_TELUGU_FONT to a Telugu-capable font family to render proposal/assets/network_N5_telugu.png")
    print("hero:", json.dumps(hinfo))
    print("visuals: reports/network_N5.html, reports/network_N5_detailed.png, proposal/assets/network_N5.png")


if __name__ == "__main__":
    main()
