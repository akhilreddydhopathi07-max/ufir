"""Rule-based extractor (provider = "rules"). Produces the same Fact objects an LLM provider would.

P5b hardening: name, place and role extraction are anchored on cue words and document structure ("A1/A2", "accused",
"nindithudu"/"నిందితుడు", "s/o w/o d/o", "r/o", "aged", "@", "mediators"/"మధ్యవర్తులు", "works for", "supplier",
"village/grama/గ్రామం") and on explicit terminator words, never on capitalisation. Section parsing tolerates missing
punctuation ("Sec 34e AP Excise Act 1968", "u s 34 a"). Confidence is penalised when the evidence looks degraded
(no capitalisation in a Latin span, cue-only name with no relation/village/age, cue matched with a typo, unusual
length, a singleton spelling that nearly duplicates another mention in the case) so that under corruption errors go
to the review queue rather than being auto-accepted.

Honesty rules (see README): this module never reads ground_truth.json, persons.json or the generator; it contains
no gazetteer of names or places. Patterns were written on 2021–2023 documents and hardened on corrupted copies of
the same 2021–2023 documents (typo seed different from the test-set evaluation).

Every fact carries an EvidenceSpan with exact character offsets into the source document.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

try:
    from rapidfuzz import fuzz
except Exception:  # pragma: no cover
    fuzz = None

from ..ingest.loader import Document
from ..ingest.translit import skeleton_key
from . import validators as V
from .schema import CaseExtraction, EvidenceSpan, Fact

# ----------------------------------------------------------------------------------------------
# building blocks (all case-insensitive; names are letter tokens bounded by terminator words)
# ----------------------------------------------------------------------------------------------
TE = r"ఀ-౿"
LET = rf"[A-Za-z{TE}]"
TOKEN = rf"(?:{LET}[A-Za-z{TE}'\-]*\.?)"

# words that end a name span (document vocabulary, not a gazetteer)
TERMINATORS = r"""and was were is in with who of at the on to for from by ni ne a an as aged age about yrs years s/o w/o d/o
so wo do r/o ro resident residing village grama vaasi mandal alias recorded red-handed red lw mediator mediators witness
accused acc complainant compl sub-inspector si ci inspector excise station stn ltrs litres liters lts ltr kgs kg grams gms
bottles btls nos no cell mobile phone number vehicle bearing regn ru rs seized panchanama panchnama staff proceeded raided
found possession unlawful illegal vaddha vicharinchanu cheppadu oppukunnadu disclosed admitted stated revealed supplied
instructions belongs works owner arrested absconding escaped fled produced remanded examined statement sample sent
ను ని మరియు వయస్సు తండ్రి భర్త నివాసం గ్రామం సమక్షంలో వాంగ్మూలం సం కోసం కు కి సుమారు అక్రమంగా వద్ద వద్దకు తో కలిసి పని
నిందితుడు నిందితులు సాక్షి మధ్యవర్తులు అక్కడ ఈరోజు అతను అతని తాను సరుకును వాహనం లభించింది పారిపోయాడు పట్టుకున్నాము
చెందినదని నుండి పంచనామా ద్వారా అబ్కారీ సబ్-ఇన్‌స్పెక్టర్ సబ్ గంటలకు దాడి
noted acted are charged absconded abscond arrest chesi oka gurthu teliyani vyakti that he his him they their used also then
further later now not nil person persons unknown unidentified identified denied confessed said told paaripoyadu paaripoyaru
being brought regd case registered under above sections against efforts nindithudu nindithulu gramam ku teesukocchamu
identify them నేను మేము""".split()
_TERM_ALT = "|".join(sorted((re.escape(t) for t in TERMINATORS), key=len, reverse=True))
TERM = rf"(?:{_TERM_ALT})(?![A-Za-z{TE}'\-])"
LB = rf"(?<![A-Za-z{TE}'\-])"                      # left boundary: a token must start a word
# a name token: not a terminator, not "A1"/"(A2"; a trailing dot is allowed only on a one-letter initial, so a
# sentence-final "Bathula." cannot run on into the next sentence
NTOK = rf"(?!{TERM}|\(?a\d)(?:{LET}\.|{LET}[A-Za-z{TE}'\-]+)"
# tokens inside a name are separated by exactly one space: a double space is where a comma used to be
NAME = rf"({LB}{NTOK}(?: {NTOK}){{0,4}}(?: ?(?:@|alias|అలియాస్) ?{NTOK}(?: {NTOK})?)?)"
NAME_NC = "(?:" + NAME[1:-1] + ")"                   # same, non-capturing (for lookaheads)
NAME_TAIL = rf"(?=\s*(?:[,;:.()\-@]|\d|$|{TERM}|\(?a\d|\n))"   # what may follow a name
FLAGS = re.IGNORECASE

STOP_FIRST = set("""the on there sd si sub excise station stn circle district fir cr crime no acc seized mediators mediator
panchanama info raided chemical examiner regional laboratory lab hon court rta nbw judicial magistrate special judge property
brief facts list witnesses witness accused submitted inspector sadaru nenu ee athanu vahanam statement sample today mobile
cell vehicle a lw section sec sections imfl ndpl id telangana maruti toyota tata mahindra hero bajaj tvs ashok leyland innova
swift splendor pulsar bolero ace january february march april may june july august september october november december date
offences complainant compl investigation efforts nindithudu nindithulu gramam raid andhra pradesh prohibition department
report first information charge sheet final under acts case diary part exc regn rs dt sri smt mr pr cd verified notice
conducted examined arrived any nil seizure decoy unknown unidentified person persons culprits none nindithudu""".split())
TE_STOP = set("""అబ్కారీ స్టేషన్ జిల్లా సబ్-ఇన్‌స్పెక్టర్ సబ్ ఇన్‌స్పెక్టర్ సిబ్బంది తేదీ కేసు నం సెక్షన్లు ఫిర్యాదుదారు నిందితుడు
నిందితులు మధ్యవర్తులు సాక్షి సాక్షులు గంటలకు సుమారు వద్దకు వద్ద అక్కడ మరియు సమక్షంలో తండ్రి భర్త నివాసం వయస్సు గ్రామం
సం. సం ను ని ఈరోజు ఆస్తి సంక్షిప్త వాస్తవాలు సర్కిల్ చట్టాలు అభియోగ పత్రం తుది నివేదిక గౌరవనీయ కోర్టు వారి గుర్తు తెలియని
వ్యక్తి""".split())

AGE_RE = re.compile(r"aged\s+(?:about\s+)?(\d{1,2})\b|\(\s*(\d{1,2})\s*\)|\b(\d{1,2})\s*(?:yrs|years)|(\d{1,2})\s*సం|వయస్సు\s+(\d{1,2})", FLAGS)
REL = r"\b([swd])\s?/\s?o\b"
REL_RE = re.compile(rf"{REL}\s+{NAME}|(తండ్రి|భర్త)\s+{NAME}", FLAGS)
PLACE_TOK = rf"(?:nh-\d+|{NTOK})"
PLACE = rf"({LB}{PLACE_TOK}(?: {PLACE_TOK}){{0,3}})"
VILLAGE_RE = re.compile(rf"(?:\br\s?/\s?o\b|resident of|residing at|నివాసం)\s+{PLACE}|{PLACE}\s+(?:grama|vaasi|గ్రామం)", FLAGS)
OFFENCE_PLACE_RES = [
    (re.compile(rf"(?:proceeded to|went to|raided|raid at)\s+{PLACE}\s*(?:,|\.|and conducted|and|వద్ద)", FLAGS), 0.9),
    (re.compile(rf"\bto\s+{PLACE}\s*(?:,|and)\s*(?:conducted|apprehended|raided)", FLAGS), 0.9),
    (re.compile(rf"(?:activity at|sold at|selling at|being sold at|sale at)\s+{PLACE}\s*(?:[.,]|\n|$)", FLAGS), 0.85),
    (re.compile(rf"\bre\b[^.\n]{{0,80}}?\bat\s+{PLACE}\s*(?:[.,]|\n|$)", FLAGS), 0.8),
    (re.compile(rf"{PLACE}\s+వద్దకు"), 0.9),
    (re.compile(rf"{PLACE}\s+వద్ద\s+(?:నాటుసారా|దాడి)"), 0.85),
    (re.compile(rf"\bat\s+{PLACE}\s*\.?\s*(?:raided|nenu)", FLAGS), 0.85),
]
VEH_TYPE_RE = re.compile(
    r"((?:[A-Za-z][\w\-]*\s){0,2}(?:motorcycle|moped|auto-rickshaw|auto|bolero|mini-lorry|lorry|car|tractor(?: with trailer)?|innova|tvs xl|splendor|pulsar|ace)"
    r"|మోటార్ సైకిల్|మోపెడ్|ఆటో|బొలెరో వాహనం|టాటా ఏస్|లారీ|కారు|ట్రాక్టర్|ఇన్నోవా కారు)", FLAGS)
PHONE_CUE_RE = re.compile(r"(cell|mobile|phone|ph\.?|contact|number|no\.?|నంబర్|ఫోన్)", FLAGS)

ITEM_CUES = [
    ("fermented jaggery wash", re.compile(r"wash|ooota|ఊట", FLAGS)),
    ("dry ganja", re.compile(r"ganja|ganjayi|గంజాయి", FLAGS)),
    ("ID arrack", re.compile(r"arrack|saara|\bsara\b|illicit liquor|I\.?D\.? liquor|సారా", FLAGS)),
    ("liquor bottles", re.compile(r"IMFL|NDPL|liquor|madyam|మద్యం|beer|non[- ]duty", FLAGS)),
]
DESTROYED_RE = re.compile(r"destroyed|dhwamsam|ధ్వంసం", FLAGS)

SECTION_LINE_RE = re.compile(r"(?:Sections? of law|Sections?|U\s?/?\s?s|Offences|Acts and Sections|సెక్షన్లు|చట్టాలు\s*&?\s*సెక్షన్లు)\s*:?\s*([^\n]+)", FLAGS)
PROC_INLINE_RE = re.compile(r"(?:u\s?/?\s?s|under\s+Section)\s+\d{1,3}\s*(?:Cr\.?\s*P\.?\s*C\.?|BNSS(?:,?\s*\d{4})?)", FLAGS)

HEADER_DATE_RES = [
    ("fir_date_cs", re.compile(r"(?:Date of FIR|FIR తేదీ)\s*:?\s*([^\n]+?)(?:\s{2,}|$)", FLAGS | re.M)),
    ("submission", re.compile(r"(?:Date of submission|సమర్పణ తేదీ)\s*:?\s*([^\n]+?)(?:\s{2,}|$)", FLAGS | re.M)),
    ("primary", re.compile(r"(?:Date of report|dated|\bdt\.?|తేదీ|Date)\s*:?\s*(" + V.DATE_ANY_RE.pattern + r")", FLAGS)),
]
NARRATIVE_DATE_RE = re.compile(r"(?:\bOn|తేదీ)\s+(" + V.DATE_ANY_RE.pattern + r")\s*(?:న)?\s*(?:at\s+(?:about|sumaru)|సుమారు)\s+(\d{4})\s*(?:hrs|hours|గంటలకు)", FLAGS)
STATION_RE = re.compile(rf"(?:^|of\s+|,\s*|Excise Station:\s*|\d{{4}}\s{{2}}|\s)((?:{TOKEN})(?: {TOKEN})?)\s+(?:Excise Station|EXC STN)|(?:^|,\s*)([{TE}]+(?: [{TE}]+)?)\s+అబ్కారీ స్టేషన్", FLAGS | re.M)
CRNO_RE = re.compile(r"(?:Cr\.?\s*No\.?|Crime No\.?|కేసు నం)\s*:?\s*(\d+\s?/\s?\d{4})", FLAGS)
DISTRICT_RE = re.compile(rf"((?:{TOKEN})(?: {TOKEN})?)\s+District\b|([{TE}]+(?: [{TE}]+)?)\s+జిల్లా", FLAGS)

EVENT_CUES = [
    ("arrest", re.compile(r"\barrest(?:ed)?\b|అరెస్టు", FLAGS)),
    ("remand", re.compile(r"remand|రిమాండ్", FLAGS)),
    ("statement", re.compile(r"recorded statement|statement of|వాంగ్మూలం|Statement recorded|recorded u\s?/?\s?s", FLAGS)),
    ("sample_sent", re.compile(r"Chemical Examiner|రసాయన పరీక్ష|Regional Lab", FLAGS)),
    ("ce_report", re.compile(r"Chemical Examiner'?s report received", FLAGS)),
    ("absconding", re.compile(r"abscond|fled|escaped|paaripoy|పారిపోయా", FLAGS)),
]


def fuzzy_word(word: str) -> str:
    """Regex that matches `word` and its one-typo neighbours: a doubled letter, a swapped vowel, or one dropped letter.
    Matches through this path carry a confidence penalty (see _penalties)."""
    strict = "".join(("[aeiou]" if c in "aeiou" else re.escape(c)) + "{1,2}" for c in word)
    drops = [re.escape(word[:i] + word[i + 1:]) for i in range(1, len(word))]
    return "(?:" + "|".join([strict] + drops) + ")"


def cue(*words: str) -> str:
    """Alternation of fuzzy cue words; group 'cue' captures the matched surface form."""
    return r"\b(?P<cue>" + "|".join(fuzzy_word(w) if re.fullmatch(r"[a-z]+", w) else re.escape(w) for w in words) + r")\b"


_VOCAB = sorted({w for w in TERMINATORS + list(STOP_FIRST) if re.fullmatch(r"[a-z'\-]{4,}", w)} |
                {"before", "court", "hon'ble", "mobile", "examined", "produced", "statement", "recorded", "remanded", "number", "noted"})


@dataclass
class Ctx:
    doc: Document
    facts: list
    used: list          # (start, end) spans already claimed by a person rule
    seq: list


# ----------------------------------------------------------------------------------------------
class RuleExtractor:
    STRUCTURED_RULES = {"accused_A_index", "accused_chargesheet_line", "accused_telegraphic", "complainant_header", "te_complainant_header",
                        "lw1_complainant", "lw_witness", "mediators_telegraphic", "mediators_telegraphic_second"}

    def __init__(self, threshold: float = 0.8):
        self.threshold = threshold
        self.corpus: dict | None = None      # unsupervised spelling statistics over the documents being processed

    # ---- corpus statistics (unsupervised; built from the input documents only, never from ground truth)
    def fit_corpus(self, docs) -> dict:
        """First pass over the documents: count person-name tokens and place spellings. A spelling that occurs once in the
        whole corpus while a near-duplicate occurs often is probably a typo/OCR error; the second pass lowers its
        confidence. This is the 'self-consistency' signal real records provide for free."""
        name_tok, place = {}, {}
        for d in docs:
            for f in self.extract_document(d, use_corpus=False):
                if f.field == "person":
                    for t in f.value["name_as_written"].lower().replace(".", "").split():
                        if len(t) >= 4:
                            name_tok[t] = name_tok.get(t, 0) + 1
                elif f.field == "place":
                    k = f.value["name"].lower()
                    place[k] = place.get(k, 0) + 1
        self.corpus = {"name_tok": name_tok, "place": place,
                       "name_common": [t for t, c in name_tok.items() if c >= 3],
                       "place_common": [k for k, c in place.items() if c >= 3]}
        return self.corpus

    def _corpus_penalty(self, facts: list[Fact]):
        if not self.corpus or not fuzz:
            return
        c = self.corpus
        for f in facts:
            pen = dict(f.value.get("confidence_penalties") or {})
            hit = False
            if f.field == "person" and "corpus_rare_spelling" not in pen:
                for t in f.value["name_as_written"].lower().replace(".", "").split():
                    if len(t) >= 4 and c["name_tok"].get(t, 0) <= 1 and any(80 <= fuzz.ratio(t, x) < 100 for x in c["name_common"]):
                        hit = True
                        break
            elif f.field == "place" and "corpus_rare_spelling" not in pen:
                k = f.value["name"].lower()
                n = c["place"].get(k, 0)
                hit = n <= 2 and any(82 <= fuzz.ratio(k, x) < 100 and c["place"][x] >= max(3, 3 * n) for x in c["place_common"])
            if hit:
                pen["corpus_rare_spelling"] = 0.16
                f.value["confidence_penalties"] = pen
                f.confidence = round(max(0.05, f.confidence - 0.16), 2)
                f.status = "auto_accepted" if f.confidence >= self.threshold else "needs_review"

    # ---- helpers
    def _fact(self, ctx: Ctx, field: str, value: dict, start: int, end: int, conf: float, rule: str,
              normalized: dict | None = None, validator_ok: bool | None = None, penalties: dict | None = None) -> Fact:
        if validator_ok is False:
            conf = min(conf, 0.5)
        conf = max(0.05, min(1.0, conf))
        if penalties:
            value = {**value, "confidence_penalties": penalties}
        f = Fact(case_id=ctx.doc.case_id, field=field, value=value, normalized=normalized or {}, confidence=round(conf, 2),
                 status="auto_accepted" if conf >= self.threshold else "needs_review", rule=rule, validator_ok=validator_ok,
                 evidence=EvidenceSpan(doc_id=ctx.doc.doc_id, start=start, end=end, text=ctx.doc.text[start:end]))
        ctx.facts.append(f)
        return f

    @staticmethod
    def _overlaps(ctx: Ctx, s: int, e: int) -> bool:
        return any(not (e <= a or s >= b) for a, b in ctx.used)

    @staticmethod
    def _is_latin(s: str) -> bool:
        return bool(re.search(r"[A-Za-z]", s)) and not re.search(rf"[{TE}]", s)

    @staticmethod
    def _valid_name(name: str) -> bool:
        toks = name.split()
        if not toks:
            return False
        first = toks[0].strip(".,").lower()
        if first in STOP_FIRST or first in TE_STOP:
            return False
        if re.fullmatch(r"[A-Za-z]\.?", toks[0]) and len(toks) == 1:
            return False
        if re.fullmatch(rf"[{TE}]", toks[0]):          # a lone Telugu letter without a dot is a particle (న, ప), not an initial
            return False
        if sum(len(re.sub(r"[^A-Za-zఀ-౿]", "", t)) for t in toks) < 3:
            return False
        if all(t.strip(".").lower() in STOP_FIRST or t.strip(".") in TE_STOP for t in toks):
            return False
        return True

    @staticmethod
    def _trim_name(name: str) -> str:
        toks = [t[:-1] if (t.endswith(".") and len(t.rstrip(".")) > 1) else t for t in name.split()]
        while toks and (toks[-1].strip(".,").lower() in STOP_FIRST or toks[-1].strip(".,") in TE_STOP) and "@" not in toks[-1]:
            toks.pop()
        return " ".join(toks)

    def _penalties(self, ctx: Ctx, name: str, raw_cue: str | None, canonical_cue: str | None, attrs: dict, rule: str) -> dict:
        """Evidence-quality penalties. Each key is explained to the officer in the review queue."""
        p = {}
        toks = name.split()
        if self._is_latin(name) and not re.search(r"[A-Z]", name):
            p["no_capitalisation"] = 0.15
        if raw_cue and canonical_cue and raw_cue.lower() != canonical_cue.lower():
            p["fuzzy_cue"] = 0.15
        if rule not in self.STRUCTURED_RULES and not any(attrs.get(k) for k in ("relation_name", "village", "age", "alias")):
            p["cue_only_no_attributes"] = 0.08
        if len(toks) >= 5 or (len(toks) == 1 and len(toks[0]) <= 4):
            p["unusual_length"] = 0.1
        if any(len(t) > 18 for t in toks):
            p["unusual_length"] = 0.1
        if fuzz:
            for t in toks:
                tl = t.lower().strip(".")
                if len(tl) >= 4 and any(86 <= fuzz.ratio(tl, w) < 100 for w in _VOCAB):
                    p["token_resembles_vocabulary"] = 0.15 if rule not in self.STRUCTURED_RULES else 0.12
                    break
        latin = [t for t in toks if re.fullmatch(r"[A-Za-z'\-.]+", t)]
        if any(re.search(r"([A-Za-z])\1\1", t) or re.search(r"uu|ii|oo", t.lower()) for t in latin):
            p["odd_letter_repeat"] = 0.12                      # 'Veeera', 'Tuummala', 'Subbbarao'
        if any(len(t.strip(".")) <= 2 and not re.fullmatch(r"[A-Za-z\u0C00-\u0C7F]\.", t) for t in toks):
            p["fragment_token"] = 0.12                         # 'Ri', 'ss', 'ad', 'DI' — not an initial, not a name
        return p

    def _clean_place(self, name: str, followed_by_mandal: bool = False) -> tuple[str | None, dict]:
        """Strip address suffixes and compute evidence-quality penalties for a place span."""
        pen = {}
        toks = [t[:-1] if (t.endswith(".") and len(t.rstrip(".")) > 1) else t for t in name.split()]
        # trailing 'village' / 'grama' / 'vaasi' (also with a typo)
        while toks and (toks[-1].lower() in ("village", "grama", "vaasi", "గ్రామం") or (fuzz and len(toks[-1]) >= 4 and any(fuzz.ratio(toks[-1].lower(), w) >= 80 for w in ("village", "grama", "vaasi")))):
            toks.pop()
        if followed_by_mandal and len(toks) > 1:
            # "<village> <station> mandal": the station name is an administrative unit from data/jurisdictions.json
            # (used ONLY to strip this suffix; never to recognise villages)
            from ..ingest.jurisdiction import station_names
            low = " ".join(toks).lower()
            for st in station_names():
                if low.endswith(" " + st.lower()):
                    toks = toks[:len(toks) - len(st.split())]
                    break
            else:
                toks = toks[:-1]
        while toks and toks[-1].lower() in STOP_FIRST:
            toks.pop()
        if not toks or toks[0].lower() in STOP_FIRST or re.fullmatch(rf"[{TE}]", toks[0]):
            return None, pen
        name = " ".join(toks)
        if self._is_latin(name) and not re.search(r"[A-Z]", name):
            pen["no_capitalisation"] = 0.15
        if len(toks) >= 3:
            pen["unusual_length"] = 0.1
        if fuzz and any(len(t) >= 4 and any(86 <= fuzz.ratio(t.lower(), w) < 100 for w in _VOCAB) for t in toks):
            pen["token_resembles_vocabulary"] = 0.15
        return name, pen

    def _person(self, ctx: Ctx, m_start: int, raw: str, role: str, conf: float, rule: str, idx: int | None = None,
                raw_cue: str | None = None, canonical_cue: str | None = None):
        raw = V.clean_name(raw)
        name = self._trim_name(raw)
        if not name or not self._valid_name(name):
            return None
        start = m_start
        end = start + len(name)
        if self._overlaps(ctx, start, end):
            return None
        alias = None
        am = re.search(r"\s*(?:@|alias|అలియాస్)\s*(.+)$", name, FLAGS)
        if am:
            alias = am.group(1).strip()
            base = name[:am.start()].strip()
        else:
            base = name
        tail = ctx.doc.text[end:end + 160]
        tail = re.split(rf"\(?a\d\)?[.:]?\s|;\s|\sand\s|\sమరియు\s|{V.SENT_END}|\n", tail, flags=FLAGS)[0]
        age = None
        ma = AGE_RE.search(tail)
        if ma:
            age = int(next(g for g in ma.groups() if g))
        rel_name, rel_type = None, "unknown"
        mr = REL_RE.search(tail)
        if mr:
            if mr.group(1):
                rel_type = mr.group(1).lower() + "/o"
                rel_name = V.clean_name(self._trim_name(mr.group(2)))
            else:
                rel_type = "father" if mr.group(3) == "తండ్రి" else "husband"
                rel_name = V.clean_name(self._trim_name(mr.group(4)))
        village, vpen = None, {}
        mv = VILLAGE_RE.search(tail)
        if mv:
            village = (mv.group(1) or mv.group(2)).strip()
            village, vpen = self._clean_place(village, followed_by_mandal=bool(re.match(r"\s*mandal\b", tail[mv.end():], FLAGS)))
        attrs = {"alias": alias, "relation_name": rel_name, "relation_type": rel_type, "age": age, "village": village}
        pen = self._penalties(ctx, base, raw_cue, canonical_cue, attrs, rule)
        value = {"name_as_written": base, "role": role, **attrs, "accused_index": idx, "raw_span": name}
        f = self._fact(ctx, "person", value, start, end, conf - sum(pen.values()), rule, penalties=pen or None)
        ctx.used.append((start, end))
        if village and role == "accused":
            vs = ctx.doc.text.lower().find(village.lower(), end, end + 200)
            if vs >= 0:
                self._fact(ctx, "place", {"name": ctx.doc.text[vs:vs + len(village)], "role": "residence", "person_ref": f.evidence.text}, vs, vs + len(village),
                           0.9 - sum(vpen.values()), "residence_of_accused", penalties=vpen or None)
        return f

    # ---- sections
    def _sections(self, ctx: Ctx):
        t = ctx.doc.text
        seen = set()
        for m in SECTION_LINE_RE.finditer(t):
            line, base = m.group(1), m.start(1)
            for ref in V.SECTION_REF_RE.finditer(line):
                parsed, ok = V.parse_section(ref.group(0))
                s, e = base + ref.start(), base + ref.end()
                if (s, e) in seen:
                    continue
                seen.add((s, e))
                conf = 0.95 if ok else 0.4
                pen = {}
                if ok and parsed.get("loose"):
                    pen["loose_section_syntax"] = 0.1
                self._fact(ctx, "section", {"raw": ref.group(0).strip()}, s, e, conf - sum(pen.values()), "section_header_line",
                           normalized={k: v for k, v in (parsed or {}).items() if k != "loose"}, validator_ok=ok, penalties=pen or None)
        for m in PROC_INLINE_RE.finditer(t):
            if any(s <= m.start() < e for s, e in seen):
                continue
            parsed, ok = V.parse_section(m.group(0))
            self._fact(ctx, "section", {"raw": m.group(0)}, m.start(), m.end(), 0.9 if ok else 0.4, "section_inline_procedural",
                       normalized={k: v for k, v in (parsed or {}).items() if k != "loose"}, validator_ok=ok)

    # ---- dates
    def _dates(self, ctx: Ctx):
        t, d = ctx.doc.text, ctx.doc
        seen = set()
        for kind, pat in HEADER_DATE_RES:
            for m in pat.finditer(t):
                raw = m.group(1).strip()
                iso, ok = V.parse_date(raw)
                if not ok:
                    continue
                if kind == "fir_date_cs":
                    ev = "fir"
                elif kind == "submission":
                    ev = "chargesheet"
                else:
                    if m.start() > 400 or (iso, "primary") in seen:
                        continue
                    ev = {"fir": "fir", "case_diary": "case_diary", "chargesheet": "chargesheet"}.get(d.doc_type, "other")
                    if d.doc_type == "chargesheet" and re.search(r"Date of FIR|FIR తేదీ", t[max(0, m.start() - 20):m.start() + 5], FLAGS):
                        continue
                key = (iso, ev)
                if key in seen:
                    continue
                seen.add(key); seen.add((iso, "primary"))
                dm = V.DATE_ANY_RE.search(raw)
                s = m.start(1) + (dm.start() if dm else 0)
                e = s + (len(dm.group(0)) if dm else len(raw))
                self._fact(ctx, "date", {"raw": t[s:e], "event_type": ev}, s, e, 0.95, f"header_date_{kind}", normalized={"iso": iso}, validator_ok=True)
        for m in NARRATIVE_DATE_RE.finditer(t):
            iso, ok = V.parse_date(m.group(1))
            hhmm, tok = V.parse_time(m.group(0))
            if ok:
                self._fact(ctx, "date", {"raw": m.group(1), "event_type": "raid", "time_hhmm": hhmm}, m.start(1), m.end(1), 0.9,
                           "narrative_raid_date", normalized={"iso": iso, "time": hhmm}, validator_ok=True)
        mt = re.search(r"Info recd\s+(\d{4})\s*hrs", t, FLAGS)
        if mt:
            hhmm, ok = V.parse_time(mt.group(0))
            primary = next((f for f in ctx.facts if f.field == "date" and f.value.get("event_type") == "fir"), None)
            if ok and primary:
                self._fact(ctx, "date", {"raw": mt.group(0), "event_type": "raid", "time_hhmm": hhmm}, mt.start(), mt.end(), 0.85,
                           "telegraphic_raid_time", normalized={"iso": primary.normalized["iso"], "time": hhmm}, validator_ok=True)

    # ---- vehicles / phones
    def _vehicles(self, ctx: Ctx):
        t = ctx.doc.text
        for m in V.VEHICLE_RE.finditer(t):
            canon, ok = V.normalize_vehicle(m.group(0))
            before = t[max(0, m.start() - 70):m.start()]
            vt = VEH_TYPE_RE.search(before)
            self._fact(ctx, "vehicle", {"as_written": m.group(0), "vehicle_type": vt.group(1).strip() if vt else None}, m.start(), m.end(),
                       0.95 if ok else 0.5, "vehicle_regex", normalized={"canonical": canon}, validator_ok=ok)

    def _phones(self, ctx: Ctx):
        t = ctx.doc.text
        for m in V.PHONE_RE.finditer(t):
            canon, ok = V.normalize_phone(m.group(0))
            c = PHONE_CUE_RE.search(t[max(0, m.start() - 45):m.start()])
            self._fact(ctx, "phone", {"as_written": m.group(0)}, m.start(), m.end(), 0.95 if (ok and c) else 0.7, "phone_regex",
                       normalized={"canonical": canon}, validator_ok=ok)

    # ---- seizures
    def _seizures(self, ctx: Ctx):
        t = ctx.doc.text
        about = {m.start(): m for m in V.ABOUT_L_RE.finditer(t)}
        compound = list(V.KG_G_RE.finditer(t))
        matches = compound + [m for m in V.QTY_RE.finditer(t) if not any(c.start() <= m.start() < c.end() for c in compound)]
        for m in matches:
            if any(a.start() <= m.start() < a.end() for a in about.values()):
                continue
            if m.re is V.QTY_RE and re.search(r"aged|yrs|years", t[max(0, m.start() - 10):m.end() + 6], FLAGS) and m.group(3).lower() in ("l", "g"):
                continue
            qty, ok = V.parse_quantity(m.group(0))
            after = t[m.end():m.end() + 90]
            before = t[max(0, m.start() - 40):m.start()]
            item, cue_conf = None, 0.55
            for label, pat in ITEM_CUES:
                if pat.search(after) or pat.search(before):
                    item, cue_conf = label, 0.9
                    break
            if not ok:
                continue
            q, u = qty
            val = {"item": item or "unknown", "quantity_as_written": m.group(0).strip(), "quantity": q, "unit": u,
                   "destroyed_on_spot": bool(DESTROYED_RE.search(after))}
            ml = V.ML_RE.search(after)
            if u == "bottles" and ml:
                val["ml_per_bottle"] = int(ml.group(1))
                val["litres"] = V.bottles_to_litres(q, int(ml.group(1)))
            am = next((a for a in about.values() if m.end() <= a.start() <= m.end() + 90), None)
            if am and u == "bottles":
                val["litres"] = float(am.group(1))
            self._fact(ctx, "seizure", val, m.start(), m.end(), cue_conf, "quantity_regex", normalized={"quantity": q, "unit": u, "litres": val.get("litres")},
                       validator_ok=ok)
        for m in V.CURRENCY_RE.finditer(t):
            self._fact(ctx, "seizure", {"item": "marked currency notes", "quantity_as_written": m.group(0), "quantity": float(m.group(1)), "unit": "INR"},
                       m.start(), m.end(), 0.85, "currency_regex", normalized={"quantity": float(m.group(1)), "unit": "INR"}, validator_ok=True)

    # ---- persons
    def _run_person_rules(self, ctx: Ctx, rules, role, extra_flags=0):
        t = ctx.doc.text
        for pat, conf, rule, canonical in rules:
            for m in re.finditer(pat, t, FLAGS | extra_flags):
                g = m.groupdict()
                self._person(ctx, m.start("name"), m.group("name"), role, conf, rule, idx=int(m.group("idx")) if g.get("idx") else None,
                             raw_cue=g.get("cue"), canonical_cue=canonical)
                yield m

    def _persons(self, ctx: Ctx):
        t = ctx.doc.text
        N = NAME.replace("(", "(?P<name>", 1)   # named group for the name
        A_IDX = r"\(?\s*a(?P<idx>\d)\s*\)?[.:]?"
        # 1. structured accused lists: "(A1) NAME", "A1. NAME", "A1 NAME" (punctuation-free)
        list(self._run_person_rules(ctx, [(rf"{A_IDX}\s*{N}{NAME_TAIL}", 0.95, "accused_A_index", None)], "accused"))
        # 2. officers / complainant (claimed first so narrative rules cannot re-label them)
        list(self._run_person_rules(ctx, [
            (rf"{cue('complainant', 'compl')}\s*:?\s*{N}{NAME_TAIL}", 0.95, "complainant_header", "complainant"),
            (rf"(?P<cue>ఫిర్యాదుదారు)\s*:?\s*{N}", 0.95, "te_complainant_header", "ఫిర్యాదుదారు"),
            (rf"\bI,?\s*{N},?\s*sub-?\s?inspector", 0.95, "complainant_narrative", None),
            (rf"^lw\s?1\s+{N}", 0.9, "lw1_complainant", None),
        ], "complainant", re.M))
        list(self._run_person_rules(ctx, [
            (rf"sd\s?/\s?-\s*{N}", 0.9, "signature", None),
            (rf"--\s*{N},?\s*si\b", 0.9, "signature_telegraphic", None),
            (rf"^{N},?\s*(?:si|సబ్-ఇన్‌స్పెక్టర్)\s*$", 0.85, "signature_line", None),
            (rf"^{N}\n(?:sub-inspector|si of excise|సబ్-ఇన్‌స్పెక్టర్|circle inspector)", 0.85, "signature_block", None),
            (rf"submitted by\n{N}", 0.9, "submitted_by", None),
        ], "officer", re.M))
        for m in re.finditer(rf"(?:with (?:my )?staff|along with|సిబ్బంది)\s+{NAME}(?:,?\s*{NAME})?(?:,?\s*{NAME})?", t, FLAGS):
            for g in (1, 2, 3):
                if m.group(g):
                    self._person(ctx, m.start(g), m.group(g), "officer", 0.85, "staff_list")
        # 3. mediators / witnesses
        for m in re.finditer(rf"{cue('mediators', 'madhyavarthulu')}\s*:?\s*{NAME}", t, FLAGS):
            is_teleg = t[max(0, m.start() - 1):m.start()] in ("", "\n")
            rule = "mediators_telegraphic" if is_teleg else "mediators_list"
            self._person(ctx, m.start(2), m.group(2), "witness", 0.95, rule, raw_cue=m.group("cue"), canonical_cue="mediators")
            seg = t[m.end():m.end() + 240]
            stop = re.search(rf"{V.SENT_END}|\n|సమక్షంలో|and the\b|and recorded", seg, FLAGS)
            if stop:
                seg = seg[:stop.start()]
            m2 = re.search(rf"(?:\band\b|మరియు|;)\s+{NAME}", seg, FLAGS)
            if m2:
                self._person(ctx, m.end() + m2.start(1), m2.group(1), "witness", 0.9, rule + "_second")
        for m in re.finditer(rf"మధ్యవర్తులు\s+{NAME}", t):
            self._person(ctx, m.start(1), m.group(1), "witness", 0.95, "te_mediators")
            seg = t[m.end():m.end() + 240]
            stop = re.search(r"సమక్షంలో|\n", seg)
            if stop:
                seg = seg[:stop.start()]
            m2 = re.search(rf"మరియు\s+{NAME}", seg)
            if m2:
                self._person(ctx, m.end() + m2.start(1), m2.group(1), "witness", 0.9, "te_mediators_second")
        list(self._run_person_rules(ctx, [
            (rf"(?:examined\s+)?{cue('mediator', 'saakshi', 'witness')}\s+{N}{NAME_TAIL}", 0.9, "diary_witness", "mediator"),
            (rf"(?P<cue>సాక్షి)\s+{N}", 0.9, "te_diary_witness", "సాక్షి"),
            (rf"^lw\s?[23]\s+{N}", 0.9, "lw_witness", None),
        ], "witness", re.M))
        # 4. disclosed associates
        list(self._run_person_rules(ctx, [
            (rf"{cue('supplied', 'instructions', 'belongs', 'works', 'owner', 'disclosed', 'admitted', 'revealed', 'supplier')}\s+(?:by|of|to|for|that|that the vehicle belongs to|of the stock is)?\s*{N}{NAME_TAIL}", 0.85, "disclosure", None),
            (rf"(?P<cue>సరుకును)\s+{N}\s*\([^)]*\)\s*నుండి", 0.85, "te_disclosure_supplier", "సరుకును"),
            (rf"(?P<cue>తాను)\s+{N}\s+కోసం", 0.85, "te_disclosure_employer", "తాను"),
            (rf"(?P<cue>వాహనం)\s+{N}\s+కు చెందినదని", 0.85, "te_disclosure_vehicle", "వాహనం"),
        ], "disclosed_associate"))
        # 5. narrative accused
        for m in self._run_person_rules(ctx, [
            (rf"^{cue('acc')}\s*:?\s*{N}{NAME_TAIL}", 0.95, "accused_telegraphic", "acc"),
            (rf"(?:there we found|we found|on the spot|sadaru vyakti|found)\s+{N}\s*(?:,|\(|\d|in\b|was\b|{REL}|aged|r\s?/\s?o|and\b|వయస్సు)", 0.9, "accused_found", None),
            (rf"{cue('apprehended', 'caught')}\s+{N}{NAME_TAIL}", 0.9, "accused_apprehended", None),
            (rf"from\s+{N},?\s*who was", 0.9, "accused_decoy_from", None),
            (rf"(?:examined the\s+)?{cue('accused', 'nindithudu')}\s+{N}{NAME_TAIL}", 0.9, "accused_diary", "accused"),
            (rf"(?P<cue>నిందితుడు)\s+{N}\s*(?:ను|సుమారు|మరియు|,|\()", 0.85, "te_accused", "నిందితుడు"),
            (rf"(?P<cue>అక్కడ)\s+{N}\s*(?:,|\(|\d|మరియు)", 0.8, "te_accused_found", "అక్కడ"),
        ], "accused", re.M):
            seg = t[m.end("name"):m.end("name") + 260]
            stop = re.search(rf"{V.SENT_END}|\n|was found|in unlawful|vaddha|అక్రమంగా|\d+(?:\.\d+)?\s*(?:L|kg|ltrs|litres|bottles|btls|nos)\b", seg, FLAGS)
            if stop:
                seg = seg[:stop.start()]
            for m2 in re.finditer(rf"(?:\band\b|మరియు|;\s*\(?a\d\)?|;|,(?=\s+{NAME_NC}\s*\(?\d))\s+{NAME}", seg, FLAGS):
                self._person(ctx, m.end("name") + m2.start(1), m2.group(1), "accused", 0.85, "accused_coaccused")

    def _singleton_penalty(self, facts: list[Fact]):
        """A spelling that occurs once in the case while a near-duplicate spelling occurs two or more times is
        suspicious (typo or OCR error): lower its confidence so it goes to review."""
        persons = [f for f in facts if f.field == "person" and f.value["role"] in ("accused", "witness", "disclosed_associate")]
        if not fuzz:
            return
        counts: dict[str, int] = {}
        for f in persons:
            k = V.normalize_name_for_match(f.value["name_as_written"])
            counts[k] = counts.get(k, 0) + 1
        keys = {id(f): skeleton_key(f.value["name_as_written"]) for f in persons}
        tok_count: dict[str, int] = {}
        for f in persons:
            for t in f.value["name_as_written"].lower().replace(".", "").split():
                tok_count[t] = tok_count.get(t, 0) + 1
        common = [t for t, c in tok_count.items() if c >= 2 and len(t) >= 4]
        for f in persons:
            if "rare_token_near_duplicate" in (f.value.get("confidence_penalties") or {}):
                continue
            for t in f.value["name_as_written"].lower().replace(".", "").split():
                if len(t) >= 4 and tok_count[t] == 1 and any(80 <= fuzz.ratio(t, c) < 100 for c in common):
                    pen = dict(f.value.get("confidence_penalties") or {})
                    pen["rare_token_near_duplicate"] = 0.12
                    f.value["confidence_penalties"] = pen
                    f.confidence = round(max(0.05, f.confidence - 0.12), 2)
                    f.status = "auto_accepted" if f.confidence >= self.threshold else "needs_review"
                    break
        for f in persons:
            k = V.normalize_name_for_match(f.value["name_as_written"])
            if counts[k] != 1 or "singleton_near_duplicate" in (f.value.get("confidence_penalties") or {}):
                continue
            for g in persons:
                gk = V.normalize_name_for_match(g.value["name_as_written"])
                if g is f or gk == k or counts[gk] < 2:
                    continue
                if keys[id(f)] != keys[id(g)] and fuzz.ratio(keys[id(f)], keys[id(g)]) >= 80:
                    pen = dict(f.value.get("confidence_penalties") or {})
                    pen["singleton_near_duplicate"] = 0.12
                    f.value["confidence_penalties"] = pen
                    f.confidence = round(max(0.05, f.confidence - 0.12), 2)
                    f.status = "auto_accepted" if f.confidence >= self.threshold else "needs_review"
                    break

    def _rare_place_penalty(self, facts: list[Fact]):
        """A place spelling seen once in the case that nearly duplicates a spelling seen twice or more (ratio >= 85)
        is probably a typo: lower its confidence."""
        places = [f for f in facts if f.field == "place"]
        if not fuzz or len(places) < 2:
            return
        counts: dict[str, int] = {}
        for f in places:
            k = f.value["name"].lower()
            counts[k] = counts.get(k, 0) + 1
        common = [k for k, c in counts.items() if c >= 2]
        for f in places:
            k = f.value["name"].lower()
            if counts[k] == 1 and any(85 <= fuzz.ratio(k, c) < 100 for c in common):
                pen = dict(f.value.get("confidence_penalties") or {})
                if "rare_spelling_near_duplicate" in pen:
                    continue
                pen["rare_spelling_near_duplicate"] = 0.12
                f.value["confidence_penalties"] = pen
                f.confidence = round(max(0.05, f.confidence - 0.12), 2)
                f.status = "auto_accepted" if f.confidence >= self.threshold else "needs_review"

    # ---- places
    def _places(self, ctx: Ctx):
        t = ctx.doc.text
        seen = set()
        for pat, conf in OFFENCE_PLACE_RES:
            for m in pat.finditer(t):
                name, pen = self._clean_place(m.group(1).strip())
                if not name or name.lower() in seen or len(name) < 3:
                    continue
                seen.add(name.lower())
                self._fact(ctx, "place", {"name": name, "role": "offence_location"}, m.start(1), m.start(1) + len(name), conf - sum(pen.values()),
                           "offence_place_cue", penalties=pen or None)

    # ---- events
    def _events(self, ctx: Ctx):
        t = ctx.doc.text
        for ev, pat in EVENT_CUES:
            m = pat.search(t)
            if m:
                self._fact(ctx, "event", {"event_type": ev, "doc_type": ctx.doc.doc_type}, m.start(), m.end(), 0.85, f"event_cue_{ev}")

    # ---- header (evidence only — the authoritative station/district come from the case folder + jurisdictions.json)
    def _header(self, ctx: Ctx):
        t = ctx.doc.text
        m = STATION_RE.search(t)
        if m:
            name = (m.group(1) or m.group(2)).strip()
            self._fact(ctx, "station", {"name": name}, m.start(), m.end(), 0.9, "station_header")
        m = CRNO_RE.search(t)
        if m:
            self._fact(ctx, "cr_no", {"cr_no": re.sub(r"\s", "", m.group(1))}, m.start(1), m.end(1), 0.95, "crno_header")
        m = DISTRICT_RE.search(t[:300])
        if m:
            name = (m.group(1) or m.group(2)).strip()
            if name.split()[0].lower() not in STOP_FIRST:
                self._fact(ctx, "district", {"name": name}, m.start(), m.end(), 0.85, "district_header")

    # ---- entry points
    def extract_document(self, doc: Document, use_corpus: bool = True) -> list[Fact]:
        ctx = Ctx(doc=doc, facts=[], used=[], seq=[])
        self._header(ctx)
        self._sections(ctx)
        self._dates(ctx)
        self._vehicles(ctx)
        self._phones(ctx)
        self._seizures(ctx)
        self._persons(ctx)
        self._places(ctx)
        self._events(ctx)
        self._singleton_penalty(ctx.facts)
        if use_corpus:
            self._corpus_penalty(ctx.facts)
        return ctx.facts

    def extract_case(self, case_id: str, docs: list[Document]) -> CaseExtraction:
        from ..ingest.jurisdiction import lookup_case   # authoritative station / circle / district
        ce = CaseExtraction(case_id=case_id)
        n = 0
        for d in docs:
            for f in self.extract_document(d):
                n += 1
                f.fact_id = f"{case_id}:F{n:03d}"
                ce.facts.append(f)
        self._singleton_penalty(ce.facts)
        self._rare_place_penalty(ce.facts)
        j = lookup_case(case_id)
        cr = next((f for f in ce.facts if f.field == "cr_no"), None)
        ce.station = j["station"] if j else next((f.value["name"] for f in ce.facts if f.field == "station"), None)
        ce.district = j["district"] if j else next((f.value["name"] for f in ce.facts if f.field == "district"), None)
        ce.cr_no = cr.value["cr_no"] if cr else None
        return ce
