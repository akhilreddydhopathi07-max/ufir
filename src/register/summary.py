"""Case summary for a register row (P13 item 2). Built only from the stored register facts; every sentence lists its facts.

The FIR-style summary (src/summarise) expects a narrative: a raid, a complainant, diaries. A register row has none of that,
and in P12 the FIR template said "date not on record" although the register holds the date. This summary states what the
row holds and says plainly what a register row cannot hold.
"""
from __future__ import annotations

from ..summarise.summarise import Sentence, TimelineEvent, fmt_iso

SHORT_ACT = {"A.P. Prohibition Act, 1995": ("A.P. Prohibition Act", "ఏ.పీ. మద్యనిషేధ చట్టం"), "A.P. Excise Act, 1968": ("A.P. Excise Act", "ఏ.పీ. ఆబ్కారీ చట్టం"),
             "NDPS Act, 1985": ("NDPS Act", "ఎన్‌డీపీఎస్ చట్టం")}


def _qty(v: dict) -> str:
    q = v.get("quantity")
    unit = {"L": "litres", "kg": "kg", "count": "no."}.get(v.get("unit"), v.get("unit") or "")
    return f"{q:g} {unit} {v.get('register_item') or v.get('item')}".replace("  ", " ")


def build_register_summary(case_id: str, facts: list[dict], meta: dict, lang: str = "en") -> tuple[list[Sentence], list[TimelineEvent], dict]:
    en = lang == "en"
    one = lambda field: next((f for f in facts if f["field"] == field), None)  # noqa: E731
    many = lambda field: [f for f in facts if f["field"] == field]  # noqa: E731
    cr, st, di, date, off, place, veh = one("cr_no"), one("station"), one("district"), one("date"), one("offence_type"), one("place"), one("vehicle_count")
    secs, rules, accused, seiz = many("section"), many("rule_citation"), many("person"), many("seizure")
    iso = date["normalized"]["iso"] if date else None
    sents, tl = [], []
    # 1. registration + offence type + sections as charged
    by_act: dict[str, list[str]] = {}
    for f in secs:
        by_act.setdefault(f["normalized"]["act"], []).append(f["normalized"]["section"])
    sec_txt = "; ".join(f"{'Sec.' if en else 'సె.'} {', '.join(v)} {SHORT_ACT.get(a, (a, a))[0 if en else 1]}" for a, v in by_act.items())
    if rules:
        sec_txt += ("; " if sec_txt else "") + ", ".join(sorted({f["value"]["family"] for f in rules}))
    ids = [x["fact_id"] for x in (cr, st, di, date, off) if x] + [f["fact_id"] for f in secs + rules]
    nature = off["value"]["nature"] if off else "?"
    if en:
        sents.append(Sentence(f"Cr. No. {cr['value']['cr_no'] if cr else '?'} of {st['value']['name'] if st else '?'} station, "
                              f"{di['value']['name'] if di else '?'} district, was registered on {fmt_iso(iso)} for {nature}"
                              + (f", charged under {sec_txt}." if sec_txt else "; no section is written in the register entry."), ids))
    else:
        sents.append(Sentence(f"{st['value']['name'] if st else '?'} స్టేషన్ ({di['value']['name'] if di else '?'} జిల్లా) కేసు నం. {cr['value']['cr_no'] if cr else '?'} "
                              f"{fmt_iso(iso, 'te')} న {nature} నేరానికి నమోదైంది" + (f"; సెక్షన్లు: {sec_txt}." if sec_txt else "; రిజిస్టర్‌లో సెక్షన్ రాయలేదు."), ids))
    if date:
        tl.append(TimelineEvent(iso, "fir", "Case registered" if en else "కేసు నమోదు", [date["fact_id"]]))
    # 2. place
    if place:
        sents.append(Sentence((f"Place of offence: {place['value']['name']}." if en else f"నేరం జరిగిన స్థలం: {place['value']['name']}."), [place["fact_id"]]))
    # 3. accused
    if accused:
        arr = sum(1 for f in accused if f["value"].get("arrest_status") == "arrested")
        ph = sum(1 for f in accused if f["value"].get("placeholder_id"))
        names = ", ".join(f["value"]["name_as_written"] for f in accused)
        txt = (f"{len(accused)} accused named ({names}): {arr} arrested, {len(accused) - arr} to be arrested. Names are pseudonymised by the Department."
               if en else f"{len(accused)} మంది నిందితులు ({names}): {arr} అరెస్టు, {len(accused) - arr} అరెస్టు చేయాల్సి ఉంది. పేర్లను శాఖ మారుపేర్లతో మార్చింది.")
        if ph:
            txt += (f" {ph} of them carry a placeholder id and are not linked to other cases." if en else f" వీరిలో {ph} మందికి ప్లేస్‌హోల్డర్ ఐడీ ఉంది; ఇతర కేసులతో అనుసంధానించలేదు.")
        sents.append(Sentence(txt, [f["fact_id"] for f in accused]))
    else:
        sents.append(Sentence("No accused is named in the register entry." if en else "రిజిస్టర్ నమోదులో నిందితుడి పేరు లేదు.", []))
    # 4. seizure + vehicles
    nveh = veh["value"]["n"] if veh else 0
    if seiz or nveh:
        parts = [_qty(f["value"]) for f in seiz]
        if nveh:
            parts.append(f"{nveh} vehicle{'s' if nveh != 1 else ''}" if en else f"{nveh} వాహనం")
        sents.append(Sentence(("Seized: " if en else "స్వాధీనం: ") + "; ".join(parts) + ".", [f["fact_id"] for f in seiz] + ([veh["fact_id"]] if veh and nveh else [])))
        tl.append(TimelineEvent(iso, "seizure", ("Seized: " if en else "స్వాధీనం: ") + "; ".join(parts), [f["fact_id"] for f in seiz]))
    else:
        sents.append(Sentence("No seizure is itemised in the register entry." if en else "రిజిస్టర్ నమోదులో స్వాధీనం వివరాలు లేవు.", []))
    # 5. what a register row does not hold
    sents.append(Sentence("Source: one register row. The register holds no narrative, case diary or charge sheet for this case."
                          if en else "ఆధారం: రిజిస్టర్‌లోని ఒక వరుస. ఈ కేసుకు కథనం, కేసు డైరీ లేదా అభియోగ పత్రం రిజిస్టర్‌లో లేవు.", []))
    info = {"facts_total": len(facts), "needs_review": 0, "documents": len(meta["documents"]), "station": meta["station"], "cr_no": meta["cr_no"],
            "person_grouping": "pseudonymised id + village + mandal", "source": "register"}
    return sents, tl, info
