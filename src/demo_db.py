"""Prebuilt demo store for the hosted dashboard (P9b).

A fresh clone (or Streamlit Community Cloud) has no data/ufir.db — that file is built by the pipeline and is git-ignored.
The repository therefore ships demo/ufir_demo.db.gz: a compressed copy of the store built by the pipeline (synthetic data
only), slimmed of build-time tables the app never reads. At run time the app works on an uncompressed copy in the temp
folder, so officer decisions still work in the hosted demo; that copy is replaced by a fresh one every RESET_HOURS hours
and whenever the app restarts.

    python3 -m src.demo_db build     # data/ufir.db → demo/ufir_demo.db.gz (run after the pipeline, before committing)
    python3 -m src.demo_db check     # decompress to the temp folder and verify the audit chain
"""
from __future__ import annotations

import gzip
import os
import shutil
import sqlite3
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEMO_GZ = ROOT / "demo" / "ufir_demo.db.gz"
RESET_HOURS = 24
# tables written while building the store and never read by the service layer, API or dashboard
BUILD_ONLY_TABLES = ("mentions", "stock_witness_flags")     # P9c: identity_review_queue is now read by the drafts


def runtime_path() -> Path:
    base = Path(os.environ.get("UFIR_DEMO_DIR") or tempfile.gettempdir()) / "ufir_demo"
    return base / "ufir_demo_runtime.db"


def ensure_runtime_copy(force: bool = False) -> dict:
    """Return the working copy of the demo store, (re)creating it from demo/ufir_demo.db.gz when it is missing, older than
    RESET_HOURS, or `force` is set. The swap is atomic, so a session reading the old copy is not disturbed."""
    dst = runtime_path()
    stamp = dst.with_name(dst.name + ".created")
    now = time.time()
    created = None
    if dst.exists() and stamp.exists():
        try:
            created = float(stamp.read_text().strip())
        except ValueError:
            created = None
    if force or created is None or now - created > RESET_HOURS * 3600:
        if not DEMO_GZ.exists():
            raise FileNotFoundError(f"{DEMO_GZ} is missing — run `python3 -m src.demo_db build` after the pipeline")
        dst.parent.mkdir(parents=True, exist_ok=True)
        tmp = dst.with_name(f"{dst.name}.{os.getpid()}.tmp")
        with gzip.open(DEMO_GZ, "rb") as src, open(tmp, "wb") as out:
            shutil.copyfileobj(src, out)
        os.replace(tmp, dst)
        stamp.write_text(str(now))
        created = now
    return {"path": dst, "created": created, "resets_at": created + RESET_HOURS * 3600}


def build(src_db: Path | None = None) -> Path:
    from .audit.log import verify_chain
    from .extract.store import DB_PATH
    src_db = Path(src_db or DB_PATH)
    if not src_db.exists():
        raise SystemExit(f"{src_db} not found — run the pipeline first (see README)")
    DEMO_GZ.parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp()) / "ufir_demo.db"
    shutil.copy(src_db, tmp)
    con = sqlite3.connect(tmp)
    for t in BUILD_ONLY_TABLES:
        con.execute(f"DROP TABLE IF EXISTS {t}")
    if con.execute("SELECT 1 FROM sqlite_master WHERE name='officer_decisions'").fetchone():
        con.execute("DELETE FROM officer_decisions")          # the demo starts with no officer decisions
    con.commit()
    ok = verify_chain(con)
    if not ok["ok"]:
        raise SystemExit(f"audit chain broken in {src_db}: {ok}")
    con.execute("VACUUM")
    con.close()
    with open(tmp, "rb") as f, gzip.GzipFile(DEMO_GZ, "wb", compresslevel=9, mtime=0) as g:
        shutil.copyfileobj(f, g)
    print(f"wrote {DEMO_GZ.relative_to(ROOT)} ({DEMO_GZ.stat().st_size / 1e6:.1f} MB compressed, {tmp.stat().st_size / 1e6:.1f} MB uncompressed); "
          f"audit chain ok, {ok['rows_checked']} rows")
    shutil.rmtree(tmp.parent, ignore_errors=True)
    return DEMO_GZ


def check() -> None:
    from .audit.log import verify_chain
    info = ensure_runtime_copy(force=True)
    con = sqlite3.connect(info["path"])
    n = {t: con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in ("cases", "facts", "audit_log", "identity_review_cards", "risk_scores")}
    print(info["path"], n, verify_chain(con))


if __name__ == "__main__":
    {"build": build, "check": check}[(sys.argv[1:] or ["build"])[0]]()
