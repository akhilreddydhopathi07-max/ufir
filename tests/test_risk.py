"""P8 risk tests: no feature uses information from after the cutoff; excluded attributes are absent from the feature set."""
from __future__ import annotations

import json
import shutil
import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.extract.store import DB_PATH  # noqa: E402
from src.risk.features import EXCLUDED_ATTRIBUTES, FEATURE_NAMES, compute_features  # noqa: E402
from src.risk.model import FEATURE_SETS  # noqa: E402
from src.risk.snapshot import document_dates, make_snapshot  # noqa: E402

CUTOFF = "2023-01-01"
pytestmark = pytest.mark.skipif(not DB_PATH.exists(), reason="needs data/ufir.db (run src.extract.run and src.resolve.run first)")


def _key(rows):
    return sorted((tuple(r.mention_fact_ids), tuple(sorted(r.values.items()))) for r in rows)


@pytest.fixture(scope="module")
def snap_features():
    snap = make_snapshot(CUTOFF)
    feats = compute_features(snap)
    return snap, feats


# ------------------------------------------------------------------------------------------------ leakage
def test_every_fact_behind_a_feature_predates_the_cutoff(snap_features):
    snap, feats = snap_features
    full = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    ddates = document_dates(full)
    doc_of = dict(full.execute("SELECT fact_id, doc_id FROM facts"))
    fir = dict(full.execute("SELECT case_id, fir_date FROM cases"))
    assert feats
    for pf in feats:
        assert all(fir[c] < CUTOFF for c in pf.prior_cases)
        for fid in pf.fact_ids + pf.mention_fact_ids:
            assert ddates[doc_of[fid]] < CUTOFF, (pf.snapshot_person_id, fid)
        assert pf.values["days_since_last_case"] > 0


def test_features_identical_when_all_post_cutoff_data_is_deleted(snap_features, tmp_path):
    """The strongest form: delete every case, document and fact dated on/after the cutoff from a copy of the store,
    rebuild the snapshot there — the features must not change by a single value."""
    _, feats_full = snap_features
    db = tmp_path / "ufir_cut.db"
    shutil.copy(DB_PATH, db)
    con = sqlite3.connect(db)
    late_docs = [d for d, iso in document_dates(con).items() if iso >= CUTOFF]
    con.executemany("DELETE FROM evidence_spans WHERE fact_id IN (SELECT fact_id FROM facts WHERE doc_id=?)", [(d,) for d in late_docs])
    con.executemany("DELETE FROM facts WHERE doc_id=?", [(d,) for d in late_docs])
    con.executemany("DELETE FROM documents WHERE doc_id=?", [(d,) for d in late_docs])
    con.execute("DELETE FROM cases WHERE fir_date >= ?", (CUTOFF,))
    con.commit(); con.close()
    feats_cut = compute_features(make_snapshot(CUTOFF, db_path=db))
    assert _key(feats_cut) == _key(feats_full)


def test_future_document_on_an_old_case_does_not_leak(snap_features, tmp_path):
    """A charge sheet written after the cutoff for a case opened before it (here: a forged vehicle + seizure fact dated
    after the cutoff) must not change any feature at the cutoff."""
    _, feats_full = snap_features
    db = tmp_path / "ufir_future.db"
    shutil.copy(DB_PATH, db)
    con = sqlite3.connect(db)
    case_id = feats_full[0].prior_cases[0]
    doc_id = f"{case_id}/99_chargesheet.txt"
    con.execute("INSERT INTO documents VALUES (?,?,?,?,?,?,?,?)", (doc_id, case_id, "99_chargesheet.txt", "chargesheet", "en", "typed", 10, "x" * 10))
    rows = [(f"{case_id}:F901", case_id, doc_id, "date", json.dumps({"raw": "2026-01-01", "event_type": "chargesheet"}), json.dumps({"iso": "2026-01-01"}), 0.95, "auto_accepted", "test", 1),
            (f"{case_id}:F902", case_id, doc_id, "vehicle", json.dumps({"as_written": "AP99ZZ9999"}), json.dumps({"canonical": "AP99ZZ9999"}), 0.95, "auto_accepted", "test", 1),
            (f"{case_id}:F903", case_id, doc_id, "seizure", json.dumps({"item": "dry ganja", "quantity": 50.0, "unit": "kg"}), json.dumps({"quantity": 50.0, "unit": "kg"}), 0.95, "auto_accepted", "test", 1)]
    con.executemany("INSERT INTO facts VALUES (?,?,?,?,?,?,?,?,?,?)", rows)
    con.executemany("INSERT INTO evidence_spans VALUES (?,?,?,?,?)", [(r[0], doc_id, 0, 1, "x") for r in rows])
    con.commit(); con.close()
    assert _key(compute_features(make_snapshot(CUTOFF, db_path=db))) == _key(feats_full)


# ------------------------------------------------------------------------------------------------ excluded attributes
def test_excluded_attributes_absent_from_feature_names():
    for f in FEATURE_NAMES:
        assert not any(tok in f for tok in EXCLUDED_ATTRIBUTES), f
    for fs in FEATURE_SETS.values():
        assert set(fs) <= set(FEATURE_NAMES)


def test_features_do_not_read_person_attributes(snap_features):
    """Scramble village, relation (father's/husband's) name, age and the name itself on every person fact AFTER identity
    resolution has run: the features must be unchanged — the scorer never reads them (identity resolution in P6 may use
    them to decide who is who; that is identification, not scoring)."""
    _, feats = snap_features
    snap = make_snapshot(CUTOFF)          # a fresh copy — the shared fixture is not mutated
    con = snap.con
    rows = con.execute("SELECT fact_id, value_json FROM facts WHERE field='person'").fetchall()
    for fid, vj in rows:
        v = json.loads(vj)
        v.update({"village": "ZZZ", "relation_name": "QQQ", "relation_type": "s/o", "age": 99, "name_as_written": "Anon Ymous"})
        con.execute("UPDATE facts SET value_json=? WHERE fact_id=?", (json.dumps(v), fid))
    con.commit()
    assert _key(compute_features(snap)) == _key(feats)
