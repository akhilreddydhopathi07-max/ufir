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


def test_case_insensitive_and_punctuation_free_extraction():
    """P5b: the same FIR lower-cased and with commas/parentheses removed must still yield the accused, with lower
    confidence (review queue), never with a silently wrong name."""
    import copy
    docs = load_case(RAW_DIR / "GNV_2021_004")
    fir = next(d for d in docs if d.doc_type == "fir")
    ex = RuleExtractor()
    clean = {f.value["name_as_written"].lower() for f in ex.extract_document(fir) if f.field == "person" and f.value["role"] == "accused"}
    low = copy.copy(fir)
    low.text = fir.text.lower()
    facts = ex.extract_document(low)
    accused = [f for f in facts if f.field == "person" and f.value["role"] == "accused"]
    assert {f.value["name_as_written"] for f in accused} == clean
    assert all("no_capitalisation" in (f.value.get("confidence_penalties") or {}) for f in accused)
    nop = copy.copy(fir)
    nop.text = fir.text.replace(",", " ").replace("(", " ").replace(")", " ")
    facts = ex.extract_document(nop)
    assert {f.value["name_as_written"].lower() for f in facts if f.field == "person" and f.value["role"] == "accused"} == clean
    sections = {(f.normalized["act"], f.normalized["section"]) for f in facts if f.field == "section" and f.normalized.get("kind") == "offence"}
    assert ("A.P. Excise Act, 1968", "34(e)") in sections


def test_authoritative_station_from_folder():
    docs = load_case(RAW_DIR / "GNV_2021_004")
    ce = RuleExtractor().extract_case("GNV_2021_004", docs)
    assert ce.station == "Gannavaram" and ce.district == "Krishna"


# ---- P5c: narrative decoy seizures (quantity not stated). Sentences are written for the test, not copied from test cases.
def _doc(text, doc_type="fir", case_id="TST_2022_001", file="01_fir.txt"):
    from src.ingest.loader import Document
    return Document(doc_id=f"{case_id}/{file}", case_id=case_id, file=file, doc_type=doc_type, language="en", source="typed", text=text)


def test_narrative_decoy_purchase_records_seizure_without_quantity():
    text = ("On 5th May 2022, acting on information that ID arrack was being sold at Kothapalem, I organised a decoy operation. "
            "The decoy purchased liquor with marked currency and at about 1900 hours we apprehended the seller.")
    facts = [f for f in RuleExtractor().extract_document(_doc(text)) if f.field == "seizure"]
    items = {f.value["item"]: f for f in facts}
    assert "ID arrack (sold to decoy)" in items and "marked currency notes" in items
    arr = items["ID arrack (sold to decoy)"]
    assert arr.value["quantity"] is None and arr.normalized["quantity"] is None      # never a guessed number
    assert arr.value["quantity_status"] == "not stated in document"
    assert arr.status == "auto_accepted" and arr.rule == "narrative_decoy_purchase"
    assert text[arr.evidence.start:arr.evidence.end] == arr.evidence.text


def test_generic_liquor_without_arrack_context_goes_to_review():
    text = "Sample of liquor sold to the decoy forwarded to the Chemical Examiner."
    facts = [f for f in RuleExtractor().extract_document(_doc(text, "case_diary", file="02_case_diary_1.txt")) if f.field == "seizure"]
    assert len(facts) == 1 and facts[0].value["item"] == "liquor bottles (sold to decoy)" and facts[0].status == "needs_review"


def test_telegraphic_quantity_line_is_not_duplicated():
    text = "Seized: 3 liters ID arrack sold to the decoy and Rs. 200/- in marked currency notes."
    facts = [f for f in RuleExtractor().extract_document(_doc(text)) if f.field == "seizure"]
    assert sorted((f.value["item"], f.value["quantity"]) for f in facts) == [("ID arrack", 3.0), ("marked currency notes", 200.0)]


def test_telugu_decoy_purchase_and_sample_reference():
    fir = ("తేదీ 05.05.2022 న Kothapalem వద్ద నాటుసారా అక్రమ విక్రయం జరుగుతున్నట్లు సమాచారం అందడంతో డికాయ్ ఆపరేషన్ నిర్వహించాము. "
           "డికాయ్ వ్యక్తి ద్వారా గుర్తు పెట్టిన కరెన్సీ నోట్లు ఇచ్చి కొనుగోలు చేయించగా సారా విక్రయించగా పట్టుకున్నాము.")
    items = {f.value["item"] for f in RuleExtractor().extract_document(_doc(fir)) if f.field == "seizure"}
    assert items == {"ID arrack (sold to decoy)", "marked currency notes"}
    cd = "స్వాధీనం చేసుకున్న డికాయ్‌కు విక్రయించిన నాటుసారా నమూనాను రసాయన పరీక్షకు పంపాము."
    items = {f.value["item"] for f in RuleExtractor().extract_document(_doc(cd, "case_diary", file="02_case_diary_1.txt")) if f.field == "seizure"}
    assert items == {"ID arrack (sold to decoy)"}


def test_narrative_facts_are_numbered_after_existing_facts():
    """Fact ids that existed before P5c must not move: narrative facts are numbered after all base facts of the case."""
    fir = _doc("Cr.No. 1/2022. The decoy vyakti purchased saara with marked notes. Accused: (A1) Ravi Kumar s/o Ramaiah.")
    cd = _doc("CASE DIARY. Sample of naatu saara sold to decoy sent to Chemical Examiner.", "case_diary", file="02_case_diary_1.txt")
    ce = RuleExtractor().extract_case("TST_2022_001", [fir, cd])
    narr = [f for f in ce.facts if f.rule.startswith("narrative_decoy") or f.rule.startswith("narrative_sold")]
    base = [f for f in ce.facts if f not in narr]
    assert narr and max(int(f.fact_id.split(":F")[1]) for f in base) < min(int(f.fact_id.split(":F")[1]) for f in narr)
