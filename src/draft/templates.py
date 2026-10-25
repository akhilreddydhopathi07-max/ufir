"""Fixed sentence templates for drafts (P9c) — English and Telugu.

A template contains only fixed wording, {slot} fields filled by renderers from cited stored facts (src/draft/build.py),
integer parameters such as {i} (list numbering) and {PH}, the visible placeholder for anything not in the record.
Nothing else can enter a draft: there is no free text.
"""
from __future__ import annotations

PH = {"en": "[to be filled by officer]", "te": "[అధికారి నింపాలి]"}

T = {
    # ---- titles and banners
    "cs_title": ("DRAFT — CHARGE SHEET / FINAL REPORT", "ముసాయిదా — ఛార్జిషీట్ / తుది నివేదిక"),
    "cd_title": ("DRAFT — CASE DIARY, entry No. {n}", "ముసాయిదా — కేసు డైరీ, ఎంట్రీ నం. {n}"),
    "banner": ("Prepared by u-FIR from the case record for the investigating officer. Every line lists the facts it was built from; "
               "anything not in the record is left as a marked blank for the officer. Verify everything before filing.",
               "కేసు రికార్డు నుండి దర్యాప్తు అధికారి కోసం u-FIR తయారు చేసింది. ప్రతి వాక్యం దేని ఆధారంగా రాసిందో ఆ వాస్తవాలను చూపుతుంది; "
               "రికార్డులో లేనిది అధికారి నింపడానికి గుర్తించిన ఖాళీగా వదిలాము. దాఖలు చేసే ముందు అన్నీ సరిచూసుకోండి."),
    "basis_cs": ("Built from {n} document(s) in the record before the charge sheet; an existing charge sheet is not used.",
                 "ఛార్జిషీట్‌కు ముందటి రికార్డులోని {n} పత్రాల నుండి తయారైంది; ఉన్న ఛార్జిషీట్‌ను వాడలేదు."),
    "basis_cd": ("Built from {n} document(s) in the record.", "రికార్డులోని {n} పత్రాల నుండి తయారైంది."),
    # ---- section headings
    "h_case": ("1. Case particulars", "1. కేసు వివరాలు"),
    "h_accused": ("2. Accused", "2. నిందితులు"),
    "h_sections": ("3. Acts and sections", "3. చట్టాలు మరియు సెక్షన్లు"),
    "h_facts": ("4. Brief facts", "4. సంక్షిప్త వాస్తవాలు"),
    "h_property": ("5. Property seized", "5. స్వాధీనం చేసుకున్న ఆస్తి"),
    "h_vehicle": ("6. Vehicle", "6. వాహనం"),
    "h_witnesses": ("7. Witnesses and mediators", "7. సాక్షులు మరియు మధ్యవర్తులు"),
    "h_ce": ("8. Chemical Examiner report", "8. రసాయన పరీక్షకుడి నివేదిక"),
    "h_docs": ("9. Documents relied on", "9. ఆధారపడిన పత్రాలు"),
    "h_submit": ("10. Submitted by", "10. సమర్పించిన వారు"),
    "h_progress": ("Progress so far", "ఇప్పటివరకు పురోగతి"),
    "h_next": ("Suggested next steps", "సూచించిన తదుపరి చర్యలు"),
    "h_today": ("Today's entry", "నేటి ఎంట్రీ"),
    # ---- case particulars
    "court": ("In the court of: {PH}", "న్యాయస్థానం: {PH}"),
    "station": ("Excise station: {station}", "అబ్కారీ స్టేషన్: {station}"),
    "station_ph": ("Excise station: {PH}", "అబ్కారీ స్టేషన్: {PH}"),
    "district": ("District: {district}", "జిల్లా: {district}"),
    "district_ph": ("District: {PH}", "జిల్లా: {PH}"),
    "crno": ("Crime No.: {cr_no}", "క్రైమ్ నం.: {cr_no}"),
    "crno_ph": ("Crime No.: {PH}", "క్రైమ్ నం.: {PH}"),
    "firdate": ("Date of FIR: {date}", "FIR తేదీ: {date}"),
    "firdate_ph": ("Date of FIR: {PH}", "FIR తేదీ: {PH}"),
    "raiddate": ("Date of offence (raid): {date}", "నేరం జరిగిన తేదీ (దాడి): {date}"),
    "raiddate_ph": ("Date of offence (raid): {PH}", "నేరం జరిగిన తేదీ (దాడి): {PH}"),
    "place": ("Place of offence: {place}", "నేర స్థలం: {place}"),
    "place_ph": ("Place of offence: {PH}", "నేర స్థలం: {PH}"),
    "subdate": ("Date of submission: {PH}", "సమర్పణ తేదీ: {PH}"),
    "cd_date": ("Date of this entry: {PH}", "ఈ ఎంట్రీ తేదీ: {PH}"),
    # ---- accused
    "acc": ("A{i}. {person}", "A{i}. {person}"),
    "acc_phones": ("Phone numbers in the record (confirm which accused each belongs to): {phones}",
                   "రికార్డులోని ఫోన్ నంబర్లు (ఏది ఏ నిందితుడిదో నిర్ధారించండి): {phones}"),
    "acc_status": ("    Status (arrested / on bail / in custody / absconding): {PH}", "    స్థితి (అరెస్టు / బెయిల్ / కస్టడీ / పరారీ): {PH}"),
    "acc_card": ("    Note: possibly the same person as A{j} — identity review {card} is pending; resolve it before filing.",
                 "    గమనిక: A{j} మరియు ఈ వ్యక్తి ఒకరే కావచ్చు — గుర్తింపు సమీక్ష {card} పెండింగ్‌లో ఉంది; దాఖలుకు ముందు తేల్చండి."),
    "acc_none": ("Accused: {PH}", "నిందితులు: {PH}"),
    # ---- sections
    "sec_accepted": ("{citation} — accepted by the officer ({decision})", "{citation} — అధికారి ఆమోదించారు ({decision})"),
    "sec_pending": ("{citation} — suggested, pending officer decision", "{citation} — సూచన, అధికారి నిర్ణయం పెండింగ్‌లో ఉంది"),
    "sec_fir": ("Sections cited in the FIR: {sections}", "FIRలో పేర్కొన్న సెక్షన్లు: {sections}"),
    "sec_none": ("Acts and sections: {PH}", "చట్టాలు మరియు సెక్షన్లు: {PH}"),
    # ---- brief facts / progress
    "bf_raid": ("On {date}, {complainant} raided {place} on credible information.",
                "{date} న, {complainant} విశ్వసనీయ సమాచారంపై {place} వద్ద దాడి చేశారు."),
    "bf_raid_noplace": ("On {date}, {complainant} conducted a raid on credible information; place of raid: {PH}",
                        "{date} న, {complainant} విశ్వసనీయ సమాచారంపై దాడి చేశారు; దాడి స్థలం: {PH}"),
    "bf_raid_ph": ("Date, place and conduct of the raid: {PH}", "దాడి తేదీ, స్థలం, వివరాలు: {PH}"),
    "bf_accused": ("Accused named in the record: {accused}.", "రికార్డులో పేర్కొన్న నిందితులు: {accused}."),
    "bf_seized": ("Property seized: {seizures}.", "స్వాధీనం చేసుకున్న ఆస్తి: {seizures}."),
    "bf_vehicle": ("Vehicle in the record: {vehicles}.", "రికార్డులోని వాహనం: {vehicles}."),
    "bf_arrest": ("Arrest of the accused is recorded in the {docs}.", "నిందితుల అరెస్టు {docs} లో నమోదైంది."),
    "bf_remand": ("Remand is recorded in the {docs}.", "రిమాండ్ {docs} లో నమోదైంది."),
    "bf_abscond": ("The record notes that an accused absconded ({docs}).", "ఒక నిందితుడు పరారైనట్లు రికార్డులో ఉంది ({docs})."),
    "bf_statement": ("Witness statements were recorded ({docs}).", "సాక్షుల వాంగ్మూలాలు నమోదు చేశారు ({docs})."),
    "bf_sample": ("Samples were sent to the Chemical Examiner ({docs}).", "నమూనాలను రసాయన పరీక్షకుడికి పంపారు ({docs})."),
    "bf_disclosure": ("During investigation the accused named {names} as supplier / associate — a lead to be verified, not evidence on its own.",
                      "దర్యాప్తులో నిందితులు {names} ను సరఫరాదారు / సహచరుడిగా పేర్కొన్నారు — ఇది తనిఖీ చేయాల్సిన సూచన మాత్రమే, సొంతంగా సాక్ష్యం కాదు."),
    "bf_conclusion": ("Conclusion of the investigating officer: {PH}", "దర్యాప్తు అధికారి నిర్ధారణ: {PH}"),
    "cd_fir": ("FIR registered on {date}.", "{date} న FIR నమోదైంది."),
    "cd_cs": ("Charge sheet date in the record: {date}.", "రికార్డులో ఛార్జిషీట్ తేదీ: {date}."),
    # ---- property / vehicle
    "prop": ("P{i}. {seizure}", "P{i}. {seizure}"),
    "prop_none": ("Property: {PH}", "ఆస్తి: {PH}"),
    "veh": ("V{i}. {vehicle}", "V{i}. {vehicle}"),
    "veh_none": ("Vehicle: {PH}", "వాహనం: {PH}"),
    # ---- witnesses
    "lw_complainant": ("LW{i}. {person} — complainant", "LW{i}. {person} — ఫిర్యాదుదారు"),
    "lw_mediator": ("LW{i}. {person} — mediator / panch witness", "LW{i}. {person} — మధ్యవర్తి / పంచ సాక్షి"),
    "lw_witness": ("LW{i}. {person} — witness", "LW{i}. {person} — సాక్షి"),
    "lw_officer": ("LW{i}. {person} — excise officer in the raid party", "LW{i}. {person} — దాడి బృందంలోని అబ్కారీ అధికారి"),
    "lw_ce": ("LW{i}. Chemical Examiner — sample sent ({docs})", "LW{i}. రసాయన పరీక్షకుడు — నమూనా పంపారు ({docs})"),
    "lw_none": ("Witnesses: {PH}", "సాక్షులు: {PH}"),
    # ---- chemical examiner
    "ce_received": ("Chemical Examiner report: received — recorded in the {docs}.", "రసాయన పరీక్షకుడి నివేదిక: అందింది — {docs} లో నమోదైంది."),
    "ce_awaited": ("Chemical Examiner report: sample sent ({docs}); the report is not in the record — {PH}",
                   "రసాయన పరీక్షకుడి నివేదిక: నమూనా పంపారు ({docs}); నివేదిక రికార్డులో లేదు — {PH}"),
    "ce_none": ("Chemical Examiner report: {PH}", "రసాయన పరీక్షకుడి నివేదిక: {PH}"),
    # ---- documents / submission
    "doc": ("D{i}. {doc}", "D{i}. {doc}"),
    "doc_mahazar": ("D{i}. Mahazar / panchanama: {PH}", "D{i}. మహజరు / పంచనామా: {PH}"),
    "sub_io": ("Investigating officer (name, rank): {PH}", "దర్యాప్తు అధికారి (పేరు, హోదా): {PH}"),
    "sub_sig": ("Signature and date: {PH}", "సంతకం మరియు తేదీ: {PH}"),
    # ---- next steps (case diary)
    "ns_ce": ("Obtain the Chemical Examiner report for the sample sent ({docs}).", "పంపిన నమూనాకు రసాయన పరీక్షకుడి నివేదిక పొందండి ({docs})."),
    "ns_abscond": ("Trace and arrest the absconding accused ({docs}).", "పరారైన నిందితుడిని గుర్తించి అరెస్టు చేయండి ({docs})."),
    "ns_disclosure": ("Verify the disclosure naming {names}: examine and record a statement before treating it as a link.",
                      "{names} పేరుతో ఉన్న వెల్లడిని తనిఖీ చేయండి: లింక్‌గా పరిగణించే ముందు విచారించి వాంగ్మూలం నమోదు చేయండి."),
    "ns_identity": ("Resolve identity review {card} (possible duplicate records of an accused) before filing.",
                    "దాఖలుకు ముందు గుర్తింపు సమీక్ష {card} (నిందితుడి రికార్డులు రెండుగా ఉండే అవకాశం) తేల్చండి."),
    "ns_sections": ("Confirm the sections: {n} suggestion(s) are pending an officer decision.", "సెక్షన్లు నిర్ధారించండి: {n} సూచనలు అధికారి నిర్ణయం కోసం ఉన్నాయి."),
    "ns_cs": ("Prepare the charge sheet once the Chemical Examiner report is in the record.", "రసాయన పరీక్షకుడి నివేదిక రికార్డులోకి వచ్చాక ఛార్జిషీట్ సిద్ధం చేయండి."),
    "cd_today": ("Investigation done today: {PH}", "నేడు చేసిన దర్యాప్తు: {PH}"),
    "cd_wit_today": ("Witnesses examined today and their statements: {PH}", "నేడు విచారించిన సాక్షులు, వారి వాంగ్మూలాలు: {PH}"),
    "cd_next_officer": ("Next steps decided by the officer: {PH}", "అధికారి నిర్ణయించిన తదుపరి చర్యలు: {PH}"),
    "cd_sig": ("Signature: {PH}", "సంతకం: {PH}"),
}

DOC_TITLE = {"fir": ("FIR dated {date}", "{date} నాటి FIR"), "case_diary": ("case diary dated {date}", "{date} నాటి కేసు డైరీ"),
             "chargesheet": ("charge sheet dated {date}", "{date} నాటి ఛార్జిషీట్")}
DOC_UNDATED = {"fir": ("FIR ({file})", "FIR ({file})"), "case_diary": ("case diary ({file})", "కేసు డైరీ ({file})"),
               "chargesheet": ("charge sheet ({file})", "ఛార్జిషీట్ ({file})")}
AND = {"en": " and ", "te": " మరియు "}


def template(tid: str, lang: str) -> str:
    en, te = T[tid]
    return te if lang == "te" else en
