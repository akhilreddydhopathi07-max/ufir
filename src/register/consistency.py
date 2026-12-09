"""Cross-station section consistency on the register (P13 item 4) - for legal-cell review, never an error list.

For each offence type the register shows how stations actually charged it. After normalisation (src/register/sections.py)
every case has one section-level charge pattern, e.g. "PA 7B r/w 8B" or "EA 34" (clauses and rules are dropped for the
comparison, so "34(a)" and "34(a) r/w 34(1)(i)" count as the same charge; the detailed pattern is kept on the case). This module stores
  charge_practice    offence type x pattern: cases and share, on 2025 cases (the reference year) and on all cases
  station_practice   offence type x station: the station's most used pattern, its share, and whether it differs from the
                     pattern most used across all stations
and replaces the per-case consistency flags of the synthetic-era engine (98% of cases flagged in P12) with one kind of flag:
"charged with a pattern used in fewer than RARE_SHARE of 2025 cases of this offence type".

Wording rule: a pattern is "what officers charged". It is not ground truth and a difference is not a mistake.
"""
from __future__ import annotations

import json
import sqlite3
from collections import Counter, defaultdict

MIN_CASES_TYPE = 30        # offence types with fewer 2025 cases are not compared
MIN_CASES_STATION = 10     # a station needs this many cases of the type to be compared
RARE_SHARE = 0.10          # per-case flag: pattern used in < 10% of 2025 cases of the type (fixed before any 2026 result)
REFERENCE_SPLIT = "dev"    # 2025
SCHEMA = """
CREATE TABLE IF NOT EXISTS charge_practice (nature TEXT, pattern TEXT, n_ref INTEGER, share_ref REAL, n_all INTEGER, rank_ref INTEGER,
  PRIMARY KEY (nature, pattern));
CREATE TABLE IF NOT EXISTS station_practice (nature TEXT, station_code TEXT, station TEXT, district TEXT, n_cases INTEGER, top_pattern TEXT,
  top_share REAL, overall_pattern TEXT, share_of_overall_pattern REAL, differs INTEGER, PRIMARY KEY (nature, station_code));
"""
FLAG_TYPE = "charged_differently_from_common_practice"


def build_consistency(con: sqlite3.Connection) -> dict:
    con.executescript(SCHEMA)
    con.execute("DELETE FROM charge_practice"); con.execute("DELETE FROM station_practice")
    rows = con.execute("SELECT case_id, split, nature, station_code, station, district, charge_base FROM register_cases").fetchall()
    ref, allc = defaultdict(Counter), defaultdict(Counter)
    for cid, split, nature, code, station, district, pat in rows:
        allc[nature][pat] += 1
        if split == REFERENCE_SPLIT:
            ref[nature][pat] += 1
    for nature in allc:
        tot = sum(ref[nature].values())
        ranked = [p for p, _ in ref[nature].most_common()]
        for pat, n_all in allc[nature].items():
            n_ref = ref[nature].get(pat, 0)
            con.execute("INSERT INTO charge_practice VALUES (?,?,?,?,?,?)",
                        (nature, pat, n_ref, round(n_ref / tot, 4) if tot else None, n_all, ranked.index(pat) + 1 if pat in ranked else None))
    compared = [n for n in allc if sum(ref[n].values()) >= MIN_CASES_TYPE]
    by_st = defaultdict(Counter)
    name = {}
    for cid, split, nature, code, station, district, pat in rows:
        by_st[(nature, code)][pat] += 1
        name[code] = (station, district)
    differs = 0
    for (nature, code), cnt in by_st.items():
        if nature not in compared:
            continue
        n = sum(cnt.values())
        overall = ref[nature].most_common(1)[0][0]
        top, top_n = cnt.most_common(1)[0]
        d = int(n >= MIN_CASES_STATION and top != overall)
        differs += d
        con.execute("INSERT INTO station_practice VALUES (?,?,?,?,?,?,?,?,?,?)",
                    (nature, code, name[code][0], name[code][1], n, top, round(top_n / n, 4), overall, round(cnt.get(overall, 0) / n, 4), d))
    # per-case flags, replacing the synthetic-era engine's flags
    from ..legal.store import LEGAL_SCHEMA
    con.executescript(LEGAL_SCHEMA)
    con.execute("DELETE FROM consistency_flags")
    flagged = 0
    for cid, split, nature, code, station, district, pat in rows:
        tot = sum(ref[nature].values())
        if nature not in compared or not tot:
            continue
        share = ref[nature].get(pat, 0) / tot
        if share < RARE_SHARE:
            common, cn = ref[nature].most_common(1)[0]
            f = {"type": FLAG_TYPE, "act": "", "section": pat, "pattern": pat, "common_pattern": common, "share_of_pattern_2025": round(share, 4),
                 "share_of_common_pattern_2025": round(cn / tot, 4), "offence_type": nature,
                 "text_en": (f"Charged as {pat}. In 2025, {100 * share:.0f}% of {nature} cases in the register were charged this way; "
                             f"{100 * cn / tot:.0f}% were charged as {common}. For legal-cell review — not an error."),
                 "text_te": (f"{pat} కింద అభియోగం. 2025లో ఈ రకం కేసుల్లో {100 * share:.0f}% ఇలా నమోదయ్యాయి; {100 * cn / tot:.0f}% {common} కింద నమోదయ్యాయి. "
                             "న్యాయ విభాగం సమీక్ష కోసం — ఇది తప్పు కాదు.")}
            con.execute("INSERT OR REPLACE INTO consistency_flags VALUES (?,?,?,?,?,?,?,?,?,?)",
                        (f"{cid}:C:{FLAG_TYPE}", cid, FLAG_TYPE, "", pat, json.dumps(f, ensure_ascii=False), "for_review", None, None, None))
            flagged += 1
    con.commit()
    return {"offence_types_compared": len(compared), "station_rows": sum(1 for k in by_st if k[0] in compared), "stations_differing": differs,
            "cases_flagged": flagged, "cases": len(rows), "params": {"min_cases_type": MIN_CASES_TYPE, "min_cases_station": MIN_CASES_STATION, "rare_share": RARE_SHARE}}


def practice_predicts(con: sqlite3.Connection, by_station: bool = False) -> dict:
    """How well 2025 practice describes 2026 charging: share of 2026 cases charged with the pattern most used in 2025 for the
    same offence type (optionally the same station). Run once, for the P13 report."""
    ref = defaultdict(Counter)
    for nature, code, pat in con.execute("SELECT nature, station_code, charge_base FROM register_cases WHERE split='dev'"):
        ref[(nature, code) if by_station else nature][pat] += 1
    n = top1 = top2 = unseen = 0
    for nature, code, pat in con.execute("SELECT nature, station_code, charge_base FROM register_cases WHERE split='test'"):
        k = (nature, code) if by_station else nature
        n += 1
        if k not in ref:
            unseen += 1
            continue
        ranked = [p for p, _ in ref[k].most_common(2)]
        top1 += pat == ranked[0]; top2 += pat in ranked
    return {"cases_2026": n, "same_as_top_2025_pattern_pct": round(100 * top1 / n, 1), "in_top_2_pct": round(100 * top2 / n, 1), "no_2025_reference": unseen,
            "by_station": by_station}
