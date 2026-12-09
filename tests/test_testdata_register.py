"""P12: the register adapter, on a small invented workbook (no Department data is used in tests)."""
import datetime as dt

import pytest

openpyxl = pytest.importorskip("openpyxl")

from src.testdata.p12_run import reference_sections
from src.testdata.register import STATION_CODES, build_documents, parse_accused, parse_items, read_rows

HEAD3 = ["S.No", "Name of the Proh. & Excise Station, District", "Crime No, Date & Time", "Place of Offence", "Nature of the Crime", "Section of Law",
         "Detected by", "Name & Address of the Persons", None, "Contraband seized", None, "Contraband volume seized", None, None, "No.of vehicles",
         "Lat & Long", None]
HEAD4 = [None] * 7 + ["Arrested", "To be arrested", "Description", "Itemized seizures", "(in Ltrs)", "(in Kgs)", "(in No.)", None, "Latitude", "Longitude"]
ROWS = [
    [1, "ELURU\nEluru District", "12/2025\n03-01-2025", "-, -, -, Sampleveedhi, Eluru", "Illicitly Distilled - Liquor",
     "u/s 7-B r/w 8-B of AP Prohibition Act, 1995", "SHO, ELURU", "A-1 -  Test Accused-901, R/o Sampleveedhi (V), Eluru (M).\n\n", "",
     "5 ltrs of ID Liquor seized", "Illicitly Distilled - Liquor : 5.000 Lts", 5, 0, 0, 0, 16.71, 81.10],
    [2, "ELURU\nEluru District", "1204/2026\n15-02-2026", "-, -, -, Sampleveedhi, Eluru", "Fermented Jaggery Wash",
     "u/s - r/w 7 (B) r/w 8(B) of AP Prohibition Act, 1995 & 34(a) r/w 34(1)(i) of AP Excise Act, 1968", "SHO, ELURU", "",
     "A-1 -  Test Accused-901, R/o Sampleveedhi (V), Eluru (M).\n\nA-2 -  Test Accused-902, R/o Other Place (V), Eluru (M).\n\n",
     "200 ltrs of FJ wash destroyed", "Fermented Jaggery Wash : 200.000 Lts, Black Jaggery : 2.500 Kgs", 200, 2.5, 0, 1, 16.72, 81.11],
]


@pytest.fixture()
def book(tmp_path):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "sample"
    ws.append(["TEST DATA FOR THE PURPOSE OF DEMO"]); ws.append([None]); ws.append(HEAD3); ws.append(HEAD4)
    for r in ROWS:
        ws.append(r)
    ws.append(["\xa0"] * 6 + ["Total:-"] + ["\xa0"] * 4 + ["205.000", "2.5", "0", "1", "\xa0", "\xa0"])
    p = tmp_path / "register.xlsx"
    wb.save(p)
    return p


def test_read_rows_excludes_total_and_parses_columns(book):
    rows, meta = read_rows(book)
    assert len(rows) == 2 and meta["total_row"]["litres"] == 205.0
    a, b = rows
    assert (a.station, a.district, a.cr_no, a.date) == ("ELURU", "Eluru", "12/2025", dt.date(2025, 1, 3))
    assert a.case_id == "ELR_2025_012" and b.case_id == "ELR_2026_1204"
    assert (a.split, b.split) == ("dev", "test")
    assert sum(r.litres for r in rows) == meta["total_row"]["litres"]
    assert len(a.arrested) == 1 and len(b.to_arrest) == 2 and b.vehicles == 1
    assert [i["unit"] for i in b.items] == ["Lts", "Kgs"]


def test_accused_and_item_cells():
    acc = parse_accused("A-1 -  Test Accused-5, R/o Some Village (V), Some Mandal (M).\n\nA-2 -  Test Accused-6, R/o X (V), Y Z (M).\n\n")
    assert [(x["idx"], x["name"], x["village"], x["mandal"]) for x in acc] == [(1, "Test Accused-5", "Some Village", "Some Mandal"), (2, "Test Accused-6", "X", "Y Z")]
    assert parse_accused("Un-Known") == [] and parse_accused("UDC") == []
    assert parse_items("Duty Paid - Liquor : 1.800 Lts") == [{"item": "Duty Paid - Liquor", "quantity": 1.8, "unit": "Lts"}]


def test_documents_keep_cells_verbatim_and_separate(book):
    rows, _ = read_rows(book)
    text_doc, cells_doc, spans = build_documents(rows[1])
    for col, (doc_id, s, e) in spans.items():
        doc = text_doc if doc_id == text_doc.doc_id else cells_doc
        raw = rows[1].raw[col]
        assert doc.text[s:e] == ("" if raw is None else str(raw))
    # the extractor's document never contains the answer columns
    assert "Itemized seizures" not in text_doc.text and "Nature of the Crime" not in text_doc.text and "Latitude" not in text_doc.text
    assert "Section of Law" in text_doc.text and text_doc.language == "english" and text_doc.doc_type == "register"


def test_station_codes_do_not_collide_with_the_synthetic_register():
    from src.ingest.jurisdiction import JURISDICTIONS, load_jurisdictions
    assert len(set(STATION_CODES.values())) == 14
    assert not set(STATION_CODES.values()) & set(load_jurisdictions(JURISDICTIONS)["by_code"])


@pytest.mark.parametrize("cell, expected, has_rule", [
    ("u/s 7-B r/w 8-B of AP Prohibition Act, 1995", {("A.P. Prohibition Act, 1995", "7"), ("A.P. Prohibition Act, 1995", "8")}, False),
    ("u/s - r/w 7 (B) r/w 8(B), 7B r/w 8A of AP Prohibition Act, 1995", {("A.P. Prohibition Act, 1995", "7"), ("A.P. Prohibition Act, 1995", "8")}, False),
    ("u/s 34(a) r/w 34(1)(i) of AP Excise Act, 1968 & 7-B r/w 8-B of AP Prohibition Act, 1995",
     {("A.P. Excise Act, 1968", "34"), ("A.P. Prohibition Act, 1995", "7"), ("A.P. Prohibition Act, 1995", "8")}, False),
    ("u/s 34(a) r/w 34(1)(i) of AP Excise Act, 1968 & Rule 13 of The Andhra Pradesh Excise (Import, Export and Transport of Indian Made Foreign "
     "Liquor and Forieng Liquor - Permits) Rules, 2005", {("A.P. Excise Act, 1968", "34")}, True),
    ("u/s 8(c) r/w 20(b)(ii)(C) of NDPS Act, 1985", {("NDPS Act, 1985", "8"), ("NDPS Act, 1985", "20")}, False),
])
def test_reference_sections_number_level(cell, expected, has_rule):
    assert reference_sections(cell) == (expected, has_rule)
