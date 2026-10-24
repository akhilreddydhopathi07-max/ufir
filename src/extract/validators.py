"""Deterministic validators / normalisers. Each returns (normalized_value_or_None, ok: bool).

Written and tuned on the 2021–2023 dev documents only (see README › Honesty rules).
"""
from __future__ import annotations

import re
from datetime import date

# ------------------------------------------------------------------ vehicles
# AP / TS registration, written with any mix of spaces and hyphens, e.g. "AP 07 BX 4521", "AP07BX4521",
# "AP-07-BX-4521", "AP 07 BX-4521", "ap07bx4521", "AP 07 BX 45 21", "AP05 TA 1751"
VEHICLE_RE = re.compile(r"\b(AP|TS|TG)[\s-]?(\d{2})[\s-]?([A-Z]{1,2})[\s-]?(\d{1,2})[\s-]?(\d{2,3})\b", re.IGNORECASE)


def normalize_vehicle(text: str):
    m = VEHICLE_RE.search(text)
    if not m:
        return None, False
    state, dist, letters, n1, n2 = m.groups()
    num = n1 + n2
    if len(num) != 4:
        return None, False
    return f"{state.upper()}{dist}{letters.upper()}{num}", True


# ------------------------------------------------------------------ phones
PHONE_RE = re.compile(r"(?<!\d)(?:\+91[\s-]?)?([6-9]\d{4})[\s-]?(\d{5})(?!\d)")


def normalize_phone(text: str):
    m = PHONE_RE.search(text)
    if not m:
        return None, False
    return m.group(1) + m.group(2), True


# ------------------------------------------------------------------ quantities
NUMWORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
            "eleven": 11, "twelve": 12, "fifteen": 15, "twenty": 20, "twenty four": 24, "twenty five": 25, "thirty": 30,
            "forty": 40, "forty eight": 48, "fifty": 50, "sixty": 60, "hundred": 100}
UNIT_MAP = {
    "l": "L", "ltr": "L", "ltrs": "L", "litre": "L", "litres": "L", "liter": "L", "liters": "L", "lts": "L", "lt": "L",
    "లీటర్లు": "L", "లీటర్": "L", "లీ": "L",
    "kg": "kg", "kgs": "kg", "kilo": "kg", "kilos": "kg", "kilogram": "kg", "kilograms": "kg", "కిలోలు": "kg", "కేజీలు": "kg",
    "g": "g", "gm": "g", "gms": "g", "gram": "g", "grams": "g", "గ్రాములు": "g",
    "bottles": "bottles", "bottle": "bottles", "btls": "bottles", "btl": "bottles", "nos": "bottles", "nos.": "bottles",
    "బాటిళ్లు": "bottles", "బాటిల్స్": "bottles",
}
_NUM = r"(\d+(?:\.\d+)?)"
_WORDNUM = r"(" + "|".join(sorted(NUMWORDS, key=len, reverse=True)) + r")"
_UNIT = r"(ltrs?|litres?|liters?|lts|lt|l|kgs?|kilos?|kilograms?|grams?|gms?|g|bottles?|btls?|nos\.?|లీటర్లు|లీటర్|కిలోలు|కేజీలు|గ్రాములు|బాటిళ్లు|బాటిల్స్)"
# "2 kg 500 gms" compound
KG_G_RE = re.compile(_NUM + r"\s*kgs?\s*" + _NUM + r"\s*(?:gms?|grams?)", re.IGNORECASE)
# "ten (10) ltrs" / "ten litres" / "10 ltrs" / "10L" / "48 Nos. bottles"
QTY_RE = re.compile(r"(?<![A-Za-z\d/\-.])(?:" + _WORDNUM + r"\s*(?:\(\s*\d+\s*\)\s*)?|" + _NUM + r"\s*)" + _UNIT + r"\b\.?", re.IGNORECASE)
ML_RE = re.compile(r"(\d{2,4})\s*ml\b", re.IGNORECASE)
ABOUT_L_RE = re.compile(r"\(?\s*(?:about|సుమారు)\s*" + _NUM + r"\s*(?:litres?|liters?|ltrs?|లీటర్లు)\s*\)?", re.IGNORECASE)
CURRENCY_RE = re.compile(r"Rs\.?\s*(\d+)\s*/-", re.IGNORECASE)


def parse_quantity(text: str):
    """'10 ltrs' -> (10.0,'L'); 'ten litres' -> (10,'L'); '2 kg 500 gms' -> (2.5,'kg'); '40000 grams' -> (40.0,'kg');
    '48 btls' -> (48,'bottles'). Returns ((quantity, unit), ok)."""
    m = KG_G_RE.search(text)
    if m:
        return (round(float(m.group(1)) + float(m.group(2)) / 1000, 3), "kg"), True
    m = QTY_RE.search(text)
    if not m:
        return None, False
    word, num, unit = m.group(1), m.group(2), m.group(3)
    q = float(num) if num else float(NUMWORDS[word.lower()])
    u = UNIT_MAP.get(unit.lower().rstrip("."), None)
    if u is None:
        return None, False
    if u == "g":
        return (round(q / 1000, 3), "kg"), True
    return (q, u), True


def bottles_to_litres(n_bottles: float, ml: int) -> float:
    return round(n_bottles * ml / 1000, 2)


# ------------------------------------------------------------------ dates
MONTHS = {m.lower(): i for i, m in enumerate(["January", "February", "March", "April", "May", "June", "July", "August",
                                              "September", "October", "November", "December"], 1)}
MONTHS.update({k[:3]: v for k, v in list(MONTHS.items())})
_MON = r"(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
DATE_PATTERNS = [
    ("dmy_slash", re.compile(r"\b(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{4}|\d{2})\b")),            # 12/03/2023 12-3-23 12.03.2023
    ("ordinal", re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+" + _MON + r"\s+(\d{4})\b", re.IGNORECASE)),  # 12th March 2023
    ("mdy", re.compile(r"\b" + _MON + r"\s+(\d{1,2}),?\s*(\d{4})\b", re.IGNORECASE)),            # March 12, 2023
    ("iso", re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")),                                          # 2023-03-12
]
DATE_ANY_RE = re.compile("|".join(f"(?:{p.pattern})" for _, p in DATE_PATTERNS), re.IGNORECASE)


def parse_date(text: str):
    """Return (iso_string, ok) for the first date found in `text`, across six written styles."""
    for name, pat in DATE_PATTERNS:
        m = pat.search(text)
        if not m:
            continue
        try:
            if name == "dmy_slash":
                d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
                if y < 100:
                    y += 2000
            elif name == "ordinal":
                d, mo, y = int(m.group(1)), MONTHS[m.group(2).lower()[:3]], int(m.group(3))
            elif name == "mdy":
                mo, d, y = MONTHS[m.group(1).lower()[:3]], int(m.group(2)), int(m.group(3))
            else:
                y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
            return date(y, mo, d).isoformat(), True
        except (ValueError, KeyError):
            continue
    return None, False


TIME_RE = re.compile(r"\b(\d{2})(\d{2})\s*(?:hrs|hours|గంటలకు)", re.IGNORECASE)


def parse_time(text: str):
    m = TIME_RE.search(text)
    if not m:
        return None, False
    hh, mm = int(m.group(1)), int(m.group(2))
    if hh > 23 or mm > 59:
        return None, False
    return f"{hh:02d}:{mm:02d}", True


# ------------------------------------------------------------------ sections
ACT_ALIASES = [
    (re.compile(r"a\.?\s*p\.?\s*excise\s*act|ap\s*excise|a\.?p\.?e\.?\s*act|అబ్కారీ\s*చట్టం", re.I), "A.P. Excise Act, 1968"),
    (re.compile(r"a\.?\s*p\.?\s*prohibition\s*act|ap\s*prohibition|నిషేధ\s*చట్టం", re.I), "A.P. Prohibition Act, 1995"),
    (re.compile(r"ndps", re.I), "NDPS Act, 1985"),
    (re.compile(r"\bbnss\b", re.I), "BNSS, 2023"),
    (re.compile(r"\bbns\b", re.I), "BNS, 2023"),
    (re.compile(r"\bbsa\b", re.I), "BSA, 2023"),
    (re.compile(r"\bipc\b|indian\s*penal", re.I), "IPC, 1860"),
    (re.compile(r"cr\.?\s*p\.?\s*c\.?|criminal\s*procedure", re.I), "CrPC, 1973"),
]
PROCEDURAL = {("CrPC, 1973", "161"), ("CrPC, 1973", "173"), ("CrPC, 1973", "41"), ("BNSS, 2023", "180"), ("BNSS, 2023", "193"), ("BNSS, 2023", "35")}
# section number with optional sub-clauses; parentheses optional so "34e", "34 a", "20 b ii B", "7(1)(a)" all parse.
# Sub-clause tokens are restricted (a–e, roman numerals, A–C, 1–2 digits) and must not be an act keyword.
_SUB = r"(?!(?:ap|of|act|ipc|bns|bnss|bsa|ndps|cr|crpc|the|and|r/w|rw|excise|prohibition)\b)(?:[a-e]|[ivx]{1,3}|[A-C]|\d{1,2})"
SECTION_NO_RE = re.compile(r"(\d{1,3}(?:\s*\(?\s*" + _SUB + r"\s*\)?){0,3})", re.IGNORECASE)
# one section reference: "Sec. 34(a) of A.P. Excise Act, 1968" | "u/s 34(e) AP Excise Act" | "34(a) AP Excise Act" |
# "Section 20(b)(ii)(B) NDPS Act, 1985" | "273 IPC" | "Sec 34e AP Excise Act 1968" | "u s 34 a AP Excise Act"
SECTION_REF_RE = re.compile(
    r"(?:sec(?:tion)?s?\.?|u\s?/?\s?s|under\s+section|సెక్షన్)?\s*" + SECTION_NO_RE.pattern +
    r"\s*(?:of\s+)?((?:the\s+)?(?:A\.?\s*P\.?\s*|AP\s+|Andhra\s+Pradesh\s+)?(?:Excise|Prohibition|NDPS|BNSS|BNS|BSA|IPC|Cr\.?\s*P\.?\s*C\.?)(?:\s*Act)?(?:,?\s*\d{4})?)",
    re.IGNORECASE)
_SUB_SPLIT = re.compile(r"\(?\s*(" + _SUB + r")\s*\)?", re.IGNORECASE)


def normalize_act(text: str):
    for pat, canon in ACT_ALIASES:
        if pat.search(text):
            return canon
    return None


def canonical_section_number(raw: str) -> tuple[str, bool]:
    """'34e' -> ('34(a)'-style canonical '34(e)', loose=True); '20(b)(ii)(B)' -> same, loose=False.
    Sub-clause case is normalised: single letters lower-case, except a letter that follows a roman numeral (NDPS
    20(b)(ii)(B) convention) which is upper-cased."""
    m = re.match(r"\s*(\d{1,3})(.*)$", raw)
    if not m:
        return raw, False
    num, rest = m.group(1), m.group(2)
    loose = bool(rest.strip()) and ("(" not in rest or ")" not in rest)
    subs = [x for x in _SUB_SPLIT.findall(rest)]
    out, prev_roman = num, False
    for sub in subs:
        if re.fullmatch(r"[ivx]{1,3}", sub, re.IGNORECASE):
            sub = sub.lower(); prev_roman = True
        elif sub.isalpha():
            sub = sub.upper() if prev_roman else sub.lower(); prev_roman = False
        else:
            prev_roman = False
        out += f"({sub})"
    return out, loose


def parse_section(text: str):
    """'Sec. 34(a) of A.P. Excise Act, 1968' -> ({'act': 'A.P. Excise Act, 1968', 'section': '34(a)', 'kind': 'offence', 'loose': False}, True)"""
    m = SECTION_REF_RE.search(text)
    if not m:
        return None, False
    sec_raw, act_text = m.group(1), m.group(2)
    act = normalize_act(act_text)
    if not act:
        return None, False
    sec, loose = canonical_section_number(sec_raw)
    kind = "procedural" if (act, sec) in PROCEDURAL or act in ("CrPC, 1973", "BNSS, 2023") else "offence"
    return {"act": act, "section": sec, "kind": kind, "loose": loose}, True


def split_section_list(text: str) -> list[str]:
    """Split a 'Sections:' line into individual references, tolerating ', ', ' & ', '; ', ' r/w '."""
    parts = re.split(r"\s*(?:;|,(?!\s*\d{4})|&|\br/w\b|\bread\s+with\b)\s*", text)
    return [p.strip() for p in parts if SECTION_NO_RE.search(p)]


# ------------------------------------------------------------------ names
def clean_name(s: str) -> str:
    s = re.sub(r"\s+", " ", s).strip(" ,.;:-")
    return s


def normalize_name_for_match(s: str) -> str:
    """Fold case/punctuation and drop a trailing relation clause ('s/o X', 'w/o X') so that name identity is
    compared on the name itself; the relation is a separate attribute."""
    s = s.lower()
    s = re.sub(r",?\s*\b[swd]/o\b.*$", "", s)
    s = re.sub(r"[.,;:()\-]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


# a full stop that ends a sentence (not the dot of an initial such as "K." or "చ.")
SENT_END = r"(?<!\s[A-Za-zఀ-౿])\.\s"
