"""P22 item 9: the AI components page. For each analytic component: method, inputs, 2025 result, 2026 result, limits, what it
never uses, and its status. Results are the ones measured in P13 to P21 (2025 to tune, 2026 once) and recorded in
reports/testdata/p*_metrics/; tests/test_p22.py checks the figures quoted here against those files.

Status: shown | plain_count (the tuned version missed its bar, a plain count is shown) | not_passed (shown as a description only,
with the reason) | off | study_only (nothing shown).
No language model is used by any component today. Scanned FIRs are not processed today."""
from __future__ import annotations

import json
from pathlib import Path

from . import registry

ROOT = Path(__file__).resolve().parents[2]
N_PERSON = ("Caste, religion, age, family details, phone or vehicle numbers.", "కులం, మతం, వయసు, కుటుంబ వివరాలు, ఫోన్ లేదా వాహన నంబర్లు.")
N_PLACE = ("Any person's details. It works on places, dates and counts only.", "ఏ వ్యక్తి వివరాలూ వాడదు. ప్రదేశాలు, తేదీలు, లెక్కలపై మాత్రమే పనిచేస్తుంది.")
N_TEXT = ("A language model. Nothing is generated: the text is shown word for word.", "భాషా నమూనా (LLM) వాడదు. ఏదీ రూపొందించదు: పాఠ్యాన్ని యథాతథంగా చూపిస్తుంది.")
N_MODEL = ("Station, village, mandal, district, date, caste, religion, age or family as inputs.",
           "స్టేషన్, గ్రామం, మండలం, జిల్లా, తేదీ, కులం, మతం, వయసు, కుటుంబ వివరాలను ఇన్‌పుట్‌గా వాడదు.")
N_FORM = ("Caste, religion, age, a relative's name, phone numbers, identification marks, or the account of how the detection was made.",
          "కులం, మతం, వయసు, బంధువు పేరు, ఫోన్ నంబర్లు, గుర్తింపు గుర్తులు, గుర్తింపు ఎలా జరిగిందనే కథనం.")
STATEMENT = ("No language model is used today. Scanned FIRs are not processed today. Every component below is a rule, a count or a small statistical model, "
             "tuned on 2025 cases and tested once on 2026 cases across the 14 stations in the test data.",
             "ఈ రోజు భాషా నమూనా (LLM) వాడటం లేదు. స్కాన్ చేసిన FIRలను ఈ రోజు ప్రాసెస్ చేయడం లేదు. కింద ఉన్న ప్రతి భాగం ఒక నియమం, ఒక లెక్క లేదా చిన్న గణాంక నమూనా; "
             "2025 కేసులపై సర్దుబాటు చేసి, పరీక్షా డేటాలోని 14 స్టేషన్ల 2026 కేసులపై ఒకసారి పరీక్షించాం.")
STATUS = {"shown": ("Shown", "చూపిస్తున్నాం"), "plain_count": ("Plain count shown (tuned version missed its bar)", "సాధారణ లెక్క చూపిస్తున్నాం (సర్దుబాటు చేసినది ప్రమాణం అందుకోలేదు)"),
          "not_passed": ("Did not pass: shown as a description only", "ప్రమాణం అందుకోలేదు: వివరణగా మాత్రమే చూపిస్తున్నాం"),
          "off": ("Switched off", "ఆపివేశాం"), "study_only": ("Study only: nothing shown", "అధ్యయనం మాత్రమే: ఏదీ చూపించడం లేదు")}

# key, feature switch (or None), status, then (en, te) pairs: name, method, inputs, 2025, 2026, limits, never
C = [
    ("masking", None, "shown",
     ("Masking of personal details", "వ్యక్తిగత వివరాల మాస్కింగ్"),
     ("Fixed rules applied when the register is imported, and again when lists and exports are built.", "రిజిస్టర్ దిగుమతి సమయంలో, జాబితాలు, ఎగుమతులు తయారు చేసేటప్పుడు మళ్లీ వర్తించే స్థిర నియమాలు."),
     ("Place and description cells of the register.", "రిజిస్టర్‌లోని ప్రదేశం, వివరణ గడులు."),
     ("At import, all years: 878 place parts with a person cue, 24 phone numbers and 66 vehicle numbers masked.", "దిగుమతిలో, అన్ని సంవత్సరాలు: వ్యక్తి సూచన ఉన్న 878 ప్రదేశ భాగాలు, 24 ఫోన్ నంబర్లు, 66 వాహన నంబర్లు మాస్క్ చేశాం."),
     ("Our own check (P18b) found 13 descriptions with a name left. The rule was fixed; in the presentation store names are masked in 139 descriptions and a scan finds none left.", "మా సొంత తనిఖీలో (P18b) 13 వివరణల్లో పేరు మిగిలి ఉంది. నియమం సరిచేశాం; ప్రదర్శన స్టోర్‌లో 139 వివరణల్లో పేర్లు మాస్క్ అయ్యాయి, స్కాన్‌లో ఏదీ మిగలలేదు."),
     ("Rules can miss a new way of writing a name. Accused names are the Department's pseudonyms and are shown as given.", "పేరు రాసే కొత్త పద్ధతిని నియమాలు గుర్తించకపోవచ్చు. నిందితుల పేర్లు శాఖ ఇచ్చిన మారుపేర్లు; అలాగే చూపిస్తాం."),
     ("Nothing beyond the cell it masks.", "మాస్క్ చేసే గడి తప్ప మరేదీ వాడదు.")),
    ("persons", "habitual", "shown",
     ("Linking the same accused across cases; repeat-accused list", "కేసుల మధ్య ఒకే నిందితుడిని కలపడం; పునరావృత నిందితుల జాబితా"),
     ("A rule: same pseudonymised ID, village and mandal. The list is a count: 3 or more cases within 365 days.", "నియమం: ఒకే మారుపేరు ID, గ్రామం, మండలం. జాబితా ఒక లెక్క: 365 రోజుల్లో 3 లేదా అంతకంటే ఎక్కువ కేసులు."),
     ("Accused entries of the register. Placeholder IDs 4, 7 and 23 are left out.", "రిజిస్టర్‌లోని నిందితుల నమోదులు. ప్లేస్‌హోల్డర్ IDలు 4, 7, 23 మినహాయించాం."),
     ("Not tuned: a fixed rule.", "సర్దుబాటు లేదు: స్థిర నియమం."),
     ("All data: 286 people in two or more cases; 35 in three or more within 365 days.", "మొత్తం డేటా: రెండు లేదా అంతకంటే ఎక్కువ కేసుల్లో 286 మంది; 365 రోజుల్లో మూడు లేదా అంతకంటే ఎక్కువ కేసుల్లో 35 మంది."),
     ("Pseudonymised records: we cannot check the link against a real identity. The register does not record convictions.", "మారుపేర్ల రికార్డులు: నిజమైన గుర్తింపుతో సరిచూడలేము. రిజిస్టర్‌లో శిక్షల వివరాలు లేవు."), N_PERSON),
    ("sections", None, "shown",
     ("Reading the sections cell", "సెక్షన్ల గడిని చదవడం"),
     ("Rules that normalise how sections are written, checked against the verified statute index.", "సెక్షన్లు రాసే విధానాన్ని ఒకే రూపంలోకి తెచ్చే నియమాలు; ధృవీకరించిన చట్ట సూచికతో సరిచూస్తాం."),
     ("The sections cell of the register.", "రిజిస్టర్‌లోని సెక్షన్ల గడి."),
     ("3,112 cells, none left unread.", "3,112 గడులు; చదవనిది ఏదీ లేదు."),
     ("1,986 cells, none left unread; 20 used a spelling not seen in 2025 and all were read.", "1,986 గడులు; చదవనిది ఏదీ లేదు. 2025లో కనిపించని స్పెల్లింగ్ 20 గడుల్లో ఉంది; అన్నీ చదివాం."),
     ("\"8(a)\" and \"8A\" are told apart from the statute text and the paired section; those cases are marked. The register changed how it writes sections in June 2025.", "\"8(a)\", \"8A\" మధ్య తేడాను చట్ట పాఠ్యం, జత సెక్షన్ ఆధారంగా నిర్ణయిస్తాం; ఆ కేసులను గుర్తు పెట్టాం. జూన్ 2025లో రిజిస్టర్ సెక్షన్లు రాసే పద్ధతి మారింది."),
     ("Nothing beyond the sections cell and the statute index.", "సెక్షన్ల గడి, చట్ట సూచిక తప్ప మరేదీ వాడదు.")),
    ("legal", None, "shown",
     ("Section suggestions for a case", "కేసుకు సెక్షన్ల సూచనలు"),
     ("A fixed map from offence type and seizure to sections of the verified statute index. The officer decides.", "నేర రకం, స్వాధీనం నుంచి ధృవీకరించిన చట్ట సూచికలోని సెక్షన్లకు స్థిర పట్టిక. నిర్ణయం అధికారిదే."),
     ("Offence type and itemised seizure.", "నేర రకం, అంశాల వారీ స్వాధీనం."),
     ("Against what officers charged: precision 0.28, recall 0.50.", "అధికారులు పెట్టిన సెక్షన్లతో పోలిస్తే: ప్రెసిషన్ 0.28, రీకాల్ 0.50."),
     ("Precision 0.32, recall 0.57.", "ప్రెసిషన్ 0.32, రీకాల్ 0.57."),
     ("It disagrees with charging practice: it proposes sections from both Acts where officers charge under one. The map has not been checked by the legal cell.", "ఇది వాస్తవ ఛార్జింగ్ పద్ధతితో ఏకీభవించదు: అధికారులు ఒక చట్టం కింద పెట్టే చోట రెండు చట్టాల సెక్షన్లు సూచిస్తుంది. ఈ పట్టికను న్యాయ విభాగం పరిశీలించలేదు."), N_PERSON),
    ("hotspots", None, "not_passed",
     ("Hotspots and their priority weighting", "హాట్‌స్పాట్‌లు, వాటి ప్రాధాన్య తూకం"),
     ("Rule: 5 or more cases of one offence type within 1 km. Ordering by recency and offence type.", "నియమం: 1 కి.మీ. లోపు ఒకే నేర రకం 5 లేదా అంతకంటే ఎక్కువ కేసులు. ఇటీవలితనం, నేర రకం ఆధారంగా క్రమం."),
     ("Coordinates, date and offence type.", "కోఆర్డినేట్లు, తేదీ, నేర రకం."),
     ("Top 20 by priority held 8.8% of later cases; top 20 by plain count 9.2%.", "ప్రాధాన్యం ప్రకారం మొదటి 20లో తర్వాతి కేసుల 8.8%; సాధారణ లెక్క ప్రకారం మొదటి 20లో 9.2%."),
     ("Top 20 by priority 12.9%, by count 12.1%; at top 10 the count is ahead (10.7% against 7.9%).", "ప్రాధాన్యం ప్రకారం మొదటి 20లో 12.9%, లెక్క ప్రకారం 12.1%; మొదటి 10లో లెక్కే ముందుంది (10.7%, 7.9%)."),
     ("The weighting does not predict better than a count. The ranking is an ordering for review, not a forecast. Coordinates are often not the scene.", "తూకం సాధారణ లెక్క కంటే మెరుగ్గా అంచనా వేయదు. ర్యాంకింగ్ సమీక్ష కోసం క్రమం మాత్రమే, అంచనా కాదు. కోఆర్డినేట్లు తరచూ ఘటనా స్థలం కావు."), N_PLACE),
    ("leads", "leads", "shown",
     ("Leads for cases with no named accused", "నిందితుడి పేరు లేని కేసులకు ఆధారాలు"),
     ("A rule: people accused earlier within 2 km and 365 days of the case, ordered by number of earlier cases.", "నియమం: కేసుకు 2 కి.మీ., 365 రోజుల లోపు ముందు నిందితులైన వారు; ముందు కేసుల సంఖ్య ప్రకారం క్రమం."),
     ("Coordinates and dates of earlier cases with a linked accused.", "లింక్ అయిన నిందితుడు ఉన్న ముందు కేసుల కోఆర్డినేట్లు, తేదీలు."),
     ("Distance and window chosen on 2025 cases.", "దూరం, కాల వ్యవధిని 2025 కేసులపై ఎంచుకున్నాం."),
     ("The accused was in the top 10 in 6.3% of cases, against 2.2% for station regulars; among people who could be found, 37.0% against 13.0%.", "6.3% కేసుల్లో నిందితుడు మొదటి 10లో ఉన్నాడు; స్టేషన్ రెగ్యులర్ల పద్ధతిలో 2.2%. కనుగొనగలిగిన వారిలో 37.0%, 13.0%."),
     ("Only a person with an earlier case can appear. A lead is for review, not evidence.", "ముందు కేసు ఉన్న వ్యక్తి మాత్రమే కనిపిస్తాడు. ఆధారం సమీక్ష కోసం, సాక్ష్యం కాదు."), N_PERSON),
    ("quantity", "quantity", "shown",
     ("Quantity check", "పరిమాణ తనిఖీ"),
     ("Reads bottle count and size from the masked description and compares with the recorded litres (tolerance 1% or 0.05 L).", "మాస్క్ చేసిన వివరణ నుంచి సీసాల సంఖ్య, పరిమాణం చదివి నమోదైన లీటర్లతో పోలుస్తుంది (సహనం 1% లేదా 0.05 లీ.)."),
     ("Masked description and the litres column.", "మాస్క్ చేసిన వివరణ, లీటర్ల నిలువు వరుస."),
     ("745 of 926 descriptions readable; 54 flagged. Hand check of 30: 24 real, 6 misread.", "926లో 745 వివరణలు చదవగలిగాం; 54 గుర్తించాం. 30 చేతి తనిఖీ: 24 నిజం, 6 తప్పుగా చదివినవి."),
     ("470 of 614 readable; 6 flagged.", "614లో 470 చదవగలిగాం; 6 గుర్తించాం."),
     ("One in five flags may be a misreading (at the limit of our bar). Most flags are rows entered before June 2025.", "ప్రతి ఐదు గుర్తింపుల్లో ఒకటి తప్పుగా చదివినది కావచ్చు (మా ప్రమాణం అంచున). చాలా గుర్తింపులు జూన్ 2025కు ముందు నమోదైన వరుసలు."), N_PERSON),
    ("substance", "substance", "shown",
     ("Substance check", "పదార్థ తనిఖీ"),
     ("Word lists: a substance named in the masked description that the itemised cell does not list.", "పద జాబితాలు: మాస్క్ చేసిన వివరణలో ఉండి, అంశాల గడిలో లేని పదార్థం."),
     ("Masked description and the itemised cell.", "మాస్క్ చేసిన వివరణ, అంశాల గడి."),
     ("125 flagged. Hand check of 30: 27 real, 3 misread.", "125 గుర్తించాం. 30 చేతి తనిఖీ: 27 నిజం, 3 తప్పుగా చదివినవి."),
     ("11 flagged.", "11 గుర్తించాం."),
     ("Most often wash destroyed at the spot in a case itemised as I.D. liquor: a recording question, not an error.", "ఎక్కువగా నాటుసారాగా నమోదైన కేసులో అక్కడికక్కడే ధ్వంసం చేసిన ఊట: ఇది నమోదు పద్ధతి ప్రశ్న, పొరపాటు కాదు."), N_PERSON),
    ("next_village", "forecast", "shown",
     ("Where next: villages", "తదుపరి ఎక్కడ: గ్రామాలు"),
     ("A count of earlier cases per village in which recent cases count more (half-life 2 months).", "గ్రామం వారీగా ముందు కేసుల లెక్క; ఇటీవలి కేసులకు ఎక్కువ బరువు (అర్ధ జీవితం 2 నెలలు)."),
     ("Village from the place text, and dates.", "ప్రదేశ పాఠ్యం నుంచి గ్రామం, తేదీలు."),
     ("Half-life chosen on 2025 months.", "అర్ధ జీవితాన్ని 2025 నెలలపై ఎంచుకున్నాం."),
     ("Top 20 villages hold 14.2% of next month's cases, about 8 times chance; a plain count does nearly as well (13.7%); monthly spread 4.9 points.", "మొదటి 20 గ్రామాల్లో తదుపరి నెల కేసుల 14.2%; యాదృచ్ఛికం కంటే సుమారు 8 రెట్లు. సాధారణ లెక్క కూడా దాదాపు అంతే (13.7%). నెలవారీ వ్యత్యాసం 4.9 పాయింట్లు."),
     ("Areas for review, not a prediction of an offence. It follows where cases were booked, so it also follows where checks were made.", "సమీక్ష కోసం ప్రాంతాలు; నేరం జరుగుతుందనే అంచనా కాదు. కేసులు నమోదైన చోటును అనుసరిస్తుంది కాబట్టి తనిఖీలు జరిగిన చోటునూ అనుసరిస్తుంది."), N_PLACE),
    ("next_cell", "forecast", "plain_count",
     ("Where next: map cells of 5 km", "తదుపరి ఎక్కడ: 5 కి.మీ. మ్యాప్ గడులు"),
     ("The same weighted count on map cells (half-life 6 months).", "మ్యాప్ గడులపై అదే బరువు లెక్క (అర్ధ జీవితం 6 నెలలు)."),
     ("Coordinates and dates.", "కోఆర్డినేట్లు, తేదీలు."),
     ("Half-life chosen on 2025 months.", "అర్ధ జీవితాన్ని 2025 నెలలపై ఎంచుకున్నాం."),
     ("Top 20 cells held 34.1%; a plain count of the last 3 months held 34.5%. Bar missed.", "మొదటి 20 గడుల్లో 34.1%; గత 3 నెలల సాధారణ లెక్కలో 34.5%. ప్రమాణం అందలేదు."),
     ("The plain count is what the screen shows. Coordinates are often shared between cases.", "స్క్రీన్‌పై సాధారణ లెక్కనే చూపిస్తున్నాం. కోఆర్డినేట్లను తరచూ అనేక కేసులు పంచుకుంటాయి."), N_PLACE),
    ("risen", "forecast", "not_passed",
     ("\"Recently risen\" label", "\"ఇటీవల పెరిగినవి\" గుర్తు"),
     ("A rule: 3 or more cases in the last 90 days and at least twice the 90 days before.", "నియమం: గత 90 రోజుల్లో 3 లేదా అంతకంటే ఎక్కువ కేసులు, అంతకు ముందు 90 రోజుల కంటే కనీసం రెట్టింపు."),
     ("Dates of cases per area.", "ప్రాంతం వారీగా కేసుల తేదీలు."),
     ("Rule fixed before the test.", "పరీక్షకు ముందే నియమం నిర్ణయించాం."),
     ("Labelled areas had a case next month 43.1% of the time; other busy areas 47.0%.", "గుర్తు ఉన్న ప్రాంతాల్లో తదుపరి నెల కేసు 43.1% సార్లు; ఇతర రద్దీ ప్రాంతాల్లో 47.0%."),
     ("No predictive value. It describes the recent past and is shown only as that.", "అంచనా విలువ లేదు. ఇటీవలి గతాన్ని వివరిస్తుంది; అలాగే చూపిస్తున్నాం."), N_PLACE),
    ("belts", "belts", "shown",
     ("Manufacturing belts", "తయారీ ప్రాంతాలు"),
     ("A rule: a mandal where, in 12 months, 3 or more villages each have 3 or more manufacturing cases.", "నియమం: 12 నెలల్లో 3 లేదా అంతకంటే ఎక్కువ గ్రామాల్లో ఒక్కోదానిలో 3 లేదా అంతకంటే ఎక్కువ తయారీ కేసులున్న మండలం."),
     ("Offence type, wash litres, village and mandal of the place.", "నేర రకం, ఊట లీటర్లు, ప్రదేశం గ్రామం, మండలం."),
     ("8 belt mandals found from 2025 cases alone.", "2025 కేసుల నుంచే 8 మండలాలు గుర్తించాం."),
     ("Those 8 mandals held 81.0% of 2026 manufacturing cases and 87.0% of wash litres.", "ఆ 8 మండలాల్లో 2026 తయారీ కేసుల 81.0%, ఊట లీటర్ల 87.0% ఉన్నాయి."),
     ("It shows where manufacturing cases were booked, not where all manufacturing happens.", "తయారీ కేసులు నమోదైన చోటును చూపిస్తుంది; తయారీ జరిగే అన్ని చోట్లను కాదు."), N_PLACE),
    ("movement", "movement", "shown",
     ("Movement: where the accused live and where the case is", "కదలిక: నిందితుల నివాసం, కేసు ప్రదేశం"),
     ("A count per accused entry of home mandal against case mandal.", "ప్రతి నిందితుడి నమోదుకు నివాస మండలం, కేసు మండలం లెక్క."),
     ("Mandal of the accused and mandal of the place, as written.", "రాసిన విధంగా నిందితుడి మండలం, ప్రదేశం మండలం."),
     ("Not tuned: a count.", "సర్దుబాటు లేదు: లెక్క మాత్రమే."),
     ("All data: 13.6% of accused entries are in a different mandal; 33 routes have 5 or more entries.", "మొత్తం డేటా: 13.6% నిందితుల నమోదులు వేరే మండలంలో; 5 లేదా అంతకంటే ఎక్కువ నమోదులున్న మార్గాలు 33."),
     ("A route with fewer than 5 entries is never shown, on any screen or export.", "5 కంటే తక్కువ నమోదులున్న మార్గాన్ని ఏ స్క్రీన్‌లోనూ, ఎగుమతిలోనూ చూపించం."), N_PERSON),
    ("spikes", "spikes", "shown",
     ("Spike alerts", "పెరుగుదల హెచ్చరికలు"),
     ("A Poisson test: cases of one offence type at a station in 28 days against that station's own earlier rate (alpha 0.01).", "పాయిజన్ పరీక్ష: ఒక స్టేషన్‌లో ఒక నేర రకం 28 రోజుల కేసులను ఆ స్టేషన్ సొంత గత రేటుతో పోలుస్తుంది (ఆల్ఫా 0.01)."),
     ("Dates, station and offence type.", "తేదీలు, స్టేషన్, నేర రకం."),
     ("Alpha chosen on 2025 weeks.", "ఆల్ఫాను 2025 వారాలపై ఎంచుకున్నాం."),
     ("48 alert starts (about one per station per quarter); 39 of 46 stayed above the earlier rate in the next 28 days.", "48 హెచ్చరికలు మొదలయ్యాయి (స్టేషన్‌కు త్రైమాసికానికి సుమారు ఒకటి); 46లో 39 తదుపరి 28 రోజుల్లోనూ గత రేటు కంటే ఎక్కువగానే ఉన్నాయి."),
     ("A rise in booked cases can come from a drive by the station. An alert is a prompt to look, not a finding.", "స్టేషన్ ప్రత్యేక డ్రైవ్ వల్ల కూడా నమోదైన కేసులు పెరగవచ్చు. హెచ్చరిక పరిశీలనకు సూచన, నిర్ధారణ కాదు."), N_PLACE),
    ("words", "brand", "shown",
     ("Brand and hazard words", "బ్రాండ్, ప్రమాదకర పదాలు"),
     ("Word lists on the masked description.", "మాస్క్ చేసిన వివరణపై పద జాబితాలు."),
     ("Masked description.", "మాస్క్ చేసిన వివరణ."),
     ("Hand check of 50 flags: brand 28 of 28 right, hazard 5 of 5.", "50 గుర్తింపుల చేతి తనిఖీ: బ్రాండ్ 28లో 28 సరైనవి, ప్రమాదకర 5లో 5."),
     ("Counted, not re-checked by hand.", "లెక్కించాం; చేతితో మళ్లీ తనిఖీ చేయలేదు."),
     ("A word in a description is not a laboratory result.", "వివరణలోని పదం ప్రయోగశాల ఫలితం కాదు."), N_PERSON),
    ("source", "source", "off",
     ("Source words (NDPL, another State)", "మూల పదాలు (NDPL, ఇతర రాష్ట్రం)"),
     ("Word list on the masked description.", "మాస్క్ చేసిన వివరణపై పద జాబితా."),
     ("Masked description.", "మాస్క్ చేసిన వివరణ."),
     ("Hand check: 13 of 17 right, 4 misread. Above our 20% limit.", "చేతి తనిఖీ: 17లో 13 సరైనవి, 4 తప్పుగా చదివినవి. మా 20% పరిమితి దాటింది."),
     ("Not run: switched off after the 2025 check.", "నడపలేదు: 2025 తనిఖీ తర్వాత ఆపివేశాం."),
     ("Switched off. The register's offence type already marks non-duty-paid liquor.", "ఆపివేశాం. రిజిస్టర్‌లోని నేర రకమే సుంకం చెల్లించని మద్యాన్ని సూచిస్తుంది."), N_PERSON),
    ("charging", "charging", "shown",
     ("Charging practice for cases like this one", "ఇలాంటి కేసులకు ఛార్జింగ్ పద్ధతి"),
     ("A small decision tree (depth 8) that gives the share of similar cases charged under each section-level pattern.", "చిన్న నిర్ణయ వృక్షం (లోతు 8): ఇలాంటి కేసుల్లో ప్రతి సెక్షన్-స్థాయి నమూనా వాటాను ఇస్తుంది."),
     ("Offence type, itemised seizure, quantities, vehicle, arrest status. No date and no station.", "నేర రకం, అంశాల వారీ స్వాధీనం, పరిమాణాలు, వాహనం, అరెస్టు స్థితి. తేదీ లేదు, స్టేషన్ లేదు."),
     ("Model and depth chosen on 2025 cases.", "నమూనా, లోతును 2025 కేసులపై ఎంచుకున్నాం."),
     ("At section level 92.3% agree with what was charged, against 87.8% for the commonest 2025 pattern; outside duty-paid liquor 89.5% against 82.6%. "
      "At exact wording a plain recent count does as well or better. The section-level figures were worked out after the 2026 run.",
      "సెక్షన్ స్థాయిలో 92.3% పెట్టిన సెక్షన్లతో సరిపోతాయి; 2025లో అత్యంత సాధారణ నమూనాతో 87.8%. సుంకం చెల్లించిన మద్యం కాకుండా 89.5%, 82.6%. "
      "ఖచ్చితమైన పదాల స్థాయిలో ఇటీవలి సాధారణ లెక్క అంతే లేదా మెరుగ్గా ఉంది. సెక్షన్-స్థాయి అంకెలను 2026 పరీక్ష తర్వాత లెక్కించాం."),
     ("It describes what officers charged; it does not say what is right. A difference is for legal-cell review, not an error.", "అధికారులు పెట్టిన సెక్షన్లను వివరిస్తుంది; ఏది సరైనదో చెప్పదు. తేడా న్యాయ విభాగం సమీక్ష కోసం, పొరపాటు కాదు."), N_MODEL),
    ("rules", "rules", "shown",
     ("Rules look-up", "నియమాల శోధన"),
     ("Search over the Acts and Government Orders the Department supplied: by section or rule number, or by words.", "శాఖ అందించిన చట్టాలు, ప్రభుత్వ ఉత్తర్వులపై శోధన: సెక్షన్ లేదా నియమం సంఖ్యతో, లేదా పదాలతో."),
     ("The question, and the text of the Acts and orders.", "ప్రశ్న, చట్టాలు, ఉత్తర్వుల పాఠ్యం."),
     ("Not tuned. Fixed set of 40 questions written before the run.", "సర్దుబాటు లేదు. పరీక్షకు ముందే రాసిన 40 ప్రశ్నల స్థిర సమితి."),
     ("Number look-ups: 20 of 20 (7 of 20 on the first run, before one number-reading bug was fixed). Topic questions: right passage first in 15 of 20, in the first three in 19.",
      "సంఖ్య శోధనలు: 20లో 20 (మొదటి పరుగులో 20లో 7; ఒక సంఖ్య చదివే లోపం సరిచేశాక). అంశ ప్రశ్నలు: 20లో 15 సార్లు సరైన భాగం మొదట; 19 సార్లు మొదటి మూడింటిలో."),
     ("Only 21 of 152 rule citations in the register resolve to a text we were given. The NDPS file is a scan with reading errors.", "రిజిస్టర్‌లోని 152 నియమ ఉల్లేఖనాల్లో 21 మాత్రమే మాకు అందిన పాఠ్యంతో సరిపోయాయి. NDPS ఫైల్ స్కాన్; చదవడంలో లోపాలున్నాయి."), N_TEXT),
    ("forms", "form_remand", "shown",
     ("Pre-filling the Department's forms", "శాఖ ఫారాల ముందస్తు నింపడం"),
     ("A fixed map from register columns to form fields. Each value shows its source column.", "రిజిస్టర్ నిలువు వరుసల నుంచి ఫారం గడులకు స్థిర పట్టిక. ప్రతి విలువ దాని మూల వరుసను చూపిస్తుంది."),
     ("Register columns of the case.", "కేసు రిజిస్టర్ నిలువు వరుసలు."),
     ("Not tuned: a fixed map.", "సర్దుబాటు లేదు: స్థిర పట్టిక."),
     ("Share of fields pre-filled: grounds of arrest 61.5%, case diary 52.8%, remand 42.1%, notice 40.0%, intimation 29.2%, letter of advice 23.1%.", "ముందస్తుగా నిండిన గడుల వాటా: అరెస్టు కారణాలు 61.5%, కేసు డైరీ 52.8%, రిమాండ్ 42.1%, నోటీసు 40.0%, సమాచారం 29.2%, సలహా లేఖ 23.1%."),
     ("The register lacks time of offence, officer names, witnesses and more. Narrative sentences are marked \"draft, officer to complete\".", "రిజిస్టర్‌లో నేర సమయం, అధికారుల పేర్లు, సాక్షులు వంటివి లేవు. కథన వాక్యాలకు \"draft, officer to complete\" గుర్తు ఉంటుంది."), N_FORM),
    ("ask", "ask_insights", "shown",
     ("Ask u-FIR", "u-FIR ని అడగండి"),
     ("Keyword and phrase lists pick a question type; the answer comes from the same scoped functions as the screens.", "కీలక పదాలు, పదబంధాల జాబితాలు ప్రశ్న రకాన్ని ఎంచుకుంటాయి; స్క్రీన్‌లు వాడే అదే పరిధి ఫంక్షన్ల నుంచి జవాబు వస్తుంది."),
     ("The typed question (phone and vehicle numbers masked before logging).", "టైప్ చేసిన ప్రశ్న (లాగ్ చేసే ముందు ఫోన్, వాహన నంబర్లు మాస్క్ చేస్తాం)."),
     ("P13 register questions: 102 of 102 recognised, 99 answered with content.", "P13 రిజిస్టర్ ప్రశ్నలు: 102లో 102 గుర్తించాం; 99కి విషయంతో జవాబు."),
     ("{ask22}", "{ask22}"),
     ("Our own question set, written by the same team: a regression set, not a test of how officers will ask.", "ఇది మా బృందమే రాసిన ప్రశ్నల సమితి: రిగ్రెషన్ సమితి మాత్రమే; అధికారులు అడిగే తీరుకు పరీక్ష కాదు."), N_TEXT),
    ("risk", None, "study_only",
     ("Re-appearance risk score", "మళ్లీ కనిపించే రిస్క్ స్కోరు"),
     ("Logistic regression on a person's earlier cases and the case's features; outcome: accused again within 182 days.", "వ్యక్తి ముందు కేసులు, కేసు లక్షణాలపై లాజిస్టిక్ రిగ్రెషన్; ఫలితం: 182 రోజుల్లో మళ్లీ నిందితుడు కావడం."),
     ("Earlier-case counts, days since last case, offence type, arrest status, co-accused, litres, vehicle.", "ముందు కేసుల సంఖ్య, చివరి కేసు నుంచి రోజులు, నేర రకం, అరెస్టు స్థితి, సహ నిందితులు, లీటర్లు, వాహనం."),
     ("No better than chance: cross-validated AUC 0.45 to 0.52.", "యాదృచ్ఛికం కంటే మెరుగు కాదు: క్రాస్-వాలిడేటెడ్ AUC 0.45 నుంచి 0.52."),
     ("29 people came back; AUC 0.632 (0.530 to 0.719); top 5% found 1 of 19 against 4 of 19 for a plain count. 5 of 6 conditions failed.", "29 మంది మళ్లీ వచ్చారు; AUC 0.632 (0.530 నుంచి 0.719); మొదటి 5%లో 19లో 1, సాధారణ లెక్కలో 19లో 4. 6 షరతుల్లో 5 విఫలం."),
     ("No risk score is shown on the test data. 24 of the 29 who came back had no earlier case in the data.", "పరీక్షా డేటాపై రిస్క్ స్కోరు చూపించడం లేదు. మళ్లీ వచ్చిన 29 మందిలో 24 మందికి డేటాలో ముందు కేసు లేదు."), N_MODEL),
]
FIELDS = ("name", "method", "inputs", "result_2025", "result_2026", "limits", "never_uses")


def _ask22() -> tuple[str, str]:
    try:
        m = json.loads((ROOT / "reports" / "testdata" / "p22_metrics" / "ask_questions.json").read_text(encoding="utf-8"))["first_run"]
        return (f"P22 question set: {m['recognised']} of {m['asked']} recognised, {m['with_content']} answered with content.",
                f"P22 ప్రశ్నల సమితి: {m['asked']}లో {m['recognised']} గుర్తించాం; {m['with_content']}కి విషయంతో జవాబు.")
    except (OSError, ValueError, KeyError):
        return ("P22 question set: see reports/testdata/P22_reports_platform.md.", "P22 ప్రశ్నల సమితి: reports/testdata/P22_reports_platform.md చూడండి.")


def components() -> dict:
    a = _ask22()
    rows = []
    for key, feature, status, *pairs in C:
        on = feature is None or registry.enabled(feature)
        st = status if on or status in ("off", "study_only") else "off"
        row = {"key": key, "status": st, "status_label": {"en": STATUS[st][0], "te": STATUS[st][1]}}
        for f, (en, te) in zip(FIELDS, pairs):
            row[f] = {"en": en.replace("{ask22}", a[0]), "te": te.replace("{ask22}", a[1])}
        rows.append(row)
    return {"statement": {"en": STATEMENT[0], "te": STATEMENT[1]}, "components": rows,
            "not_shown": [r["key"] for r in rows if r["status"] in ("not_passed", "off", "study_only", "plain_count")]}
