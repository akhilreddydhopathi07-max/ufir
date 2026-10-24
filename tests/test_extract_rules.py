"""End-to-end extraction on one dev-set case folder (GNV_2021_004): evidence offsets must point at the matched text."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.extract.rules import RuleExtractor  # noqa: E402
from src.ingest.loader import RAW_DIR, load_case  # noqa: E402


def test_evidence_offsets_are_exact():
    docs = load_case(RAW_DIR / "GNV_2021_004")
    ce = RuleExtractor().extract_case("GNV_2021_004", docs)
    by_id = {d.doc_id: d.text for d in docs}
    assert ce.facts
    for f in ce.facts:
        assert by_id[f.evidence.doc_id][f.evidence.start:f.evidence.end] == f.evidence.text
        assert 0.0 <= f.confidence <= 1.0
        assert f.status in ("auto_accepted", "needs_review")


def test_fir_core_facts():
    docs = load_case(RAW_DIR / "GNV_2021_004")
    ce = RuleExtractor().extract_case("GNV_2021_004", docs)
    vehicles = {f.normalized["canonical"] for f in ce.by_field("vehicle")}
    assert "AP21CT3884" in vehicles
    sections = {(f.normalized["act"], f.normalized["section"]) for f in ce.by_field("section")}
    assert ("A.P. Excise Act, 1968", "34(e)") in sections and ("IPC, 1860", "420") in sections
    fir = [f for f in ce.by_field("date") if f.value["event_type"] == "fir"]
    assert fir and fir[0].normalized["iso"] == "2021-03-26"
    accused = [f for f in ce.by_field("person") if f.value["role"] == "accused"]
    assert any("Kakarla" in f.value["name_as_written"] for f in accused)
    witnesses = [f for f in ce.by_field("person") if f.value["role"] == "witness"]
    assert len(witnesses) >= 2
    assert ce.station == "Gannavaram"
