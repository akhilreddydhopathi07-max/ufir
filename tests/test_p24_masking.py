"""P24: the importer masks descriptions with the village list taken from the register's own village and mandal columns.
A village name inside a narrative stays readable; a name next to a title or initials is masked even if it is also a village name.
Invented rows only."""
import sqlite3

from src.register import mask as M
from src.register.importer import build_case, place_words
from src.testdata.register import read_rows
from test_p18 import HEAD3, IDL, _rows, reg  # noqa: F401

NARR = ("On credible information the Sub-Inspector, Ramapuram along with staff and mediators proceeded to Sampleveedhi village of Samplemandal mandal and raided the house, "
        "where one person by name K.Ramapuram was found with 5 lts of I.D. Liquor. Later Venkata Subbaiah of Otherpalli came there and the staff seized the liquor under "
        "cover of panchanama and brought it to the station at Ramapuram for further action as per law.")
PLACES = {"sampleveedhi", "samplemandal", "otherpalli", "ramapuram"}


def test_village_names_stay_in_a_narrative_but_not_next_to_a_title_or_initials():
    out, n = M.mask_description(NARR, PLACES)
    assert "Sampleveedhi village of Samplemandal" in out and "of Otherpalli" in out and "station at Ramapuram" in out      # rule 3: village names are left alone
    assert "Sub-Inspector, Ramapuram" not in out and "Sub-Inspector, " + M.NAME in out                                      # rule 2: masked although it is a village name
    assert "K.Ramapuram" not in out                                                                                         # rule 1: initials + a village name
    assert "Venkata" not in out and "Subbaiah" not in out and "I.D. Liquor" in out and "5 lts" in out
    assert M.mask_description(out, PLACES)[0] == out                                                                        # applying the rules again changes nothing
    bare, _ = M.mask_description(NARR)                                                                                      # without the list more is masked, never less
    assert bare.count(M.NAME) > out.count(M.NAME) and "Otherpalli" not in bare


def test_importer_takes_the_village_list_from_the_registers_own_columns(tmp_path):
    openpyxl = __import__("pytest").importorskip("openpyxl")
    rows = _rows()
    rows[0][9] = NARR                                                             # the description cell of the first case
    rows[9][7] = "A-1 -  Test Accused-905, R/o Ramapuram (V), Samplemandal (M).\n\n"        # Ramapuram is a village in the accused column of another row
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["TEST DATA (invented for unit tests)"]); ws.append([None]); ws.append(HEAD3); ws.append([None] * 17)
    for r in rows:
        ws.append(r)
    ws.append(["\xa0"] * 6 + ["Total:-"] + ["\xa0"] * 4 + ["0", "0", "0", "0", "\xa0", "\xa0"])
    wb.save(tmp_path / "r.xlsx")
    rs, _ = read_rows(tmp_path / "r.xlsx")
    places = place_words(rs)
    assert {"sampleveedhi", "samplemandal", "otherpalli", "ramapuram", "eluru", "nuzvid"} <= places and "accused" not in places and "test" not in places
    ce, docs, reg_, n = build_case(rs[0], places)
    text = " ".join(d.text for d in docs)
    assert "Sampleveedhi village of Samplemandal" in text and "station at Ramapuram" in text and "K.Ramapuram" not in text and "Venkata" not in text
    assert n["description_names_masked"] >= 3
    text0 = " ".join(d.text for d in build_case(rs[0])[1])                        # the old call, without the list, still works and masks more
    assert text0.count(M.NAME) > text.count(M.NAME)
    from src.register.importer import import_register
    db = tmp_path / "s.db"
    import_register(tmp_path / "r.xlsx", db)
    con = sqlite3.connect(db)
    stored = " ".join(r[0] for r in con.execute("SELECT text FROM documents"))
    con.close()
    assert "station at Ramapuram" in stored and "K.Ramapuram" not in stored and "Venkata" not in stored and "Subbaiah" not in stored
