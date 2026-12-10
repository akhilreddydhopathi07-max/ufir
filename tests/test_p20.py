"""P20: charging practice, the rules assistant, six more Department forms, the case file and the document checklist.
Everything runs on INVENTED rows and invented statute text; no Department data and none of the Department's files are needed
(where the blank forms are present the forms are filled in place, elsewhere the rebuilt layout is used)."""
import datetime as dt
import io
import json
import os
import re
import sqlite3
import warnings
import zipfile

import pytest

from src.insights import charging, registry
from test_p18 import DPL, IDL, WASH, case, reg  # noqa: F401

D = dt.date


# ------------------------------------------------------------------------------------------------ charging practice
def _practice_cases():
    cs = []
    for i in range(40):
        c = case(f"AAA_{i}", D(2025, 1, 1) + dt.timedelta(days=i), IDL, litres=5.0)
        c.charge_pattern = "PA 7B r/w 8B" if i % 4 else "PA 7A r/w 8(e)"
        cs.append(c)
    for i in range(40, 70):
        c = case(f"BBB_{i}", D(2025, 3, 1) + dt.timedelta(days=i), DPL, litres=2.0)
        c.charge_pattern = "EA 34(a)"
        cs.append(c)
    rare = case("AAA_99", D(2025, 6, 1), WASH)
    rare.charge_pattern = "PA 13(b)"
    return cs + [rare]


def test_charging_classes_baseline_and_model():
    cs = _practice_cases()
    cl = charging.classes_from(cs)
    assert cl == {"PA 7B r/w 8B", "PA 7A r/w 8(e)", "EA 34(a)"} and charging.label(cs[-1], cl) == "other"       # a pattern seen once is "other"
    base = charging.baseline(cs, cl, by_station=False)
    assert base(cs[0])[0][0] == "PA 7B r/w 8B" and base(cs[45])[0] == ("EA 34(a)", 1.0)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        m = charging.fit(cs, cl, "tree", 3, with_station=False)
        top = charging.top(m, [cs[1], cs[45]], False)
        assert top[0][0][0] == "PA 7B r/w 8B" and top[1][0][0] == "EA 34(a)" and abs(sum(s for _, s in top[0]) - 1) < 1e-6
        acc = charging.accuracy(top, ["PA 7B r/w 8B", "EA 34(a)"])
        assert acc["top1"] == 2 and acc["top1_pct"] == 100.0
        oof = charging.out_of_fold(cs, cl, "tree", 3, False)
        assert len(oof) == len(cs) and all(p for p in oof)
        sel = charging.select(cs[:50], cs[50:], cl, False)
    assert sel["chosen"]["kind"] in ("tree", "logreg") and len(sel["grid"]) == 6
    assert charging.share_of_charged([("a", 0.9), ("b", 0.1)], "b") == 0.1 and charging.share_of_charged([("a", 1.0)], "z") == 0.0
    assert "not a legal opinion" in charging.NOTE
    for c in cs:                                             # P20b: two ways of writing one charge are one practice at section level
        c.charge_base = "EA 34" if c.charge_pattern.startswith("EA") else c.charge_pattern
    cs[45].charge_pattern = "EA 34(a) r/w 34(1)(i)"
    bases = charging.base_map(cs)
    assert bases["EA 34(a)"] == bases["EA 34(a) r/w 34(1)(i)"] == "EA 34"
    core = charging.to_core([("EA 34(a)", 0.45), ("EA 34(a) r/w 34(1)(i)", 0.40), ("PA 7B r/w 8B", 0.15)], bases)
    assert [k for k, _ in core] == ["EA 34", "PA 7B r/w 8B"] and core[0][1] == pytest.approx(0.85)
    assert charging.core_accuracy([[("EA 34(a)", 1.0)]], [cs[45]], bases)["top1"] == 1 and charging.accuracy([[("EA 34(a)", 1.0)]], ["EA 34(a) r/w 34(1)(i)"])["top1"] == 0
    assert not any(k.startswith(("date", "month", "year")) for k in charging.features(cs[0], True))       # the model has no date input
    f = charging.features(cs[0], with_station=True)
    assert "station=AAA" in f and "nature=" + IDL in f and "station=AAA" not in charging.features(cs[0], with_station=False)


# ------------------------------------------------------------------------------------------------ rules: cutting an Act into sections
ACT = ["THE SAMPLE ACT, 1999\nARRANGEMENT OF SECTIONS\n1. Short title, extent and commencement\n2. Definitions\n7A. Prohibition of sample things\n9. Arrest, how to be made\n",
       "1. Short title, extent and commencement - (1) This Act may be called the Sample Act.\n2. Definitions - In this Act, unless the context otherwise requires.\n"
       "1. Inserted by Act No. 5 of 2001, section 2.\n",
       "2[7-A. Prohibition of sample things – No person shall keep sample things.\n9.Arrest, how to be made - Any person arrested shall be informed under the Code of Criminal\nProcedure, 1973.\n"]


def test_an_act_is_cut_by_its_own_arrangement_of_sections():
    from src.rules import build as B
    secs, n = B.cut_sections(ACT)
    assert n == 4 and [s["number"] for s in secs] == ["1", "2", "7A", "9"]
    by = {s["number"]: s for s in secs}
    assert by["7A"]["page"] == 3 and "No person shall keep" in by["7A"]["text"] and "Arrest" not in by["7A"]["text"]
    assert by["2"]["text"].startswith("2. Definitions") and "Arrest" in by["9"]["title"]
    assert ("APEA_1968", "59") in B.MUST_HAVE and ("APPA_1995", "23") in B.MUST_HAVE and "not checked against the official gazette" in B.LABEL


@pytest.fixture()
def dept_index(tmp_path, monkeypatch):
    from src.rules import build as B
    from src.rules import search as RS
    ents = [{"id": "APEA_1968:59", "doc": "APEA_1968", "doc_title": "A.P. Excise Act, 1968", "kind": "section", "number": "59", "title": "Arrest, search, etc., how to be made",
             "text": "59. Arrest, search etc, how to be made - Any person arrested under this Act shall be informed of the grounds.", "page": 29, "file": "sample.pdf", "file_sha256": "x",
             "note": B.CRPC_NOTE},
            {"id": "APEA_1968:47", "doc": "APEA_1968", "doc_title": "A.P. Excise Act, 1968", "kind": "section", "number": "47", "title": "Compounding of offences",
             "text": "47. Compounding of offences - The officer may accept a sum of money by way of composition for the offence.", "page": 22, "file": "sample.pdf", "file_sha256": "x", "note": ""},
            {"id": "GO_1:p2", "doc": "GO_1", "doc_title": "G.O.Ms.No.1, dated 01-01-2026", "kind": "page", "number": "p2", "title": "page 2",
             "text": "The licence fee for a sample shop shall be paid in six instalments.", "page": 2, "file": "go.pdf", "file_sha256": "y", "note": ""}]
    p = tmp_path / "dept_rules.json"
    p.write_text(json.dumps({"label": B.LABEL, "entries": ents}), encoding="utf-8")
    monkeypatch.setattr(RS, "OUT", p)
    monkeypatch.setattr(B, "OUT", p)
    return p


def test_number_lookup_and_topic_search_return_the_text_itself(dept_index):
    from src.rules import search as RS
    assert RS.parse("what does section 29 of the Prohibition Act say") == {"acts": ["APPA_1995"], "number": "29"}     # "of" is not a letter suffix
    assert RS.parse("sec 8-B prohibition")["number"] == "8B" and RS.parse("section 7A of the prohibition act")["number"] == "7A"
    r = RS.search("what does section 59 of the Excise Act say")
    assert r["mode"] == "number" and r["passages"][0]["id"] == "APEA_1968:59" and r["passages"][0]["text"].startswith("59. Arrest") and "CrPC" in r["passages"][0]["note"]
    assert r["passages"][0]["label"].startswith("Department-supplied text")
    v = RS.search("section 25A of the Prohibition Act")
    assert v["passages"] and v["passages"][0]["label"] == "verified index"                      # a section of the 82 comes from the verified index
    tpc = RS.search("compounding an offence by paying money under the excise act")
    assert tpc["mode"] == "topic" and tpc["passages"][0]["id"] == "APEA_1968:47"
    assert RS.search("licence fee instalments for a shop")["passages"][0]["id"] == "GO_1:p2"
    ev = RS.evaluate([{"kind": "number", "q": "section 59 of the excise act", "expect": "APEA_1968:59"}, {"kind": "topic", "q": "compounding of offences excise", "expect": "APEA_1968:47"}])
    assert ev == {"number": {"n": 1, "first": 1, "top3": 1}, "topic": {"n": 1, "first": 1, "top3": 1}}
    q = json.load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "rules", "questions.json")))["questions"]
    assert len(q) == 40 and sum(x["kind"] == "number" for x in q) == 20


def test_rules_questions_are_logged_by_reference_only(reg, dept_index):  # noqa: F811
    from src.chat import assistant as A
    for q in ("how many cases by offence type in 2026", "repeat offenders in my jurisdiction", "sections suggested for ELR_2026_1001", "how is illicitly distilled liquor charged"):
        assert A._parse_rules(q) is None and A.parse(q).intent != "rule_lookup", q           # the existing questions are read exactly as before
    con = sqlite3.connect(reg["db"])
    before = con.execute("SELECT MAX(seq) FROM audit_log").fetchone()[0]
    ans = A.answer(reg["si"], "what does section 59 of the Excise Act say")
    assert ans["intent"] == "rule_lookup" and ans["items"][0]["passage"].startswith("59. Arrest") and ans["sources"]["cases"] == []
    seq, after = con.execute("SELECT seq, after_json FROM audit_log ORDER BY seq DESC LIMIT 1").fetchone()
    assert seq == before + 1 == ans["audit_seq"]
    assert "shall be informed of the grounds" not in after and "s.59" in after                   # the reference is logged, the passage is not
    con.close()
    os.environ["UFIR_FEATURES_OFF"] = "rules"
    try:
        assert A._parse_rules("what does section 59 of the Excise Act say") is None             # switched off: not a question type any more
    finally:
        del os.environ["UFIR_FEATURES_OFF"]


# ------------------------------------------------------------------------------------------------ the six forms
def test_six_forms_fill_only_what_the_register_holds(reg):  # noqa: F811
    from src.forms import docx_fill as DF
    from src.forms import more as MF
    from src.forms.fields import NEVER_PLACEHOLDER, PLACEHOLDER, counts
    con = sqlite3.connect(reg["db"])
    cid, todo = reg["ids"][1], reg["ids"][8]                                     # an arrested accused; an accused still to be arrested
    assert MF.accused_options(con, cid) == [{"index": 1, "name": "Test Accused-900", "arrested": True, "status": "Arrested"}]
    for form, build in MF.BUILDERS.items():
        f = build(con, todo if form == "notice35" else cid, 1)                  # the notice is for an accused still to be arrested
        c = counts(f)
        assert c["filled"] >= 3 and c["fields"] == c["filled"] + c["blank"] + c["never"], form
        for x in f["fields"]:
            if x["status"] == "filled":
                assert x["source"], (form, x["key"])                             # every filled value names its register column
            if re.search(r"(?i)caste|— age|S/o|phone|how the detection|brief (history|facts)", x["label"]):
                assert x["status"] == "never", (form, x["label"])
        doc = DF.render(f, "TEST")
        text = DF.docx_text(doc["docx"])
        assert doc["layout"] in ("department", "rebuilt") and ("Test Accused-900" in text or "Test Accused-904" in text) or form == "advice"
        assert "illegal possession, manufacture, transportation and sale" not in text          # P20b: never the form's blanket list of offences
        if doc["layout"] == "department" and form in ("grounds47", "intimation48", "remand"):
            assert MF.DRAFT_MARK in text and (form == "remand" or "the offence recorded as Illicitly Distilled - Liquor" in text)
        assert PLACEHOLDER in text and (NEVER_PLACEHOLDER in text or c["never"] == 0 or doc["layout"] == "department")
        spec = json.load(open(DF.MAPS / f"{form}.json", encoding="utf-8"))
        assert not [w for w in spec["leftovers"] if w in text], form             # nothing left from an earlier case draft
        assert not re.search(r"\b[6-9]\d{9}\b", text)
    assert MF.build_notice35(con, todo, 1) is not None and MF.build_notice35(con, cid, 1) is None      # the notice only for "to be arrested" (P20b) ...
    assert MF.build_grounds47(con, todo, 1) is None and MF.build_remand(con, todo, 1) is None and MF.build_intimation48(con, todo, 1) is None   # ... arrest forms only for "arrested"
    assert MF.offered("notice35", "To be arrested") and not MF.offered("notice35", "Arrested") and MF.offered("remand", "Arrested") and not MF.offered("remand", "To be arrested")
    off = {x["key"]: x for x in MF.build_grounds47(con, cid, 1)["fields"]}["g.offence"]
    assert off["value"] == "Illicitly Distilled - Liquor" and "register column" in off["source"]       # the offence wording is the register's offence type
    assert MF.build_grounds47(con, reg["ids"][4], None) is None                  # no accused at all
    g = MF.build_grounds47(con, cid, 1)
    assert "s.23" in g["notes"][0] and g["object_id"].endswith(":A1")
    con.close()


def test_generate_one_form_case_file_and_checklist(reg, monkeypatch):  # noqa: F811
    S, si, nzd = reg["S"], reg["si"], reg["nzd"]
    cid = reg["ids"][1]
    con = sqlite3.connect(reg["db"])
    head = lambda: con.execute("SELECT MAX(seq) FROM audit_log").fetchone()[0]  # noqa: E731
    h0 = head()
    forms = {m["form"]: m for m in S.more_forms(si, cid)["forms"]}
    assert set(forms) == {"advice", "casediary", "grounds47", "intimation48", "remand"} and forms["remand"]["accused"] == [{"index": 1, "name": "Test Accused-900"}]
    assert [m["form"] for m in S.more_forms(si, reg["ids"][8])["forms"]] == ["advice", "casediary", "notice35"]
    assert S.more_forms(nzd, cid).get("restricted") and S.more_form_preview(nzd, "remand", cid, 1).get("restricted") and S.case_file(nzd, cid).get("restricted")
    pv = S.more_form_preview(si, "remand", cid, 1)
    ck = S.document_checklist(si, cid)
    assert pv["counts"]["filled"] >= 5 and len(ck["rows"]) == 10 and ck["heading"] == "documents u-FIR can prepare"
    assert head() == h0                                                          # previews and the checklist write nothing
    by = {r["form"]: r for r in ck["rows"]}
    assert by["notice35"]["applies"] is False and by["notice35"]["why_not"] == "needs an accused listed as to be arrested"
    assert by["vehicle"]["applies"] is False and by["vehicle"]["why_not"] == "needs a seized vehicle" and by["destruction"]["why_not"].startswith("prepared per station")
    g = S.more_generate_form(si, "remand", cid, 1)
    assert g["audit_seq"] == h0 + 1 and g["filename"] == f"remand_{cid}_A1.docx" and g["docx"][:2] == b"PK"
    cf = S.case_file(si, cid)
    assert cf["audit_seq"] == h0 + 2 and head() == h0 + 2 and cf["forms"] == 7                      # ONE entry for the whole batch
    z = zipfile.ZipFile(io.BytesIO(cf["zip"]))
    names = z.namelist()
    assert "CONTENTS.txt" in names and len(names) == 8 and not any("Accused" in n for n in names)   # never a person's name in a file name
    assert "the officer decides" in z.read("CONTENTS.txt").decode()
    rows = con.execute("SELECT object_type, object_id, after_json FROM audit_log WHERE seq > ? ORDER BY seq", (h0,)).fetchall()
    assert [r[0] for r in rows] == ["department_form", "department_form_batch"] and rows[1][1] == f"case_file:{cid}"
    assert not re.search("Test Accused|Sampleveedhi", rows[0][2] + rows[1][2]) and json.loads(rows[1][2])["forms"] == 7          # counts only
    ck2 = S.document_checklist(si, cid)
    assert {r["form"]: r["generated_seq"] for r in ck2["rows"]}["remand"] == h0 + 1 and ck2["case_file_seq"] == h0 + 2
    monkeypatch.setenv("UFIR_FEATURES_OFF", "form_remand,case_file")
    assert "remand" not in [m["form"] for m in S.more_forms(si, cid)["forms"]] and S.case_file(si, cid).get("error") and head() == h0 + 2
    con.close()


st = pytest.importorskip("streamlit")
APP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src", "ui", "app_v2.py")


def test_p20_screens_in_both_languages_log_nothing(reg, monkeypatch):  # noqa: F811
    from streamlit.testing.v1 import AppTest
    from src.ui.i18n import V2
    monkeypatch.setenv("UFIR_STORE", str(reg["db"]))
    st.cache_resource.clear(); st.cache_data.clear(); reg["S"]._SELECTED.clear()
    head = lambda: sqlite3.connect(reg["db"]).execute("SELECT MAX(seq) FROM audit_log").fetchone()[0]  # noqa: E731
    before = head()
    cid = reg["ids"][2]
    try:
        for lang in ("en", "te"):
            for qp in (dict(user="si_elr", page="case", case=cid, tab="draft"), dict(user="si_elr", page="case", case=cid, tab="legal"), dict(user="hq", page="checks", sec="charging"),
                       dict(user="si_elr", page="ask"), dict(user="si_nzd", page="case", case=cid, tab="draft")):
                at = AppTest.from_file(APP, default_timeout=120)
                for k, v in dict(qp, lang=lang).items():
                    at.query_params[k] = v
                at.run()
                assert not at.exception, (qp, lang, [str(e.value)[:200] for e in at.exception])
                text = " ".join(m.value for m in at.markdown) + " ".join(c.value for c in at.caption)
                te = lang == "te"
                if qp.get("tab") == "draft" and qp["user"] == "si_elr":
                    assert V2["f20_head"][te] in text and V2["cf_head"][te] in text and V2["ckl_head"][te] in text and V2["f20_note2"][te] in text
                if qp.get("tab") == "draft" and qp["user"] == "si_nzd":
                    assert V2["f20_head"][te] not in text                        # another station's case: nothing offered
                if qp["page"] == "ask":
                    assert V2["rl_hint"][te] in text
        assert head() == before
    finally:
        st.cache_resource.clear(); st.cache_data.clear(); reg["S"]._SELECTED.clear()


def test_rules_of_a_government_order_are_cut_in_sequence_and_amendments_stay_separate():
    from src.rules import build as B
    pages = ["GOVERNMENT OF SAMPLE\nRead the following:\n1. G.O.Ms.No.1, dated 01-01-2020.\n2. From the Director.\nNOTIFICATION\n1. Short title, extent and commencement:\n(1) These rules may be called the Sample Rules.\n",
             "2. Definitions: - (1) In these rules:\n1. \"shop\" means a sample shop.\n3. Maximum Retail Price:- No licensee shall sell above the price.\nFORM A-1\n1. Name of the applicant\n"]
    rules = B.cut_rules(pages)
    assert [(r["number"], r["title"]) for r in rules] == [("1", "Short title, extent and commencement"), ("2", "Definitions"), ("3", "Maximum Retail Price")]
    assert "Name of the applicant" not in rules[-1]["text"] and rules[2]["page"] == 2 and "sample shop" in rules[1]["text"]       # the appended forms are not part of the last rule
    assert B.AMENDED_BY["GO_MS210_2024"] == ["GO_MS387_2026", "GO_MS580_2026"] and "not consolidated" in B.NOT_CONSOLIDATED and "does not merge" in B.AMENDMENT_NOTE
    from src.rules import search as RS
    assert RS.parse("rule 40 of the shop licence rules under the excise act") == {"acts": ["GO_MS210_2024"], "number": "40"}
    assert RS.resolve_citation("Toddy licence rules, 2007", ["27(1)"]) == []                 # rules that were not supplied resolve to nothing


def test_p20_switches_and_telugu():
    from src.ui.i18n import V2
    for k in ("charging", "rules", "form_notice35", "form_grounds47", "form_intimation48", "form_remand", "form_advice", "form_casediary", "case_file", "checklist"):
        assert registry.enabled(k), k
    new = [k for k in V2 if k.startswith(("f20_", "cf_", "ckl_", "cp_", "rl_")) or k in ("form_notice35", "form_grounds47", "form_intimation48", "form_remand", "form_advice", "form_casediary", "ck_charging", "ask_logged_rules", "never_officer")]
    assert len(new) >= 40
    for k in new:
        en, te = V2[k]
        assert re.search("[ఀ-౿]", te), k
        assert set(re.findall(r"\{(\w+)\}", en)) == set(re.findall(r"\{(\w+)\}", te)), k
