"""P17a: the store is selected once per process, so the cached indexes are not cleared on every dashboard run."""
import sqlite3

import src.service as S


def test_select_store_configures_once_per_store(tmp_path, monkeypatch):
    a, b = tmp_path / "a.db", tmp_path / "b.db"
    for p in (a, b):
        sqlite3.connect(p).close()
    before = S._DB["path"]
    calls = []
    real = S.configure
    monkeypatch.setattr(S, "configure", lambda p: (calls.append(str(p)), real(p))[1])
    try:
        monkeypatch.setenv("UFIR_STORE", str(a))
        first = S.select_store()
        for _ in range(3):                                   # what the dashboard does on every click
            assert S.select_store() == first
        assert calls == [str(a)]                             # configured once: the caches were not cleared again
        monkeypatch.setenv("UFIR_STORE", str(b))             # another store: configured again
        S.select_store()
        assert calls == [str(a), str(b)]
        real(a)                                              # something else re-pointed the service (tests do this) ...
        S.select_store()                                     # ... so the next selection puts it back
        assert calls == [str(a), str(b), str(b)] and str(S._DB["path"]) == str(b)
    finally:
        monkeypatch.delenv("UFIR_STORE", raising=False)
        S._SELECTED.clear()
        real(before)
