"""P24: the presentation store module (src/register/demo2.py) on invented rows: the derived outputs' log joined to the audit trail,
the section-level practice line, the store name, the name scan and the refusals. No test data is read here."""
import shutil
import sqlite3

import pytest

from test_p18 import reg  # noqa: F401  (invented register)


def test_demo2_join_meta_scan_and_practice_line(reg, tmp_path, monkeypatch):  # noqa: F811
    from src.audit.log import verify_chain
    from src.insights import build as IB
    from src.register import demo2 as D2
    S = reg["S"]
    db = tmp_path / "ufir_demo2_build.db"
    shutil.copy(reg["db"], db)
    cid = reg["ids"][1]
    old = S.get_legal(reg["si"], cid)["charged"]
    assert "level" not in old                                                    # the earlier stores keep the line as it was
    IB.build(db)
    con = sqlite3.connect(db)
    h0 = con.execute("SELECT max(seq) FROM audit_log").fetchone()[0]
    n_log = sqlite3.connect(D2.insights_of(db)).execute("SELECT count(*) FROM build_log").fetchone()[0]
    con.close()
    j = D2.join_build_log(db, D2.insights_of(db))
    assert j["joined"] == n_log > 5 and j["first_seq"] == h0 + 1 and j["last_seq"] == h0 + n_log and j["chain_ok"]
    con = sqlite3.connect(db)
    rows = con.execute("SELECT actor_type, event_type, object_id, after_json FROM audit_log WHERE object_type = 'derived_output' ORDER BY seq").fetchall()
    assert len(rows) == n_log and {r[0] for r in rows} == {"system"} and "pending" in {r[2] for r in rows} and not any("Test Accused" in r[3] for r in rows)   # counts only
    assert verify_chain(con)["ok"]
    con.close()
    with pytest.raises(SystemExit):
        D2.join_build_log(db, D2.insights_of(db))                                # joined once only
    D2.set_meta(db)
    h = D2.head2(db)
    assert h["derived_rows"] == n_log and h["chain_ok"] and h["head_seq"] == h0 + n_log
    s = D2.scan(db)
    assert s["cases"] == 11 and all(v == 0 for c in s["lines_still_matching"].values() for v in c.values())
    for name in ("ufir_demo.db", "ufir_demo_frozen.db", "ufir.db"):
        with pytest.raises(SystemExit):
            D2.set_meta(tmp_path / name)                                         # never an earlier demo store, never the synthetic store
    monkeypatch.setenv("UFIR_STORE", "demo2")
    monkeypatch.setattr(S, "DEMO2_DB", db)
    S._SELECTED.clear()
    assert str(S.select_store()["path"]) == str(db) and S.store_info()["practice_level"] == "section"
    ch = S.get_legal(S.make_user("SI", "ELR"), cid)["charged"]
    assert ch["level"] == "section" and ch["charged"] == old["charged"]          # what the officer charged is shown as written ...
    assert ch["practice_2025"] and abs(sum(p["share_2025"] for p in ch["practice_2025"]) - 1) < 1e-9 or len(ch["practice_2025"]) == 3   # ... the 2025 line is section-level shares
    assert all("(" not in p["pattern"] for p in ch["practice_2025"])              # no clause or penalty sub-clause in a section-level pattern
    S._SELECTED.clear()
    S.configure(reg["db"])
    assert S.store_info()["practice_level"] == "pattern"
