"""Small BM25 (Okapi) over clause-level statute passages. No external dependency; deterministic."""
from __future__ import annotations

import math
import re
from collections import Counter

TOKEN_RE = re.compile(r"[a-z0-9]+")
STOP = {"the", "of", "or", "and", "any", "to", "in", "a", "be", "by", "for", "such", "shall", "with", "which", "under", "this",
        "that", "is", "as", "may", "on", "an", "not", "his", "at", "it", "has", "have", "been", "than", "but", "who", "whoever", "s"}


def tokenize(text: str) -> list[str]:
    return [t for t in TOKEN_RE.findall(text.lower()) if t not in STOP]


class BM25:
    def __init__(self, docs: list[tuple[str, int, str]], k1: float = 1.5, b: float = 0.75):
        self.ids = [(eid, i) for eid, i, _ in docs]
        self.texts = [t for _, _, t in docs]
        self.toks = [tokenize(t) for t in self.texts]
        self.k1, self.b = k1, b
        self.N = len(self.toks)
        self.avgdl = (sum(len(t) for t in self.toks) / self.N) if self.N else 1.0
        self.df: Counter = Counter()
        for t in self.toks:
            self.df.update(set(t))
        self.tf = [Counter(t) for t in self.toks]

    def idf(self, term: str) -> float:
        n = self.df.get(term, 0)
        return math.log(1 + (self.N - n + 0.5) / (n + 0.5))

    def score(self, q: list[str], i: int) -> float:
        tf, dl = self.tf[i], len(self.toks[i])
        s = 0.0
        for term in q:
            f = tf.get(term, 0)
            if not f:
                continue
            s += self.idf(term) * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * dl / self.avgdl))
        return s

    def search(self, query: str, k: int = 5, restrict: set[str] | None = None) -> list[dict]:
        q = tokenize(query)
        hits = []
        for i, (eid, pi) in enumerate(self.ids):
            if restrict is not None and eid not in restrict:
                continue
            s = self.score(q, i)
            if s > 0:
                hits.append({"index_id": eid, "passage_no": pi, "score": round(s, 3), "passage": self.texts[i]})
        hits.sort(key=lambda h: (-h["score"], h["index_id"], h["passage_no"]))
        return hits[:k]

    def best_passage(self, query: str, index_id: str) -> dict | None:
        hits = self.search(query, k=1, restrict={index_id})
        return hits[0] if hits else None
