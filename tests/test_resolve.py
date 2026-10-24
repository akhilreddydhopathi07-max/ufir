"""Normaliser, phonetic key and resolver tests with real spelling variants from the synthetic documents."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.resolve.normalise import normalise_name, phonetic_key  # noqa: E402
from src.resolve import resolver as R  # noqa: E402


@pytest.mark.parametrize("variants", [
    ["Venkatesh", "Venkatesu", "Venkatesam", "వెంకటేష్"],
    ["Ramu", "Ramudu", "Rama Rao", "Ramaiah", "రాము"],
    ["Lakshmaiah", "Lakshmayya", "Laxmaiah", "లక్ష్మయ్య"],
    ["Subbarao", "Subba Rao", "Subbarayudu", "Subbu", "సుబ్బారావు"],
    ["Kondaiah", "Kondayya", "Konda", "కొండయ్య"],
    ["Koteswara Rao", "Koti", "Koteswararao", "కోటేశ్వరరావు"],
    ["Durga Rao", "Durgarao", "దుర్గారావు"],
    ["Anjaneyulu", "Anjaiah", "Anji", "ఆంజనేయులు"],
    ["Peddi Raju", "Peddiraju", "పెద్దిరాజు"],
    ["Bhaskar", "Bhaskara Rao", "భాస్కర్"],
])
def test_variants_share_phonetic_key(variants):
    keys = {normalise_name(v).joined_key for v in variants}
    assert len(keys) == 1, keys


def test_aspirates_and_vowels_collapse():
    assert phonetic_key("Bhaskar") == phonetic_key("Baskar")
    assert phonetic_key("Sathyanarayana") == phonetic_key("Satyanarayana")
    assert phonetic_key("Veeraiah") == phonetic_key("Veerayya")
    assert phonetic_key("Wenkatesh") == phonetic_key("Venkatesh")


def test_distinct_names_keep_distinct_keys():
    assert phonetic_key("Ramu") != phonetic_key("Ravi")
    assert phonetic_key("Nagaraju") != phonetic_key("Naresh")
    assert phonetic_key("Kotha") != phonetic_key("Kondru")


def test_initials_and_order():
    k = normalise_name("K. Ramu")
    assert k.initials == ["k"] and k.tokens == ["ramu"]
    assert normalise_name("Kotha Ramu").keys == ["kot", "ram"]
    a, b = normalise_name("Kotha Ramu"), normalise_name("Ramu Kotha")
    assert set(a.keys) == set(b.keys)
    te = normalise_name("చ. భాస్కర్")
    assert te.initials == ["c"] and te.keys == ["baskar"]


def test_alias_and_relation_clause_are_split_off():
    p = normalise_name("Kotha Ramu @ Pandu")
    assert p.tokens == ["kotha", "ramu"] and p.alias == "pandu"
    q = normalise_name("Bathula Durga Rao s/o Yesu")
    assert q.tokens == ["bathuladurgarao"] or q.tokens == ["bathula", "durgarao"]


def _m(name, role="accused", case="TNL_2021_001", doc="TNL_2021_001/01_fir.txt", **kw):
    parts = normalise_name(name)
    m = R.Mention(fact_id=f"{case}:{name}", case_id=case, doc_id=doc, name=name, role=role, parts=parts,
                  alias=kw.get("alias") or parts.alias, relation_name=kw.get("relation_name"), relation_type=kw.get("relation_type"),
                  relation_parts=normalise_name(kw["relation_name"]) if kw.get("relation_name") else None,
                  gender={"s/o": "M", "w/o": "F", "d/o": "F"}.get(kw.get("relation_type")), age=kw.get("age"), village=kw.get("village"),
                  station=case.split("_")[0], district=kw.get("district", "Guntur"), year=int(case.split("_")[-2]),
                  phones=set(kw.get("phones", ())), vehicles=set(kw.get("vehicles", ())), span=kw.get("span", (0, 1)))
    return m


def test_initials_vs_full_name_scores_auto_merge_with_support():
    a = _m("K. Ramu", relation_name="Narayana", village="burripalem", case="TNL_2021_001")
    b = _m("Kotha Ramu", relation_name="Narayana", village="burripalem", case="PNR_2022_003")
    f = R.features(a, b)
    assert f["name"] >= 0.9 and R.cannot_link(a, b, f) is None
    assert R.score(f) >= R.T_AUTO


def test_gender_and_age_constraints():
    a = _m("Kotha Ramu", relation_type="s/o", relation_name="Narayana", case="TNL_2021_001")
    b = _m("Kotha Ramu", relation_type="w/o", relation_name="Narayana", case="TNL_2022_001")
    assert R.cannot_link(a, b) == "gender_conflict"
    c = _m("Kotha Ramu", age=25, case="TNL_2021_001")
    d = _m("Kotha Ramu", age=50, case="TNL_2023_001")
    assert R.cannot_link(c, d) == "impossible_age"
    e = _m("Kotha Ramu", age=25, case="TNL_2021_001")
    g = _m("Kotha Ramu", age=29, case="TNL_2025_001")    # 4 years later, 4 years older: consistent
    assert R.cannot_link(e, g) is None and R.features(e, g)["age"] == 1.0


def test_role_gate_blocks_auto_merge_but_allows_review():
    acc = _m("Ganta Peddi Raju", role="accused", case="TNL_2021_001", village="ganapavaram")
    wit = _m("Ganta Peddi Raju", role="witness", case="GNT_E_2022_003", village="ganapavaram")
    assert R.role_gated(acc, wit)
    res = R.resolve([acc, wit])
    assert res.mention_cluster[0] != res.mention_cluster[1]
    assert res.review_queue and res.review_queue[0]["reason"].startswith("role_gate")


def test_two_accused_in_same_document_never_merge():
    a = _m("Kotha Ramu", span=(10, 20), accused_index=1)
    b = _m("Kotha Ravi", span=(40, 50), accused_index=2)
    a.accused_index, b.accused_index = 1, 2
    assert R.cannot_link(a, b) == "different_accused_in_same_document"


def test_context_cannot_replace_the_name():
    a = _m("Bathula Ravi", village="undur", vehicles={"AP05CQ9981"}, case="KKD_2023_006")
    b = _m("Nagaraju", village="undur", vehicles={"AP05CQ9981"}, case="PDP_2025_007")
    res = R.resolve([a, b])
    assert res.mention_cluster[0] != res.mention_cluster[1]
    assert any(q["reason"] == "context_strong_but_name_weak" for q in res.review_queue)
