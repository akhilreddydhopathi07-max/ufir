"""P22 item 11: the Telugu proofreading sheet. Lists every Telugu string added (or changed) since a given commit - by default
the last P15 commit - as: file, key, English, Telugu, and two empty columns for the reviewer.

    python tools/telugu_sheet.py [<since-commit>] [<out.csv>]

It reads the source files as text (it runs nothing from them): every (English, Telugu) pair written as a two-string tuple, and
every _t(lang, "English", "Telugu") call. No register data is read."""
from __future__ import annotations

import ast
import csv
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FILES = ["src/ui/i18n.py", "src/ui/style.py", "src/ui/v2/core.py", "src/ui/v2/pages.py", "src/ui/v2/insights.py", "src/ui/v2/patterns.py", "src/ui/v2/forms20.py",
         "src/ui/v2/reports.py", "src/chat/assistant.py", "src/chat/insight_questions.py", "src/reports/monthly.py", "src/reports/export.py", "src/reports/lists.py",
         "src/insights/components.py", "src/service.py", "src/api/main.py"]
TE = re.compile("[ఀ-౿]")


def _const(n) -> str | None:
    return n.value if isinstance(n, ast.Constant) and isinstance(n.value, str) else None


def pairs(src: str) -> dict:
    """{key: (english, telugu)} for one source text. The key is the dictionary key when the pair is a dictionary value, else the English text."""
    out = {}
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return out
    keyed = {}
    for n in ast.walk(tree):
        if isinstance(n, ast.Dict):
            for k, v in zip(n.keys, n.values):
                if k is not None and _const(k) is not None:
                    keyed[id(v)] = _const(k)
    for n in ast.walk(tree):
        en = te = None
        if isinstance(n, ast.Tuple) and len(n.elts) == 2:
            en, te = _const(n.elts[0]), _const(n.elts[1])
        elif isinstance(n, ast.Call) and getattr(n.func, "id", getattr(n.func, "attr", "")) == "_t" and len(n.args) >= 3:
            en, te = _const(n.args[1]), _const(n.args[2])
        elif isinstance(n, ast.Dict) and {"message", "message_te"} <= {_const(k) for k in n.keys if k is not None}:
            d = {_const(k): _const(v) for k, v in zip(n.keys, n.values) if k is not None}
            en, te = d.get("message"), d.get("message_te")
        if en is not None and te is not None and TE.search(te) and not TE.search(en):
            out[keyed.get(id(n)) or en[:60]] = (en, te)
    return out


def at(commit: str, path: str) -> str:
    r = subprocess.run(["git", "show", f"{commit}:{path}"], cwd=ROOT, capture_output=True)
    return r.stdout.decode("utf-8", "replace") if r.returncode == 0 else ""


def rows(since: str) -> list[list]:
    out = []
    for f in FILES:
        p = ROOT / f
        if not p.exists():
            continue
        now, old = pairs(p.read_text(encoding="utf-8")), pairs(at(since, f))
        had = set(old.values())
        for k, (en, te) in now.items():
            if (en, te) not in had:
                out.append([f, k, en, te, "", ""])
    return out


def main(argv=None) -> int:
    a = (argv if argv is not None else sys.argv[1:])
    since = a[0] if a else "7f2cb54"          # the P15 commit
    path = Path(a[1]) if len(a) > 1 else ROOT / "reports" / "telugu_proofreading_sheet.csv"
    data = rows(since)
    with open(path, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["File", "Key", "English", "Telugu", "OK? (Y/N)", "Correction"])
        w.writerows(data)
    print(len(data), "strings ->", path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
