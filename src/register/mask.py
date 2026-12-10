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


# ---- P18b: names in narrative descriptions (an officer's name was found in one description by our own check)
TITLE_RE = (r"(?:sub\s*-?\s*inspector|inspector|head\s*constable|constable|superintendent|commissioner|tahsildar|sarpanch|mediators?|panchayatdars?|"
            r"witness(?:es)?|v\.?r\.?o\.?|v\.?r\.?a\.?|s\.?h\.?o\.?)")
_ORG = r"(?:\s*,?\s*(?:\(?enforcement\)?|of police|special enforcement bureau|seb|prohibition\s*(?:and|&)\s*excise|excise|station))*"
_CAPRUN = r"((?:(?:[A-Z]\s?\.\s?)*[A-Z][A-Za-z'’]+\.?\s*){1,4})"
AFTER_TITLE_RE = re.compile(r"(?i:\b" + TITLE_RE + r"\b" + _ORG + r")\s*[,:-]?\s*(?i:of\s+|than\s+|by\s+name\s+|namely\s+|sri\s+|smt\s+)?" + _CAPRUN)
BEFORE_TITLE_RE = re.compile(_CAPRUN + r"(?=\s*,?\s*(?:\(\s*L\.?\s?W\.?|(?i:(?:the\s+)?(?:prohibition\s*(?:and|&)\s*)?(?:excise\s+)?" + TITLE_RE + r")\b))")
INITIALS_NAME_RE = re.compile(r"\b((?:[A-Z]\s?\.\s?){1,6})\s?([A-Z][a-z]{2,}[A-Za-z]*)")
NARRATIVE_RE = re.compile(r"(?i)\b(raided|raid|proceeded|conducted|noticed|apprehended|arrested|panchanama|mediators?|" + TITLE_RE + r")\b")
# words that may stay capitalised inside a narrative: offices, the trade's own vocabulary, calendar words, and common sentence words
SAFE = GENERIC | set("""prohibition excise enforcement special bureau seb inspector sub head constable superintendent commissioner staff mediator mediators
police department government act section sections rule rules crime cr fir case cases accused person persons male female unknown known
liquor liquors liqour arrack wash jaggery fermented illicitly illicit distilled id fj imfl dpl ndpl duty paid non beer whisky whiskey brandy rum vodka gin wine
toddy kallu natu sara sarai bellam spirit rectified ganja black bottle bottles btls nips tins cans drum drums pots pot packets sachets polythene plastic covers cover bags bag cartons carton
box boxes litres liters lts ltrs ltr ml kgs kg nos total sample samples sealed seized seizure destroyed spot scene offence property mrp rs cash rupees
january february march april may june july august september october november december monday tuesday wednesday thursday friday saturday sunday am pm
on at in the and of to with from by for as is was were be been one two three four five six seven eight nine ten along while when then there this that
it he she they his her their who which above said same hence therefore further later after before during under over into upon also not no each every
test motor cycle bike scooter auto car van lorry vehicle vehicles two wheeler honda hero bajaj tvs yamaha suzuki activa splendor passion pulsar
telangana andhra pradesh karnataka goa odisha tamil nadu puducherry yanam india indian state states""".split())
_LIQUOR_AFTER_INITIALS = set("liquor liquors liqour liquior arrack wash whisky whiskey brandy rum vodka gin wine beer bottles bottle".split())
_WORD = re.compile(r"[A-Za-z][A-Za-z'’]*")


def _all_safe(run: str, places: set) -> bool:
    ws = [w.lower().strip("'’") for w in _WORD.findall(run) if len(w) > 1]
    return bool(ws) and all(w in SAFE or w in places for w in ws)


def _is_narrative(text: str) -> bool:
    return len(text) >= 250 and bool(NARRATIVE_RE.search(text))


def mask_description(cell: str, places: set | None = None) -> tuple[str, dict]:
    """Phones and vehicle numbers everywhere; names after an explicit person cue (owner / belongs to / S/o ...).

    P18b adds three rules for names that carry no such cue. `places` is an optional set of lower-case words that are known village,
    mandal or station names; rule 3 leaves them alone. Rules 1 and 2 do not (P24): a word next to initials or a title is masked even
    when it is also a village name. Masking too much is accepted; a bottle size or count is never touched.
      1. initials followed by a capitalised word ("X.Y.Zzzz"), unless it is trade wording such as "I.D. Liquor" or "F.J. Wash";
      2. the capitalised words right after, or right before, an officer's or witness's title ("Sub-Inspector, ...", "... (L.W.)");
      3. in a narrative (250 characters or more, with a raid verb or a title), every capitalised word inside a sentence that is not
         an office, trade, calendar or common word."""
    places = places or set()
    text, n = mask_numbers(cell)
    n["description_names_masked"] = 0

    def nm(m):
        n["description_names_masked"] += 1
        return m.group(1) + " " + NAME
    text = re.sub(r"(?i)\b(belongs to|belonging to|owned by|owner(?: of the vehicle)?(?: is| namely)?|driver(?: is| namely)?|[swdc]\s?/\s?o\.?|"
                  r"sri|smt|mr\.?|mrs\.?)\s+((?:[A-Z][A-Za-z.'’]*\s*){1,4})", nm, text)

    def initials(m):
        if m.group(2).lower() in _LIQUOR_AFTER_INITIALS:          # P24: masked even when the word is also a village name
            return m.group(0)
        n["description_names_masked"] += 1
        return NAME
    text = INITIALS_NAME_RE.sub(initials, text)

    def after(m):
        run = m.group(1)
        if _all_safe(run, set()):                                 # P24: next to a title, a village name does not protect a word
            return m.group(0)
        n["description_names_masked"] += 1
        return m.group(0)[:m.start(1) - m.start(0)] + NAME + (" " if run.endswith(" ") else "")
    text = AFTER_TITLE_RE.sub(after, text)

    def before(m):
        if _all_safe(m.group(1), set()):
            return m.group(0)
        n["description_names_masked"] += 1
        return NAME + (" " if m.group(1).endswith(" ") else "")
    text = BEFORE_TITLE_RE.sub(before, text)
    if _is_narrative(text):
        out, pos, last = [], 0, None
        for m in _WORD.finditer(text):
            w = m.group(0)
            start_of_sentence = not re.search(r"[A-Za-z0-9\]),]\s*$", text[max(0, m.start() - 3):m.start()].replace(".", "§")) or re.search(r"[.§:;]\s*$", text[:m.start()][-3:].replace(".", "§"))
            inside_mask = text.rfind("[", 0, m.start()) > text.rfind("]", 0, m.start())
            if (w[0].isupper() and len(w) > 2 and not inside_mask and not w.isupper() and w.lower().strip("'’") not in SAFE
                    and w.lower() not in places and not start_of_sentence):
                out.append(text[pos:m.start()])
                if last != len(out) - 1 or text[pos:m.start()].strip(" .,-"):
                    out.append(NAME)
                    n["description_names_masked"] += 1
                else:                                           # a run of name words collapses into one mask
                    out.pop()
                    out.append(NAME)
                last = len(out)
                pos = m.end()
        out.append(text[pos:])
        text = "".join(out)
    text = re.sub(r"(\[name masked\][\s.,]*){2,}", NAME + " ", text)
    return text, n


def locality(cell: str) -> str:
    """'village, mandal' - the last two parts of a place cell, the level shown in lists and maps."""
    parts = [p.strip() for p in cell.split(",") if p.strip() and p.strip() != "-"]
    return ", ".join(parts[-2:]) if parts else ""


def mask_free_text(text: str) -> str:
    """For anything typed or logged outside the store (questions, search boxes, exports): numbers only."""
    return mask_numbers(text)[0]
