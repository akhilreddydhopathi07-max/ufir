"""P16: fill rates of the Department's forms on the register store, for 2025 and 2026 separately. Counts only.

    python -m src.forms.measure --store data/testdata/ufir_register.db [--render 150]

Per form and year: forms built, fields, pre-filled, left for the officer, never filled (sensitive). The destruction proposal is
built once per station and calendar month. With --render N, N forms of each kind are also written in place and checked: no
leftover text from earlier drafts, no phone or vehicle number, no "S/o". Nothing from the register is printed or saved.
"""
from __future__ import annotations

import argparse
import calendar
import json
import re
import sqlite3
from pathlib import Path

from . import docx_fill as DF
from . import fields as FF

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "reports" / "testdata" / "p16_metrics" / "fill_rates.json"
JUNK = ("145/2019", "824 Ltrs", "Polythin", "Sub-Inspector", "S/o", "(to be arrested)") + DF.LEFTOVERS


def _add(acc: dict, form: dict):
    c = FF.counts(form)
    acc["forms"] += 1
    for k in ("fields", "filled", "blank", "never"):
        acc[k] += c[k]


def _check(form: dict, problems: dict):
    out = DF.render(form, "measure")
    problems["rendered"] += 1
    problems["layout_" + out["layout"]] = problems.get("layout_" + out["layout"], 0) + 1
    text = DF.docx_text(out["docx"])
    rest = text
    for f in form["fields"]:
        if f["status"] == "filled":
            rest = rest.replace(f["value"], "")
    problems["leftover"] += any(j in rest for j in JUNK)
    problems["phone_or_vehicle_number"] += bool(re.search(r"\b[6-9]\d{9}\b", text) or re.search(r"\bAP\s?\d{2}\s?[A-Z]{1,2}\s?\d{4}\b", text))
    problems["relation_marker"] += bool(re.search(r"\b[SWD]/o\b", text))
    problems["sensitive_filled"] += sum(1 for f in form["fields"] if FF.is_sensitive(f["label"]) and f["status"] != "never")
    problems["filled_without_source"] += sum(1 for f in form["fields"] if f["status"] == "filled" and not f["source"])


def run(store: Path, render: int = 0) -> dict:
    con = sqlite3.connect(f"file:{store}?mode=ro&immutable=1", uri=True)
    zero = lambda: {"forms": 0, "fields": 0, "filled": 0, "blank": 0, "never": 0}  # noqa: E731
    res = {f: {y: zero() for y in ("2025", "2026")} for f in ("fir", "chargesheet", "vehicle", "destruction")}
    problems = {f: {"rendered": 0, "leftover": 0, "phone_or_vehicle_number": 0, "relation_marker": 0, "sensitive_filled": 0, "filled_without_source": 0}
                for f in res}
    cases = con.execute("SELECT case_id, substr(date,1,4), vehicles FROM register_cases ORDER BY case_id").fetchall()
    step = {y: max(1, sum(1 for c in cases if c[1] == y) // render) if render else 0 for y in ("2025", "2026")}
    seen = {"2025": 0, "2026": 0}
    for cid, year, veh in cases:
        if year not in seen:
            continue
        seen[year] += 1
        for name, build in (("fir", FF.build_fir), ("chargesheet", FF.build_chargesheet), ("vehicle", FF.build_vehicle)):
            form = build(con, cid)
            if form is None:
                continue
            assert name != "vehicle" or (veh or 0) > 0
            _add(res[name][year], form)
            if render and (seen[year] % step[year] == 0 or name == "vehicle" and problems[name]["rendered"] < render):
                _check(form, problems[name])
    sums = {"2025": {"proposals_checked": 0, "total_equals_row_sum": 0}, "2026": {"proposals_checked": 0, "total_equals_row_sum": 0}}
    months = con.execute("SELECT DISTINCT station_code, substr(date,1,7) FROM register_cases WHERE nature=? ORDER BY 1, 2", (FF.IDL,)).fetchall()
    for st, ym in months:
        y, m = int(ym[:4]), int(ym[5:7])
        if str(y) not in sums:
            continue
        form = FF.build_destruction(con, st, f"{ym}-01", f"{ym}-{calendar.monthrange(y, m)[1]:02d}")
        if not form["n_rows"]:
            continue
        _add(res["destruction"][str(y)], form)
        k = {f["key"]: f for f in form["fields"]}
        rows = [float(f["value"]) for f in form["fields"] if re.fullmatch(r"row\[\d+\]\.litres", f["key"])]
        sums[str(y)]["proposals_checked"] += 1
        sums[str(y)]["total_equals_row_sum"] += abs(sum(rows) - float(k["total.litres"]["value"])) < 1e-6 and float(k["letter.total_litres"]["value"]) == float(k["total.litres"]["value"])
        if render and problems["destruction"]["rendered"] < render:
            _check(form, problems["destruction"])
    con.close()
    for f in res:
        for y in res[f]:
            r = res[f][y]
            r["pct_prefilled"] = round(100 * r["filled"] / r["fields"], 1) if r["fields"] else None
    return {"store": store.name, "unit": {"fir": "per case", "chargesheet": "per case", "vehicle": "per case with at least one vehicle",
                                           "destruction": "per station and calendar month with at least one I.D. liquor case"},
            "fill": res, "destruction_totals": sums, "render_checks": problems, "placeholder": FF.PLACEHOLDER}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--store", default=str(ROOT / "data" / "testdata" / "ufir_register.db"))
    ap.add_argument("--render", type=int, default=0)
    a = ap.parse_args()
    out = run(Path(a.store), a.render)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps(out, indent=1))
