"""Report builder: the officer picks the sections, orders them, renames them, adds notes or whole new sections, picks a layout,
previews it with live counts and generates it as a Word file in u-FIR's own layout ("u-FIR report, not a Department form").

Every section reads an existing scoped function (the same ones the Home, review-list and pattern screens read), so a report can
never hold more than the officer may see. Counts and pseudonymised names only: no address, phone or description text.
Previewing writes nothing; generating writes ONE audit entry (layout, number of sections and tables, language)."""
from __future__ import annotations

import io
import re

from .. import service as S
from ..audit import log as audit
from ..insights import registry

MARK = ("u-FIR report, not a Department form", "u-FIR నివేదిక, శాఖ ఫారం కాదు")
LAYOUTS = ("standard", "compact", "landscape")
# key: (feature switch or None, English title, Telugu title, the screen the count opens)
SECTIONS: dict[str, tuple[str | None, str, str, str]] = {
    "kpis": (None, "Headline numbers", "ముఖ్య సంఖ్యలు", "/"),
    "by_month": (None, "Cases by month (last 12 months)", "నెలవారీ కేసులు (గత 12 నెలలు)", "/metrics/cases?by=month"),
    "by_offence": (None, "Cases and seizures by offence type", "నేర రకం వారీగా కేసులు, స్వాధీనాలు", "/metrics/litres?by=offence"),
    "by_station": (None, "Cases by station", "స్టేషన్ వారీగా కేసులు", "/metrics/cases?by=station"),
    "pending": ("pending", "Arrests pending, by age", "పెండింగ్ అరెస్టులు, వయసు వారీగా", "/review/pending-arrests"),
    "no_accused": ("leads", "Cases with no named accused", "నిందితుల పేరు లేని కేసులు", "/review/no-named-accused"),
    "repeat": ("habitual", "Repeat accused (3 or more cases in 365 days)", "పునరావృత నిందితులు (365 రోజుల్లో 3 లేదా ఎక్కువ కేసులు)", "/review/repeat-accused"),
    "checks": (None, "Register checks for review", "సమీక్ష కోసం రిజిస్టర్ తనిఖీలు", "/review"),
    "hotspots": (None, "Top hotspots", "ప్రధాన హాట్‌స్పాట్‌లు", "/patterns/hotspots"),
    "where_next": ("forecast", "Where next: areas for review next month", "తదుపరి ఎక్కడ: వచ్చే నెల సమీక్షించాల్సిన ప్రాంతాలు", "/patterns/where-next"),
    "belts": ("belts", "Manufacturing belts", "తయారీ బెల్టులు", "/patterns/belts"),
    "spikes": ("spikes", "Spike alerts", "అకస్మాత్తు పెరుగుదల హెచ్చరికలు", "/patterns/spikes"),
    "digest": ("digest", "What changed in the latest week", "గత వారంలో ఏమి మారింది", "/reports/digest"),
}
DEFAULT_ORDER = list(SECTIONS)


def _V():
    from ..insights import views as V
    return V


def _W():
    from ..insights import views19 as W
    return W


def _guard(user, station, district):
    from ..reports import lists as L
    return L.guard(user, station, district)


def _lists_ok() -> bool:
    return S.is_register() and bool(_V().status().get("ok"))


def _tab(cols: list[tuple[str, str]], rows: list[list]) -> dict:
    return {"columns": [list(c) for c in cols], "rows": rows}


def _f(x) -> float:
    return round(float(x or 0), 1)


def data(user, station: str | None = None, district: str | None = None) -> dict:
    """Every section's count and table for the caller's scope (optionally one station or one district). Writes nothing."""
    if not S.is_register():
        return {"error": "the report builder needs the test-data store (UFIR_STORE=demo2 or testdata)"}
    g = _guard(user, station, district)
    if g:
        return g
    if user.role == "SI":
        station, district = None, None
    district = district if user.role == "HQ" and not station else (None if station else district)
    out: dict[str, dict] = {}
    lists = _lists_ok()

    def add(key, count, table=None, note=""):
        feat, en, te, href = SECTIONS[key]
        out[key] = {"key": key, "title": [en, te], "href": href, "count": count, "table": table, "note": note}

    m = S.register_summary(user, "month", station=station, district=district)
    if m.get("restricted"):
        return {k: v for k, v in m.items() if k != "rows"}
    tot = m["total"]
    months = sorted(m["rows"], key=lambda r: r["key"])
    add("kpis", int(tot["cases"]), _tab([("Measure", "అంశం"), ("Value", "విలువ")], [
        ["Cases", int(tot["cases"])], ["Litres seized", _f(tot["litres"])], ["Kg seized", _f(tot["kgs"])], ["Vehicles", int(tot["vehicles"])],
        ["Accused entries: arrested", int(tot["arrested"])], ["Accused entries: to be arrested", int(tot["to_be_arrested"])]]))
    add("by_month", sum(int(r["cases"]) for r in months[-12:]), _tab([("Month", "నెల"), ("Cases", "కేసులు"), ("Litres", "లీటర్లు"), ("Kg", "కిలోలు")],
        [[r["key"], int(r["cases"]), _f(r["litres"]), _f(r["kgs"])] for r in months[-12:]]))
    o = S.register_summary(user, "offence", station=station, district=district)
    add("by_offence", len(o.get("rows", [])), _tab([("Offence type", "నేర రకం"), ("Cases", "కేసులు"), ("Litres", "లీటర్లు"), ("Kg", "కిలోలు"), ("Vehicles", "వాహనాలు")],
        [[r["key"], int(r["cases"]), _f(r["litres"]), _f(r["kgs"]), int(r["vehicles"])] for r in o.get("rows", [])]))
    if user.role != "SI" and not station:
        s = S.register_summary(user, "station", station=None, district=district)
        add("by_station", len(s.get("rows", [])), _tab([("Station", "స్టేషన్"), ("Cases", "కేసులు"), ("Arrested", "అరెస్టు"), ("To be arrested", "అరెస్టు చేయాలి")],
            [[r["key"], int(r["cases"]), int(r["arrested"]), int(r["to_be_arrested"])] for r in s.get("rows", [])]))

    if lists:
        V, W = _V(), _W()
        on = registry.enabled
        if on("pending"):
            p = V.pending(user, station, district)
            add("pending", len(p["rows"]), _tab([("Age band (days)", "వయసు (రోజులు)"), ("Named accused", "పేరున్న నిందితులు"), ("Placeholder only", "ప్లేస్‌హోల్డర్ మాత్రమే")],
                [[b, v["named"], v["placeholder_only"]] for b, v in p["bands"].items()]))
        if on("leads"):
            le = V.leads(user, station, district)
            add("no_accused", len(le["rows"]), _tab([("Measure", "అంశం"), ("Cases", "కేసులు")], [["No named accused", len(le["rows"])], ["…with a lead for review", le["with_lead"]]]))
        if on("habitual"):
            h = V.habitual(user, station, district, 3)
            add("repeat", len(h["rows"]), _tab([("Person (pseudonymised)", "వ్యక్తి (మారుపేరు)"), ("Cases in 365 days", "365 రోజుల్లో కేసులు"), ("Last case", "చివరి కేసు")],
                [[r["name"], r["cases_in_span"], r["last"]] for r in h["rows"][:15]]), "pseudonymised records")
        checks = []
        if on("quantity"):
            checks.append(["Bottle count x size differs from the recorded litres", len(V.quantity(user, station, district)["rows"])])
        if on("substance"):
            checks.append(["Description names a substance that is not itemised", len(V.substance(user, station, district)["rows"])])
        if on("coords"):
            checks.append(["Coordinates shared by 5 or more cases", len(V.shared_points(user, station, district, True)["rows"])])
        if on("charging"):
            checks.append(["Charged differently from most cases like them", len(W.charging_unusual(user, station, district)["rows"])])
        if checks:
            add("checks", sum(c[1] for c in checks), _tab([("Check", "తనిఖీ"), ("Cases", "కేసులు")], checks), "for review, not a conclusion")
        if on("forecast"):
            wn = W.where_next(user, station, district, "village", 10)
            add("where_next", len(wn["rows"]), _tab([("Rank", "ర్యాంక్"), ("Village", "గ్రామం"), ("Cases in 90 days", "90 రోజుల్లో కేసులు"), ("All cases", "మొత్తం కేసులు")],
                [[r["rank"], r["label"], r["n_90"], r["n_cases"]] for r in wn["rows"]]))
        if on("belts"):
            b = W.belts(user, station, district)
            add("belts", len(b["belts"]), _tab([("Mandal", "మండలం"), ("Villages with 3+ cases", "3+ కేసుల గ్రామాలు"), ("Cases", "కేసులు"), ("Wash litres", "వాష్ లీటర్లు")],
                [[r["mandal"], r["villages_3_or_more"], r["cases"], _f(r["wash_litres"])] for r in b["belts"]]))
        if on("spikes"):
            sp = W.spike_alerts(user, station, district)
            add("spikes", len(sp["current"]), _tab([("Station", "స్టేషన్"), ("Offence type", "నేర రకం"), ("Observed (28 days)", "గమనించినవి (28 రోజులు)"), ("Expected", "అంచనా")],
                [[r["station"], r["nature"], r["observed"], r["expected"]] for r in sp["current"]]))
        if on("digest"):
            dg = S.weekly_digest(user, station, district)
            if "counts" in dg:
                c = dg["counts"]
                add("digest", int(c["spikes"] + c["entered"] + c["repeat_cases"] + c["pending_crossed"]), _tab([("Change this week", "ఈ వారం మార్పు"), ("Count", "సంఖ్య")], [
                    ["New spike alerts", c["spikes"]], ["Villages entering where-next", c["entered"]], ["Cases of repeat accused", c["repeat_cases"]],
                    ["Pending arrests crossing 90 / 180 / 365 days", c["pending_crossed"]]]), f"week {dg['week']['from']} to {dg['week']['to']}")
    hs = S.ranked_hotspots(user)
    cl = [c for c in hs.get("clusters", []) if user.role == "SI" or (station and station in c["stations"]) or (not station and (not district or district in c["districts"]))]
    add("hotspots", len(cl), _tab([("Rank", "ర్యాంక్"), ("Offence type", "నేర రకం"), ("Cases", "కేసులు"), ("In the last 90 days", "గత 90 రోజుల్లో"), ("Locality", "ప్రాంతం")],
        [[i + 1, c["offence"], c["n_cases"], c["n_recent"], ", ".join(c["localities"][:2])] for i, c in enumerate(cl[:10])]))
    scope = (S._jur().get(station) or {}).get("station", station) if station else (f"{district} district" if district else
             ("the stations in your jurisdiction" if user.role != "SI" else (S._jur().get(user.station) or {}).get("station", user.station)))
    return {"scope": scope, "scope_id": station or district or user.jurisdiction or "all", "as_of": months[-1]["key"] if months else None,
            "sections": out, "order": [k for k in DEFAULT_ORDER if k in out], "layouts": list(LAYOUTS)}


def _table(doc, cols, rows, lang):
    i = 1 if lang == "te" else 0
    tb = doc.add_table(rows=1, cols=len(cols))
    tb.style = "Table Grid"
    for j, c in enumerate(cols):
        tb.rows[0].cells[j].text = c[i] if isinstance(c, (list, tuple)) else str(c)
    for r in rows:
        cells = tb.add_row().cells
        for j, v in enumerate(r):
            cells[j].text = "" if v is None else (f"{v:,}" if isinstance(v, int) else str(v))


def generate(user, body: dict) -> dict:
    """The report as .docx. body: title, subtitle, layout, lang, station, district, sections [{key, title?, note?} or {key: "custom", title, text}].
    One audit entry: layout, language, number of sections, tables and officer-written sections; never their text."""
    from docx import Document
    from docx.enum.section import WD_ORIENT
    from docx.shared import Pt
    lang = "te" if body.get("lang") == "te" else "en"
    layout = body.get("layout") if body.get("layout") in LAYOUTS else "standard"
    d = data(user, body.get("station") or None, body.get("district") or None)
    if "sections" not in d:
        return d
    asked = body.get("sections") or [{"key": k} for k in d["order"]]
    if not isinstance(asked, list) or len(asked) > 40:
        return {"error": "sections must be a list of at most 40 entries"}
    i = 1 if lang == "te" else 0
    doc = Document()
    doc.styles["Normal"].font.size = Pt(10.5)
    sec = doc.sections[0]
    if layout == "landscape":
        sec.orientation = WD_ORIENT.LANDSCAPE
        sec.page_width, sec.page_height = sec.page_height, sec.page_width
    sec.header.paragraphs[0].text = MARK[i]
    sec.footer.paragraphs[0].text = (S._STORE.get("label", "") + " · " if S.is_register() else "") + MARK[i]
    title = str(body.get("title") or ("Review report" if lang == "en" else "సమీక్ష నివేదిక"))[:200]
    doc.add_heading(title, 0)
    if body.get("subtitle"):
        doc.add_paragraph(str(body["subtitle"])[:400])
    doc.add_paragraph().add_run(MARK[i]).bold = True
    doc.add_paragraph(("Scope: " if lang == "en" else "పరిధి: ") + d["scope"] + ("    Register up to: " if lang == "en" else "    రిజిస్టర్ ఈ నెల వరకు: ") + str(d["as_of"] or "—"))
    n_sec = n_tab = n_custom = 0
    if layout == "compact":
        rows = []
        for s in asked:
            k = s.get("key") if isinstance(s, dict) else None
            if k in d["sections"]:
                rows.append([str(s.get("title") or d["sections"][k]["title"][i])[:200], d["sections"][k]["count"]])
        _table(doc, [("Section", "విభాగం"), ("Count", "సంఖ్య")], rows, lang)
        n_tab += 1
    for s in asked:
        if not isinstance(s, dict):
            continue
        k = s.get("key")
        if k == "custom":
            n_custom += 1
            n_sec += 1
            doc.add_heading(str(s.get("title") or "Officer's section")[:200], 1)
            for para in str(s.get("text") or "").split("\n")[:200]:
                doc.add_paragraph(para[:4000])
            continue
        if k not in d["sections"]:
            continue
        x = d["sections"][k]
        n_sec += 1
        doc.add_heading(str(s.get("title") or x["title"][i])[:200], 1)
        if s.get("note"):
            doc.add_paragraph(str(s["note"])[:4000])
        if layout == "compact":
            continue
        if x.get("note"):
            doc.add_paragraph().add_run(x["note"]).italic = True
        if x.get("table") and x["table"]["rows"]:
            _table(doc, x["table"]["columns"], x["table"]["rows"][: int(s.get("rows") or 50)], lang)
            n_tab += 1
        else:
            doc.add_paragraph("None in this scope." if lang == "en" else "ఈ పరిధిలో ఏవీ లేవు.")
    buf = io.BytesIO()
    doc.save(buf)
    con = S._con()
    jur = S._jur()
    st, di = body.get("station") or None, body.get("district") or None
    scope = sorted(c for c in user.stations if (not st or c == st) and (not di or (jur.get(c) or {}).get("district", "").lower() == str(di).lower()))
    seq = audit.append(con, {"actor_type": "officer", "actor_id": user.user_id, "role": user.role, "jurisdiction": user.jurisdiction,
                             "event_type": "officer_action", "object_type": "ufir_report", "object_id": f"custom:{d['scope_id']}:{d['as_of']}", "case_id": None,
                             "scope_stations": scope, "action": "generate", "before": None,
                             "after": {"report": "custom", "layout": layout, "lang": lang, "sections": n_sec, "tables": n_tab, "custom_sections": n_custom}, "reason": ""})
    con.close()
    slug = re.sub(r"[^A-Za-z0-9]+", "_", title).strip("_")[:40] or "report"
    return {"docx": buf.getvalue(), "filename": f"ufir_{slug}_{d['scope_id'].replace(' ', '_')}.docx", "sections": n_sec, "tables": n_tab, "layout": layout, "audit_seq": seq}
