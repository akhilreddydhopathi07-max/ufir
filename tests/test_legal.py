"""P7 tests: hard rule (never emits a non-indexed section), era switch on 1 July 2024, NDPS quantity bands at the boundaries."""
from __future__ import annotations

import copy
import datetime as dt
import json
from pathlib import Path

import pytest

from src.legal.consistency import check_case
from src.legal.facts import ERA_SWITCH, CaseFacts, Trigger
from src.legal.index import StatuteIndex, load_map, split_section
from src.legal.suggest import LegalEngine

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def engine():
    return LegalEngine()


def _t(fid: str, field: str, summary: str, conf: float = 0.9) -> Trigger:
    return Trigger(fid, field, summary, conf, "auto_accepted", {"doc_id": "T/01_fir.txt", "start": 0, "end": 10, "text": summary})


def make_facts(date: str, seizures: list[tuple[str, float, str]], vehicle: bool = False, n_accused: int = 1, cited=()) -> CaseFacts:
    era = "new" if dt.date.fromisoformat(date) >= ERA_SWITCH else "old"
    cf = CaseFacts("TEST_0001", "Test", "Test", date, date, _t("T:F001", "date", f"raid date {date}"), era)
    for i, (cls, q, unit) in enumerate(seizures):
        item = {"arrack": "ID arrack", "liquor": "liquor bottles", "ganja": "dry ganja", "wash": "fermented jaggery wash", "marked_currency": "marked currency notes"}[cls]
        grams = q * 1000.0 if unit == "kg" else (q if unit == "g" else None)
        cf.seizures.append({"cls": cls, "item": item, "quantity": q, "unit": unit, "grams": grams, "litres": None, "trigger": _t(f"T:S{i}", "seizure", f"{item} {q} {unit}")})
    if vehicle:
        cf.vehicles = [_t("T:V0", "vehicle", "vehicle AP07BX4521")]
    cf.accused = [{"person_id": f"RP{i}", "name": f"A{i}", "trigger": _t(f"T:P{i}", "person", f"accused A{i}")} for i in range(n_accused)]
    cf.n_accused = n_accused
    goods = [s for s in cf.seizures if s["cls"] in ("arrack", "liquor", "ganja", "wash")]
    if goods:
        cf.activities["possession"] = [s["trigger"] for s in goods]
    if vehicle and any(s["cls"] in ("arrack", "liquor", "ganja") for s in cf.seizures):
        cf.activities["transport"] = [cf.vehicles[0]]
    if any(s["cls"] == "marked_currency" for s in cf.seizures):
        cf.activities["sale"] = [s["trigger"] for s in cf.seizures if s["cls"] == "marked_currency"]
    if any(s["cls"] == "wash" for s in cf.seizures):
        cf.activities["manufacture_materials"] = [s["trigger"] for s in cf.seizures if s["cls"] == "wash"]
    cf.cited = [{"act": a, "section": s, "kind": "offence", "triggers": [_t(f"T:C{i}", "section", f"{s} {a}")]} for i, (a, s) in enumerate(cited)]
    return cf


# ------------------------------------------------------------------------------------------------ hard rule
def test_index_entries_are_verified_records():
    idx = StatuteIndex()
    assert len(idx.entries) > 50
    for e in idx.entries.values():
        assert e["text"] and e["sha256_text"] and e["source"]["url"].startswith("https://")
        assert e["fetched"]
    assert idx.lookup("CrPC, 1973", "161") is None            # listed as not verified → not indexed
    assert any("CrPC" in nv["act"] for nv in idx.not_verified)


def test_map_entries_all_resolve_to_index(engine):
    for e in engine.map["entries"]:
        ok, why = engine.index.verify(e["act"], e["section"])
        assert ok, (e["id"], why)
        assert engine.index.get(e["index_id"])["act"] == e["act"]


def test_every_emitted_section_is_in_index_over_all_shapes(engine):
    shapes = [("2021-03-26", [("liquor", 480, "bottles")], True, 1), ("2025-01-21", [("ganja", 2.5, "kg")], True, 4),
              ("2022-05-05", [("arrack", 12, "L"), ("marked_currency", 200, "INR")], False, 2), ("2026-02-02", [("wash", 500, "L"), ("arrack", 5, "L")], False, 1),
              ("2024-07-01", [("ganja", 25, "kg")], True, 3), ("2023-12-31", [("arrack", 20, "L")], True, 1)]
    for date, seiz, veh, n in shapes:
        res = engine.suggest(make_facts(date, seiz, veh, n))
        assert res["suggestions"], (date, seiz)
        for s in res["suggestions"]:
            ok, why = engine.index.verify(s["act"], s["section"])
            assert ok, (s["citation"], why)
            assert engine.index.get(s["index_id"]) is not None
            assert s["source_url"] and s["statute_passage"] and s["reason_te"] and s["triggering_facts"]
        assert res["refused_unverified"] == []


def test_engine_refuses_unindexed_map_entry(engine):
    """Inject map entries pointing at sections that are NOT in the verified index: the engine must refuse them."""
    bad_map = copy.deepcopy(engine.map)
    bad_map["entries"].append({"id": "BAD1", "act": "CrPC, 1973", "section": "161", "index_id": "CRPC_1973:161", "tier": "core", "role": "procedural",
                               "when": {"substance": ["arrack"]}, "reason_en": "x", "reason_te": "x", "passage_hint": "x"})
    bad_map["entries"].append({"id": "BAD2", "act": "A.P. Prohibition Act, 1995", "section": "7(1)(a)", "index_id": "APPA_1995:7", "tier": "core", "role": "penalty",
                               "when": {"substance": ["arrack"]}, "reason_en": "x", "reason_te": "x", "passage_hint": "x"})
    bad_map["entries"].append({"id": "BAD3", "act": "A.P. Excise Act, 1968", "section": "999", "index_id": "APEA_1968:999", "tier": "core", "role": "penalty",
                               "when": {"substance": ["arrack"]}, "reason_en": "x", "reason_te": "x", "passage_hint": "x"})
    bad = LegalEngine(engine.index, bad_map)
    res = bad.suggest(make_facts("2022-01-10", [("arrack", 10, "L")]))
    emitted = {(s["act"], s["section"]) for s in res["suggestions"]}
    assert ("CrPC, 1973", "161") not in emitted
    assert ("A.P. Prohibition Act, 1995", "7(1)(a)") not in emitted
    assert ("A.P. Excise Act, 1968", "999") not in emitted
    assert {r["map_entry"] for r in res["refused_unverified"]} == {"BAD1", "BAD2", "BAD3"}
    assert ("A.P. Prohibition Act, 1995", "7A") in emitted      # the good entries still come through


def test_sub_clause_verification():
    idx = StatuteIndex()
    assert idx.verify("A.P. Excise Act, 1968", "34(a)") == (True, "verified")
    assert idx.verify("NDPS Act, 1985", "20(b)(ii)(B)")[0]
    assert not idx.verify("A.P. Prohibition Act, 1995", "7(1)(a)")[0]        # s.7 has no sub-clauses
    assert not idx.verify("NDPS Act, 1985", "20(z)")[0]
    assert split_section("20(b)(ii)(B)") == ("20", ["b", "ii", "B"])
    assert split_section("52A") == ("52A", [])


# ------------------------------------------------------------------------------------------------ era switch
def test_era_switch_on_1_july_2024(engine):
    old = engine.suggest(make_facts("2024-06-30", [("arrack", 10, "L"), ("marked_currency", 100, "INR")], n_accused=2))
    new = engine.suggest(make_facts("2024-07-01", [("arrack", 10, "L"), ("marked_currency", 100, "INR")], n_accused=2))
    acts_old = {s["act"] for s in old["suggestions"]}
    acts_new = {s["act"] for s in new["suggestions"]}
    assert old["era"] == "old" and new["era"] == "new"
    assert "IPC, 1860" in acts_old and "BNS, 2023" not in acts_old and "BNSS, 2023" not in acts_old
    assert "BNS, 2023" in acts_new and "BNSS, 2023" in acts_new and "IPC, 1860" not in acts_new
    assert "CrPC, 1973" not in acts_old                      # not verified → never emitted, note instead
    assert old["notes"] and "CrPC" in old["notes"][0]["text"]
    assert not new["notes"]
    # the state acts do not depend on the era
    for a in ("A.P. Excise Act, 1968", "A.P. Prohibition Act, 1995"):
        assert a in acts_old and a in acts_new


def test_consistency_era_mismatch_flags(engine):
    cf = make_facts("2025-03-03", [("liquor", 48, "bottles")], True, 1, cited=[("IPC, 1860", "420"), ("CrPC, 1973", "161"), ("A.P. Excise Act, 1968", "34(a)")])
    res = engine.suggest(cf)
    chk = check_case(cf, res, engine.index)
    kinds = {(f["act"], f["section"]): f["type"] for f in chk["flags"]}
    assert kinds[("IPC, 1860", "420")] == "era_mismatch"
    assert kinds[("CrPC, 1973", "161")] == "era_mismatch"
    assert ("A.P. Excise Act, 1968", "34(a)") not in kinds
    assert all(f["text_en"].startswith("For officer/prosecutor review") for f in chk["flags"])
    cf2 = make_facts("2023-03-03", [("liquor", 48, "bottles")], True, 1, cited=[("BNSS, 2023", "180"), ("A.P. Prohibition Act, 1995", "7(1)(a)"), ("A.P. Excise Act, 1968", "37")])
    chk2 = check_case(cf2, engine.suggest(cf2), engine.index)
    kinds2 = {(f["act"], f["section"]): f["type"] for f in chk2["flags"]}
    assert kinds2[("BNSS, 2023", "180")] == "era_mismatch"
    assert kinds2[("A.P. Prohibition Act, 1995", "7(1)(a)")] == "cited_not_in_verified_index"
    assert kinds2[("A.P. Excise Act, 1968", "37")] == "cited_but_unsupported"
    assert kinds2[("A.P. Prohibition Act, 1995", "8(b)")] == "supported_but_not_cited"


# ------------------------------------------------------------------------------------------------ NDPS quantity bands
@pytest.mark.parametrize("grams,band,section", [
    (0.0, "small", "20(b)(ii)(A)"), (999.0, "small", "20(b)(ii)(A)"), (999.99, "small", "20(b)(ii)(A)"),
    (1000.0, "intermediate", "20(b)(ii)(B)"), (1000.01, "intermediate", "20(b)(ii)(B)"), (19999.0, "intermediate", "20(b)(ii)(B)"),
    (20000.0, "intermediate", "20(b)(ii)(B)"), (20000.01, "commercial", "20(b)(ii)(C)"), (40000.0, "commercial", "20(b)(ii)(C)"),
])
def test_ganja_quantity_bands_at_boundaries(engine, grams, band, section):
    assert engine.ganja_band(grams) == band
    cf = make_facts("2025-05-05", [("ganja", grams, "g")], vehicle=True)
    res = engine.suggest(cf)
    ndps20 = [s for s in res["suggestions"] if s["act"] == "NDPS Act, 1985" and s["section"].startswith("20")]
    assert [s["section"] for s in ndps20] == [section]
    assert ndps20[0]["quantity_band"]["band"] == band
    assert ndps20[0]["quantity_band"]["notification_index_id"] == "NDPS_SO1055E_2001:ganja"
    secs = {s["section"] for s in res["suggestions"] if s["act"] == "NDPS Act, 1985"}
    assert {"8(c)", "60", "49"} <= secs                        # prohibition, confiscation (vehicle → 60(3)), stop-and-search


def test_band_thresholds_come_from_verified_notification(engine):
    q = engine.index.quantity_bands("NDPS_SO1055E_2001:ganja")
    assert q["small_grams"] == 1000 and q["commercial_grams"] == 20000
    assert engine.ganja_small_g == q["small_grams"] and engine.ganja_commercial_g == q["commercial_grams"]
    e = engine.index.get("NDPS_SO1055E_2001:ganja")
    assert "Ganja" in e["text"] and "S.O. 1055" in e["text"]


def test_kg_units_convert_to_grams(engine):
    res = engine.suggest(make_facts("2025-05-05", [("ganja", 1.0, "kg")]))
    assert [s["section"] for s in res["suggestions"] if s["section"].startswith("20")] == ["20(b)(ii)(B)"]
    res = engine.suggest(make_facts("2025-05-05", [("ganja", 0.5, "kg")]))
    assert [s["section"] for s in res["suggestions"] if s["section"].startswith("20")] == ["20(b)(ii)(A)"]
    res = engine.suggest(make_facts("2025-05-05", [("ganja", 25, "kg")]))
    assert [s["section"] for s in res["suggestions"] if s["section"].startswith("20")] == ["20(b)(ii)(C)"]
