"""P21 risk study: rows, outcome, measures and the bar, on invented rows only. No test data is read here."""
import datetime as dt
import pathlib

import pytest

from src.insights import params, registry, risk_study as R
from test_p18 import DPL, IDL, case  # noqa: F401  (invented Case builder)

D = dt.date


def _cases():
    return [case("AAA_1", D(2025, 1, 10), persons=["p1", "p2"], litres=10.0),
            case("AAA_2", D(2025, 3, 1), persons=["p1"]),                       # p1 again after 50 days
            case("BBB_3", D(2025, 12, 1), nature=DPL, persons=["p1"]),          # p1 again after 275 days, another station and type
            case("AAA_4", D(2025, 1, 10), persons=["p3"]),                      # same day as AAA_1
            case("AAA_5", D(2025, 1, 10), todo=["p3"], placeholder=2)]          # p3 on the same day: neither history nor outcome


def test_rows_use_only_what_was_known_on_the_index_date():
    rs = {(r["person_id"], r["case_id"]): r for r in R.rows(_cases())}
    assert len(rs) == 6                                                         # placeholder IDs give no row
    a, b, c = rs[("p1", "AAA_1")], rs[("p1", "AAA_2")], rs[("p1", "BBB_3")]
    assert (a["y"], b["y"], c["y"]) == (1, 0, 0)                                # 50 days is inside 182; 275 is not
    assert a["x"]["no_prior"] == 1.0 and a["x"]["prior_cases"] == 0.0 and a["x"]["co_accused"] == 1.0
    assert b["x"]["prior_cases"] == 1.0 and b["x"]["prior_90"] == 1.0 and b["x"]["prior_same_type"] == 1.0 and b["x"]["prior_other_station"] == 0.0
    assert c["x"]["prior_cases"] == 2.0 and c["x"]["prior_90"] == 0.0 and c["x"]["prior_365"] == 2.0
    assert c["x"]["prior_same_type"] == 0.0 and c["x"]["prior_other_station"] == 1.0
    assert rs[("p2", "AAA_1")]["y"] == 0
    assert rs[("p3", "AAA_4")]["y"] == 0 and rs[("p3", "AAA_5")]["x"]["prior_cases"] == 0.0
    assert rs[("p3", "AAA_5")]["x"]["arrested"] == 0.0 and a["x"]["arrested"] == 1.0
    assert R.rows(_cases(), horizon=300)[0]["y"] in (0, 1) and {(r["case_id"], r["y"]) for r in R.rows(_cases(), 300) if r["person_id"] == "p1"} >= {("AAA_2", 1)}


def test_no_place_or_date_is_an_input():
    keys = {k.split("=")[0] for r in R.rows(_cases()) for k in r["x"]}
    assert keys == set(R.FEATURES) | {"nature"}
    assert not keys & {"station", "station_code", "village", "mandal", "district", "date", "month", "year", "locality", "age", "caste", "religion"}


def test_window_and_count_score():
    rs = R.rows(_cases())
    assert {r["case_id"] for r in R.window(rs, D(2025, 2, 1), D(2025, 6, 30))} == {"AAA_2"}
    by = {(r["person_id"], r["case_id"]): R.count_score(r) for r in rs}
    assert by[("p1", "BBB_3")] > by[("p1", "AAA_2")] > by[("p1", "AAA_1")] == 0.0


def test_auc_average_precision_and_top_share():
    y = [1, 0, 1, 0, 0, 0, 0, 0, 0, 0]
    s = [0.9, 0.8, 0.7, 0.6, 0.5, 0.4, 0.3, 0.2, 0.1, 0.0]
    assert R.auc(s, y) == pytest.approx(15 / 16)
    assert R.auc([1.0] * 10, y) == pytest.approx(0.5)                           # all tied: no better than chance
    assert R.auc(s, [0] * 10) is None
    assert R.average_precision(s, y) == pytest.approx((1 + 2 / 3) / 2)
    assert R.at_top(s, y, 0.2) == {"k": 2, "true_positives": 1, "precision_pct": 50.0, "recall_pct": 50.0}
    cal = R.calibration(s, y, bands=5)
    assert [b["rows"] for b in cal] == [2] * 5 and cal[-1]["observed_pct"] == 50.0 and cal[-1]["predicted_pct"] == 85.0


def test_interval_resamples_persons_and_is_repeatable():
    rs = [{"person_id": "p%d" % (i // 2), "y": int(i % 5 == 0)} for i in range(60)]
    s = [1.0 - i / 60 + (0.5 if i % 5 == 0 else 0) for i in range(60)]
    lo, hi = R.auc_interval(rs, s, n=100)
    assert (lo, hi) == R.auc_interval(rs, s, n=100) and 0.5 < lo <= hi <= 1.0


def test_choice_takes_best_average_precision_then_smaller_c():
    assert R.choose([{"C": 1.0, "average_precision": 0.2}, {"C": 0.1, "average_precision": 0.2}, {"C": 0.03, "average_precision": 0.1}])["C"] == 0.1


def _m(pos=40, auc=0.75, lo=0.68, base=5.0, top=20.0):
    return {"positives": pos, "auc": auc, "auc_95": (lo, 0.8), "base_rate_pct": base, "top5": {"precision_pct": top}}


def test_bar_needs_all_six_conditions():
    count = {"auc": 0.70, "top5": {"precision_pct": 18.0}}
    cal = [{"predicted_pct": 2.0, "observed_pct": 2.0}, {"predicted_pct": 20.0, "observed_pct": 16.0}]
    dist = {"A": {"positives": 20, "auc": 0.7}, "B": {"positives": 3, "auc": 0.4}}           # B has too few positives to count
    assert R.bar(_m(), count, cal, dist)["all_met"]
    for bad, key in ((_m(pos=29), "1_"), (_m(lo=0.64), "2_"), (_m(auc=0.69, lo=0.66), "2_"), (_m(top=14.9), "3_"), (_m(auc=0.72), "4_"), (_m(top=17.0), "4_")):
        b = R.bar(bad, count, cal, dist)
        assert not b["all_met"] and any(k.startswith(key) and not v["met"] for k, v in b["conditions"].items())
    assert not R.bar(_m(), count, [{"predicted_pct": 20.0, "observed_pct": 10.0}], dist)["all_met"]
    assert not R.bar(_m(), count, cal, {"A": {"positives": 20, "auc": 0.59}})["all_met"]


def test_model_runs_on_invented_rows():
    pytest.importorskip("sklearn")
    cs = []
    for i in range(60):                                                         # persons with a big seizure come back; the others do not
        big = i % 3 == 0
        cs.append(case("AAA_%d" % i, D(2025, 1, 1) + dt.timedelta(days=i), persons=["q%d" % i], litres=200.0 if big else 1.0))
        if big:
            cs.append(case("AAA_r%d" % i, D(2025, 4, 1) + dt.timedelta(days=i), persons=["q%d" % i], litres=1.0))
    rs = R.window(R.rows(cs), D(2025, 1, 1), D(2025, 3, 15))
    g = R.cross_validate(rs, 1.0)
    assert g["auc"] > 0.9
    m = R.make(1.0).fit([r["x"] for r in rs], [r["y"] for r in rs])
    e = R.evaluate(rs, [float(p) for p in m.predict_proba([r["x"] for r in rs])[:, 1]], with_interval=False)
    assert e["positives"] == 20 and e["top5"]["precision_pct"] == 100.0


def test_the_study_is_not_wired_to_any_screen_or_switch():
    assert "risk" not in registry.active() and not any("risk" in k for k in registry.active())
    root = pathlib.Path(__file__).resolve().parents[1] / "src"
    users = [p for p in root.rglob("*.py") if "risk_study" in p.read_text(encoding="utf-8") and p.name not in ("risk_study.py", "params.py")]   # params only names the design file
    assert users == []
    assert params.RISK_C in R.C_GRID and params.RISK_HORIZON_DAYS == R.HORIZON
