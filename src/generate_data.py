#!/usr/bin/env python3
"""
generate_data.py — synthetic Andhra Pradesh Excise case-record dataset WITH ground truth.

Everything produced by this script is SYNTHETIC. Persons, villages, vehicles, phone numbers,
officers and case narratives are invented; any resemblance to real persons or cases is
coincidental. Legal section references are *plausible placeholders* and every one of them is
marked "verified": false in the ground truth — they are verified against statute text in P7.

Outputs (all under data/):
  jurisdictions.json            district -> circles -> stations (+ coords, officers, places)
  raw_documents/<case_id>/*.txt free-text FIR / case-diary / chargesheet files (the ONLY input the
                                system is allowed to see)
  ground_truth.json             per-case structured truth (persons+roles, vehicles, places+lat/lon,
                                seizures normalised, offence type, sections, dates, network group)
  persons.json                  canonical persons with every name variant used in the documents
  reoffence_labels.csv          person x cutoff-date rows: features known at cutoff + 12-month label
  summary_stats.json            counts printed at the end of the run

Run:  python3 src/generate_data.py          (stdlib only; fixed seed; idempotent)
"""
from __future__ import annotations

import csv
import json
import random
import shutil
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path

SEED = 20261024
rng = random.Random(SEED)

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
RAW = DATA / "raw_documents"

N_CASES_TARGET = 300
DATE_START = date(2021, 1, 10)
DATE_END = date(2026, 9, 30)
NEW_LAW_DATE = date(2024, 7, 1)          # BNS / BNSS / BSA in force
LABEL_CUTOFFS = [date(2022, 1, 1), date(2022, 7, 1), date(2023, 1, 1), date(2023, 7, 1),
                 date(2024, 1, 1), date(2024, 7, 1), date(2025, 1, 1), date(2025, 7, 1)]

# ----------------------------------------------------------------------------------------------
# 1. JURISDICTIONS  (district -> circle -> station), coordinates are approximate real-town coords
# ----------------------------------------------------------------------------------------------
# place tuples: (name, dlat, dlon, hotspot_id or None)
J = {
    "Guntur": {"te": "గుంటూరు", "lat": 16.306, "lon": 80.436, "circles": {
        "Guntur Urban": {"stations": {
            "Guntur East": {"code": "GNT_E", "te": "గుంటూరు తూర్పు", "lat": 16.306, "lon": 80.455,
                            "places": [("Sangadigunta", 0.004, 0.006, "H4"), ("Nallapadu Road", -0.012, -0.018, None),
                                       ("Etukuru", -0.030, 0.020, None), ("Budampadu", -0.040, 0.030, None),
                                       ("Gorantla", 0.020, 0.030, None)]},
            "Guntur West": {"code": "GNT_W", "te": "గుంటూరు పశ్చిమ", "lat": 16.300, "lon": 80.410,
                            "places": [("Pattabhipuram", 0.008, 0.004, None), ("Ankireddypalem", -0.020, -0.030, None),
                                       ("Chowdavaram", 0.035, -0.010, None), ("Perecherla", 0.050, -0.040, None)]},
            "Mangalagiri": {"code": "MGL", "te": "మంగళగిరి", "lat": 16.430, "lon": 80.552,
                            "places": [("Chinakakani", 0.020, -0.010, None), ("Nidamarru", -0.030, -0.020, None),
                                       ("Kuragallu", 0.010, 0.040, None), ("Atmakur", -0.010, 0.010, None)]}}},
        "Tenali": {"stations": {
            "Tenali": {"code": "TNL", "te": "తెనాలి", "lat": 16.243, "lon": 80.640,
                       "places": [("Kolakaluru Lanka", 0.040, 0.030, "H1"), ("Pedaravuru", -0.020, 0.010, None),
                                  ("Burripalem", 0.030, -0.030, None), ("Angalakuduru", 0.015, 0.020, None),
                                  ("Chinaravuru", -0.010, 0.005, None)]},
            "Ponnur": {"code": "PNR", "te": "పొన్నూరు", "lat": 16.071, "lon": 80.549,
                       "places": [("Nidubrolu", 0.015, 0.010, None), ("Chintalapudi", -0.020, 0.030, None),
                                  ("Aravapalli", 0.030, -0.020, None), ("Kasukarru", -0.040, -0.010, None)]}}},
        "Narasaraopet": {"stations": {
            "Narasaraopet": {"code": "NRT", "te": "నరసరావుపేట", "lat": 16.234, "lon": 80.046,
                             "places": [("Ravipadu", 0.020, 0.030, None), ("Yelamanda", -0.030, 0.010, None),
                                        ("Palapadu", 0.040, -0.020, None), ("Kotappakonda Road", -0.010, -0.030, None)]},
            "Sattenapalli": {"code": "STP", "te": "సత్తెనపల్లి", "lat": 16.395, "lon": 80.150,
                             "places": [("Dhulipalla", 0.030, 0.020, None), ("Panidem", -0.020, -0.030, None),
                                        ("Nandigampadu", 0.010, 0.040, None)]},
            "Chilakaluripet": {"code": "CLP", "te": "చిలకలూరిపేట", "lat": 16.090, "lon": 80.167,
                               "places": [("Pasumarru", 0.020, 0.010, None), ("Boppudi", -0.030, 0.020, None),
                                          ("Ganapavaram", 0.030, -0.030, None)]}}}}},
    "Krishna": {"te": "కృష్ణా", "lat": 16.51, "lon": 80.63, "circles": {
        "Vijayawada": {"stations": {
            "Vijayawada North": {"code": "VJA_N", "te": "విజయవాడ ఉత్తర", "lat": 16.530, "lon": 80.640,
                                 "places": [("Gollapudi", 0.020, -0.050, None), ("Payakapuram", 0.030, 0.010, None),
                                            ("Ramavarappadu", 0.010, 0.050, None), ("Nunna", 0.050, 0.030, None)]},
            "Vijayawada South": {"code": "VJA_S", "te": "విజయవాడ దక్షిణ", "lat": 16.490, "lon": 80.650,
                                 "places": [("Krishnalanka", -0.010, 0.005, None), ("Yanamalakuduru", -0.030, 0.020, None),
                                            ("Penamaluru", -0.040, 0.050, None), ("Kanuru", -0.005, 0.040, None)]}}},
        "Nuzvid": {"stations": {
            "Gannavaram": {"code": "GNV", "te": "గన్నవరం", "lat": 16.541, "lon": 80.802,
                           "places": [("NH-16 Keesara Checkpost", 0.012, 0.018, "H2"), ("Surampalli", -0.020, -0.030, None),
                                      ("Buddhavaram", 0.030, -0.010, None), ("Mustabada", 0.040, 0.030, None)]},
            "Nuzvid": {"code": "NZV", "te": "నూజివీడు", "lat": 16.788, "lon": 80.846,
                       "places": [("Ramannagudem", 0.020, 0.020, None), ("Digavalli", -0.030, 0.010, None),
                                  ("Kokilampadu", 0.010, -0.040, None), ("Meerjapuram", -0.015, 0.035, None)]}}},
        "Machilipatnam": {"stations": {
            "Machilipatnam": {"code": "MTM", "te": "మచిలీపట్నం", "lat": 16.187, "lon": 81.138,
                              "places": [("Chilakalapudi", 0.010, 0.010, None), ("Manginapudi Beach Road", 0.030, 0.040, None),
                                         ("Rudravaram", -0.010, -0.030, None), ("Tallapalem", -0.030, 0.020, None)]},
            "Pedana": {"code": "PDN", "te": "పెడన", "lat": 16.258, "lon": 81.144,
                       "places": [("Kappaladoddi", 0.030, -0.020, None), ("Chennuru", -0.010, 0.030, None),
                                  ("Gudur", 0.040, 0.010, None)]},
            "Gudivada": {"code": "GDV", "te": "గుడివాడ", "lat": 16.436, "lon": 80.992,
                         "places": [("Moturu", 0.020, -0.030, None), ("Doddipatla", -0.030, 0.020, None),
                                    ("Nandivada", 0.040, 0.030, None), ("Lingavaram", 0.010, 0.040, None)]}}}}},
    "East Godavari": {"te": "తూర్పు గోదావరి", "lat": 17.0, "lon": 81.8, "circles": {
        "Rajamahendravaram": {"stations": {
            "Rajamahendravaram": {"code": "RJY", "te": "రాజమహేంద్రవరం", "lat": 17.005, "lon": 81.777,
                                  "places": [("Bommuru", -0.020, 0.030, None), ("Dowleswaram", -0.040, 0.010, None),
                                             ("Katheru", 0.010, -0.020, None), ("Rajavolu", 0.030, 0.030, None)]},
            "Kovvur": {"code": "KVR", "te": "కొవ్వూరు", "lat": 17.016, "lon": 81.727,
                       "places": [("Vadapalli", 0.030, -0.020, None), ("Pasivedala", 0.020, -0.040, None),
                                  ("Madduru", -0.010, -0.030, None)]}}},
        "Kakinada": {"stations": {
            "Kakinada": {"code": "KKD", "te": "కాకినాడ", "lat": 16.989, "lon": 82.247,
                         "places": [("Jagannaickpur", -0.010, 0.010, None), ("Sarpavaram", 0.030, -0.030, None),
                                    ("Turangi", -0.030, -0.010, None), ("Vakalapudi", 0.040, 0.010, None)]},
            "Peddapuram": {"code": "PDP", "te": "పెద్దాపురం", "lat": 17.077, "lon": 82.138,
                           "places": [("Kandrakota", 0.015, -0.012, "H3"), ("Divili", -0.020, 0.020, None),
                                      ("Valuthimmapuram", 0.030, 0.010, None), ("Rajupalem", -0.030, -0.020, None)]},
            "Samalkot": {"code": "SMK", "te": "సామర్లకోట", "lat": 17.053, "lon": 82.171,
                         "places": [("Pedabrahmadevam", 0.010, 0.020, None), ("Vetlapalem", -0.020, 0.010, None),
                                    ("Undur", 0.020, -0.030, None)]}}},
        "Amalapuram": {"stations": {
            "Amalapuram": {"code": "AMP", "te": "అమలాపురం", "lat": 16.578, "lon": 82.006,
                           "places": [("Muktheswaram", 0.030, 0.010, None), ("Bhatlapalem", -0.020, -0.020, None),
                                      ("Indupalli", 0.010, -0.030, None), ("Palagummi", -0.030, 0.030, None)]},
            "Ramachandrapuram": {"code": "RCP", "te": "రామచంద్రపురం", "lat": 16.838, "lon": 82.028,
                                 "places": [("Draksharama", 0.020, 0.020, None), ("Vedurupaka", -0.020, 0.010, None),
                                            ("Kapavaram", 0.030, -0.020, None)]}}}}},
}

# ----------------------------------------------------------------------------------------------
# 2. NAME POOLS   (canonical, [transliteration variants], telugu script, gender)
# ----------------------------------------------------------------------------------------------
GIVEN = [
    ("Venkatesh", ["Venkatesu", "Venkatesam", "Venkateswarlu"], "వెంకటేష్", "M"),
    ("Ramu", ["Ramudu", "Rama Rao", "Ramaiah"], "రాము", "M"),
    ("Srinivas", ["Srinivasulu", "Seenu", "Sreenivas", "Srinu"], "శ్రీనివాస్", "M"),
    ("Nagaraju", ["Naga Raju", "Nagaraj", "Nagaraju"], "నాగరాజు", "M"),
    ("Suresh", ["Suresh Babu", "Suri"], "సురేష్", "M"),
    ("Ravi", ["Ravi Kumar", "Ravindra"], "రవి", "M"),
    ("Kondaiah", ["Kondayya", "Konda"], "కొండయ్య", "M"),
    ("Subbarao", ["Subba Rao", "Subbarayudu", "Subbu"], "సుబ్బారావు", "M"),
    ("Lakshmaiah", ["Lakshmayya", "Laxmaiah", "Lachaiah"], "లక్ష్మయ్య", "M"),
    ("Prasad", ["Prasada Rao", "Prasadu"], "ప్రసాద్", "M"),
    ("Krishna", ["Krishnaiah", "Kistaiah", "Kishna"], "కృష్ణ", "M"),
    ("Anjaneyulu", ["Anjaiah", "Anji", "Anjaneyalu"], "ఆంజనేయులు", "M"),
    ("Mallikarjuna", ["Mallikharjuna", "Malli", "Mallesh"], "మల్లికార్జున", "M"),
    ("Govind", ["Govindu", "Govinda Rao"], "గోవింద్", "M"),
    ("Yesu", ["Yesu Babu", "Yesaiah"], "యేసు", "M"),
    ("Satyanarayana", ["Satyam", "Satti Babu", "Sathyanarayana"], "సత్యనారాయణ", "M"),
    ("Bhaskar", ["Bhaskara Rao", "Bhasker"], "భాస్కర్", "M"),
    ("Durga Rao", ["Durgarao", "Durga"], "దుర్గారావు", "M"),
    ("Appa Rao", ["Apparao", "Appala Naidu"], "అప్పారావు", "M"),
    ("Ganesh", ["Ganesha", "Ganapathi"], "గణేష్", "M"),
    ("Raghu", ["Raghava", "Raghavulu"], "రఘు", "M"),
    ("Koteswara Rao", ["Koti", "Koteswar Rao", "Koteswararao"], "కోటేశ్వరరావు", "M"),
    ("Naresh", ["Naresh Babu"], "నరేష్", "M"),
    ("Peddi Raju", ["Peddiraju"], "పెద్దిరాజు", "M"),
    ("Adi Narayana", ["Adinarayana", "Adi"], "ఆదినారాయణ", "M"),
    ("Balaji", ["Balaji"], "బాలాజీ", "M"),
    ("Sambasiva Rao", ["Samba", "Sambasivarao"], "సాంబశివరావు", "M"),
    ("Veeraiah", ["Veerayya", "Veera"], "వీరయ్య", "M"),
    ("Narayana", ["Narayana Rao", "Narayanudu"], "నారాయణ", "M"),
    ("Hanumantha Rao", ["Hanumanthu", "Hanmanth"], "హనుమంతరావు", "M"),
    ("Siva", ["Sivaiah", "Shiva", "Sivudu"], "శివ", "M"),
    ("Gopi", ["Gopi Krishna", "Gopaiah"], "గోపి", "M"),
    ("Mohan", ["Mohan Rao", "Mohana Rao"], "మోహన్", "M"),
    ("Rajesh", ["Rajesh Kumar", "Raju"], "రాజేష్", "M"),
    ("Khaja", ["Khaja Bhai", "Khaza"], "ఖాజా", "M"),
    ("Rafi", ["Rafee", "Mohammad Rafi"], "రఫీ", "M"),
    ("Basha", ["Baasha", "Mastan Basha"], "బాషా", "M"),
    ("Lakshmi", ["Laxmi", "Lakshmamma"], "లక్ష్మి", "F"),
    ("Nagamani", ["Naga Mani"], "నాగమణి", "F"),
    ("Ramulamma", ["Ramulu Amma"], "రాములమ్మ", "F"),
    ("Venkatamma", ["Venkamma"], "వెంకటమ్మ", "F"),
    ("Padma", ["Padmavathi"], "పద్మ", "F"),
    ("Kotamma", ["Kotamma"], "కోటమ్మ", "F"),
]
SURNAMES = [("Kotha", "కొత్త"), ("Gudivada", "గుడివాడ"), ("Chintala", "చింతల"), ("Boddu", "బొడ్డు"),
            ("Yarlagadda", "యార్లగడ్డ"), ("Pothula", "పోతుల"), ("Kommineni", "కొమ్మినేని"), ("Vemula", "వేముల"),
            ("Mekala", "మేకల"), ("Nalluri", "నల్లూరి"), ("Ganta", "గంట"), ("Shaik", "షేక్"), ("Dasari", "దాసరి"),
            ("Pamarthi", "పామర్తి"), ("Kakarla", "కాకర్ల"), ("Jonnalagadda", "జొన్నలగడ్డ"), ("Bandaru", "బండారు"),
            ("Palli", "పల్లి"), ("Tummala", "తుమ్మల"), ("Gorantla", "గోరంట్ల"), ("Chekka", "చెక్క"), ("Madala", "మాదల"),
            ("Bathula", "బత్తుల"), ("Pilli", "పిల్లి"), ("Maddala", "మద్దాల"), ("Karri", "కర్రి"), ("Dadi", "దాడి"),
            ("Kondru", "కొండ్రు"), ("Mulpuri", "ముల్పూరి"), ("Sunkara", "సుంకర")]
ALIASES = [("Pandu", "పండు"), ("Chinna", "చిన్న"), ("Bujji", "బుజ్జి"), ("Nani", "నాని"), ("Babji", "బాబ్జి"),
           ("Dora", "దొర"), ("Kittu", "కిట్టు"), ("Munna", "మున్నా"), ("Gandhi", "గాంధీ"), ("Pedda", "పెద్ద"),
           ("Bullodu", "బుల్లోడు"), ("Simham", "సింహం"), ("Tiger", "టైగర్"), ("Bablu", "బబ్లు"), ("Chanti", "చంటి"),
           ("Kanna", "కన్న"), ("Gudu", "గుడు"), ("Pulla", "పుల్ల"), ("Vadde", "వడ్డే"), ("Babu", "బాబు")]
VEHICLE_TYPES = [("Hero Splendor motorcycle", "మోటార్ సైకిల్"), ("Bajaj Pulsar motorcycle", "మోటార్ సైకిల్"),
                 ("TVS XL moped", "మోపెడ్"), ("Bajaj auto-rickshaw", "ఆటో"), ("Mahindra Bolero", "బొలెరో వాహనం"),
                 ("Tata Ace mini-lorry", "టాటా ఏస్"), ("Ashok Leyland lorry", "లారీ"), ("Maruti Swift car", "కారు"),
                 ("Mahindra tractor with trailer", "ట్రాక్టర్"), ("Toyota Innova", "ఇన్నోవా కారు")]
REG_SERIES = ["AP07", "AP16", "AP05", "AP39", "AP31", "AP21", "TS09", "AP29", "AP09"]
REG_LETTERS = ["BX", "CT", "AV", "DK", "BJ", "CQ", "AZ", "BN", "DA", "TA", "AQ", "CE"]

OFFENCES = {
    "id_arrack": {"label": "Possession/sale of illicitly distilled liquor (ID arrack)", "w": 26},
    "wash_destruction": {"label": "Fermented jaggery wash detected and destroyed", "w": 12},
    "ndpl_transport": {"label": "Transport of non-duty-paid liquor (NDPL)", "w": 18},
    "sale_without_licence": {"label": "Sale of liquor without licence (belt shop)", "w": 16},
    "ganja": {"label": "Possession/transport of ganja (NDPS)", "w": 18},
    "decoy": {"label": "Decoy operation — sale of ID arrack to decoy", "w": 10},
}
# Plausible placeholders ONLY. All marked verified:false in ground truth; verified in P7.
SECTIONS = {
    "id_arrack": {"excise": [("A.P. Excise Act, 1968", "34(a)"), ("A.P. Prohibition Act, 1995", "7(1)(a)"), ("A.P. Prohibition Act, 1995", "8(b)")],
                  "ipc": [("IPC, 1860", "273")], "bns": [("BNS, 2023", "275")]},
    "wash_destruction": {"excise": [("A.P. Excise Act, 1968", "34(a)"), ("A.P. Prohibition Act, 1995", "7(1)(b)")],
                         "ipc": [("IPC, 1860", "290")], "bns": [("BNS, 2023", "292")]},
    "ndpl_transport": {"excise": [("A.P. Excise Act, 1968", "34(e)"), ("A.P. Excise Act, 1968", "34(a)")],
                       "ipc": [("IPC, 1860", "420")], "bns": [("BNS, 2023", "318(4)")]},
    "sale_without_licence": {"excise": [("A.P. Excise Act, 1968", "34(a)"), ("A.P. Excise Act, 1968", "37")],
                             "ipc": [], "bns": []},
    "ganja": {"excise": [], "ipc": [], "bns": []},   # NDPS handled by quantity
    "decoy": {"excise": [("A.P. Excise Act, 1968", "34(a)"), ("A.P. Prohibition Act, 1995", "8(a)")],
              "ipc": [], "bns": []},
}

# ----------------------------------------------------------------------------------------------
# helpers
# ----------------------------------------------------------------------------------------------
def rdate(a: date, b: date) -> date:
    return a + timedelta(days=rng.randint(0, (b - a).days))


MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]


def fmt_date(d: date, style: int) -> str:
    """Six inconsistent date styles seen in station records."""
    if style == 0:
        return d.strftime("%d/%m/%Y")
    if style == 1:
        return f"{d.day}-{d.month}-{str(d.year)[2:]}"
    if style == 2:
        suf = "th" if 11 <= d.day <= 13 else {1: "st", 2: "nd", 3: "rd"}.get(d.day % 10, "th")
        return f"{d.day}{suf} {MONTHS[d.month-1]} {d.year}"
    if style == 3:
        return d.strftime("%d.%m.%Y")
    if style == 4:
        return f"{MONTHS[d.month-1]} {d.day}, {d.year}"
    return d.isoformat()


NUMWORDS = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight", 9: "nine", 10: "ten",
            12: "twelve", 15: "fifteen", 20: "twenty", 24: "twenty four", 25: "twenty five", 30: "thirty", 40: "forty", 48: "forty eight", 50: "fifty"}


def fmt_qty(q: float, unit: str, style: int) -> str:
    """Inconsistent quantity formats: '10 ltrs', 'ten litres', '10L', '2 kg 500 gms' ..."""
    if unit == "L":
        qi = int(q) if float(q).is_integer() else q
        opts = [f"{qi} ltrs", f"{qi} litres", f"{qi}L", f"{qi} Ltrs", f"{qi} liters", f"{qi} Lts"]
        if isinstance(qi, int) and qi in NUMWORDS:
            opts.append(f"{NUMWORDS[qi]} litres")
            opts.append(f"{NUMWORDS[qi]} ({qi}) ltrs")
        return opts[style % len(opts)]
    if unit == "kg":
        grams = int(round(q * 1000))
        kg, g = divmod(grams, 1000)
        opts = [f"{q} kgs", f"{q} kg", f"{grams} grams", f"{q} Kgs", f"{grams} gms"]
        if g:
            opts.append(f"{kg} kg {g} gms")
        return opts[style % len(opts)]
    if unit == "bottles":
        n = int(q)
        opts = [f"{n} bottles", f"{n} Nos. bottles", f"{n} nos", f"{n} btls"]
        if n in NUMWORDS:
            opts.append(f"{NUMWORDS[n]} bottles")
        return opts[style % len(opts)]
    return f"{q} {unit}"


def fmt_reg(reg: str, style: int) -> str:
    """AP registration written inconsistently. reg canonical like 'AP07BX4521'."""
    s, d, l, n = reg[:2], reg[2:4], reg[4:6], reg[6:]
    opts = [f"{s} {d} {l} {n}", f"{s}{d}{l}{n}", f"{s}-{d}-{l}-{n}", f"{s} {d}{l} {n}", f"{s}{d} {l} {n}",
            f"{s} {d} {l}-{n}", f"{s}{d}{l}{n}".lower(), f"{s} {d} {l} {n[:2]} {n[2:]}"]
    return opts[style % len(opts)]


def fmt_sections(secs, style: int) -> str:
    parts = []
    for s in secs:
        act, sec = s["act"], s["section"]
        short = act.replace(", 1968", "").replace(", 1995", "").replace(", 1985", "").replace(", 2023", "").replace(", 1860", "")
        if style == 0:
            parts.append(f"Sec. {sec} of {act}")
        elif style == 1:
            parts.append(f"u/s {sec} {short}")
        elif style == 2:
            parts.append(f"{sec} {short.replace('A.P. ', 'AP ').replace('Act', 'Act')}")
        else:
            parts.append(f"Section {sec} {act}")
    joiner = [", ", " r/w ", " & ", "; "][style % 4] if len(parts) > 1 else ""
    return joiner.join(parts) if joiner else (parts[0] if parts else "")


def fmt_phone(p: str, style: int) -> str:
    return [p, f"{p[:5]} {p[5:]}", f"+91 {p}", f"{p[:5]}-{p[5:]}", f"+91-{p}"][style % 5]


def pick_weighted(d):
    items = list(d.items())
    return rng.choices([k for k, _ in items], weights=[v["w"] for _, v in items])[0]


# ----------------------------------------------------------------------------------------------
# 3. BUILD JURISDICTION OBJECTS, PLACES, OFFICERS
# ----------------------------------------------------------------------------------------------
stations = {}      # code -> dict
places = {}        # place_id -> dict
officer_seq = 0


def mk_officer(rank, station_code):
    global officer_seq
    officer_seq += 1
    g = rng.choice([x for x in GIVEN if x[3] == "M"])
    s = rng.choice(SURNAMES)
    return {"officer_id": f"OFF{officer_seq:03d}", "name": f"{s[0]} {g[0]}", "name_te": f"{s[1]} {g[2]}",
            "rank": rank, "station": station_code}


jur_out = {"generated": "synthetic", "districts": []}
for dname, d in J.items():
    dd = {"district": dname, "district_te": d["te"], "lat": d["lat"], "lon": d["lon"], "circles": []}
    for cname, c in d["circles"].items():
        ci = mk_officer("Circle Inspector of Excise", None)
        cc = {"circle": cname, "circle_inspector": ci, "stations": []}
        for sname, s in c["stations"].items():
            code = s["code"]
            si = mk_officer("Sub-Inspector of Excise", code)
            ci["station"] = ci["station"] or code
            constables = [mk_officer("Excise Constable", code) for _ in range(rng.randint(2, 3))]
            pl_ids = []
            for (pname, dlat, dlon, hot) in s["places"]:
                pid = f"PL{len(places)+1:03d}"
                places[pid] = {"place_id": pid, "name": pname, "station": code, "circle": cname, "district": dname,
                               "lat": round(s["lat"] + dlat, 4), "lon": round(s["lon"] + dlon, 4),
                               "hotspot": hot}
                pl_ids.append(pid)
            stations[code] = {"code": code, "name": sname, "name_te": s["te"], "circle": cname, "district": dname,
                              "district_te": d["te"], "lat": s["lat"], "lon": s["lon"], "si": si, "ci": ci,
                              "constables": constables, "places": pl_ids,
                              # documentation style of this station (drives inconsistency)
                              "style": {"lang_w": rng.choice([(0.75, 0.2, 0.05), (0.45, 0.4, 0.15), (0.3, 0.35, 0.35), (0.6, 0.3, 0.1)]),
                                        "format": rng.choice(["formal", "narrative", "telegraphic"]),
                                        "date": rng.randint(0, 5), "qty": rng.randint(0, 5), "reg": rng.randint(0, 7),
                                        "sec": rng.randint(0, 3)}}
            cc["stations"].append({"station": sname, "station_te": s["te"], "code": code, "lat": s["lat"], "lon": s["lon"],
                                   "sub_inspector": si, "constables": constables,
                                   "places": [places[p] for p in pl_ids]})
        dd["circles"].append(cc)
    jur_out["districts"].append(dd)

jur_out["roles"] = {
    "station_si": {"scope": "station", "description": "Station Sub-Inspector — sees own station's cases"},
    "circle_inspector": {"scope": "circle", "description": "Circle Inspector — all stations in the circle"},
    "district_superintendent": {"scope": "district", "description": "District Prohibition & Excise Officer / Superintendent — all circles in the district"},
    "hq_commissioner": {"scope": "state", "description": "Commissioner / HQ — all districts"},
}
jur_out["hotspots"] = {"H1": "Kolakaluru Lanka (Tenali) — ID arrack distillation belt",
                       "H2": "NH-16 Keesara Checkpost (Gannavaram) — NDPL transport interceptions",
                       "H3": "Kandrakota (Peddapuram) — ganja transit from Agency area",
                       "H4": "Sangadigunta (Guntur East) — belt shops / sale without licence"}
station_codes = list(stations)
dist_stations = defaultdict(list)
for code, s in stations.items():
    dist_stations[s["district"]].append(code)

# ----------------------------------------------------------------------------------------------
# 4. PERSONS
# ----------------------------------------------------------------------------------------------
persons = {}


def mk_person(kind, home_station):
    pid = f"P{len(persons)+1:04d}"
    g = rng.choice(GIVEN) if kind != "accused" or rng.random() < 0.9 else rng.choice([x for x in GIVEN if x[3] == "F"])
    if kind == "accused" and rng.random() < 0.88:
        g = rng.choice([x for x in GIVEN if x[3] == "M"])
    s = rng.choice(SURNAMES)
    if s[0] == "Shaik":
        g = rng.choice([x for x in GIVEN if x[0] in ("Khaja", "Rafi", "Basha")])
    father = rng.choice([x for x in GIVEN if x[3] == "M" and x[0] != g[0]])
    st = stations[home_station]
    village = places[rng.choice(st["places"])]
    alias = rng.choice(ALIASES) if (kind == "accused" and rng.random() < 0.38) else None
    birth_year = rng.randint(1965, 2003)
    p = {"person_id": pid, "kind": kind, "given": g[0], "given_variants": g[1], "given_te": g[2], "gender": g[3],
         "surname": s[0], "surname_te": s[1], "father": father[0], "father_te": father[2],
         "alias": alias[0] if alias else None, "alias_te": alias[1] if alias else None,
         "birth_year": birth_year, "home_station": home_station, "home_district": st["district"],
         "village_id": village["place_id"], "village": village["name"],
         "phone": None, "canonical_name": f"{s[0]} {g[0]}", "canonical_name_te": f"{s[1]} {g[2]}",
         "repeat_offender": False, "network_group": None, "name_variants_used": set()}
    persons[pid] = p
    return p


N_ACCUSED, N_WITNESS = 138, 18
accused_pool = [mk_person("accused", rng.choice(station_codes)) for _ in range(N_ACCUSED)]
witness_pool = [mk_person("witness", rng.choice(station_codes)) for _ in range(N_WITNESS)]
N_REPEAT = 30
repeaters = rng.sample(accused_pool, N_REPEAT)
for p in repeaters:
    p["repeat_offender"] = True
singles = [p for p in accused_pool if not p["repeat_offender"]]


def render_name(p, mode: str, lang: str) -> str:
    """Produce one realistic written form of a person's name and record it."""
    if lang == "te":
        forms = [f"{p['surname_te']} {p['given_te']}", f"{p['given_te']} {p['surname_te']}", f"{p['surname_te'][0]}. {p['given_te']}"]
        if p["alias_te"]:
            forms.append(f"{p['surname_te']} {p['given_te']} @ {p['alias_te']}")
        out = rng.choice(forms)
    else:
        given = p["given"] if rng.random() < 0.55 else rng.choice(p["given_variants"])
        sur = p["surname"]
        if mode == "full":
            out = f"{sur} {given}"
        elif mode == "initial":
            out = f"{sur[0]}. {given}"
        elif mode == "given_first":
            out = f"{given} {sur}"
        elif mode == "alias" and p["alias"]:
            out = rng.choice([f"{sur} {given} @ {p['alias']}", f"{given} alias {p['alias']}", f"{sur} {given} alias {p['alias']}", f"{given} @ {p['alias']}"])
        elif mode == "father":
            rel = "w/o" if p["gender"] == "F" else "s/o"
            out = rng.choice([f"{sur} {given} {rel} {p['father']}", f"{given} {rel.upper()[0]}/o {p['father']}", f"{sur} {given}, {rel} {sur} {p['father']}"])
        elif mode == "given_only":
            out = given
        else:
            out = f"{sur} {given}"
        if rng.random() < 0.12:
            out = out.upper()
    p["name_variants_used"].add(out)
    return out


def name_modes_for(role):
    if role == "accused":
        return ["full", "full", "initial", "given_first", "alias", "father", "father", "given_only"]
    return ["full", "initial", "given_first", "father"]


# ----------------------------------------------------------------------------------------------
# 5. VEHICLES, PHONES, NETWORK GROUPS
# ----------------------------------------------------------------------------------------------
vehicles = {}


def mk_vehicle(vtype=None):
    vid = f"V{len(vehicles)+1:03d}"
    reg = f"{rng.choice(REG_SERIES)}{rng.choice(REG_LETTERS)}{rng.randint(1000, 9999)}"
    vt = vtype or rng.choice(VEHICLE_TYPES)
    vehicles[vid] = {"vehicle_id": vid, "registration": reg, "type": vt[0], "type_te": vt[1], "as_written": set()}
    return vehicles[vid]


def mk_phone():
    return f"{rng.choice('6789')}{rng.randint(100000000, 999999999)}"


NETWORKS = [
    {"id": "N1", "name": "Kolakaluru Lanka arrack suppliers", "stations": ["TNL", "PNR", "TNL"], "base": "H1",
     "offences": ["id_arrack", "wash_destruction", "id_arrack", "decoy"], "size": 6, "n_cases": 8},
    {"id": "N2", "name": "NH-16 NDPL transport ring", "stations": ["GNV", "NZV", "MGL", "GNV"], "base": "H2",
     "offences": ["ndpl_transport"], "size": 7, "n_cases": 8},
    {"id": "N3", "name": "Peddapuram–Kakinada ganja transit", "stations": ["PDP", "SMK", "KKD", "PDP"], "base": "H3",
     "offences": ["ganja"], "size": 6, "n_cases": 8},
    {"id": "N4", "name": "Guntur East belt-shop syndicate", "stations": ["GNT_E", "GNT_W", "GNT_E"], "base": "H4",
     "offences": ["sale_without_licence", "ndpl_transport", "sale_without_licence"], "size": 5, "n_cases": 7},
    {"id": "N5", "name": "Amalapuram–Machilipatnam coastal ring", "stations": ["AMP", "MTM", "RCP"], "base": None,
     "offences": ["ganja", "id_arrack", "ndpl_transport"], "size": 5, "n_cases": 6},
]
hot_place = {pl["hotspot"]: pl for pl in places.values() if pl["hotspot"]}
rep_iter = iter(repeaters)
for net in NETWORKS:
    members = [next(rep_iter) for _ in range(net["size"] - 1)] + [rng.choice(singles)]
    for m in members:
        m["network_group"] = net["id"]
        if rng.random() < 0.7:
            hs = rng.choice(net["stations"])
            m["home_station"], m["home_district"] = hs, stations[hs]["district"]
            v = places[rng.choice(stations[hs]["places"])]
            m["village_id"], m["village"] = v["place_id"], v["name"]
        if m["kind"] == "accused" and not m["repeat_offender"]:
            m["network_associate"] = True
    net["members"] = [m["person_id"] for m in members]
    net["vehicles"] = [mk_vehicle(rng.choice(VEHICLE_TYPES[4:8] if net["id"] in ("N2", "N3") else VEHICLE_TYPES))["vehicle_id"] for _ in range(rng.randint(2, 3))]
    net["phones"] = [mk_phone() for _ in range(2)]
    for m in members[:3]:
        m["phone"] = rng.choice(net["phones"]) if rng.random() < 0.5 else mk_phone()
non_network_repeaters = [p for p in repeaters if p["network_group"] is None]
for p in accused_pool:
    if p["phone"] is None and rng.random() < 0.45:
        p["phone"] = mk_phone()

# ----------------------------------------------------------------------------------------------
# 6. CASE PLANS
# ----------------------------------------------------------------------------------------------
cases = []


def seizure_for(offence, has_vehicle):
    if offence == "id_arrack":
        q = rng.choice([5, 8, 10, 12, 15, 20, 25, 30, 40, 50, 60])
        return [{"item": "ID arrack", "quantity": q, "unit": "L"}]
    if offence == "wash_destruction":
        q = rng.choice([100, 150, 200, 300, 400, 500, 600, 800, 1000, 1500, 2000])
        return [{"item": "fermented jaggery wash", "quantity": q, "unit": "L", "destroyed_on_spot": True},
                {"item": "ID arrack", "quantity": rng.choice([2, 5, 10]), "unit": "L"}] if rng.random() < 0.5 else \
               [{"item": "fermented jaggery wash", "quantity": q, "unit": "L", "destroyed_on_spot": True}]
    if offence == "ndpl_transport":
        n = rng.choice([48, 96, 144, 240, 480, 960]) if has_vehicle else rng.choice([12, 24, 48])
        ml = rng.choice([180, 180, 90, 375, 750])
        return [{"item": f"non-duty-paid IMFL {ml} ml bottles", "quantity": n, "unit": "bottles", "ml_per_bottle": ml, "litres": round(n * ml / 1000, 2)}]
    if offence == "sale_without_licence":
        n = rng.choice([6, 10, 12, 18, 24, 30, 36])
        ml = rng.choice([180, 180, 90, 650])
        return [{"item": f"IMFL/beer {ml} ml bottles", "quantity": n, "unit": "bottles", "ml_per_bottle": ml, "litres": round(n * ml / 1000, 2)}]
    if offence == "ganja":
        q = rng.choice([0.3, 0.5, 0.8, 1.2, 2.0, 2.5, 3.0, 5.0, 8.0, 12.0, 25.0, 40.0]) if has_vehicle else rng.choice([0.2, 0.3, 0.5, 0.75, 1.0, 1.5, 2.0])
        return [{"item": "dry ganja", "quantity": q, "unit": "kg"}]
    if offence == "decoy":
        return [{"item": "ID arrack (sold to decoy)", "quantity": rng.choice([1, 2, 3, 5]), "unit": "L"},
                {"item": "marked currency notes", "quantity": rng.choice([100, 200, 500]), "unit": "INR"}]
    return []


def sections_for(offence, d: date, seizures, n_accused, has_vehicle):
    out = []
    era = "bns" if d >= NEW_LAW_DATE else "ipc"
    if offence == "ganja":
        q = seizures[0]["quantity"]
        sub = "20(b)(ii)(A)" if q < 1 else ("20(b)(ii)(B)" if q <= 20 else "20(b)(ii)(C)")
        out.append(("NDPS Act, 1985", "8(c)"))
        out.append(("NDPS Act, 1985", sub))
        if has_vehicle:
            out.append(("NDPS Act, 1985", "25"))
        if n_accused >= 2:
            out.append(("NDPS Act, 1985", "29"))
    else:
        out.extend(SECTIONS[offence]["excise"])
        out.extend(SECTIONS[offence][era])
    proc = ("BNSS, 2023", "35") if era == "bns" else ("CrPC, 1973", "41")
    return [{"act": a, "section": s, "era": era, "verified": False, "note": "placeholder reference — verify against statute text (P7)"} for a, s in out], \
           {"act": proc[0], "section": proc[1], "era": era, "verified": False, "kind": "procedural"}


def add_case(station_code, offence, accused_ids, d, place=None, vehicle=None, network=None, phones=None, unknown_accused=False):
    st = stations[station_code]
    if place is None:
        place = places[rng.choice(st["places"])]
    has_vehicle = vehicle is not None
    if not has_vehicle and offence in ("ndpl_transport", "ganja") and rng.random() < 0.8:
        vehicle = mk_vehicle()
        has_vehicle = True
    elif not has_vehicle and offence in ("id_arrack", "sale_without_licence") and rng.random() < 0.3:
        vehicle = mk_vehicle(rng.choice(VEHICLE_TYPES[:4]))
        has_vehicle = True
    seiz = seizure_for(offence, has_vehicle)
    secs, proc = sections_for(offence, d, seiz, len(accused_ids), has_vehicle)
    cases.append({"station": station_code, "offence": offence, "accused": list(accused_ids), "date": d, "place": place,
                  "vehicle": vehicle, "network": network, "phones": phones or [], "seizures": seiz, "sections": secs,
                  "procedural": proc, "unknown_accused": unknown_accused})


def spread_dates(n, start=DATE_START, end=DATE_END):
    return sorted(rdate(start, end) for _ in range(n))


# 6a network cases
for net in NETWORKS:
    members = net["members"]
    for d in spread_dates(net["n_cases"]):
        k = rng.choice([2, 2, 3, 1])
        acc = rng.sample(members, k)
        code = rng.choice(net["stations"])
        offence = rng.choice(net["offences"])
        if net["base"] and rng.random() < 0.65:
            place = hot_place[net["base"]]
            # make the station match the hotspot's station most of the time
            if rng.random() < 0.85:
                code = place["station"]
        else:
            place = None
        veh = vehicles[rng.choice(net["vehicles"])] if rng.random() < 0.75 else None
        ph = [rng.choice(net["phones"])] if rng.random() < 0.5 else []
        add_case(code, offence, acc, d, place=place, vehicle=veh, network=net["id"], phones=ph)

# 6b repeat-offender solo/extra cases (ensures 2–6 total appearances, incl. cross-station/district)
def pick_station_for(p):
    r = rng.random()
    if r < 0.6:
        return p["home_station"]
    if r < 0.85:
        return rng.choice([c for c in dist_stations[p["home_district"]] if c != p["home_station"]] or [p["home_station"]])
    other = [c for c in station_codes if stations[c]["district"] != p["home_district"]]
    return rng.choice(other)


appearances = Counter()
for c in cases:
    for a in c["accused"]:
        appearances[a] += 1
for p in repeaters:
    target = rng.randint(2, 5)
    need = max(0, target - appearances[p["person_id"]])
    if appearances[p["person_id"]] == 0 and need < 2:
        need = 2
    for d in spread_dates(need):
        offence = pick_weighted(OFFENCES)
        acc = [p["person_id"]]
        if rng.random() < 0.12:
            fresh = [x for x in singles if appearances[x["person_id"]] == 0 and x["network_group"] is None]
            if fresh:
                acc.append(rng.choice(fresh)["person_id"])
        code = pick_station_for(p)
        add_case(code, offence, acc, d)
        appearances[p["person_id"]] += 1
        for a in acc[1:]:
            appearances[a] += 1

# 6d hotspot filler (unknown / absconded accused, wash destruction with no accused)
HOT_OFFENCE = {"H1": ["id_arrack", "wash_destruction", "id_arrack"], "H2": ["ndpl_transport"], "H3": ["ganja"], "H4": ["sale_without_licence", "ndpl_transport"]}
hot_counts = Counter(c["place"]["hotspot"] for c in cases if c["place"]["hotspot"])
for hid, pl in hot_place.items():
    while hot_counts[hid] < rng.randint(16, 22):
        offence = rng.choice(HOT_OFFENCE[hid])
        fresh = [x for x in singles if appearances[x["person_id"]] == 0 and x["network_group"] is None]
        unknown = rng.random() < 0.45 or not fresh
        acc = [] if unknown else [rng.choice(fresh)["person_id"]]
        add_case(pl["station"], offence, acc, rdate(DATE_START, DATE_END), place=pl, unknown_accused=unknown)
        for a in acc:
            appearances[a] += 1
        hot_counts[hid] += 1

# 6c single-offender cases
for p in singles:
    if appearances[p["person_id"]] > 0:
        continue
    offence = pick_weighted(OFFENCES)
    acc = [p["person_id"]]
    if rng.random() < 0.08:
        other = rng.choice([s for s in singles if appearances[s["person_id"]] == 0 and s is not p])
        acc.append(other["person_id"])
    code = pick_station_for(p)
    d = rdate(DATE_START, DATE_END)
    add_case(code, offence, acc, d)
    for a in acc:
        appearances[a] += 1

# 6e generic filler to reach target
while len(cases) < N_CASES_TARGET:
    code = rng.choice(station_codes)
    offence = rng.choice(["wash_destruction", "wash_destruction", "id_arrack", "ndpl_transport", "ganja", "decoy"])
    add_case(code, offence, [], rdate(DATE_START, DATE_END), unknown_accused=True)

cases.sort(key=lambda c: (c["date"], c["station"]))
crno = Counter()
for c in cases:
    key = (c["station"], c["date"].year)
    crno[key] += rng.randint(1, 4)
    c["cr_no"] = f"{crno[key]}/{c['date'].year}"
    c["case_id"] = f"{c['station']}_{c['date'].year}_{crno[key]:03d}"

# witnesses & complainant per case
witness_by_district = defaultdict(list)
for w in witness_pool:
    witness_by_district[w["home_district"]].append(w)
for c in cases:
    st = stations[c["station"]]
    pool = witness_by_district[st["district"]] or witness_pool
    c["witnesses"] = [w["person_id"] for w in rng.sample(pool, min(2, len(pool)))]
    c["complainant"] = st["si"]["officer_id"]
    c["staff"] = [o["officer_id"] for o in rng.sample(st["constables"], 2)]
    c["time"] = f"{rng.choice(['05', '06', '07', '11', '14', '16', '18', '19', '20', '21', '22', '23'])}{rng.choice(['00', '15', '30', '45'])}"

# ----------------------------------------------------------------------------------------------
# 7. DOCUMENT GENERATION
# ----------------------------------------------------------------------------------------------
ITEM_TEXT = {
    "ID arrack": {"en": ["ID arrack", "illicitly distilled liquor (ID arrack)", "I.D. liquor", "illicit liquor"],
                  "mixed": ["naatu saara (ID arrack)", "naatu sara", "ID saara", "natu sara"],
                  "te": ["నాటుసారా", "అక్రమంగా తయారు చేసిన సారా (ID arrack)"]},
    "ID arrack (sold to decoy)": {"en": ["ID arrack sold to the decoy", "ID liquor sold to decoy"],
                                  "mixed": ["naatu saara sold to decoy", "ID sara sold to the decoy party"], "te": ["డికాయ్‌కు విక్రయించిన నాటుసారా"]},
    "fermented jaggery wash": {"en": ["fermented jaggery wash", "jaggery wash (fermented)", "wash kept for distillation"],
                               "mixed": ["bellam ooota (fermented wash)", "pulisina bellam wash", "bellam wash"],
                               "te": ["పులిసిన బెల్లం ఊట", "బెల్లం ఊట (wash)"]},
    "dry ganja": {"en": ["dry ganja", "ganja (cannabis)", "dried ganja"], "mixed": ["ganjayi (dry ganja)", "endu ganjayi", "ganja"],
                  "te": ["ఎండు గంజాయి", "గంజాయి"]},
    "marked currency notes": {"en": ["marked currency notes"], "mixed": ["marked currency notes"], "te": ["గుర్తు పెట్టిన కరెన్సీ నోట్లు"]},
}


def item_text(seiz, lang):
    it = seiz["item"]
    if it.startswith("non-duty-paid"):
        ml = seiz["ml_per_bottle"]
        return rng.choice({"en": [f"non-duty-paid IMFL ({ml} ml) bottles", f"NDPL quarter bottles of {ml} ml", f"Telangana-origin IMFL {ml}ml bottles (NDPL)"],
                           "mixed": [f"NDPL {ml} ml bottles (duty kattani madyam)", f"non duty paid madyam {ml}ml bottles"],
                           "te": [f"సుంకం చెల్లించని మద్యం {ml} ml బాటిళ్లు (NDPL)", f"NDPL మద్యం {ml} ml బాటిళ్లు"]}[lang])
    if it.startswith("IMFL/beer"):
        ml = seiz["ml_per_bottle"]
        return rng.choice({"en": [f"IMFL {ml} ml bottles (sold without licence)", f"liquor bottles of {ml} ml", f"beer/IMFL {ml}ml bottles"],
                           "mixed": [f"madyam {ml} ml bottles", f"IMFL {ml}ml bottles (licence lekunda ammakam)"],
                           "te": [f"మద్యం {ml} ml బాటిళ్లు (లైసెన్స్ లేకుండా విక్రయం)", f"IMFL {ml} ml బాటిళ్లు"]}[lang])
    return rng.choice(ITEM_TEXT[it][lang])


def seizure_phrase(c, lang, qs):
    parts = []
    for s in c["seizures"]:
        q = fmt_qty(s["quantity"], s["unit"], qs) if s["unit"] != "INR" else f"Rs. {s['quantity']}/- in"
        txt = f"{q} {item_text(s, lang)}"
        if s["unit"] == "bottles" and rng.random() < 0.5:
            txt += f" (about {s['litres']} litres)" if lang != "te" else f" (సుమారు {s['litres']} లీటర్లు)"
        if s.get("destroyed_on_spot"):
            txt += {"en": " which was destroyed on the spot", "mixed": " which was akkadikakkade dhwamsam (destroyed on spot)", "te": " — అక్కడికక్కడే ధ్వంసం చేశాము"}[lang]
        s.setdefault("as_written", set()).add(q)
        parts.append(txt)
    return (" and " if lang != "te" else " మరియు ").join(parts)


def person_block(pid, lang, role, c):
    p = persons[pid]
    mode = rng.choice(name_modes_for(role))
    nm = render_name(p, mode, "te" if lang == "te" else "en")
    age = c["date"].year - p["birth_year"]
    vill = p["village"]
    rel = "w/o" if p["gender"] == "F" else "s/o"
    rel_te = "భర్త" if p["gender"] == "F" else "తండ్రి"
    if lang == "te":
        extra = rng.choice([f" ({age} సం., {rel_te} {p['father_te']}, నివాసం {vill})", f", వయస్సు {age}, {vill} గ్రామం", ""])
    elif lang == "mixed":
        extra = rng.choice([f", aged {age} yrs, {rel} {p['father']}, r/o {vill} grama", f" ({age} yrs), {vill} vaasi", f", {vill} grama", ""])
    else:
        extra = rng.choice([f", aged about {age} years, {rel} {p['father']}, r/o {vill}", f" ({age}), resident of {vill}", f", r/o {vill} village", ""])
    if "/o" in nm.lower() and "/o" in extra.lower():
        extra = extra.replace(f", {rel} {p['father']}", "")
    c["_mentions"][pid].add(nm)
    return nm + extra


def vehicle_phrase(c, lang, rs):
    v = c["vehicle"]
    if not v:
        return ""
    reg = fmt_reg(v["registration"], rs)
    v["as_written"].add(reg)
    c["_veh_mentions"].add(reg)
    if lang == "te":
        return rng.choice([f" నిందితుడు {v['type_te']} నం. {reg} పై సరుకును రవాణా చేస్తున్నాడు; వాహనాన్ని కూడా స్వాధీనం చేసుకున్నాము.",
                           f" సరుకును {v['type_te']} ({reg}) లో తరలిస్తుండగా పట్టుకున్నాము. వాహనం స్వాధీనం."])
    if lang == "mixed":
        return rng.choice([f" The contraband was being transported in a {v['type']} bearing No. {reg}, which vahanam was also seized.",
                           f" Sadaru saruku was found in {v['type']} No {reg}; vehicle swadheenam chesukunnamu."])
    return rng.choice([f" The contraband was being transported in a {v['type']} bearing Regn. No. {reg}, which was also seized.",
                       f" The accused was intercepted while driving a {v['type']} bearing No. {reg}. Vehicle seized.",
                       f" A {v['type']} with registration number {reg} used for transport was seized along with the contraband."])


def officer_name(oid_or_obj, lang):
    o = oid_or_obj if isinstance(oid_or_obj, dict) else OFFICERS[oid_or_obj]
    return o["name_te"] if lang == "te" else o["name"]


OFFICERS = {}
for s in stations.values():
    OFFICERS[s["si"]["officer_id"]] = s["si"]
    OFFICERS[s["ci"]["officer_id"]] = s["ci"]
    for o in s["constables"]:
        OFFICERS[o["officer_id"]] = o


def choose_lang(st):
    return rng.choices(["en", "mixed", "te"], weights=st["style"]["lang_w"])[0]


def accused_list_text(c, lang, role="accused"):
    if not c["accused"]:
        return {"en": rng.choice(["an unknown person who fled on seeing the party", "unidentified persons who escaped into the fields", "no person present at the spot"]),
                "mixed": rng.choice(["oka gurthu teliyani vyakti who paaripoyadu on seeing us", "unknown persons escaped (parugu theesaru)"]),
                "te": rng.choice(["గుర్తు తెలియని వ్యక్తి మమ్మల్ని చూసి పారిపోయాడు", "నిందితులు పొలాల్లోకి పారిపోయారు"])}[lang]
    blocks = [person_block(pid, lang, role, c) for pid in c["accused"]]
    if len(blocks) == 1:
        return blocks[0]
    if lang == "te":
        return ", ".join(blocks[:-1]) + " మరియు " + blocks[-1]
    return "; ".join(f"(A{i+1}) {b}" for i, b in enumerate(blocks)) if rng.random() < 0.6 else ", ".join(blocks[:-1]) + " and " + blocks[-1]


def gen_fir(c):
    st = stations[c["station"]]
    sty = st["style"]
    lang = choose_lang(st)
    ds, qs, rs, ss = sty["date"], sty["qty"], sty["reg"], sty["sec"]
    if rng.random() < 0.3:
        ds = rng.randint(0, 5)
    d_txt = fmt_date(c["date"], ds)
    sec_txt = fmt_sections(c["sections"], ss)
    si = officer_name(c["complainant"], lang)
    staff = ", ".join(officer_name(o, lang) for o in c["staff"])
    w1, w2 = (person_block(w, lang, "witness", c) for w in c["witnesses"])
    place = c["place"]["name"]
    seiz = seizure_phrase(c, lang, qs)
    veh = vehicle_phrase(c, lang, rs)
    acc = accused_list_text(c, lang)
    off = c["offence"]
    hdr_en = f"ANDHRA PRADESH PROHIBITION & EXCISE DEPARTMENT\n{st['name']} Excise Station, {st['circle']} Circle, {st['district']} District\n"
    if lang == "te":
        body = (f"ఆంధ్రప్రదేశ్ నిషేధ మరియు అబ్కారీ శాఖ\n{st['name_te']} అబ్కారీ స్టేషన్, {st['district_te']} జిల్లా\n"
                f"ప్రథమ సమాచార నివేదిక (FIR)\nకేసు నం: {c['cr_no']}    తేదీ: {d_txt}\nసెక్షన్లు: {sec_txt}\n"
                f"ఫిర్యాదుదారు: {si}, సబ్-ఇన్‌స్పెక్టర్ (అబ్కారీ), {st['name_te']}\n\n")
        if off == "decoy":
            body += (f"తేదీ {d_txt} న {place} వద్ద నాటుసారా అక్రమ విక్రయం జరుగుతున్నట్లు సమాచారం అందడంతో, నేను సిబ్బంది {staff} తో కలిసి డికాయ్ ఆపరేషన్ నిర్వహించాము. "
                     f"డికాయ్ వ్యక్తి ద్వారా గుర్తు పెట్టిన కరెన్సీ నోట్లు ఇచ్చి కొనుగోలు చేయించగా, నిందితుడు {acc} సుమారు {c['time']} గంటలకు సారా విక్రయించగా పట్టుకున్నాము. ")
        else:
            body += (f"తేదీ {d_txt} న సుమారు {c['time']} గంటలకు విశ్వసనీయ సమాచారం అందిన మేరకు, నేను సిబ్బంది {staff} తో కలిసి {place} వద్దకు వెళ్లి దాడి చేశాము. "
                     + (f"అక్కడ {acc} {seiz} అక్రమంగా కలిగి ఉండగా పట్టుకున్నాము." if c["accused"] else f"అక్కడ {seiz} లభించింది; {acc}."))
        body += veh
        body += (f" సదరు సరుకును మధ్యవర్తులు {w1} మరియు {w2} సమక్షంలో పంచనామా ద్వారా స్వాధీనం చేసుకున్నాము. "
                 + ("నిందితుడిని అరెస్టు చేసి స్టేషన్‌కు తీసుకువచ్చి, పై సెక్షన్ల కింద కేసు నమోదు చేశాము." if c["accused"] else "నిందితుల గుర్తింపు కోసం దర్యాప్తు కొనసాగుతోంది."))
        if c["phones"]:
            body += f" నిందితుడి వద్ద లభించిన ఫోన్ నంబర్: {fmt_phone(c['phones'][0], rng.randint(0, 4))}."
        body += f"\n\n{si}\nసబ్-ఇన్‌స్పెక్టర్ (అబ్కారీ)"
        return body, lang
    if lang == "mixed":
        body = hdr_en + f"FIR  Cr.No. {c['cr_no']}  dt. {d_txt}\nSections: {sec_txt}\nComplainant: {si}, SI of Excise, {st['name']}\n\n"
        if off == "decoy":
            body += (f"On {d_txt} samacharam andindi that naatu saara is being sold at {place}. Nenu along with staff {staff} arranged a decoy. "
                     f"The decoy vyakti purchased saara with marked notes and at sumaru {c['time']} hrs we caught {acc} red-handed while selling. ")
        else:
            body += (f"On {d_txt} at sumaru {c['time']} hrs credible samacharam andindi regarding illegal activity at {place}. Nenu with staff {staff} went there and dadi chesaamu. "
                     + (f"Sadaru vyakti {acc} was found vaddha {seiz}." if c["accused"] else f"At the spot {seiz} was found; {acc}."))
        body += veh
        body += f" Panchanama was conducted in the presence of madhyavarthulu {w1} and {w2} and the saruku was swadheenam chesukunnamu."
        body += (" Nindithudu arrest chesi station ku teesukocchamu and case registered under the above sections." if c["accused"] else " Nindithulu paaripoyaru, enquiry continuing to identify them.")
        if c["phones"]:
            body += f" Cell number found with accused: {fmt_phone(c['phones'][0], rng.randint(0, 4))}."
        body += f"\n\n{si}\nSI of Excise"
        return body, lang
    # English — three formats
    f = sty["format"]
    if f == "telegraphic":
        body = (f"{st['name']} EXC STN // FIR // Cr.No {c['cr_no']} // dt {d_txt}\nU/s: {sec_txt}\nCompl: {si} SI\n"
                f"Info recd {c['time']} hrs re {OFFENCES[off]['label'].lower()} at {place}. Raided with staff {staff}.\n"
                f"Acc: {acc}.\nSeized: {seiz}.{veh}\nMediators: {w1}; {w2}. Panchanama drawn on spot.\n"
                + ("Acc arrested, brought to stn, case regd." if c["accused"] else "Acc absconded. Efforts on to identify.") + "\n"
                + (f"Cell: {fmt_phone(c['phones'][0], rng.randint(0, 4))}\n" if c["phones"] else "") + f"-- {si}, SI")
    elif f == "narrative":
        body = hdr_en + f"First Information Report — Crime No. {c['cr_no']} dated {d_txt}\nOffences: {sec_txt}\n\n"
        if off == "decoy":
            body += (f"I, {si}, Sub-Inspector of Excise, {st['name']}, submit that on {d_txt}, acting on information that ID arrack was being sold at {place}, "
                     f"I organised a decoy operation with staff {staff}. The decoy purchased liquor with marked currency and at about {c['time']} hours we apprehended {acc} in the act of sale.")
        else:
            body += (f"I, {si}, Sub-Inspector of Excise, {st['name']}, submit that on {d_txt} at about {c['time']} hours, on receipt of credible information, "
                     f"I proceeded with my staff {staff} to {place} and conducted a raid. "
                     + (f"There we found {acc} in unlawful possession of {seiz}." if c["accused"] else f"There we found {seiz} lying abandoned; {acc}."))
        body += veh
        body += (f" The contraband was seized under a panchanama in the presence of mediators {w1} and {w2}. "
                 + ("The accused was arrested and brought to the station and this case is registered under the sections cited above." if c["accused"]
                    else "The culprits escaped from the scene; investigation is taken up to identify them."))
        if c["phones"]:
            body += f" A mobile phone with number {fmt_phone(c['phones'][0], rng.randint(0, 4))} was found with the accused."
        body += f"\n\nSd/- {si}\nSub-Inspector of Excise"
    else:  # formal numbered
        body = hdr_en + f"FIRST INFORMATION REPORT\nCr. No. {c['cr_no']}      Date of report: {d_txt}\nSections of law: {sec_txt}\nComplainant: {si}, Sub-Inspector of Excise, {st['name']}\n\n"
        if off == "decoy":
            body += (f"1. On {d_txt} on credible information that ID arrack was being sold at {place}, the complainant along with {staff} organised a decoy operation.\n"
                     f"2. At about {c['time']} hrs the decoy purchased liquor with marked currency notes from {acc}, who was apprehended on the spot.\n")
        else:
            body += (f"1. On {d_txt} at about {c['time']} hrs, on receipt of credible information, the complainant along with {staff} proceeded to {place} and conducted a raid.\n"
                     + (f"2. On the spot {acc} was found in possession of {seiz}.\n" if c["accused"] else f"2. On the spot {seiz} was found; {acc}.\n"))
        body += f"3.{veh if veh else ' No vehicle was involved.'}\n"
        body += f"4. The property was seized under cover of a panchanama in the presence of mediators {w1} and {w2}.\n"
        body += ("5. The accused was arrested and produced before the station. A case is registered under the sections cited above and investigation is taken up.\n" if c["accused"]
                 else "5. The accused escaped. The case is registered against unknown persons and investigation is taken up.\n")
        if c["phones"]:
            body += f"6. Mobile number noted from the accused: {fmt_phone(c['phones'][0], rng.randint(0, 4))}.\n"
        body += f"\nSd/- {si}\nSub-Inspector of Excise, {st['name']}"
    return body, lang


DISCLOSURES_EN = ["disclosed that the stock was supplied by {sup} of {supv}", "stated that he was transporting the stock on the instructions of {sup}",
                  "admitted that {sup} @ his associate used to collect the liquor every week", "revealed that the vehicle belongs to {sup} of {supv}"]
DISCLOSURES_MX = ["cheppadu that saruku was supplied by {sup} of {supv} grama", "oppukunnadu that he works for {sup}", "disclosed {sup} ({supv}) is the owner of the stock"]
DISCLOSURES_TE = ["సరుకును {sup} ({supv}) నుండి తెచ్చినట్లు తెలిపాడు", "తాను {sup} కోసం పని చేస్తున్నట్లు ఒప్పుకున్నాడు", "వాహనం {sup} కు చెందినదని చెప్పాడు"]


def gen_diary(c, idx, d):
    st = stations[c["station"]]
    sty = st["style"]
    lang = choose_lang(st)
    ds = sty["date"] if rng.random() < 0.7 else rng.randint(0, 5)
    d_txt = fmt_date(d, ds)
    si = officer_name(c["complainant"], lang)
    acc_txt = accused_list_text(c, lang) if c["accused"] else None
    # supplier disclosure -> network link (only for network cases, or 15% random other repeater)
    sup_line = ""
    sup_pid = None
    if c["network"] and rng.random() < 0.7:
        net = next(n for n in NETWORKS if n["id"] == c["network"])
        others = [m for m in net["members"] if m not in c["accused"]]
        if others:
            sup_pid = rng.choice(others)
    elif rng.random() < 0.12 and c["accused"]:
        sup_pid = rng.choice(repeaters)["person_id"]
        if sup_pid in c["accused"]:
            sup_pid = None
    if sup_pid:
        sp = persons[sup_pid]
        sup = render_name(sp, rng.choice(["full", "alias", "initial", "given_first"]), "te" if lang == "te" else "en")
        c["_mentions"][sup_pid].add(sup)
        c.setdefault("_disclosed", set()).add(sup_pid)
        tmpl = rng.choice({"en": DISCLOSURES_EN, "mixed": DISCLOSURES_MX, "te": DISCLOSURES_TE}[lang])
        sup_line = tmpl.format(sup=sup, supv=sp["village"])
    w = person_block(c["witnesses"][idx % 2], lang, "witness", c)
    item = item_text(c["seizures"][0], lang)
    ph = ""
    if c["accused"] and rng.random() < 0.5:
        p0 = persons[c["accused"][0]]
        if p0["phone"]:
            ph = fmt_phone(p0["phone"], rng.randint(0, 4))
            c["_phone_mentions"].add(p0["phone"])
    veh_line = ""
    if c["vehicle"] and rng.random() < 0.6:
        reg = fmt_reg(c["vehicle"]["registration"], rng.randint(0, 7))
        c["vehicle"]["as_written"].add(reg)
        c["_veh_mentions"].add(reg)
        veh_line = {"en": f" RTA particulars of vehicle {reg} called for.", "mixed": f" Vahanam {reg} RTA details requested.", "te": f" వాహనం {reg} RTA వివరాలు కోరాము."}[lang]
    if lang == "te":
        t = f"కేసు డైరీ — పార్ట్ I\nకేసు నం {c['cr_no']}, {st['name_te']} అబ్కారీ స్టేషన్\nతేదీ: {d_txt}\n\n"
        if acc_txt:
            t += f"ఈరోజు నిందితుడు {acc_txt} ను విచారించాను." + (f" అతను {sup_line}." if sup_line else "") + (f" అతని ఫోన్ నంబర్ {ph}." if ph else "")
        else:
            t += "నిందితుల గుర్తింపు కోసం గ్రామంలో విచారణ చేశాను; ఇంకా గుర్తించలేదు."
        t += f" సాక్షి {w} వాంగ్మూలం నమోదు చేశాను. స్వాధీనం చేసుకున్న {item} నమూనాను రసాయన పరీక్షకు పంపాము.{veh_line}"
        t += " నిందితుడిని గౌరవ కోర్టు ముందు హాజరుపరచి రిమాండ్‌కు పంపాము." if (acc_txt and idx == 0) else ""
        t += f"\n\n{si}, సబ్-ఇన్‌స్పెక్టర్"
    elif lang == "mixed":
        t = f"CASE DIARY Part-I  Cr.No {c['cr_no']}  {st['name']} Exc Stn\nDate: {d_txt}\n\n"
        if acc_txt:
            t += f"Ee roju nindithudu {acc_txt} ni vicharinchanu. " + (f"Athanu {sup_line}. " if sup_line else "") + (f"His cell no is {ph}. " if ph else "")
        else:
            t += "Gramam lo enquiry chesanu to identify the nindithulu; not yet identified. "
        t += f"Statement of saakshi {w} recorded u/s 161 CrPC. Sample of {item} sent to Chemical Examiner, Regional Lab.{veh_line}"
        t += " Accused produced before Hon'ble court and remanded." if (acc_txt and idx == 0) else ""
        t += f"\n\n{si}, SI"
    else:
        s161 = "u/s 180 BNSS" if d >= NEW_LAW_DATE else "u/s 161 CrPC"
        t = f"CASE DIARY — PART I\nCr. No. {c['cr_no']} of {st['name']} Excise Station\nDate: {d_txt}\n\n"
        if acc_txt:
            t += f"Today I examined the accused {acc_txt}. " + (f"The accused {sup_line}. " if sup_line else "") + (f"Mobile number of the accused noted as {ph}. " if ph else "")
        else:
            t += "Conducted enquiry in the village to identify the culprits; no fruitful result so far. "
        t += f"Examined mediator {w} and recorded statement {s161}. Sample of {item} forwarded to the Chemical Examiner, Regional Laboratory, for analysis.{veh_line}"
        t += " The accused was produced before the Hon'ble Court and remanded to judicial custody." if (acc_txt and idx == 0) else ""
        if idx > 0 and rng.random() < 0.5:
            t += rng.choice([" Chemical Examiner's report received confirming the sample as alcohol.", " Property deposited in station malkhana; PR submitted to court.",
                             " Verified previous involvement of the accused; antecedents being collected.", " Notice issued to the vehicle owner."])
        t += f"\n\n{si}\nSub-Inspector of Excise"
    return t, lang


def gen_chargesheet(c, d):
    st = stations[c["station"]]
    sty = st["style"]
    lang = choose_lang(st)
    if lang == "te" and rng.random() < 0.5:
        lang = "en"    # chargesheets are more often English
    d_txt = fmt_date(d, sty["date"])
    fir_txt = fmt_date(c["date"], sty["date"])
    sec_txt = fmt_sections(c["sections"], rng.randint(0, 3))
    si = officer_name(c["complainant"], lang)
    ci = officer_name(st["ci"], lang)
    new = c["date"] >= NEW_LAW_DATE
    rep_sec = "Section 193 BNSS, 2023" if new else "Section 173 Cr.P.C."
    court = "Special Judge for NDPS cases" if (c["offence"] == "ganja" and c["seizures"][0]["quantity"] > 20) else f"Judicial Magistrate of First Class, {st['name']}"
    acc_blocks = []
    for i, pid in enumerate(c["accused"]):
        p = persons[pid]
        nm = render_name(p, rng.choice(["full", "father", "alias", "initial"]), "te" if lang == "te" else "en")
        c["_mentions"][pid].add(nm)
        age = c["date"].year - p["birth_year"]
        ph = ""
        if p["phone"] and rng.random() < 0.5:
            ph = f", cell {fmt_phone(p['phone'], rng.randint(0, 4))}"
            c["_phone_mentions"].add(p["phone"])
        status = rng.choice(["arrested, released on bail", "in judicial custody", "absconding — NBW obtained"])
        so = "" if "/o" in nm.lower() else (f", w/o {p['father']}" if p["gender"] == "F" else f", s/o {p['father']}")
        acc_blocks.append(f"A{i+1}. {nm}, aged {age}{so}, r/o {p['village']}, {stations[p['home_station']]['name']} mandal{ph} — {status}")
    w_blocks = [person_block(w, lang, "witness", c) for w in c["witnesses"]]
    seiz = seizure_phrase(c, lang, rng.randint(0, 5))
    veh = vehicle_phrase(c, lang, rng.randint(0, 7))
    if lang == "te":
        t = (f"గౌరవనీయ {court} కోర్టు వారి సమక్షంలో\nఅభియోగ పత్రం / తుది నివేదిక ({rep_sec})\n{st['name_te']} అబ్కారీ స్టేషన్, కేసు నం {c['cr_no']}\nFIR తేదీ: {fir_txt}    సమర్పణ తేదీ: {d_txt}\n"
             f"చట్టాలు & సెక్షన్లు: {sec_txt}\n\nనిందితులు:\n" + "\n".join(acc_blocks) +
             f"\n\nసాక్షులు:\nLW1 {si}, సబ్-ఇన్‌స్పెక్టర్ (ఫిర్యాదుదారు)\nLW2 {w_blocks[0]}\nLW3 {w_blocks[1]}\nLW4 రసాయన పరీక్షకుడు, ప్రాంతీయ ప్రయోగశాల\n\n"
             f"ఆస్తి: {seiz}.{veh}\n\nసంక్షిప్త వాస్తవాలు: తేదీ {fir_txt} న {c['place']['name']} వద్ద దాడి చేసి పై నిందితులను పైన పేర్కొన్న ఆస్తితో పట్టుకున్నాము. "
             f"దర్యాప్తులో సేకరించిన సాక్ష్యాల ఆధారంగా నిందితులపై పై సెక్షన్ల కింద అభియోగం దాఖలు చేస్తున్నాము.\n\n{ci}\nసర్కిల్ ఇన్‌స్పెక్టర్ (అబ్కారీ)")
    else:
        prefix = "Sadaru" if lang == "mixed" else "The"
        t = (f"IN THE COURT OF THE {court.upper()}\nCHARGE SHEET / FINAL REPORT under {rep_sec}\n"
             f"Excise Station: {st['name']}    Cr. No.: {c['cr_no']}\nDate of FIR: {fir_txt}    Date of submission: {d_txt}\n"
             f"Acts and Sections: {sec_txt}\nDistrict: {st['district']}   Circle: {st['circle']}\n\nACCUSED:\n" + "\n".join(acc_blocks) +
             f"\n\nLIST OF WITNESSES:\nLW1 {si}, Sub-Inspector of Excise (complainant)\nLW2 {w_blocks[0]} (mediator)\nLW3 {w_blocks[1]} (mediator)\n"
             f"LW4 Chemical Examiner, Regional Laboratory\n\nPROPERTY: {seiz}.{veh}\n\nBRIEF FACTS: {prefix} complainant on {fir_txt} raided {c['place']['name']} "
             f"and apprehended the above accused with the property mentioned. "
             + ("The investigation disclosed that the accused acted in concert and the contraband was meant for illegal sale. " if len(c["accused"]) > 1 else "")
             + f"On the evidence collected the accused are charged under the sections cited above.\n\nSubmitted by\n{ci}\nCircle Inspector of Excise, {st['circle']}")
    return t, lang


# ----------------------------------------------------------------------------------------------
# 8. WRITE EVERYTHING
# ----------------------------------------------------------------------------------------------
if RAW.exists():
    shutil.rmtree(RAW)
RAW.mkdir(parents=True)
ground = []
doc_type_counts = Counter()
lang_counts = Counter()
for c in cases:
    c["_mentions"] = defaultdict(set)
    c["_veh_mentions"] = set()
    c["_phone_mentions"] = set(c["phones"])
    cdir = RAW / c["case_id"]
    cdir.mkdir()
    docs = []
    fir, lang = gen_fir(c)
    (cdir / "01_fir.txt").write_text(fir, encoding="utf-8")
    docs.append({"file": "01_fir.txt", "type": "fir", "date": c["date"].isoformat(), "language": lang})
    doc_type_counts["fir"] += 1
    lang_counts[lang] += 1
    n_d = rng.choice([1, 2, 2, 3])
    dd = c["date"]
    for i in range(n_d):
        dd = dd + timedelta(days=rng.randint(1, 20))
        txt, lang = gen_diary(c, i, dd)
        fn = f"{i+2:02d}_case_diary_{i+1}.txt"
        (cdir / fn).write_text(txt, encoding="utf-8")
        docs.append({"file": fn, "type": "case_diary", "date": dd.isoformat(), "language": lang})
        doc_type_counts["case_diary"] += 1
        lang_counts[lang] += 1
    cs_date = None
    if c["accused"] and rng.random() < 0.58:
        cs_date = dd + timedelta(days=rng.randint(30, 120))
        txt, lang = gen_chargesheet(c, cs_date)
        fn = f"{n_d+2:02d}_chargesheet.txt"
        (cdir / fn).write_text(txt, encoding="utf-8")
        docs.append({"file": fn, "type": "chargesheet", "date": cs_date.isoformat(), "language": lang})
        doc_type_counts["chargesheet"] += 1
        lang_counts[lang] += 1
    st = stations[c["station"]]
    gt_persons = [{"person_id": pid, "role": "accused", "name_as_written": sorted(c["_mentions"][pid])} for pid in c["accused"]]
    gt_persons += [{"person_id": pid, "role": "witness", "name_as_written": sorted(c["_mentions"][pid])} for pid in c["witnesses"]]
    gt_persons += [{"person_id": pid, "role": "disclosed_associate", "name_as_written": sorted(c["_mentions"][pid])} for pid in c.get("_disclosed", set())]
    gt_places = [{"place_id": c["place"]["place_id"], "name": c["place"]["name"], "role": "offence_location", "lat": c["place"]["lat"], "lon": c["place"]["lon"], "hotspot": c["place"]["hotspot"]}]
    for pid in c["accused"]:
        v = places[persons[pid]["village_id"]]
        gt_places.append({"place_id": v["place_id"], "name": v["name"], "role": "residence", "person_id": pid, "lat": v["lat"], "lon": v["lon"], "hotspot": None})
    ground.append({
        "case_id": c["case_id"], "cr_no": c["cr_no"], "station": c["station"], "station_name": st["name"], "circle": st["circle"], "district": st["district"],
        "fir_date": c["date"].isoformat(), "legal_era": "BNS/BNSS" if c["date"] >= NEW_LAW_DATE else "IPC/CrPC",
        "offence_type": c["offence"], "offence_label": OFFENCES[c["offence"]]["label"],
        "unknown_accused": c["unknown_accused"] or not c["accused"],
        "complainant_officer_id": c["complainant"], "complainant_name": OFFICERS[c["complainant"]]["name"],
        "persons": gt_persons,
        "vehicles": ([{"vehicle_id": c["vehicle"]["vehicle_id"], "registration": c["vehicle"]["registration"], "type": c["vehicle"]["type"], "as_written": sorted(c["_veh_mentions"])}] if c["vehicle"] else []),
        "phones": sorted(c["_phone_mentions"]),
        "places": gt_places,
        "seizures": [{k: (sorted(v) if isinstance(v, set) else v) for k, v in s.items()} for s in c["seizures"]],
        "sections": c["sections"] + [c["procedural"]],
        "dates": {"fir": c["date"].isoformat(), "case_diaries": [d["date"] for d in docs if d["type"] == "case_diary"], "chargesheet": cs_date.isoformat() if cs_date else None},
        "network_group": c["network"],
        "documents": docs,
    })

(DATA / "ground_truth.json").write_text(json.dumps({"generated": "synthetic", "seed": SEED, "cases": ground}, ensure_ascii=False, indent=1), encoding="utf-8")

# persons.json
pout = []
for p in persons.values():
    pre = [f"{p['surname']} {p['given']}", f"{p['given']} {p['surname']}", f"{p['surname'][0]}. {p['given']}", p["canonical_name_te"]]
    pre += [f"{p['surname']} {v}" for v in p["given_variants"]]
    if p["alias"]:
        pre.append(f"{p['surname']} {p['given']} @ {p['alias']}")
    pout.append({"person_id": p["person_id"], "kind": p["kind"], "canonical_name": p["canonical_name"], "canonical_name_te": p["canonical_name_te"],
                 "given": p["given"], "given_variants": p["given_variants"], "surname": p["surname"], "father": p["father"], "alias": p["alias"],
                 "gender": p["gender"], "birth_year": p["birth_year"], "village": p["village"], "village_id": p["village_id"],
                 "home_station": p["home_station"], "home_district": p["home_district"], "phone": p["phone"],
                 "repeat_offender": p["repeat_offender"], "network_group": p["network_group"],
                 "n_cases_as_accused": appearances[p["person_id"]],
                 "name_variants_used": sorted(p["name_variants_used"]), "name_variants_possible": sorted(set(pre))})
(DATA / "persons.json").write_text(json.dumps({"generated": "synthetic", "persons": pout,
                                                "networks": [{k: v for k, v in n.items() if k != "stations"} | {"stations": sorted(set(n["stations"]))} for n in NETWORKS],
                                                "vehicles": [{"vehicle_id": v["vehicle_id"], "registration": v["registration"], "type": v["type"], "as_written": sorted(v["as_written"])} for v in vehicles.values()]},
                                               ensure_ascii=False, indent=1), encoding="utf-8")
(DATA / "jurisdictions.json").write_text(json.dumps(jur_out, ensure_ascii=False, indent=1), encoding="utf-8")

# reoffence labels
by_person = defaultdict(list)
for c in cases:
    for a in c["accused"]:
        by_person[a].append(c)
coacc = defaultdict(set)
for c in cases:
    for a in c["accused"]:
        coacc[a].update(x for x in c["accused"] if x != a)
rows = []
for pid, cl in by_person.items():
    cl.sort(key=lambda c: c["date"])
    p = persons[pid]
    for cut in LABEL_CUTOFFS:
        prior = [c for c in cl if c["date"] < cut]
        if not prior:
            continue
        future = [c for c in cl if cut <= c["date"] < cut + timedelta(days=365)]
        litres = sum(s.get("litres", s["quantity"] if s["unit"] == "L" else 0) for c in prior for s in c["seizures"])
        rows.append({
            "person_id": pid, "cutoff_date": cut.isoformat(),
            "n_prior_cases": len(prior),
            "days_since_last_case": (cut - prior[-1]["date"]).days,
            "days_since_first_case": (cut - prior[0]["date"]).days,
            "n_distinct_stations": len({c["station"] for c in prior}),
            "n_distinct_districts": len({stations[c["station"]]["district"] for c in prior}),
            "n_prior_ndps": sum(c["offence"] == "ganja" for c in prior),
            "n_prior_liquor": sum(c["offence"] in ("id_arrack", "ndpl_transport", "sale_without_licence", "decoy", "wash_destruction") for c in prior),
            "n_prior_with_vehicle": sum(c["vehicle"] is not None for c in prior),
            "total_prior_litres": round(litres, 2),
            "total_prior_ganja_kg": round(sum(s["quantity"] for c in prior for s in c["seizures"] if s["unit"] == "kg"), 2),
            "n_known_coaccused_before_cutoff": len({x for c in prior for x in c["accused"] if x != pid}),
            "n_prior_chargesheeted": sum(1 for c in prior if any(d["type"] == "chargesheet" for d in next(g for g in ground if g["case_id"] == c["case_id"])["documents"])),
            "age_at_cutoff": cut.year - p["birth_year"],
            "home_district": p["home_district"],
            "reoffended_12m": int(bool(future)),
            "next_case_id": future[0]["case_id"] if future else "",
        })
with (DATA / "reoffence_labels.csv").open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader()
    w.writerows(rows)

# summary
stats = {
    "cases_total": len(cases),
    "cases_per_district": dict(Counter(stations[c["station"]]["district"] for c in cases)),
    "cases_per_station": dict(Counter(c["station"] for c in cases)),
    "cases_per_year": dict(sorted(Counter(c["date"].year for c in cases).items())),
    "cases_per_offence": dict(Counter(c["offence"] for c in cases)),
    "cases_ipc_era": sum(c["date"] < NEW_LAW_DATE for c in cases), "cases_bns_era": sum(c["date"] >= NEW_LAW_DATE for c in cases),
    "cases_unknown_accused": sum(1 for c in cases if not c["accused"]),
    "persons_total": len(persons), "persons_accused_pool": N_ACCUSED, "persons_witness_pool": N_WITNESS,
    "persons_with_cases_as_accused": len(by_person),
    "repeat_offenders": sum(1 for p in persons.values() if appearances[p["person_id"]] >= 2),
    "repeat_offender_case_counts": dict(sorted(Counter(appearances[p["person_id"]] for p in persons.values() if appearances[p["person_id"]] >= 2).items())),
    "repeaters_cross_station": sum(1 for pid, cl in by_person.items() if len(cl) >= 2 and len({c["station"] for c in cl}) >= 2),
    "repeaters_cross_district": sum(1 for pid, cl in by_person.items() if len(cl) >= 2 and len({stations[c["station"]]["district"] for c in cl}) >= 2),
    "networks": {n["id"]: {"name": n["name"], "members": len(n["members"]), "cases": sum(c["network"] == n["id"] for c in cases),
                           "vehicles": len(n["vehicles"]), "stations": sorted({c["station"] for c in cases if c["network"] == n["id"]})} for n in NETWORKS},
    "hotspot_cases": {h: hot_counts[h] for h in sorted(hot_place)},
    "vehicles_total": len(vehicles), "cases_with_vehicle": sum(c["vehicle"] is not None for c in cases),
    "documents_total": sum(doc_type_counts.values()), "documents_by_type": dict(doc_type_counts), "documents_by_language": dict(lang_counts),
    "name_variants_used_total": sum(len(p["name_variants_used"]) for p in persons.values()),
    "reoffence_rows": len(rows), "reoffence_positive": sum(r["reoffended_12m"] for r in rows),
    "reoffence_positive_rate": round(sum(r["reoffended_12m"] for r in rows) / len(rows), 4),
}
(DATA / "summary_stats.json").write_text(json.dumps(stats, indent=1), encoding="utf-8")
print(json.dumps(stats, indent=1))
