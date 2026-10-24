"""Entity resolution over extracted person mentions (data/ufir.db only — never ground truth).

Pipeline: load mentions → blocking (phonetic key of every full name token, concatenation key, shared phone, shared
vehicle) → pairwise features → weighted score → three bands (auto-merge / officer review / reject) → cannot-link
constraints → role-aware gate → constrained transitive closure → resolved persons + identity review queue.

Weights and thresholds were tuned ONLY on mentions from 2021–2023 cases (see tune.py); the values below are the
tuned ones and are frozen.
"""
from __future__ import annotations

import json
import re
import sqlite3
from collections import defaultdict
from dataclasses import dataclass, field

from rapidfuzz.distance import JaroWinkler

from ..extract.store import DB_PATH, connect
from ..ingest.jurisdiction import lookup_case
from .normalise import NameParts, gender_from_relation, normalise_name, phonetic_key

ROLE_ACCUSED = {"accused", "disclosed_associate"}
ROLE_NON_ACCUSED = {"witness", "mediator", "complainant", "officer"}

# ------------------------------------------------------------------ tuned parameters (dev set 2021–2023 only)
WEIGHTS = {
    "name": 1.0,            # 0..1 name similarity
    "relation": 0.35,       # relation (s/o, w/o) name agreement
    "village": 0.25,        # same village
    "age": 0.20,            # ages consistent after adjusting for years between cases
    "phone": 0.45,          # shared mobile number
    "vehicle": 0.35,        # shared vehicle
    "district": 0.08,       # same district
    "alias": 0.40,          # alias agreement
    "village_conflict": -0.20,
    "weak_name": -0.25,     # single short token with no supporting attribute
}
T_AUTO = 0.95
T_REVIEW = 0.90          # P6b: raised from 0.80 on DEV evidence — precision of dev pairs scored 0.80–0.90 was 0.22, 0.90–0.95 was 0.81
NAME_MIN_AUTO = 0.72    # context (village, vehicle, phone, age) can confirm a name match, never replace it


@dataclass
class Mention:
    fact_id: str
    case_id: str
    doc_id: str
    name: str
    role: str
    parts: NameParts
    alias: str | None = None
    relation_name: str | None = None
    relation_type: str | None = None
    relation_parts: NameParts | None = None
    gender: str | None = None
    age: int | None = None
    village: str | None = None
    station: str | None = None
    district: str | None = None
    year: int | None = None
    phones: set = field(default_factory=set)
    vehicles: set = field(default_factory=set)
    confidence: float = 0.0
    span: tuple = (0, 0)
    accused_index: int | None = None


# ------------------------------------------------------------------ loading
def load_mentions(con: sqlite3.Connection) -> list[Mention]:
    cases = {r[0]: r[1] for r in con.execute("SELECT case_id, fir_date FROM cases")}
    phones, vehicles = defaultdict(set), defaultdict(set)
    for cid, nj in con.execute("SELECT case_id, normalized_json FROM facts WHERE field='phone' AND status='auto_accepted'"):
        c = json.loads(nj).get("canonical")
        if c:
            phones[cid].add(c)
    for cid, nj in con.execute("SELECT case_id, normalized_json FROM facts WHERE field='vehicle'"):
        c = json.loads(nj).get("canonical")
        if c:
            vehicles[cid].add(c)
    out = []
    rows = con.execute("""SELECT f.fact_id, f.case_id, f.doc_id, f.value_json, f.confidence, e.start, e.end
                          FROM facts f JOIN evidence_spans e ON e.fact_id = f.fact_id WHERE f.field='person'""").fetchall()
    for fact_id, case_id, doc_id, vj, conf, s, e in rows:
        v = json.loads(vj)
        role = v.get("role", "unknown")
        if role not in ROLE_ACCUSED | ROLE_NON_ACCUSED:
            continue
        parts = normalise_name(v["name_as_written"])
        if not parts.tokens and not parts.initials:
            continue
        j = lookup_case(case_id)
        fir = cases.get(case_id)
        rel = v.get("relation_name")
        m = Mention(fact_id=fact_id, case_id=case_id, doc_id=doc_id, name=v["name_as_written"], role=role, parts=parts,
                    alias=(v.get("alias") or parts.alias), relation_name=rel, relation_type=v.get("relation_type"),
                    relation_parts=normalise_name(rel) if rel else None, gender=gender_from_relation(v.get("relation_type")),
                    age=v.get("age"), village=(v.get("village") or "").lower().strip() or None,
                    station=j["station_code"] if j else case_id.split("_")[0], district=j["district"] if j else None,
                    year=int(fir[:4]) if fir else int(re.search(r"_(\d{4})_", case_id).group(1)),
                    phones=set(phones[case_id]) if role == "accused" else set(),
                    vehicles=set(vehicles[case_id]) if role in ROLE_ACCUSED else set(),
                    confidence=conf, span=(s, e), accused_index=v.get("accused_index"))
        if m.alias:
            m.alias = re.sub(r"[^a-z]", "", normalise_name(m.alias).latin.replace(" ", "")) or None
        out.append(m)
    return out


# ------------------------------------------------------------------ features
def _token_similarity(a: NameParts, b: NameParts) -> float:
    """Order-free similarity of two names on phonetic keys, with initials handled."""
    ka, kb = a.keys, b.keys
    if not ka or not kb:
        # one side is initials only (e.g. "K. R.") — can't say much
        return 0.0
    # best-match coverage (Dice-like) on token keys; a token with no good match still counts 0.9 when the other
    # side carries a compatible initial ("K. Ramu" vs "Kotha Ramu")
    def best(xs, ys, ys_initials, xs_tokens):
        tot = 0.0
        for x, xt in zip(xs, xs_tokens):
            m = max(JaroWinkler.similarity(x, y) for y in ys)
            if m < 0.85 and xt and xt[0] in ys_initials:
                m = max(m, 0.9)
            tot += m
        return tot
    cov = (best(ka, kb, set(b.initials), a.tokens) + best(kb, ka, set(a.initials), b.tokens)) / (len(ka) + len(kb))
    # concatenation key only when the token counts differ ("peddi raju" vs "peddiraju"); with equal counts it would
    # reward a shared surname prefix ("kotha narayana" vs "kotha yesaiah")
    joined = JaroWinkler.similarity(a.joined_key, b.joined_key) if len(ka) != len(kb) else 0.0
    sim = max(cov, joined) if joined >= 0.9 else cov          # the concatenation route must be a near-exact match
    # an initial that matches nothing on the other side is evidence against
    for ini, other in ((a.initials, b), (b.initials, a)):
        for i in ini:
            firsts = {t[0] for t in other.tokens} | set(other.initials)
            if i not in firsts:
                sim -= 0.25
    return max(0.0, min(1.0, sim))


def features(a: Mention, b: Mention) -> dict:
    f = {}
    f["name"] = _token_similarity(a.parts, b.parts)
    # relation name (s/o, w/o)
    if a.relation_parts and b.relation_parts and a.relation_parts.keys and b.relation_parts.keys:
        f["relation"] = _token_similarity(a.relation_parts, b.relation_parts)
    else:
        f["relation"] = None
    f["gender_conflict"] = bool(a.gender and b.gender and a.gender != b.gender)
    if a.age and b.age and a.year and b.year:
        birth_gap = abs((a.year - a.age) - (b.year - b.age))
        f["age"] = 1.0 if birth_gap <= 3 else (0.0 if birth_gap <= 6 else -1.0)
    else:
        f["age"] = None
    if a.village and b.village:
        f["village"] = 1.0 if a.village == b.village else (1.0 if JaroWinkler.similarity(a.village, b.village) >= 0.92 else 0.0)
    else:
        f["village"] = None
    # shared phone / vehicle is evidence only ACROSS cases (within one case every accused shares the case's vehicle)
    f["phone"] = bool(a.phones & b.phones) and a.case_id != b.case_id
    f["vehicle"] = bool(a.vehicles & b.vehicles) and a.case_id != b.case_id
    f["district"] = bool(a.district and b.district and a.district == b.district)
    if a.alias and b.alias:
        f["alias"] = 1.0 if phonetic_key(a.alias) == phonetic_key(b.alias) else 0.0
    elif a.alias or b.alias:
        # alias on one side may be the given name on the other ("Ramu @ Pandu" vs "Pandu")
        al = phonetic_key(a.alias or b.alias)
        other = b if a.alias else a
        f["alias"] = 1.0 if al in other.parts.keys else None
    else:
        f["alias"] = None
    weak = (len(a.parts.tokens) == 1 and not a.parts.initials and not a.relation_name and not a.village and not a.age) or \
           (len(b.parts.tokens) == 1 and not b.parts.initials and not b.relation_name and not b.village and not b.age)
    f["weak_name"] = weak
    return f


def cannot_link(a: Mention, b: Mention, f: dict | None = None) -> str | None:
    """Return the reason this pair can never be the same person, or None."""
    f = f or features(a, b)
    if f["gender_conflict"]:
        return "gender_conflict"
    if f["age"] == -1.0:
        return "impossible_age"
    if f["relation"] is not None and f["relation"] < 0.6:
        return "conflicting_relation_name"
    if a.case_id == b.case_id and {a.role, b.role} == {"accused", "disclosed_associate"}:
        return "accused_named_this_person_as_someone_else"       # the accused disclosed a supplier/employer: not himself
    if a.doc_id == b.doc_id and a.role == b.role and a.role in ("accused", "witness") and a.span != b.span:
        if a.accused_index and b.accused_index and a.accused_index != b.accused_index:
            return "different_accused_in_same_document"
        if not a.accused_index and not b.accused_index:
            return "two_persons_listed_in_same_document"
    return None


def score(f: dict) -> float:
    s = WEIGHTS["name"] * f["name"]
    if f["relation"] is not None:
        s += WEIGHTS["relation"] * (f["relation"] if f["relation"] >= 0.85 else 0.0)
    if f["village"] is not None:
        s += WEIGHTS["village"] * f["village"] + (WEIGHTS["village_conflict"] if f["village"] == 0.0 else 0.0)
    if f["age"] is not None and f["age"] >= 0:
        s += WEIGHTS["age"] * f["age"]
    if f["phone"]:
        s += WEIGHTS["phone"]
    if f["vehicle"]:
        s += WEIGHTS["vehicle"]
    if f["district"]:
        s += WEIGHTS["district"]
    if f["alias"] is not None:
        s += WEIGHTS["alias"] * f["alias"]
    if f["weak_name"]:
        s += WEIGHTS["weak_name"]
    return round(s, 4)


def role_gated(a: Mention, b: Mention) -> bool:
    """A mediator / panch witness / complainant / officer mention is never auto-merged with an accused."""
    return (a.role in ROLE_NON_ACCUSED) != (b.role in ROLE_NON_ACCUSED)


# ------------------------------------------------------------------ blocking
def candidate_pairs(mentions: list[Mention], max_block: int = 600) -> set[tuple[int, int]]:
    blocks = defaultdict(list)
    for i, m in enumerate(mentions):
        for k in m.parts.keys:
            if len(k) >= 3:
                blocks[("k", k)].append(i)
        if m.parts.joined_key:
            blocks[("j", m.parts.joined_key)].append(i)
        for p in m.phones:
            blocks[("p", p)].append(i)
        for v in m.vehicles:
            blocks[("v", v)].append(i)
    pairs = set()
    for key, ids in blocks.items():
        if len(ids) > max_block:
            continue
        for x in range(len(ids)):
            for y in range(x + 1, len(ids)):
                a, b = ids[x], ids[y]
                if a != b:
                    pairs.add((min(a, b), max(a, b)))
    return pairs


# ------------------------------------------------------------------ clustering
class UnionFind:
    def __init__(self, n):
        self.parent = list(range(n))
        self.members = {i: [i] for i in range(n)}

    def find(self, x):
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return ra
        if len(self.members[ra]) < len(self.members[rb]):
            ra, rb = rb, ra
        self.parent[rb] = ra
        self.members[ra].extend(self.members.pop(rb))
        return ra


@dataclass
class Resolution:
    mentions: list[Mention]
    clusters: dict[int, list[int]]            # root -> member indexes
    mention_cluster: dict[int, int]
    auto_pairs: list[tuple]                   # (i, j, score, features)
    review_queue: list[dict]
    rejected_by_constraint: int
    stats: dict


def resolve(mentions: list[Mention], t_auto: float = T_AUTO, t_review: float = T_REVIEW) -> Resolution:
    pairs = candidate_pairs(mentions)
    scored = []
    cl_pairs = set()
    n_role_gated = 0
    for i, j in pairs:
        a, b = mentions[i], mentions[j]
        f = features(a, b)
        reason = cannot_link(a, b, f)
        if reason:
            cl_pairs.add((i, j))
            continue
        s = score(f)
        if s < t_review:
            continue
        gated = role_gated(a, b)
        if gated:
            n_role_gated += 1
        elif f["name"] < NAME_MIN_AUTO:
            gated = "name_below_minimum"
        scored.append((s, i, j, f, gated))
    scored.sort(key=lambda x: -x[0])
    uf = UnionFind(len(mentions))
    blocked = 0
    auto_pairs = []
    deferred = []
    for s, i, j, f, gated in scored:
        if gated or s < t_auto:
            deferred.append((s, i, j, f, gated))
            continue
        ra, rb = uf.find(i), uf.find(j)
        if ra == rb:
            auto_pairs.append((i, j, s, f))
            continue
        # constrained closure: no member pair across the two clusters may be cannot-linked
        conflict = None
        for x in uf.members[ra]:
            for y in uf.members[rb]:
                key = (min(x, y), max(x, y))
                if key in cl_pairs or cannot_link(mentions[x], mentions[y]):
                    conflict = key
                    break
            if conflict:
                break
        if conflict:
            blocked += 1
            deferred.append((s, i, j, f, "constraint_conflict"))
            continue
        uf.union(ra, rb)
        auto_pairs.append((i, j, s, f))
    mention_cluster = {i: uf.find(i) for i in range(len(mentions))}
    clusters = {r: sorted(ms) for r, ms in uf.members.items()}
    # review queue at cluster level
    queue = {}
    for s, i, j, f, why in deferred:
        ci, cj = mention_cluster[i], mention_cluster[j]
        if ci == cj:
            continue
        key = (min(ci, cj), max(ci, cj))
        reason = ("role_gate: witness/officer vs accused" if why is True else
                  ("constraint_conflict_in_cluster" if why == "constraint_conflict" else
                   ("context_strong_but_name_weak" if why == "name_below_minimum" else "score_in_review_band")))
        if key not in queue or s > queue[key]["score"]:
            queue[key] = {"cluster_a": key[0], "cluster_b": key[1], "score": s, "reason": reason, "mention_a": mentions[i].fact_id,
                          "mention_b": mentions[j].fact_id, "name_a": mentions[i].name, "name_b": mentions[j].name,
                          "role_a": mentions[i].role, "role_b": mentions[j].role, "features": {k: v for k, v in f.items()}}
    review = sorted(queue.values(), key=lambda q: -q["score"])
    stats = {"mentions": len(mentions), "candidate_pairs": len(pairs), "cannot_link_pairs": len(cl_pairs), "scored_pairs": len(scored),
             "auto_merge_pairs": len(auto_pairs), "role_gated_pairs": n_role_gated, "closure_blocked": blocked,
             "clusters": len(clusters), "clusters_multi": sum(1 for ms in clusters.values() if len(ms) > 1),
             "review_queue": len(review), "t_auto": t_auto, "t_review": t_review}
    return Resolution(mentions=mentions, clusters=clusters, mention_cluster=mention_cluster, auto_pairs=auto_pairs,
                      review_queue=review, rejected_by_constraint=blocked, stats=stats)


# ------------------------------------------------------------------ canonical naming & storage
def canonical_name(ms: list[Mention]) -> tuple[str, list[str]]:
    """Most complete Latin spelling (most tokens, then most frequent); other spellings listed."""
    latin = [m for m in ms if m.parts.script == "latin"]
    pool = latin or ms
    counts = defaultdict(int)
    for m in pool:
        counts[m.name] += 1
    best = max(pool, key=lambda m: (len(m.parts.tokens), counts[m.name], len(m.name)))
    others = sorted({m.name for m in ms} - {best.name})
    return best.name, others


STORE_SCHEMA = """
CREATE TABLE IF NOT EXISTS resolved_persons (
  person_id TEXT PRIMARY KEY, canonical_name TEXT, other_spellings_json TEXT, n_mentions INTEGER, n_cases INTEGER,
  n_cases_as_accused INTEGER, roles_json TEXT, stations_json TEXT, districts_json TEXT, phones_json TEXT, vehicles_json TEXT,
  villages_json TEXT, relation_names_json TEXT, ages_json TEXT);
CREATE TABLE IF NOT EXISTS mention_links (
  fact_id TEXT PRIMARY KEY, person_id TEXT, case_id TEXT, role TEXT, name_as_written TEXT, method TEXT);
CREATE TABLE IF NOT EXISTS identity_review_queue (
  queue_id INTEGER PRIMARY KEY AUTOINCREMENT, person_a TEXT, person_b TEXT, score REAL, reason TEXT, mention_a TEXT, mention_b TEXT,
  name_a TEXT, name_b TEXT, role_a TEXT, role_b TEXT, features_json TEXT, status TEXT DEFAULT 'open');
CREATE INDEX IF NOT EXISTS idx_links_person ON mention_links(person_id);
CREATE INDEX IF NOT EXISTS idx_links_case ON mention_links(case_id);
"""


def save_resolution(con: sqlite3.Connection, res: Resolution) -> dict[int, str]:
    con.executescript(STORE_SCHEMA)
    con.execute("DELETE FROM resolved_persons"); con.execute("DELETE FROM mention_links"); con.execute("DELETE FROM identity_review_queue")
    pid_of = {}
    rows = []
    for n, (root, members) in enumerate(sorted(res.clusters.items(), key=lambda kv: (-len(kv[1]), kv[0])), 1):
        ms = [res.mentions[i] for i in members]
        pid = f"RP{n:04d}"
        pid_of[root] = pid
        name, others = canonical_name(ms)
        cases = {m.case_id for m in ms}
        acc = {m.case_id for m in ms if m.role == "accused"}
        rows.append((pid, name, json.dumps(others, ensure_ascii=False), len(ms), len(cases), len(acc),
                     json.dumps(sorted({m.role for m in ms})), json.dumps(sorted({m.station for m in ms if m.station})),
                     json.dumps(sorted({m.district for m in ms if m.district})), json.dumps(sorted(set().union(*[m.phones for m in ms]))),
                     json.dumps(sorted(set().union(*[m.vehicles for m in ms]))), json.dumps(sorted({m.village for m in ms if m.village})),
                     json.dumps(sorted({m.relation_name for m in ms if m.relation_name}), ensure_ascii=False),
                     json.dumps(sorted({m.age for m in ms if m.age}))))
    con.executemany("INSERT INTO resolved_persons VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)
    con.executemany("INSERT INTO mention_links VALUES (?,?,?,?,?,?)",
                    [(m.fact_id, pid_of[res.mention_cluster[i]], m.case_id, m.role, m.name, "rules_resolver") for i, m in enumerate(res.mentions)])
    con.executemany("INSERT INTO identity_review_queue(person_a, person_b, score, reason, mention_a, mention_b, name_a, name_b, role_a, role_b, features_json) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                    [(pid_of[q["cluster_a"]], pid_of[q["cluster_b"]], q["score"], q["reason"], q["mention_a"], q["mention_b"], q["name_a"], q["name_b"],
                      q["role_a"], q["role_b"], json.dumps(q["features"])) for q in res.review_queue])
    con.commit()
    return pid_of


def run(db_path=DB_PATH) -> tuple[Resolution, dict[int, str]]:
    con = connect(db_path)
    mentions = load_mentions(con)
    res = resolve(mentions)
    pid_of = save_resolution(con, res)
    return res, pid_of
