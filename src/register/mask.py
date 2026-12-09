"""Masking of personal details in register free text (P13 item 8).

Three things are masked before any text reaches the store, a screen, an export or a log:
  * phone numbers                          -> [phone masked]
  * vehicle registration numbers           -> [vehicle no. masked]
  * names of third parties in place cells  -> [name masked]   ("house of X, S/o Y", "X's shop", "At X house premises")
and the same person cues inside contraband descriptions ("belongs to X", "owner X").

Place cells are comma-separated; the last two parts are village and mandal and are kept. In an earlier part that carries a
person cue, every word that is not a number or a generic place word is masked - deliberately over-masking rather than
guessing which words are a name. A part that is a relation ("S/o X") is masked together with the part before it.

Strict mode (the default): in the other parts before village and mandal, any word that is not a number or a generic place
word is replaced by [detail withheld]. A name can sit there with no cue word at all ("X wines", "near X mill"), and a
regular expression cannot tell a person's name from a street name - so the door / street / locality detail is withheld
rather than risked. Maps and hotspots use the register's coordinates and the village, so nothing they need is lost.
Set UFIR_MASK_PLACE_DETAIL=0 to keep that detail (person cues are still masked).

Accused are already pseudonymised by the Department ("Test Accused-N") and are left as written.
"""
from __future__ import annotations

import re

import os

NAME = "[name masked]"
DETAIL = "[detail withheld]"
PHONE = "[phone masked]"
VEHICLE = "[vehicle no. masked]"

PHONE_RE = re.compile(r"(?<!\d)(?:\+?91[\s-]?)?(?:[6-9]\d{4}[\s-]?\d{5}|\d{10})(?!\d)")   # any 10-digit run is treated as a phone
# AP07BX4521 · AP 07 BX 4521 · AP-07-BX-4521 · AP39TR1234 · old style AP 5 A 123
VEHICLE_RE = re.compile(r"\b[A-Za-z]{2}[\s.-]?\d{1,2}[\s.-]?[A-Za-z]{1,3}[\s.-]?\d{3,4}\b")
RELATION_RE = re.compile(r"(?i)\b[swdc]\s?/\s?o\b\.?")
PERSON_CUE_RE = re.compile(r"(?i)\b(house|houses|shop|shops|field|fields|land|lands|shed|sheds|premises|residence|hotel|dhaba|hut|garden|"
                           r"belongs|belonging|owned|owner|property)\b")
GENERIC = set("""a an and at the of to in on by from near nearby beside besides opp opposite behind backside back side front before after towards
way leading between inside outside outskirts middle adjacent adjoining area place point spot site corner end entrance
house houses shop shops field fields land lands shed sheds premises residence hotel dhaba hut huts garden gardens tope farm
belongs belonging owned owner property his her their own rented vacant open government govt private
road roads rd street lane centre center junction jn circle cross bridge culvert canal bund drain river stream tank pond lake well bore
village villages hamlet colony nagar peta veedhi bazar bazaar market ward town city mandal district
temple church mosque school college hospital office station bus stand stop railway gate check post panchayat
wine wines bar restaurant liquor a4 kirana pan tea stall mill godown petrol bunk pump
mango cashew palm oil coconut lemon banana paddy maize sugarcane tobacco eucalyptus casuarina teak forest hill hills
door no d h s sy survey plot flat floor block main bye pass highway nh sh""".split())
_TOK = re.compile(r"[A-Za-z][A-Za-z'’]*|\d+|[^\sA-Za-z\d]")


def mask_numbers(text: str) -> tuple[str, dict]:
    """Phones first (a phone must never be read as part of a vehicle number), then vehicle registrations."""
    n = {"phones": 0, "vehicles": 0}

    def ph(m):
        n["phones"] += 1
        return PHONE

    def vh(m):
        if not re.search(r"\d", m.group(0)) or re.fullmatch(r"(?i)(?:of|in|on|at|to|is|no|rs)[\s.-]?\d.*", m.group(0)):
            return m.group(0)
        n["vehicles"] += 1
        return VEHICLE
    text = PHONE_RE.sub(ph, text)
    text = VEHICLE_RE.sub(vh, text)
    return text, n


def _mask_words(part: str, token: str = NAME) -> str:
    out, last_masked = [], False
    for m in _TOK.finditer(part):
        w = m.group(0)
        if w[0].isalpha() and w.lower().strip("'’") not in GENERIC and len(w) > 1 or (w[0].isalpha() and len(w) == 1 and w.lower() not in GENERIC):
            if not last_masked:
                out.append(token)
            last_masked = True
        elif w in ".-" and last_masked:
            continue                                   # initials and hyphenated names collapse into one mask
        else:
            out.append(w)
            last_masked = False
    s = " ".join(out)
    s = re.sub(r"\s+([,.;:)])", r"\1", s)
    return re.sub(r"\(\s+", "(", s)


def mask_place(cell: str, strict: bool | None = None) -> tuple[str, dict]:
    """Mask third-party names in a 'door, street, locality, village, mandal' place cell. Village and mandal are kept."""
    if strict is None:
        strict = os.environ.get("UFIR_MASK_PLACE_DETAIL", "1") != "0"
    text, n = mask_numbers(cell)
    parts = text.split(",")
    keep_from = max(0, len(parts) - 2)
    flagged = set()
    for i, p in enumerate(parts[:keep_from]):
        if RELATION_RE.search(p):
            flagged.update({i, i - 1} if i > 0 else {i})
            if i + 1 < keep_from and not p.strip().rstrip(".").split()[-1:] == []:   # "S/o" alone: the name is in the next part
                if RELATION_RE.fullmatch(p.strip()) or RELATION_RE.sub("", p).strip(" .") == "":
                    flagged.add(i + 1)
        elif PERSON_CUE_RE.search(p):
            flagged.add(i)
            if re.search(r"(?i)\bof\s*$", p.strip()) and i + 1 < keep_from:           # "... opposite to the house of , X Y"
                flagged.add(i + 1)
    # a relation marker in the village / mandal parts means the cell did not follow the layout: mask those parts too
    for i in range(keep_from, len(parts)):
        if RELATION_RE.search(parts[i]):
            flagged.add(i)
    n["place_parts_masked"] = 0
    for i in sorted(flagged):
        lead = re.match(r"\s*", parts[i]).group(0)
        new = lead + _mask_words(RELATION_RE.sub(" Zzrelation ", parts[i])).strip()
        new = re.sub(r"(\[name masked\][\s.]*)+", NAME + " ", new).rstrip()
        if NAME in new:
            n["place_parts_masked"] += 1
        parts[i] = new
    n["place_parts_detail_withheld"] = 0
    if strict:
        for i in range(keep_from):
            if i in flagged:
                continue
            lead = re.match(r"\s*", parts[i]).group(0)
            new = lead + _mask_words(parts[i], DETAIL).strip()
            if DETAIL in new:
                n["place_parts_detail_withheld"] += 1
                parts[i] = new
    return ",".join(parts), n


def mask_description(cell: str) -> tuple[str, dict]:
    """Phones and vehicle numbers everywhere; names only right after an explicit person cue (owner / belongs to / S/o ...)."""
    text, n = mask_numbers(cell)
    n["description_names_masked"] = 0

    def nm(m):
        n["description_names_masked"] += 1
        return m.group(1) + " " + NAME
    text = re.sub(r"(?i)\b(belongs to|belonging to|owned by|owner(?: of the vehicle)?(?: is| namely)?|driver(?: is| namely)?|[swdc]\s?/\s?o\.?|"
                  r"sri|smt|mr\.?|mrs\.?)\s+((?:[A-Z][A-Za-z.'’]*\s*){1,4})", nm, text)
    return text, n


def locality(cell: str) -> str:
    """'village, mandal' - the last two parts of a place cell, the level shown in lists and maps."""
    parts = [p.strip() for p in cell.split(",") if p.strip() and p.strip() != "-"]
    return ", ".join(parts[-2:]) if parts else ""


def mask_free_text(text: str) -> str:
    """For anything typed or logged outside the store (questions, search boxes, exports): numbers only."""
    return mask_numbers(text)[0]
