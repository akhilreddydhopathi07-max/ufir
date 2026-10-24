"""Validator tests. Every input string is taken verbatim from the synthetic documents (2021–2023 dev set)."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.extract import validators as V  # noqa: E402


@pytest.mark.parametrize("text,expected", [
    ("AP 07 BX 4521", "AP07BX4521"), ("AP07BX4521", "AP07BX4521"), ("AP-07-BX-4521", "AP07BX4521"),
    ("AP 07 BX-4521", "AP07BX4521"), ("ap07bx4521", "AP07BX4521"), ("AP 07 BX 45 21", "AP07BX4521"),
    ("AP05 TA 1751", "AP05TA1751"), ("bearing No. AP 16 CE-7804, which", "AP16CE7804"), ("Vahanam AP05CQ9981 RTA", "AP05CQ9981"),
    ("ట్రాక్టర్ (AP-07-BJ-3085)", "AP07BJ3085"), ("Tata Ace mini-lorry with registration number ap21ct3884 used", "AP21CT3884"),
])
def test_vehicle_normalisation(text, expected):
    assert V.normalize_vehicle(text) == (expected, True)


def test_vehicle_rejects_bad_length():
    assert V.normalize_vehicle("AP 07 BX 45") == (None, False)
    assert V.normalize_vehicle("Cr.No 4/2021") == (None, False)


@pytest.mark.parametrize("text,expected", [
    ("61325-20520", "6132520520"), ("+91-6860765265", "6860765265"), ("88992 75417", "8899275417"),
    ("noted as +91 7205031836.", "7205031836"), ("Cell: 9876543210", "9876543210"),
])
def test_phone_normalisation(text, expected):
    assert V.normalize_phone(text) == (expected, True)


def test_phone_rejects_landline_like_and_short():
    assert V.normalize_phone("Cr.No 12/2023 dt 12-3-23") == (None, False)
    assert V.normalize_phone("1234567890") == (None, False)       # must start 6–9


@pytest.mark.parametrize("text,expected", [
    ("10 ltrs", (10.0, "L")), ("ten litres", (10.0, "L")), ("10L", (10.0, "L")), ("ten (10) ltrs", (10.0, "L")),
    ("60L illicit liquor", (60.0, "L")), ("12 Lts", (12.0, "L")), ("5 liters", (5.0, "L")), ("300L బెల్లం ఊట", (300.0, "L")),
    ("48 btls", (48.0, "bottles")), ("48 nos non-duty-paid IMFL", (48.0, "bottles")), ("36 Nos. bottles liquor", (36.0, "bottles")),
    ("twenty four bottles", (24.0, "bottles")), ("96 bottles సుంకం", (96.0, "bottles")),
    ("2 kg 500 gms", (2.5, "kg")), ("0 kg 500 gms ganjayi", (0.5, "kg")), ("40000 grams ganjayi", (40.0, "kg")),
    ("8.0 kgs ఎండు గంజాయి", (8.0, "kg")), ("2500 gms", (2.5, "kg")), ("2.5 Kgs", (2.5, "kg")),
])
def test_quantity_parsing(text, expected):
    assert V.parse_quantity(text) == (expected, True)


def test_quantity_ignores_list_numbering_and_ages():
    # "LW2 G. Peddiraju" must not become 2 grams; ages are not quantities
    assert not V.QTY_RE.search("LW2 G. Peddiraju, aged 48 yrs")
    assert V.parse_quantity("aged about 47 years") == (None, False)


def test_bottles_to_litres():
    assert V.bottles_to_litres(48, 180) == 8.64
    assert V.bottles_to_litres(480, 375) == 180.0


@pytest.mark.parametrize("text,expected", [
    ("12/03/2023", "2023-03-12"), ("12-3-23", "2023-03-12"), ("12th March 2023", "2023-03-12"), ("12.03.2023", "2023-03-12"),
    ("March 12, 2023", "2023-03-12"), ("2023-03-12", "2023-03-12"), ("dt. January 15, 2021", "2021-01-15"), ("7-8-22", "2022-08-07"),
    ("1st October 2021", "2021-10-01"), ("dated April 26, 2021", "2021-04-26"), ("తేదీ: 11/02/2021", "2021-02-11"),
])
def test_date_parsing(text, expected):
    assert V.parse_date(text) == (expected, True)


def test_date_rejects_impossible():
    assert V.parse_date("31/02/2023") == (None, False)


@pytest.mark.parametrize("text,hhmm", [("at about 2200 hours", "22:00"), ("సుమారు 0500 గంటలకు", "05:00"), ("Info recd 1415 hrs", "14:15")])
def test_time_parsing(text, hhmm):
    assert V.parse_time(text) == (hhmm, True)


@pytest.mark.parametrize("text,act,section,kind", [
    ("Sec. 34(a) of A.P. Excise Act, 1968", "A.P. Excise Act, 1968", "34(a)", "offence"),
    ("u/s 34(e) AP Excise Act", "A.P. Excise Act, 1968", "34(e)", "offence"),
    ("34(a) AP Excise Act", "A.P. Excise Act, 1968", "34(a)", "offence"),
    ("7(1)(a) AP Prohibition Act", "A.P. Prohibition Act, 1995", "7(1)(a)", "offence"),
    ("Section 20(b)(ii)(B) NDPS Act, 1985", "NDPS Act, 1985", "20(b)(ii)(B)", "offence"),
    ("273 IPC", "IPC, 1860", "273", "offence"), ("Section 420 IPC, 1860", "IPC, 1860", "420", "offence"),
    ("318(4) BNS", "BNS, 2023", "318(4)", "offence"), ("u/s 161 CrPC", "CrPC, 1973", "161", "procedural"),
    ("under Section 173 Cr.P.C.", "CrPC, 1973", "173", "procedural"), ("u/s 180 BNSS", "BNSS, 2023", "180", "procedural"),
    ("Section 193 BNSS, 2023", "BNSS, 2023", "193", "procedural"),
])
def test_section_parsing(text, act, section, kind):
    parsed, ok = V.parse_section(text)
    assert ok and parsed["act"] == act and parsed["section"] == section and parsed["kind"] == kind
    assert parsed["loose"] is False


@pytest.mark.parametrize("text,act,section", [
    ("Sec 34e AP Excise Act 1968", "A.P. Excise Act, 1968", "34(e)"),           # P5b: missing parentheses
    ("u s 34 a AP Excise Act", "A.P. Excise Act, 1968", "34(a)"),               # P5b: "u s" and spaced sub-clause
    ("section 20 b ii b ndps act 1985", "NDPS Act, 1985", "20(b)(ii)(B)"),      # P5b: lower-case, NDPS convention restored
    ("7 1 a ap prohibition act", "A.P. Prohibition Act, 1995", "7(1)(a)"),
])
def test_section_parsing_tolerates_missing_punctuation(text, act, section):
    parsed, ok = V.parse_section(text)
    assert ok and parsed["act"] == act and parsed["section"] == section
    assert parsed["loose"] is True        # the extractor lowers confidence for loose syntax


def test_date_parsing_without_comma():
    assert V.parse_date("March 12 2023") == ("2023-03-12", True)


def test_section_list_splitting():
    assert V.split_section_list("Sec. 34(e) of A.P. Excise Act, 1968, Sec. 34(a) of A.P. Excise Act, 1968, Sec. 420 of IPC, 1860") == \
        ["Sec. 34(e) of A.P. Excise Act, 1968", "Sec. 34(a) of A.P. Excise Act, 1968", "Sec. 420 of IPC, 1860"]
    assert V.split_section_list("u/s 8(c) NDPS Act r/w u/s 20(b)(ii)(B) NDPS Act r/w u/s 25 NDPS Act") == \
        ["u/s 8(c) NDPS Act", "u/s 20(b)(ii)(B) NDPS Act", "u/s 25 NDPS Act"]
    assert V.split_section_list("34(a) AP Excise Act & 7(1)(b) AP Prohibition Act & 290 IPC") == \
        ["34(a) AP Excise Act", "7(1)(b) AP Prohibition Act", "290 IPC"]


def test_name_normalisation_drops_relation_clause():
    assert V.normalize_name_for_match("Bathula Durga Rao s/o Yesu") == "bathula durga rao"
    assert V.normalize_name_for_match("KOTHA SAMBASIVA RAO, S/O KOTHA NAGARAJU") == "kotha sambasiva rao"
    assert V.normalize_name_for_match("K. Ramu") == "k ramu"
