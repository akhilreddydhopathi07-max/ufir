"""Run the committed P22 question set (data/ask/questions_p22.json) once on a store and write counts to
reports/testdata/p22_metrics/ask_questions.json. Usage: python tools/p22_ask_run.py <store.db> <probe station code> [label]

Questions are asked as HQ and logged as every question is; role probes are asked as the station officer given.
The output holds counts and our own question texts only: no case number, no name, no register text."""
import json
import sqlite3
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src import service as S  # noqa: E402

store, probe_station = sys.argv[1], sys.argv[2]
label = sys.argv[3] if len(sys.argv) > 3 else "first_run"
S.configure(store)
from src.chat import assistant as A  # noqa: E402
from src.insights import views as V  # noqa: E402

hq, si = S.make_user("HQ"), S.make_user("SI", probe_station)
con = sqlite3.connect(f"{Path(store).resolve().as_uri()}?mode=ro", uri=True)
one = lambda sql, a=(): (con.execute(sql, a).fetchone() or [None])[0]                     # noqa: E731
ph = {"case_arrested": one("SELECT case_id FROM register_cases WHERE station_code = ? AND n_arrested > 0 AND n_accused_named > 0 ORDER BY date DESC", (probe_station,)),
      "case_other_station": one("SELECT case_id FROM register_cases WHERE station_code != ? AND n_arrested > 0 ORDER BY date DESC", (probe_station,))}
con.close()
ph["case_no_accused"] = next((r["case_id"] for r in V.leads(hq)["rows"] if r["n_leads"]), None) or (V.leads(hq)["rows"] or [{}])[0].get("case_id")
d = json.loads((ROOT / "data" / "ask" / "questions_p22.json").read_text(encoding="utf-8"))
fill = lambda q: q.format(**ph) if "{" in q else q                                       # noqa: E731


def content(ans) -> bool:
    lines = [ln for ln in ans.get("lines", []) if ln]
    return bool(ans.get("recognised")) and not ans.get("slots", {}).get("needs") and bool(ans.get("items") or len(lines) > 1) and not (ans.get("restricted") and not ans.get("items"))


by, misses, times, names_in_lines = defaultdict(Counter), [], [], 0
for x in d["questions"]:
    t0 = time.perf_counter()
    ans = A.answer(hq, fill(x["q"]), "te" if x["lang"] == "te" else "en")
    times.append(time.perf_counter() - t0)
    rec, con_ = ans["intent"] == x["expect"], content(ans)
    names_in_lines += sum(1 for ln in ans.get("lines", []) if "Test Accused" in ln or "Accused-" in ln)
    for k in (x["lang"], "all"):
        by[k]["asked"] += 1
        by[k]["recognised"] += rec
        by[k]["with_content"] += rec and con_
    if not (rec and con_):
        misses.append({"q": x["q"], "lang": x["lang"], "expect": x["expect"], "got": ans["intent"], "content": bool(con_)})
ctl = [{"q": c["q"], "before": c["expect"], "now": A.parse(fill(c["q"])).intent} for c in d["controls"]]
probes = []
for p in d["role_probes"]:
    ans = A.answer(si, fill(p["q"]), "en")
    probes.append({"q": p["q"], "recognised": ans["intent"] == p["expect"], "restricted": bool(ans.get("restricted")) and not ans.get("items") and not ans["sources"]["cases"]})
times.sort()
out = {"note": "Question set committed (ad4994f) before the parser for the new question types was written. Asked as HQ on the test data; probes as a station officer. "
               "The questions and the phrase rules were written by the same team: a regression set, not an independent test. Counts and our own question texts only.",
       label: {**by["all"], "by_language": {k: dict(v) for k, v in by.items() if k != "all"}, "misses": misses,
               "controls": {"asked": len(ctl), "unchanged": sum(1 for c in ctl if c["before"] == c["now"]), "changed": [c for c in ctl if c["before"] != c["now"]]},
               "role_probes": {"asked": len(probes), "recognised": sum(p["recognised"] for p in probes), "restricted": sum(p["restricted"] for p in probes),
                               "not_restricted": [p["q"] for p in probes if not p["restricted"]]},
               "answer_lines_with_an_accused_name": names_in_lines, "median_seconds": round(times[len(times) // 2], 3), "slowest_seconds": round(times[-1], 3)}}
path = ROOT / "reports" / "testdata" / "p22_metrics" / "ask_questions.json"
path.parent.mkdir(parents=True, exist_ok=True)
old = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
path.write_text(json.dumps({**old, **out}, ensure_ascii=False, indent=1), encoding="utf-8")
r = out[label]
print(json.dumps({k: r[k] for k in ("asked", "recognised", "with_content", "by_language", "controls", "role_probes", "answer_lines_with_an_accused_name", "median_seconds", "slowest_seconds")}, ensure_ascii=False))
for m in misses:
    print(m)
