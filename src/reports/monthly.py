"""P22 item 2: monthly review report for a station or a district and one month, as a Word file in u-FIR's own layout.
Every page says "u-FIR report, not a Department form". Counts only: no person, address, crime number or description text.
Design: reports/testdata/designs/p22_reports_questions_platform.md."""
from __future__ import annotations

import calendar
import datetime as dt
import io
import re
from collections import defaultdict

from .. import service as S
from ..insights import belts as B
from ..insights import registry
from ..insights import views as V
from ..insights import views19 as W
from . import lists as L

MARK = ("u-FIR report, not a Department form", "u-FIR నివేదిక, శాఖ ఫారం కాదు")
FOOT = ("Department test data: accused pseudonymised, personal details masked", "శాఖ పరీక్షా డేటా: నిందితుల పేర్లు మారుపేర్లతో, వ్యక్తిగత వివరాలు దాచబడ్డాయి")
T = {
    "title": ("Monthly review report", "నెలవారీ సమీక్ష నివేదిక"),
    "scope": ("Scope", "పరిధి"), "month": ("Month", "నెల"), "register_to": ("Register up to", "రిజిస్టర్ ఈ తేదీ వరకు"),
    "s_cases": ("1. Cases by offence type", "1. నేర రకం వారీగా కేసులు"),
    "offence": ("Offence type", "నేర రకం"), "this": ("This month", "ఈ నెల"), "prev": ("Month before", "గత నెల"), "year_ago": ("Same month a year before", "గత ఏడాది ఇదే నెల"),
    "total": ("Total", "మొత్తం"),
    "s_seiz": ("2. Seizures and arrests", "2. స్వాధీనాలు, అరెస్టులు"),
    "measure": ("Measure", "అంశం"), "litres": ("Litres seized", "స్వాధీనం చేసిన లీటర్లు"), "kgs": ("Kg seized", "స్వాధీనం చేసిన కిలోలు"), "vehicles": ("Vehicles", "వాహనాలు"),
    "arrested": ("Accused entries: arrested", "నిందితుల నమోదులు: అరెస్టయినవి"), "to_arrest": ("Accused entries: to be arrested", "నిందితుల నమోదులు: అరెస్టు చేయాల్సినవి"),
    "no_accused": ("Cases with no accused entry", "నిందితుల నమోదు లేని కేసులు"),
    "arrest_note": ("As the register row says; it has no arrest date, so later arrests may not be recorded.",
                    "రిజిస్టర్ వరుసలో ఉన్నట్లుగా; అరెస్టు తేదీ లేదు కాబట్టి తర్వాత జరిగిన అరెస్టులు నమోదై ఉండకపోవచ్చు."),
    "s_checks": ("3. Register checks on this month's cases (for review)", "3. ఈ నెల కేసులపై రిజిస్టర్ తనిఖీలు (సమీక్ష కోసం)"),
    "check": ("Check", "తనిఖీ"), "cases": ("Cases", "కేసులు"),
    "quantity": ("Bottle count x size differs from the recorded litres", "సీసాల సంఖ్య x పరిమాణం, నమోదైన లీటర్లకు భిన్నం"),
    "bottle": ("…of which litres equal the bottle count", "…వీటిలో లీటర్లు సీసాల సంఖ్యకు సమానం"),
    "substance": ("Description names a substance that is not itemised", "వివరణలో ఉన్న పదార్థం అంశాల జాబితాలో లేదు"),
    "s_charge": ("4. Sections charged, at section level (what officers charged)", "4. పెట్టిన సెక్షన్లు, సెక్షన్ స్థాయిలో (అధికారులు పెట్టినవి)"),
    "pattern": ("Charged as", "పెట్టిన సెక్షన్లు"),
    "differently": ("Cases charged differently from most cases like them (for legal-cell review, not an error)",
                    "ఇలాంటి చాలా కేసులకు భిన్నంగా సెక్షన్లు పెట్టిన కేసులు (న్యాయ విభాగం సమీక్ష కోసం, పొరపాటు కాదు)"),
    "s_spikes": ("5. Spike alerts that started in the month", "5. ఈ నెలలో మొదలైన పెరుగుదల హెచ్చరికలు"),
    "station": ("Station", "స్టేషన్"), "week": ("Week of", "వారం"), "observed": ("Cases in 28 days", "28 రోజుల్లో కేసులు"), "expected": ("Expected", "అంచనా"),
    "none": ("None in this month.", "ఈ నెలలో ఏవీ లేవు."),
    "s_manu": ("6. Manufacturing cases by mandal (wash, jaggery, illicit distillation)", "6. మండలం వారీగా తయారీ కేసులు (ఊట, బెల్లం, నాటుసారా తయారీ)"),
    "mandal": ("Mandal", "మండలం"), "villages": ("Villages", "గ్రామాలు"), "wash": ("Wash (litres)", "ఊట (లీటర్లు)"),
    "s_stations": ("7. By station, in name order (not a ranking)", "7. స్టేషన్ వారీగా, పేరు క్రమంలో (ర్యాంకింగ్ కాదు)"),
    "s_not": ("What this report does not say", "ఈ నివేదిక చెప్పనివి"),
    "not_1": ("It counts what the register records. It does not judge a station, an officer or a case.",
              "ఇది రిజిస్టర్‌లో నమోదైన వాటిని లెక్కిస్తుంది. స్టేషన్‌ను, అధికారిని లేదా కేసును అంచనా వేయదు."),
    "not_2": ("Stations differ in size and offence mix, so counts are not compared between stations.",
              "స్టేషన్ల పరిమాణం, నేరాల రకాలు వేరు కాబట్టి స్టేషన్ల మధ్య లెక్కలను పోల్చలేదు."),
    "not_3": ("Lists and checks are for review. A difference in sections is for legal-cell review, not an error.",
              "జాబితాలు, తనిఖీలు సమీక్ష కోసం. సెక్షన్లలో తేడా న్యాయ విభాగం సమీక్ష కోసం, పొరపాటు కాదు."),
    "not_4": ("No person is named and no risk score is used.", "ఏ వ్యక్తి పేరూ లేదు; రిస్క్ స్కోరు వాడలేదు."),
}


def _t(key: str, lang: str) -> str:
    return T[key][1 if lang == "te" else 0]


def _shift(month: str, k: int) -> str:
    y, m = int(month[:4]), int(month[5:7])
    n = y * 12 + (m - 1) + k
    return f"{n // 12:04d}-{n % 12 + 1:02d}"


def _span(month: str) -> tuple[str, str]:
    y, m = int(month[:4]), int(month[5:7])
    return f"{month}-01", f"{month}-{calendar.monthrange(y, m)[1]:02d}"


def data(user, month: str, station: str | None = None, district: str | None = None) -> dict:
    """Everything the report prints, as counts. Reads only; writes nothing."""
    if not S.is_register() or not registry.enabled("monthly_report"):
        return {"error": "the monthly report needs the test-data store"}
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", month or ""):
        return {"error": "month must be YYYY-MM"}
    if station and station not in S._jur():
        return {"error": "not found"}
    g = L.guard(user, station, district)
    if g:
        return g
    if not V.status().get("ok"):
        return {"error": "the review lists are not built for this store (python -m src.insights.build)"}
    jur = S._jur()

    def summ(m, by="offence", st=station):
        a, b = _span(m)
        return S.register_summary(user, by, station=st, start=a, end=b, district=district)
    cur, prev, ya = summ(month), summ(_shift(month, -1)), summ(_shift(month, -12))
    n = lambda r, k: next((x["cases"] for x in r["rows"] if x["key"] == k), 0)            # noqa: E731
    kinds = sorted({x["key"] for r in (cur, prev, ya) for x in r["rows"]}, key=lambda k: (-n(cur, k), k))
    a, b = _span(month)
    cond, args = V._scope(user, station, district)
    cond += " AND r.date >= ? AND r.date <= ?"
    args += [a, b]
    con = V._con()
    one = lambda sql, extra=(): con.execute(sql, args + list(extra)).fetchone()[0] or 0   # noqa: E731
    j = f"JOIN case_ref r USING (case_id) WHERE {cond}"
    checks = {"quantity": one(f"SELECT count(*) FROM quantity_flags f {j}") if registry.enabled("quantity") else None,
              "bottle": one(f"SELECT count(*) FROM quantity_flags f {j} AND f.count_as_litres = 1") if registry.enabled("quantity") else None,
              "substance": one(f"SELECT count(*) FROM substance_flags f {j}") if registry.enabled("substance") else None}
    no_acc = one(f"SELECT count(*) FROM case_ref r WHERE r.has_accused = 0 AND {cond}")
    w, wa = S._reg_filter(user, station, None, a, b, district)                             # the register's own section-level pattern (P13)
    sc = S._con()
    charge = [{"offence_type": r[0], "pattern": r[1], "cases": r[2]}
              for r in sc.execute(f"SELECT nature, charge_base, count(*) FROM register_cases WHERE {w} AND charge_base != '' GROUP BY 1, 2 ORDER BY 3 DESC, 1, 2 LIMIT 12", wa)]
    sc.close()
    from ..insights.charging import LOW_SHARE
    differently = one(f"SELECT count(*) FROM charge_pred p {j} AND p.share_charged < ?", [LOW_SHARE]) if registry.enabled("charging") else None
    no_acc_st = dict(con.execute(f"SELECT r.station_code, count(*) FROM case_ref r WHERE r.has_accused = 0 AND {cond} GROUP BY 1", args))
    con.close()
    spikes = [r for r in W.spike_alerts(user, station, district)["starts"] if a <= r["date"] <= b] if registry.enabled("spikes") else None
    manu = None
    if registry.enabled("belts"):
        by = defaultdict(lambda: {"cases": 0, "wash_litres": 0.0, "villages": 0})
        for v in B.villages(W._cases(user, station, district), dt.date.fromisoformat(a), dt.date.fromisoformat(b)):
            m = by[v["mandal"]]
            m["cases"] += v["cases"]; m["wash_litres"] += v["wash_litres"]; m["villages"] += 1
        manu = sorted(({"mandal": k, **v, "wash_litres": round(v["wash_litres"], 1)} for k, v in by.items()), key=lambda r: (-r["cases"], r["mandal"]))[:15]
    per_station = None
    if not station:
        rows = {r["key"]: r for r in summ(month, "station", None)["rows"]}
        codes = [c for c in user.stations if not district or (jur.get(c) or {}).get("district", "").lower() == district.lower()]
        per_station = sorted(({"station": jur[c]["station"], **{k: (rows.get(jur[c]["station"]) or {}).get(k, 0) for k in ("cases", "litres", "kgs", "vehicles", "arrested", "to_be_arrested")},
                               "no_accused": no_acc_st.get(c, 0)} for c in codes), key=lambda r: r["station"])
    scope = jur[station]["station"] if station else (district + " district" if district else user.jurisdiction)
    return {"month": month, "scope": scope, "scope_id": station or district or "all", "as_of": V.status().get("as_of"),
            "offence": [{"offence_type": k, "this": n(cur, k), "prev": n(prev, k), "year_ago": n(ya, k)} for k in kinds],
            "total": {"this": cur["total"]["cases"], "prev": prev["total"]["cases"], "year_ago": ya["total"]["cases"]},
            "seizures": {k: cur["total"][k] for k in ("litres", "kgs", "vehicles", "arrested", "to_be_arrested")}, "no_accused": no_acc, "checks": checks,
            "charging": charge, "charged_differently": differently, "spikes": spikes, "manufacturing": manu, "stations": per_station}


def _table(doc, head: list[str], rows: list[list]):
    t = doc.add_table(rows=1, cols=len(head))
    t.style = "Table Grid"
    for i, h in enumerate(head):
        c = t.rows[0].cells[i]
        c.text = ""
        c.paragraphs[0].add_run(str(h)).bold = True
    for r in rows:
        cells = t.add_row().cells
        for i, v in enumerate(r):
            cells[i].text = f"{v:,}" if isinstance(v, int) else f"{v:,.1f}" if isinstance(v, float) else str(v if v is not None else "")
    return t


def render(d: dict, lang: str = "en", register: bool = True) -> dict:
    """The report as .docx bytes, with how many sections and tables it holds (for the audit entry)."""
    from docx import Document
    from docx.shared import Pt
    t = lambda k: _t(k, lang)                                                             # noqa: E731
    doc = Document()
    doc.styles["Normal"].font.size = Pt(10)
    sec = doc.sections[0]
    sec.header.paragraphs[0].text = MARK[1 if lang == "te" else 0]
    sec.footer.paragraphs[0].text = (FOOT[1 if lang == "te" else 0] + " · " if register else "") + MARK[1 if lang == "te" else 0]
    doc.add_heading(t("title"), 0)
    p = doc.add_paragraph()
    p.add_run(MARK[1 if lang == "te" else 0]).bold = True
    doc.add_paragraph(f"{t('scope')}: {d['scope']}    {t('month')}: {d['month']}    {t('register_to')}: {d.get('as_of') or '—'}")
    n_sec = n_tab = 0

    def head(key):
        nonlocal n_sec
        n_sec += 1
        doc.add_heading(t(key), 1)

    def tab(h, rows):
        nonlocal n_tab
        n_tab += 1
        _table(doc, h, rows)
    head("s_cases")
    tab([t("offence"), t("this"), t("prev"), t("year_ago")], [[r["offence_type"], r["this"], r["prev"], r["year_ago"]] for r in d["offence"]]
        + [[t("total"), int(d["total"]["this"]), int(d["total"]["prev"]), int(d["total"]["year_ago"])]])
    head("s_seiz")
    s = d["seizures"]
    tab([t("measure"), t("this")], [[t("litres"), float(s["litres"])], [t("kgs"), float(s["kgs"])], [t("vehicles"), int(s["vehicles"])], [t("arrested"), int(s["arrested"])],
                                    [t("to_arrest"), int(s["to_be_arrested"])], [t("no_accused"), d["no_accused"]]])
    doc.add_paragraph(t("arrest_note"))
    c = d["checks"]
    rows = [[t(k), c[k]] for k in ("quantity", "bottle", "substance") if c.get(k) is not None]
    if rows:
        head("s_checks")
        tab([t("check"), t("cases")], rows)
    if d["charging"]:
        head("s_charge")
        tab([t("offence"), t("pattern"), t("cases")], [[r["offence_type"], r["pattern"], r["cases"]] for r in d["charging"]])
        if d["charged_differently"] is not None:
            doc.add_paragraph(f"{t('differently')}: {d['charged_differently']}")
    if d["spikes"] is not None:
        head("s_spikes")
        if d["spikes"]:
            tab([t("week"), t("station"), t("offence"), t("observed"), t("expected")], [[r["date"], r["station"], r["nature"], r["observed"], r["expected"]] for r in d["spikes"]])
        else:
            doc.add_paragraph(t("none"))
    if d["manufacturing"] is not None:
        head("s_manu")
        if d["manufacturing"]:
            tab([t("mandal"), t("cases"), t("villages"), t("wash")], [[r["mandal"], r["cases"], r["villages"], r["wash_litres"]] for r in d["manufacturing"]])
        else:
            doc.add_paragraph(t("none"))
    if d["stations"]:
        head("s_stations")
        tab([t("station"), t("cases"), t("litres"), t("kgs"), t("vehicles"), t("arrested"), t("to_arrest"), t("no_accused")],
            [[r["station"], int(r["cases"]), float(r["litres"]), float(r["kgs"]), int(r["vehicles"]), int(r["arrested"]), int(r["to_be_arrested"]), r["no_accused"]] for r in d["stations"]])
    head("s_not")
    for k in ("not_1", "not_2", "not_3", "not_4"):
        doc.add_paragraph(t(k), style="List Bullet")
    buf = io.BytesIO()
    doc.save(buf)
    return {"docx": buf.getvalue(), "sections": n_sec, "tables": n_tab}
