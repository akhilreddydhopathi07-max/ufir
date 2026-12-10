"""P18b: names in narrative descriptions are masked without a cue, and the review lists use the fixed rules without touching the store.
All text here is INVENTED."""
import re
import sqlite3

import pytest

from src.register.mask import NAME, mask_description

PLACES = {"otherpalli", "samplepuram", "korukonda"}
NARRATIVE = ("On 09.04.2024 at about 04.45PM., in presence of SEB Inspector, Otherpalli than K.L.M.Ramesh, Sub-Inspector Special Enforcement Bureau, "
             "Otherpalli along with staff while conducting raids for Prohibition and Excise offences and when reached at clay road margin in Samplepuram "
             "Village outskirts found one female person and seized 1) Sample Strong beer – 650 ml –10 bottles, (6.5 Lts), MRP of Rs.160/-; "
             "2) Sample Brandy-180ml-03 Nips total: 13 bottles (7.04 Lts). The Excise Sub-Inspector, Ravi Kumar (L.W.1) and Suresh Babu, Head Constable drafted it.")


def test_names_in_a_narrative_are_masked_and_quantities_survive():
    out, n = mask_description(NARRATIVE, PLACES)
    for name in ("Ramesh", "K.L.M", "Ravi", "Kumar", "Suresh", "Babu"):
        assert name not in out
    assert n["description_names_masked"] >= 3 and NAME in out
    for keep in ("650 ml –10 bottles", "180ml-03 Nips", "13 bottles (7.04 Lts)", "Samplepuram", "Prohibition and Excise", "Sub-Inspector"):
        assert keep in out
    assert "Otherpalli" not in out                                    # P24: right after a title a word is masked even if it is also a village name
    assert mask_description(out, PLACES)[0] == out                    # applying the rules again changes nothing


@pytest.mark.parametrize("text", ["Sample Whisky 180 ml - 12 bottles", "5 lts of I.D. Liquor and 200 lts of F.J. Wash destroyed", "BANGALORE WHISKY 180 ML SIZE 12 BOTLES",
                                  "1) Old Sample Fine VSOP Brandy 180 ml size- 03 bottles.(Rs.130/-) TOTAL 11 bottles.",
                                  "Prohibition and Excise staff of Korukonda raided and seized 10 lts"])
def test_ordinary_descriptions_are_left_alone(text):
    assert mask_description(text, PLACES)[0] == text


def test_a_village_name_right_after_a_title_is_masked():
    """P24 decision: a name next to a title or initials is masked even if it matches a village name."""
    out = mask_description("Prohibition and Excise Sub-Inspector, Korukonda along with staff raided and seized 10 lts", PLACES)[0]
    assert out == "Prohibition and Excise Sub-Inspector, " + NAME + " along with staff raided and seized 10 lts"


@pytest.mark.parametrize("text, gone", [("seized from X.Y.Zzzzz at the spot", "Zzzzz"), ("handed over to the Sub-Inspector, Ravi Kumar for custody", "Ravi"),
                                        ("drafted by Suresh Babu, Head Constable on the spot", "Suresh"), ("in presence of mediators Ravi Kumar and staff", "Ravi"),
                                        ("auto owned by Ravi Kumar was seized", "Ravi")])
def test_cues_for_names(text, gone):
    out, n = mask_description(text, PLACES)
    assert gone not in out and NAME in out and n["description_names_masked"] >= 1


def test_review_lists_use_the_fixed_masking_and_the_store_keeps_its_text(tmp_path):
    """A store built before the fix holds a description with a name; the derived file holds the masked one; the store is not changed."""
    from src.insights import build as IB
    from src.insights.data import load
    from src.testdata.register import HEAD, TEXT_COLS
    db = tmp_path / "s.db"
    con = sqlite3.connect(db)
    con.executescript("""CREATE TABLE register_cases (case_id TEXT PRIMARY KEY, s_no INTEGER, station_code TEXT, station TEXT, district TEXT, cr_no TEXT, date TEXT, split TEXT,
        nature TEXT, litres REAL, kgs REAL, count REAL, vehicles INTEGER, lat REAL, lon REAL, locality TEXT, n_arrested INTEGER, n_to_arrest INTEGER, n_accused_named INTEGER,
        has_placeholder_id INTEGER, charge_pattern TEXT, charge_base TEXT, cites_rules INTEGER, items_json TEXT);
        CREATE TABLE documents (doc_id TEXT PRIMARY KEY, case_id TEXT, file TEXT, doc_type TEXT, language TEXT, source TEXT, n_chars INTEGER, text TEXT);
        CREATE TABLE facts (fact_id TEXT PRIMARY KEY, case_id TEXT, doc_id TEXT, field TEXT, value_json TEXT, normalized_json TEXT, confidence REAL, status TEXT, rule TEXT, validator_ok INTEGER);
        CREATE TABLE mention_links (fact_id TEXT PRIMARY KEY, person_id TEXT, case_id TEXT, role TEXT, name_as_written TEXT, method TEXT);""")
    desc = NARRATIVE.replace("Sample Brandy-180ml-03 Nips total: 13 bottles (7.04 Lts)", "Sample Brandy-180ml-03 Nips")
    text = "".join(f"{HEAD[c]}: {desc if c == 'description' else '-'}\n" for c in TEXT_COLS)
    con.execute("INSERT INTO register_cases VALUES ('AAA_2026_1',1,'AAA','Station A','District A','1/2026','2026-01-05','test','Duty Paid - Liquor',0.9,0,0,0,16.5,81.0,"
                "'Samplepuram, Samplemandal',1,0,1,0,'','',0,?)", ('[{"item": "Duty Paid - Liquor", "quantity": 0.9, "unit": "Lts"}]',))
    con.execute("INSERT INTO documents VALUES ('AAA_2026_1/register_text.txt','AAA_2026_1','register_text.txt','register','english','register',?,?)", (len(text), text))
    con.commit(); con.close()
    before = db.read_bytes()
    assert "Ramesh" in load(db, remask=False)[0].description and "Ramesh" not in load(db)[0].description
    out = IB.build(db, features=["quantity"])
    assert db.read_bytes() == before
    d = sqlite3.connect(out["out"])
    stored = d.execute("SELECT description FROM case_text").fetchall()
    spans = d.execute("SELECT spans_json FROM quantity_flags").fetchall()
    d.close()
    assert len(stored) == 1 and not re.search("Ramesh|Ravi|Suresh", stored[0][0]) and "650 ml –10 bottles" in stored[0][0] and len(spans) == 1
