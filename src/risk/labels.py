"""Labels: did the person appear as ACCUSED in a new case within 12 months after the cutoff?

Computed from our pipeline's resolved records — the deployed P6 resolution in data/ufir.db (mention_links + case FIR
dates) — exactly as a deployed system would learn the outcome later: a snapshot person is mapped to the deployed resolved
person by the majority of its mention fact ids, and the label is 1 when that person is accused in a case whose FIR date
falls in [cutoff, cutoff + 12 months).
"""
from __future__ import annotations

import datetime as dt
import sqlite3
from collections import Counter, defaultdict
from pathlib import Path

from ..extract.store import DB_PATH


def add_months(d: dt.date, months: int) -> dt.date:
    y, m = divmod(d.month - 1 + months, 12)
    return dt.date(d.year + y, m + 1, min(d.day, 28))


class LabelSource:
    def __init__(self, db_path: Path = DB_PATH):
        con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
        self.person_of_fact = dict(con.execute("SELECT fact_id, person_id FROM mention_links"))
        self.fir = dict(con.execute("SELECT case_id, fir_date FROM cases"))
        self.accused_cases = defaultdict(set)
        for pid, cid in con.execute("SELECT person_id, case_id FROM mention_links WHERE role='accused'"):
            self.accused_cases[pid].add(cid)
        self.data_end = max(self.fir.values())
        con.close()

    def global_person(self, mention_fact_ids: list[str]) -> str | None:
        c = Counter(self.person_of_fact[f] for f in mention_fact_ids if f in self.person_of_fact)
        return c.most_common(1)[0][0] if c else None

    def window_complete(self, cutoff: str, months: int = 12) -> bool:
        return add_months(dt.date.fromisoformat(cutoff), months).isoformat() <= self.data_end

    def label(self, global_pid: str | None, cutoff: str, months: int = 12) -> tuple[int, str | None]:
        if global_pid is None:
            return 0, None
        start = dt.date.fromisoformat(cutoff)
        end = add_months(start, months).isoformat()
        nxt = sorted((self.fir[c], c) for c in self.accused_cases.get(global_pid, ()) if cutoff <= self.fir[c] < end)
        return (1, nxt[0][1]) if nxt else (0, None)
