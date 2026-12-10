"""Export the dashboard's English / Telugu strings (src/ui/i18n.py) to JSON for UI v3 (web/), and list UI v3's own new
Telugu strings for proofreading.

    python tools/export_i18n.py

Writes  web/src/strings/base.json                  every string table of src/ui/i18n.py, unchanged: {table: {key: [en, te]}}
        reports/ui/v3/new_telugu_strings.csv       the strings in web/src/strings/v3.json (new in UI v3), one row each
Strings are never retyped: base.json is generated; v3.json holds only what src/ui/i18n.py does not have."""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.ui import i18n  # noqa: E402

BASE = ROOT / "web" / "src" / "strings" / "base.json"
V3 = ROOT / "web" / "src" / "strings" / "v3.json"
SHEET = ROOT / "reports" / "ui" / "v3" / "new_telugu_strings.csv"


def tables() -> dict:
    out = {}
    for name in sorted(n for n in dir(i18n) if n.isupper()):
        v = getattr(i18n, name)
        if not isinstance(v, dict) or not v:
            continue
        first = next(iter(v.values()))
        if isinstance(first, tuple):                         # (English, Telugu)
            out[name] = {k: [p[0], p[1]] for k, p in v.items()}
        elif isinstance(first, str):                         # English key -> Telugu
            out[name] = {k: [k, te] for k, te in v.items()}
    return out


def main() -> int:
    base = tables()
    BASE.parent.mkdir(parents=True, exist_ok=True)
    BASE.write_text(json.dumps(base, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    n = sum(len(t) for t in base.values())
    print(f"wrote {BASE.relative_to(ROOT)}: {n} strings in {len(base)} tables")
    if V3.exists():
        v3 = json.loads(V3.read_text(encoding="utf-8"))
        missing = [k for k, p in v3.items() if len(p) != 2 or not p[0].strip() or not p[1].strip()]
        if missing:
            print("v3.json entries without both languages:", ", ".join(missing))
            return 1
        SHEET.parent.mkdir(parents=True, exist_ok=True)
        with SHEET.open("w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow(["key", "English", "Telugu (not proofread)", "Correction"])
            for k in sorted(v3):
                w.writerow([k, v3[k][0], v3[k][1], ""])
        print(f"wrote {SHEET.relative_to(ROOT)}: {len(v3)} new strings")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
