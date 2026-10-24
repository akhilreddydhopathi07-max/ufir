"""Write reports/sample_summaries.md for the given case ids.   python3 -m src.summarise.run GNV_2021_004 MTM_2021_002"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.extract.store import connect  # noqa: E402
from src.summarise.summarise import render_markdown  # noqa: E402


def main(argv=None):
    ids = (argv or sys.argv[1:]) or ["GNV_2021_004", "MTM_2021_002"]
    con = connect()
    out = ["# Sample case summaries and timelines (rules provider, built from stored facts only)", ""]
    for cid in ids:
        out.append(render_markdown(cid, con))
    rep = ROOT / "reports"
    rep.mkdir(exist_ok=True)
    (rep / "sample_summaries.md").write_text("\n".join(out), encoding="utf-8")
    print("\n".join(out))


if __name__ == "__main__":
    main()
