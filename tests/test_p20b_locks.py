"""Locks for the three arrest-form rules agreed in P20b. They hold without the Department's blank forms: they read the committed
form maps (the text u-FIR puts into each form), the builders and the service, on invented rows only.

  1. every narrative sentence that carries register values ends with the draft mark;
  2. the offence wording comes from the register's offence type and the charged sections, never from the form's blanket list;
  3. arrest forms are offered only for an accused listed as arrested, and the s.35(3) notice only for one listed as to be arrested.
"""
import json
import re
import sqlite3

from src.forms import docx_fill as DF
from src.forms import more as MF
from test_p18 import reg  # noqa: F401  (invented register)

ARREST = ("grounds47", "intimation48", "remand")
BLANKET = "illegal possession, manufacture, transportation and sale"
PLACE = re.compile(r"\{[a-z]\.[a-z_0-9]+\}")


def _texts(form):
    spec = json.load(open(DF.MAPS / f"{form}.json", encoding="utf-8"))
    out = []
    for s in spec["slots"]:
        out += [s["t"]] if "t" in s else []
        out += [x for x in s.get("lines", []) if isinstance(x, str)]
        out += [b for _, b in s.get("sub", [])]
    return spec, out


def _strings(x):
    if isinstance(x, str):
        yield x
    elif isinstance(x, dict):
        for v in x.values():
            yield from _strings(v)
    elif isinstance(x, list):
        for v in x:
            yield from _strings(v)


_REG = {}


def _con():
    return sqlite3.connect(_REG["db"])


def _cid():
    return _REG["ids"][1]


def test_rule_0_fixture(reg):  # noqa: F811
    _REG.update(db=reg["db"], ids=reg["ids"])


def test_rule_1_narrative_sentences_with_register_values_carry_the_draft_mark():
    assert MF.DRAFT_MARK == "[draft, officer to complete]"
    for form in ARREST:
        spec = json.load(open(DF.MAPS / f"{form}.json", encoding="utf-8"))
        narrative = [s for s in _strings(spec["slots"]) if PLACE.search(s) and re.search(r"\b(inform you|has been arrested|arrested without|offence recorded as|under Sec\.|Hon.ble Court)", s)]
        assert narrative, form
        for s in narrative:
            assert MF.DRAFT_MARK in s, (form, s[:60])
        # the account of how the detection was made is never pre-filled, in any of the three
        fields = {f["key"]: f for f in (MF.build_grounds47, MF.build_intimation48, MF.build_remand)[ARREST.index(form)].__call__(_con(), _cid(), 1)["fields"]}
        for k, f in fields.items():
            if k.endswith(".narrative"):
                assert f["status"] == "never" and not f.get("value")


def test_rule_2_offence_wording_is_the_registers_never_the_blanket_list():
    con = _con()
    for form, build in (("grounds47", MF.build_grounds47), ("intimation48", MF.build_intimation48), ("remand", MF.build_remand)):
        spec = json.load(open(DF.MAPS / f"{form}.json", encoding="utf-8"))
        assert BLANKET in spec["leftovers"] or form == "remand"                  # the blanket list is named as a leftover to remove
        for s in _strings(spec["slots"]):
            assert BLANKET not in s, form
        f = build(con, _cid(), 1)
        by = {x["key"]: x for x in f["fields"]}
        sec = next(v for k, v in by.items() if k.endswith(".sections"))
        assert sec["status"] == "filled" and "charged by the officer" in sec["label"] and sec["source"]
        if form != "remand":
            off = next(v for k, v in by.items() if k.endswith(".offence"))
            assert off["value"] == "Illicitly Distilled - Liquor" and "register column" in off["source"]
            assert any("offence recorded as {" + off["key"] + "}" in s for s in _strings(spec["slots"])), form
        text = DF.docx_text(DF.render(f, "TEST")["docx"])
        assert BLANKET not in text
    con.close()


def test_rule_3_who_each_form_is_offered_for(reg):  # noqa: F811
    S, con = reg["S"], _con()
    arrested, todo = reg["ids"][1], reg["ids"][8]
    for form in ARREST:
        assert MF.offered(form, "Arrested") and not MF.offered(form, "To be arrested") and not MF.offered(form, None)
        assert MF.BUILDERS[form](con, arrested, 1) is not None and MF.BUILDERS[form](con, todo, 1) is None
    assert MF.offered("notice35", "To be arrested") and not MF.offered("notice35", "Arrested") and not MF.offered("notice35", None)
    assert MF.build_notice35(con, todo, 1) is not None and MF.build_notice35(con, arrested, 1) is None
    con.close()
    u = reg["si"]
    offered = lambda cid: {f["form"] for f in S.more_forms(u, cid)["forms"] if f["accused"]}      # noqa: E731
    assert offered(arrested) == set(ARREST) and offered(todo) == {"notice35"}
    assert S.more_form_preview(u, "notice35", arrested, 1).get("error") and S.more_form_preview(u, "remand", todo, 1).get("error")
    rows = {(r["form"], r["applies"]) for r in S.document_checklist(u, todo)["rows"]}
    assert ("notice35", True) in rows and all((f, False) in rows for f in ARREST)
