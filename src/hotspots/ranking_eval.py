"""Does the ranking put the places that stay active at the top? (P13 item 5)

    python3 -m src.hotspots.ranking_eval --db <register store> tune     # 2025 only: Jan-Jun clusters -> Jul-Dec cases
    python3 -m src.hotspots.ranking_eval --db <register store> test     # ONCE: 2025 clusters -> 2026 cases

Measure: of the later cases, the share that falls within 1 km of a top-k ranked hotspot of the same offence type. Compared
with ranking by case count alone. `tune` is the only place a parameter (the recency half-life) was chosen.
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from src.hotspots.ranking import HALF_LIFE_DAYS, capture, rank_clusters, register_points  # noqa: E402

KS = (10, 20, 50)


def evaluate(con, fit: tuple[str, str], later: tuple[str, str], half_lives=(HALF_LIFE_DAYS,)) -> dict:
    pts = register_points(con, *fit)
    fut = register_points(con, *later)
    out = {"fit_period": fit, "later_period": later, "fit_cases": len(pts), "later_cases": len(fut)}
    base = rank_clusters(pts, fit[1], by="count")
    out["clusters"] = len(base)
    out["by_count"] = {f"top_{k}": capture(base, fut, k)["capture_pct"] for k in KS}
    out["all_clusters"] = capture(base, fut, len(base))["capture_pct"]
    for h in half_lives:
        cl = rank_clusters(pts, fit[1], half_life=h)
        out[f"priority_half_life_{h}"] = {f"top_{k}": capture(cl, fut, k)["capture_pct"] for k in KS}
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--db", required=True); ap.add_argument("mode", choices=["tune", "test"])
    a = ap.parse_args(argv)
    con = sqlite3.connect(a.db)
    if a.mode == "tune":
        r = evaluate(con, ("2025-01-01", "2025-06-30"), ("2025-07-01", "2025-12-31"), half_lives=(90, 180, 365))
    else:
        r = evaluate(con, ("2025-01-01", "2025-12-31"), ("2026-01-01", "2026-12-31"))
    print(json.dumps(r, indent=1))
    return r


if __name__ == "__main__":
    main()
