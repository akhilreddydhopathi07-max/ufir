"""Run extraction over data/raw_documents and populate data/ufir.db.

    python3 -m src.extract.run              # all cases, provider from .env (default: rules)
    python3 -m src.extract.run --years 2021 2022 2023
    python3 -m src.extract.run --threshold 0.85

Reads nothing but the raw documents. Prints a short summary of facts by field and status.
"""
from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.extract.rules import RuleExtractor  # noqa: E402
from src.extract.store import DB_PATH, connect, save_case  # noqa: E402
from src.ingest.loader import RAW_DIR, iter_cases  # noqa: E402
from src.llm import get_provider  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--years", nargs="*", type=int, default=None)
    ap.add_argument("--threshold", type=float, default=0.8)
    ap.add_argument("--db", default=str(DB_PATH))
    args = ap.parse_args(argv)
    provider = get_provider()
    if provider.name != "rules":
        print(f"[info] provider {provider.name} is configured; this prototype's extractor still runs the rules path "
              f"(LLM extraction is the P5-LLM upgrade — same schema, same evaluator).")
    ex = RuleExtractor(threshold=args.threshold)
    con = connect(Path(args.db))
    by_field, by_status, n_cases, n_docs = Counter(), Counter(), 0, 0
    years = set(args.years) if args.years else None
    ex.fit_corpus(d for _, docs in iter_cases(RAW_DIR, years) for d in docs)      # unsupervised spelling statistics
    for case_id, docs in iter_cases(RAW_DIR, years):
        ce = ex.extract_case(case_id, docs)
        save_case(con, ce, docs, provider="rules")
        n_cases += 1
        n_docs += len(docs)
        for f in ce.facts:
            by_field[f.field] += 1
            by_status[f.status] += 1
    con.commit()
    total = sum(by_status.values())
    print(f"cases={n_cases} documents={n_docs} facts={total} db={args.db}")
    print("by field:", dict(sorted(by_field.items())))
    print("by status:", dict(by_status), f"→ needs_review {100 * by_status['needs_review'] / total:.1f} %" if total else "")
    return 0


if __name__ == "__main__":
    sys.exit(main())
