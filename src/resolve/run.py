"""P6 pipeline: resolve → store → graph → networks → stock witnesses → evaluation → reports → visuals.

    python3 -m src.resolve.run

Resolution and graph building read only data/ufir.db. Evaluation (and only evaluation) reads persons.json /
ground_truth.json. The N5 visual is chosen as the detected component with the best overlap with planted network N5.
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.extract.store import connect  # noqa: E402
from src.graph.build import build_graph, detect_networks, person_projection, repeat_offender_table, save_graph, stock_witnesses  # noqa: E402
from src.graph.evaluate import cluster_majority_labels, evaluate_networks, evaluate_stock_witnesses  # noqa: E402
from src.graph.visualise import network_subgraph, to_png, to_pyvis  # noqa: E402
from src.resolve.evaluate import evaluate, render_markdown  # noqa: E402
from src.resolve.resolver import load_mentions, resolve, save_resolution  # noqa: E402

STOCK_MIN_CASES = 5


def main():
    con = connect()
    mentions = load_mentions(con)
    res = resolve(mentions)
    pid_of_root = save_resolution(con, res)
    pid_of_fact = {m.fact_id: pid_of_root[res.mention_cluster[i]] for i, m in enumerate(mentions)}
    print("resolution:", json.dumps(res.stats))

    G = build_graph(con)
    P = person_projection(G)
    nets = detect_networks(P)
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
    (rep / "resolution_eval.json").write_text(json.dumps({"resolution": ev, "networks": net_ev, "stock_witnesses": stock_ev}, indent=1, ensure_ascii=False), encoding="utf-8")
    md = render_markdown(ev, net_ev, stock_ev)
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
    to_png(H, assets / "network_N5.png", title)
    print("visuals: reports/network_N5.html, proposal/assets/network_N5.png")


if __name__ == "__main__":
    main()
