"""P19: patterns in the register (where next, belts, movement, co-accused groups, word flags, detecting units, spike alerts).
Everything runs on INVENTED rows; no Department data is used."""
import datetime as dt
import os
import re
import sqlite3

import pytest

from src.insights import belts, flags, forecast, movement, registry, spikes, units
from src.insights.data import Accused
from test_p18 import DPL, IDL, WASH, case, reg  # noqa: F401  (invented Case builder and invented register)

D = dt.date


# ------------------------------------------------------------------------------------------------ registry
def test_source_flag_is_off_by_default_and_can_be_turned_on(monkeypatch):
    assert not registry.enabled("source") and registry.enabled("brand") and registry.enabled("hazard") and registry.enabled("forecast")
    monkeypatch.setenv("UFIR_FEATURES_ON", "source")
    assert registry.enabled("source")
    monkeypatch.setenv("UFIR_FEATURES_OFF", "source,spikes")
    assert not registry.enabled("source") and not registry.enabled("spikes")


# ------------------------------------------------------------------------------------------------ where next
def _area_cases():
    v = lambda name: f"{name}, Samplemandal"  # noqa: E731
    cs = [case(f"AAA_{i}", D(2026, 1, 5) + dt.timedelta(days=20 * i), locality=v("Oldpalli"), lat=16.50) for i in range(4)]          # old and steady
    cs += [case(f"AAA_{10 + i}", D(2026, 5, 1) + dt.timedelta(days=7 * i), locality=v("Newpalli"), lat=16.70) for i in range(3)]     # recent
    cs += [case("AAA_20", D(2026, 6, 10), locality=v("Newpalli"), lat=16.70), case("AAA_21", D(2026, 6, 12), locality=v("Oncepalli"), lat=16.90),
           case("AAA_22", D(2026, 6, 20), locality=v("Neverseen"), lat=17.20)]
    return cs


def test_scores_rank_recent_areas_first_and_baselines_count_plainly():
    cs = [c for c in _area_cases() if c.date < D(2026, 6, 1)]
    hist = [(forecast.area_of(c, "village"), c.date) for c in cs]
    last = {a: d for a, d in sorted(hist, key=lambda r: r[1])}
    decay = forecast.rank(forecast.scores(hist, D(2026, 6, 1), "decay", 1), last)
    alltime = forecast.rank(forecast.scores(hist, D(2026, 6, 1), "all"), last)
    assert decay[0].startswith("newpalli") and alltime[0].startswith("oldpalli")
    assert forecast.scores(hist, D(2026, 6, 1), "last3")[decay[0]] == 3
    assert forecast.area_of(cs[0], "cell", 5.0) != forecast.area_of(cs[-1], "cell", 5.0) and forecast.area_of(cs[0], "cell", 5.0) == forecast.area_of(cs[1], "cell", 5.0)


def test_hit_rate_and_index_for_one_month():
    r = forecast.evaluate(_area_cases(), "village", [D(2026, 6, 1)], "decay", h=1)
    # June has 3 cases: one in a ranked village, one in a village... the top 20 hold both known villages; the never-seen village is a miss
    assert r["months"] == 1 and r["cases"] == 3 and r["areas_last_month"] == 2
    assert r["top20_hit_rate"] == pytest.approx(1 / 3, abs=1e-3) and r["top20_index"] == pytest.approx(1 / 3, abs=1e-3)
    assert r["top5pct_hit_rate"] == pytest.approx(1 / 3, abs=1e-3) and r["top5pct_index"] == pytest.approx(2 / 3, abs=1e-3)       # top 1 of 2 areas
    pick = forecast.choose([{"top20_hit_rate": 0.3, "h": 6, "size_km": 5.0}, {"top20_hit_rate": 0.3, "h": 2, "size_km": 5.0}, {"top20_hit_rate": 0.2, "h": 1, "size_km": 1.0}])
    assert pick["h"] == 2


def test_recently_risen_rule_and_build():
    rows = [("a", D(2026, 5, 1)), ("a", D(2026, 5, 10)), ("a", D(2026, 5, 20)), ("a", D(2026, 1, 15)),            # 3 recent, 1 before: risen
            ("b", D(2026, 5, 1)), ("b", D(2026, 5, 2)), ("b", D(2026, 5, 3)), ("b", D(2026, 1, 10)), ("b", D(2026, 1, 20)),   # 3 recent, 2 before: not twice
            ("c", D(2026, 5, 1)), ("c", D(2026, 5, 2))]                                                           # only 2 recent
    assert set(forecast.emerging(rows, D(2026, 6, 1))) == {"a"}
    out = forecast.build(_area_cases(), "village", "decay", 1, 1.0, D(2026, 7, 1))
    assert out[0]["label"] == "Newpalli, Samplemandal" and out[0]["rank"] == 1 and out[0]["n_cases"] == 4 and out[0]["emerging"] == 1
    assert sorted(out[0]["case_ids"]) == ["AAA_10", "AAA_11", "AAA_12", "AAA_20"]


# ------------------------------------------------------------------------------------------------ movement
def _with_home(c, mandal, n=1, placeholder=False):
    c.accused = [Accused(c.case_id, None if placeholder else f"P{i}", "arrested", placeholder, village="Homepalli", mandal=mandal) for i in range(n)]
    return c


def test_movement_counts_entries_from_another_mandal_and_hides_routes_under_five():
    cs = [_with_home(case("AAA_1", D(2026, 1, 1)), "Samplemandal"), _with_home(case("AAA_2", D(2026, 1, 2)), "Other Mandal", n=3),
          _with_home(case("AAA_3", D(2026, 1, 3)), "OTHER-MANDAL", n=2, placeholder=True), _with_home(case("AAA_4", D(2026, 1, 4)), "Thirdmandal", n=4)]
    rows = movement.entries(cs)
    assert len(rows) == 10 and sum(r["moved"] for r in rows) == 9
    assert movement.MIN_FLOW == 5
    fl = movement.flows(rows)
    assert len(fl) == 1 and fl[0]["entries"] == 5 and fl[0]["cases"] == ["AAA_2", "AAA_3"] and fl[0]["to"] == "Samplemandal"     # spelling variants fold; the 4-entry route is hidden
    t = movement.tally(cs)["all"]
    assert t["different_mandal"] == 9 and t["same_mandal"] == 1 and t["flows_of_5_or_more"] == 1 and t["entries_in_those_flows"] == 5
    assert "samplemandal" in movement.mandal_points(cs)


def test_where_next_wording_does_not_claim_the_score_beats_a_count():
    from src.ui.i18n import V2
    for k in ("nx_test", "nx_test_count", "nx_m_decay", "nx_m_last3", "nx_m_all"):
        en = V2[k][0].lower()
        assert not re.search(r"\bbeat|better than|outperform|did not beat", en), k
    assert "a plain count does nearly as well" in V2["nx_test"][0] and "times chance" in V2["nx_test"][0] and "monthly spread" in V2["nx_test"][0]


# ------------------------------------------------------------------------------------------------ belts
def test_a_belt_needs_three_villages_with_three_cases_each_in_twelve_months():
    cs, n = [], 0
    for v in ("Onepalli", "Twopalli", "Threepalli"):
        for k in range(3):
            n += 1
            cs.append(case(f"AAA_{n}", D(2026, 3, 1) + dt.timedelta(days=n), WASH, locality=f"{v}, Beltmandal", litres=100.0))
    cs += [case("AAA_50", D(2026, 3, 1), WASH, locality="Lonepalli, Quietmandal", litres=50.0), case("AAA_51", D(2026, 3, 2), IDL, locality="Onepalli, Beltmandal"),
           case("AAA_52", D(2024, 1, 1), WASH, locality="Fourpalli, Beltmandal", litres=10.0)]
    b = belts.belts(cs, D(2026, 10, 31))
    assert [x["mandal"] for x in b] == ["Beltmandal"] and b[0]["villages_3_or_more"] == 3 and b[0]["cases"] == 9 and b[0]["wash_litres"] == 900.0
    assert belts.belts(cs[:8] + cs[9:], D(2026, 10, 31)) == []                   # one village drops to two cases: no belt
    v = belts.villages(cs)
    assert v[0]["cases"] == 3 and not belts.is_manufacturing(cs[-2]) and len(v) == 5


# ------------------------------------------------------------------------------------------------ word flags
def test_brand_source_and_hazard_words():
    r = flags.read("1) Old Admiral VSOP Brandy 180 ml - 5 bottles of NDPL (Telangana) 2) 20 Kgs of Ammonia")
    assert set(r) == {"brand", "source", "hazard"} and "Old Admiral" in r["brand"] and "non-duty-paid wording" in r["source"] and "ammonia / ammonium" in r["hazard"]
    assert flags.read("Sample Whisky 180 ml - 12 bottles, no urea found") == {}
    assert "source" not in flags.read("Kerala Malted Fine Whisky 180 ml - 9 bottles")          # the brand word is not a State
    t = flags.tally([case("AAA_1", D(2026, 1, 1), DPL, desc="Bangalore Whisky 180 ml - 8 bottles"), case("AAA_2", D(2026, 1, 2), WASH, desc="400 Lts of FJ Wash & 2 Kgs of Urea")])
    assert t["brand"]["by_name"] == {"Bangalore Whisky": 1} and t["hazard"]["cases_flagged"] == 1 and t["source"]["cases_flagged"] == 0


# ------------------------------------------------------------------------------------------------ detecting units
def test_unit_kinds_and_table():
    assert [units.unit_kind(x) for x in ("SHO, Sampleveedhi", "ESTF, X", "ENF, A & B", "AC ENF, X", "Chk DPEO, X", "STF, Asst Commissioner-I, X", "Someone", "")] == \
           ["SHO", "ESTF", "ENF", "AC ENF", "DPEO", "STF", "other", "other"]
    a, b = case("AAA_1", D(2026, 1, 1), persons=["P1"], litres=4.0), case("AAA_2", D(2026, 1, 2), litres=10.0)
    a.detected_by, b.detected_by, b.vehicles = "SHO, X", "SHO, X", 1
    row = next(r for r in units.table([a, b]) if r["nature"] == "All offence types")
    assert row == {"unit": "SHO", "nature": "All offence types", "cases": 2, "median_litres": 7.0, "with_arrest_pct": 50.0, "with_vehicle_pct": 50.0, "no_accused_pct": 50.0}
    assert "not a performance appraisal" in units.NOTE


# ------------------------------------------------------------------------------------------------ spikes
def test_poisson_tail_and_alert_rule():
    assert spikes.poisson_tail(0, 3.0) == 1.0 and spikes.poisson_tail(1, 1.0) == pytest.approx(0.6321, abs=1e-4) and spikes.poisson_tail(3, 0.0) == 0.0
    base = [D(2026, 1, 1) + dt.timedelta(days=30 * i) for i in range(6)]                       # about one a month
    burst = [D(2026, 9, 1) + dt.timedelta(days=i) for i in range(8)]
    a = spikes.check(base + burst, D(2026, 9, 14), 0.01)
    assert a and a["observed"] == 8 and a["expected"] < 2
    assert spikes.check(base + burst[:4], D(2026, 9, 14), 0.01) is None                         # fewer than 5 cases: never an alert
    assert spikes.check(base, D(2026, 9, 14), 0.01) is None
    cs = [case(f"AAA_{i}", d) for i, d in enumerate(base + burst)]
    st = spikes.starts(cs, spikes.mondays(D(2026, 8, 1), D(2026, 10, 31)), 0.01)
    assert len(st) == 1 and st[0]["station_code"] == "AAA" and st[0]["date"] == "2026-09-07"    # one start, not one per Monday
    assert spikes.choose([{"alpha": 0.01, "starts_per_station_per_quarter": 1.2}, {"alpha": 0.005, "starts_per_station_per_quarter": 0.9},
                          {"alpha": 0.001, "starts_per_station_per_quarter": 0.5}])["alpha"] == 0.005
    assert "drive" in spikes.NOTE and "backlog" in spikes.NOTE


# ================================================================================================ the invented register, end to end
def test_p19_views_are_scoped(reg):  # noqa: F811
    from src.insights import views19 as W
    ids, si, nzd, hq = reg["ids"], reg["si"], reg["nzd"], reg["hq"]
    v = W.where_next(hq, kind="village")
    assert v["areas"] >= 2 and v["rows"][0]["rank"] == 1 and v["method"] in ("decay", "last3", "all")
    mine = W.where_next(nzd, kind="village")
    assert {c for r in mine["rows"] for c in r["case_ids"]} == {ids[10], ids[11]}               # only the own station's cases are counted
    assert W.where_next(si, kind="cell")["size_km"] == 5.0
    assert W.unit_yield(si) == {"restricted": True, "rows": []} and W.unit_yield(hq)["rows"][0]["unit"] == "SHO"
    m = W.movement(hq)
    assert m["entries"] == 9 and m["moved"] == 0 and m["flows"] == []
    assert W.belts(hq)["belts"] == [] and W.spike_alerts(nzd)["starts"] == []
    assert W.word_flags(hq, "brand")["cases"] == 0 and W.word_flags(hq, "source")["rows"] == []  # source is off: nothing was built for it
    assert isinstance(W.groups(hq)["rows"], list)


st = pytest.importorskip("streamlit")
APP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src", "ui", "app_v2.py")


def test_patterns_page_in_both_languages_logs_nothing(reg, monkeypatch):  # noqa: F811
    from streamlit.testing.v1 import AppTest
    from src.ui.i18n import V2
    monkeypatch.setenv("UFIR_STORE", str(reg["db"]))
    st.cache_resource.clear(); st.cache_data.clear(); reg["S"]._SELECTED.clear()
    head = lambda: sqlite3.connect(reg["db"]).execute("SELECT MAX(seq) FROM audit_log").fetchone()[0]  # noqa: E731
    before = head()
    try:
        for user in ("hq", "si_elr"):
            for lang in ("en", "te"):
                for sec in ("next", "belts", "movement", "groups", "words", "units", "spikes"):
                    at = AppTest.from_file(APP, default_timeout=120)
                    for k, v in dict(user=user, page="patterns", sec=sec, lang=lang).items():
                        at.query_params[k] = v
                    at.run()
                    assert not at.exception, (user, lang, sec, [str(e.value)[:200] for e in at.exception])
                    text = " ".join(m.value for m in at.markdown) + " ".join(c.value for c in at.caption) + " ".join(i.value for i in at.info)
                    te = lang == "te"
                    assert V2["pt_title"][te] in text and V2["pt_intro"][te] in text
                    if sec == "units":
                        assert ("not a performance appraisal" in text or "పనితీరు మదింపు కాదు" in text)
                        assert (V2["un_hq"][te] in text) == (user != "hq")                   # an SI is told the section is HQ only, and sees no table
                    if sec == "spikes":
                        assert "backlog" in text or "బకాయి" in text
                    if sec == "groups":
                        assert "not evidence of an organisation" in text or "సాక్ష్యం కాదు" in text
                    if sec == "next":
                        assert "not a forecast of offending" in text or "నేరాల అంచనా కాదు" in text
        assert head() == before                                                  # page views write nothing
    finally:
        st.cache_resource.clear(); st.cache_data.clear(); reg["S"]._SELECTED.clear()


def test_every_p19_string_has_telugu():
    from src.ui.i18n import V2
    new = [k for k in V2 if k.startswith(("pt_", "nx_", "bl_", "mv_", "gp_", "wd_", "un_", "sp_")) or k == "nav_patterns"]
    assert len(new) >= 75
    for k in new:
        en, te = V2[k]
        assert re.search("[ఀ-౿]", te) or re.fullmatch(r"[\d\W]*", te), k
        assert set(re.findall(r"\{(\w+)\}", en)) == set(re.findall(r"\{(\w+)\}", te)), k
