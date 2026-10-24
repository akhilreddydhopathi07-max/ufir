"""Rule-based extractor (provider = "rules"). Produces the same Fact objects an LLM provider would.

Honesty rules (see README): this module never reads ground_truth.json, persons.json or the generator; it contains
no gazetteer of names or places. Patterns were written and tuned on 2021–2023 documents only.

Every fact carries an EvidenceSpan with exact character offsets into the source document and a confidence derived
from the strength of the rule that produced it plus whether the validator accepted the value.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from ..ingest.loader import Document
from . import validators as V
from .schema import CaseExtraction, EvidenceSpan, Fact

# ----------------------------------------------------------------------------------------------
# building blocks
# ----------------------------------------------------------------------------------------------
TE = r"[ఀ-౿]"
LAT_TOKEN = r"(?:[A-Z][A-Za-z'\-]+|[A-Z]\.)"
LAT_NAME = rf"{LAT_TOKEN}(?:\s+{LAT_TOKEN}){{0,4}}"
TE_FUNC = r"(?:ను|ని|మరియు|తో|కలిసి|వయస్సు|సమక్షంలో|వాంగ్మూలం|తండ్రి|భర్త|నివాసం|కోసం|కు|సుమారు|అక్రమంగా|వద్దకు|వద్ద|పని|గ్రామం|సం|చెందినదని|నుండి|పంచనామా|ద్వారా|అబ్కారీ|సబ్-ఇన్‌స్పెక్టర్|సబ్|గంటలకు|అక్కడ|నిందితుడు|నిందితులు|సాక్షి|మధ్యవర్తులు|ఈరోజు|అతను|అతని|తాను|సరుకును|వాహనం|లభించింది)"
TE_TOKEN = rf"(?!{TE_FUNC}(?:\s|$|[,.()]))(?:{TE}+\.?)"
TE_NAME = rf"{TE_TOKEN}(?:\s+{TE_TOKEN}){{0,2}}"
SENT_END = r"(?<!\s[A-Za-z\u0C00-\u0C7F])\.\s"      # a full stop that is not an initial's dot
ALIAS = rf"(?:\s*(?:@|alias|అలియాస్)\s*(?:{LAT_TOKEN}|{TE_TOKEN})(?:\s+(?:{LAT_TOKEN}|{TE_TOKEN}))?)?"
NAME = rf"((?:{LAT_NAME}|{TE_NAME}){ALIAS})"

# capitalised words that are not names (document vocabulary, not a gazetteer of people or places)
STOP_FIRST = set("""The On There Sd SI CI Sub Excise Station Stn Circle District FIR Cr Crime No Acc Seized Mediators Mediator
Panchanama Info Raided Chemical Examiner Regional Laboratory Lab Hon Court RTA NBW Judicial Magistrate Special Judge
Property Brief Facts List Witnesses Witness Accused Submitted Inspector Sadaru Nenu Ee Athanu Vahanam Statement Sample
Today Mobile Cell Vehicle A LW Section Sec Sections IMFL NDPL ID Telangana Maruti Toyota Tata Mahindra Hero Bajaj TVS
Ashok Leyland Innova Swift Splendor Pulsar Bolero Ace January February March April May June July August September
October November December Date Offences Complainant Compl Investigation Efforts Nindithudu Nindithulu Gramam Raid
Andhra Pradesh Prohibition Department Report First Information Charge Sheet Final Under Acts Case Diary Part Exc
Regn Rs Dt Sri Smt Mr PR CD Verified Notice Conducted Examined Arrived Any Nil Seizure Mediators: Decoy""".split())
STOP_ANY = STOP_FIRST | set("Excise Station Sub-Inspector SI of and the at in to with was were".split())
TE_STOP = set("""అబ్కారీ స్టేషన్ జిల్లా సబ్-ఇన్‌స్పెక్టర్ సబ్ ఇన్‌స్పెక్టర్ సిబ్బంది తేదీ కేసు నం సెక్షన్లు ఫిర్యాదుదారు నిందితుడు
నిందితులు మధ్యవర్తులు సాక్షి సాక్షులు గంటలకు సుమారు వద్దకు వద్ద అక్కడ మరియు సమక్షంలో తండ్రి భర్త నివాసం వయస్సు గ్రామం
సం. సం ను ని ఈరోజు ఆస్తి సంక్షిప్త వాస్తవాలు సర్కిల్ చట్టాలు అభియోగ పత్రం తుది నివేదిక గౌరవనీయ కోర్టు వారి""".split())

AGE_RE = re.compile(r"aged\s+(?:about\s+)?(\d{1,2})|\((\d{1,2})\)|(\d{1,2})\s*yrs|(\d{1,2})\s*సం|వయస్సు\s+(\d{1,2})", re.I)
REL_RE = re.compile(rf"\b([sSwWdD]/[oO])\s+({LAT_NAME}|{TE_NAME})|(తండ్రి|భర్త)\s+({TE_NAME}|{LAT_NAME})")
VILLAGE_RE = re.compile(
    rf"(?:r/o|R/o|resident of|నివాసం)\s+((?:NH-\d+|[A-Z][A-Za-z\-]+|{TE_TOKEN})(?:\s+(?:NH-\d+|[A-Z][A-Za-z\-]+|{TE_TOKEN})){{0,3}})"
    rf"|((?:NH-\d+|[A-Z][A-Za-z\-]+)(?:\s+(?:NH-\d+|[A-Z][A-Za-z\-]+)){{0,3}})\s+(?:grama|vaasi|గ్రామం)", re.U)
PLACE = r"((?:NH-\d+|[A-Z][A-Za-z\-]+)(?:\s+(?:NH-\d+|[A-Z][A-Za-z\-]+)){0,3})"
OFFENCE_PLACE_RES = [
    (re.compile(rf"(?:proceeded to|went to|raided|raid at|\bto)\s+{PLACE}\s*(?:and conducted|and|,|\.|వద్ద)"), 0.9),
    (re.compile(rf"(?:activity at|sold at|selling at|being sold at|sale at|re\s[^.\n]*?\bat)\s+{PLACE}\s*[.,]"), 0.85),
    (re.compile(rf"{PLACE}\s+వద్దకు"), 0.9),
    (re.compile(rf"{PLACE}\s+వద్ద\s+(?:నాటుసారా|దాడి)"), 0.85),
    (re.compile(rf"\bat\s+{PLACE}\s*\.\s*(?:Raided|Nenu)"), 0.85),
]
VEH_TYPE_RE = re.compile(
    r"((?:[A-Z][\w\-]*\s){0,2}(?:motorcycle|moped|auto-rickshaw|auto|Bolero|mini-lorry|lorry|car|tractor(?: with trailer)?|Innova|TVS XL|Splendor|Pulsar|Ace)"
    r"|మోటార్ సైకిల్|మోపెడ్|ఆటో|బొలెరో వాహనం|టాటా ఏస్|లారీ|కారు|ట్రాక్టర్|ఇన్నోవా కారు)", re.I)
PHONE_CUE_RE = re.compile(r"(cell|mobile|phone|ph\.?|contact|number|no\.?|నంబర్|ఫోన్)", re.I)

ITEM_CUES = [
    ("fermented jaggery wash", re.compile(r"wash|ooota|ఊట", re.I)),
    ("dry ganja", re.compile(r"ganja|ganjayi|గంజాయి", re.I)),
    ("ID arrack", re.compile(r"arrack|saara|\bsara\b|illicit liquor|I\.?D\.? liquor|సారా", re.I)),
    ("liquor bottles", re.compile(r"IMFL|NDPL|liquor|madyam|మద్యం|beer|non[- ]duty", re.I)),
]
DESTROYED_RE = re.compile(r"destroyed|dhwamsam|ధ్వంసం", re.I)

SECTION_LINE_RE = re.compile(r"(?:Sections? of law|Sections?|U/s|Offences|Acts and Sections|సెక్షన్లు|చట్టాలు\s*&\s*సెక్షన్లు)\s*:\s*([^\n]+)", re.I)
PROC_INLINE_RE = re.compile(r"(?:u/s|under\s+Section|Under\s+Section)\s+\d{1,3}\s*(?:Cr\.?\s*P\.?\s*C\.?|BNSS(?:,\s*\d{4})?)", re.I)

HEADER_DATE_RES = [
    ("fir_date_cs", re.compile(r"(?:Date of FIR|FIR తేదీ)\s*:\s*([^\n]+?)(?:\s{2,}|$)", re.I | re.M)),
    ("submission", re.compile(r"(?:Date of submission|సమర్పణ తేదీ)\s*:\s*([^\n]+?)(?:\s{2,}|$)", re.I | re.M)),
    ("primary", re.compile(r"(?:Date of report|dated|\bdt\.?|తేదీ|Date)\s*:?\s*(" + V.DATE_ANY_RE.pattern + r")", re.I)),
]
NARRATIVE_DATE_RE = re.compile(r"(?:\bOn|తేదీ)\s+(" + V.DATE_ANY_RE.pattern + r")\s*(?:న)?\s*(?:at\s+(?:about|sumaru)|సుమారు)\s+(\d{4})\s*(?:hrs|hours|గంటలకు)", re.I)

STATION_RE = re.compile(r"^(?:\s*)([A-Z][A-Za-z ]+?)\s+(?:Excise Station|EXC STN|Exc Stn)|^([ఀ-౿ ]+?)\s+అబ్కారీ స్టేషన్", re.M)
CRNO_RE = re.compile(r"(?:Cr\.?\s*No\.?|Crime No\.?|కేసు నం)\s*:?\s*(\d+/\d{4})", re.I)
DISTRICT_RE = re.compile(r",\s*([A-Z][A-Za-z ]+?)\s+District|([ఀ-౿ ]+?)\s+జిల్లా")

EVENT_CUES = [
    ("arrest", re.compile(r"\barrest(?:ed)?\b|అరెస్టు", re.I)),
    ("remand", re.compile(r"remand|రిమాండ్", re.I)),
    ("statement", re.compile(r"recorded statement|statement of|వాంగ్మూలం|Statement recorded|recorded u/s", re.I)),
    ("sample_sent", re.compile(r"Chemical Examiner|రసాయన పరీక్ష|Regional Lab", re.I)),
    ("ce_report", re.compile(r"Chemical Examiner's report received", re.I)),
    ("absconding", re.compile(r"abscond|fled|escaped|paaripoy|పారిపోయా", re.I)),
]


@dataclass
class Ctx:
    doc: Document
    facts: list
    used: list          # (start, end) spans already claimed by a person rule, to avoid double roles
    seq: list


# ----------------------------------------------------------------------------------------------
class RuleExtractor:
    def __init__(self, threshold: float = 0.8):
        self.threshold = threshold

    # ---- helpers
    def _fact(self, ctx: Ctx, field: str, value: dict, start: int, end: int, conf: float, rule: str,
              normalized: dict | None = None, validator_ok: bool | None = None) -> Fact:
        if validator_ok is False:
            conf = min(conf, 0.5)
        f = Fact(case_id=ctx.doc.case_id, field=field, value=value, normalized=normalized or {}, confidence=round(conf, 2),
                 status="auto_accepted" if conf >= self.threshold else "needs_review", rule=rule, validator_ok=validator_ok,
                 evidence=EvidenceSpan(doc_id=ctx.doc.doc_id, start=start, end=end, text=ctx.doc.text[start:end]))
        ctx.facts.append(f)
        return f

    @staticmethod
    def _overlaps(ctx: Ctx, s: int, e: int) -> bool:
        return any(not (e <= a or s >= b) for a, b in ctx.used)

    @staticmethod
    def _valid_name(name: str) -> bool:
        toks = name.split()
        if not toks:
            return False
        first = toks[0].strip(".,")
        if first in STOP_FIRST or first in TE_STOP:
            return False
        if re.fullmatch(r"[A-Z]\.", first) and len(toks) == 1:
            return False
        if all(t.strip(".") in STOP_ANY for t in toks):
            return False
        return True

    @staticmethod
    def _trim_name(name: str) -> str:
        """Drop trailing vocabulary tokens that the capital-letter regex may have swallowed."""
        toks = name.split()
        while toks and toks[-1].strip(".,") in STOP_ANY and "@" not in toks[-1]:
            toks.pop()
        # Telugu: drop trailing function words
        while toks and toks[-1].strip(".,") in TE_STOP:
            toks.pop()
        return " ".join(toks)

    def _person(self, ctx: Ctx, m_start: int, raw: str, role: str, conf: float, rule: str, idx: int | None = None):
        raw = V.clean_name(raw)
        name = self._trim_name(raw)
        if not name or not self._valid_name(name):
            return None
        start = m_start
        end = start + len(name)
        if self._overlaps(ctx, start, end):
            return None
        alias = None
        am = re.search(r"\s*(?:@|alias|అలియాస్)\s*(.+)$", name)
        if am:
            alias = am.group(1).strip()
            base = name[:am.start()].strip()
        else:
            base = name
        # attributes in the window after the name (until a strong boundary)
        tail = ctx.doc.text[end:end + 140]
        tail = re.split(rf"\(A\d\)|;\s|\sand\s|\sమరియు\s|{SENT_END}|\n", tail)[0]
        age = None
        ma = AGE_RE.search(tail)
        if ma:
            age = int(next(g for g in ma.groups() if g))
        rel_name, rel_type = None, "unknown"
        mr = REL_RE.search(tail)
        if mr:
            if mr.group(1):
                rel_type = mr.group(1).lower()
                rel_name = V.clean_name(self._trim_name(mr.group(2)))
            else:
                rel_type = "father" if mr.group(3) == "తండ్రి" else "husband"
                rel_name = V.clean_name(self._trim_name(mr.group(4)))
        village = None
        mv = VILLAGE_RE.search(tail)
        if mv:
            village = (mv.group(1) or mv.group(2)).strip()
            village = re.sub(r"\s+(village|grama|గ్రామం|vaasi)$", "", village).strip()
        if rel_type == "unknown" and age is None and village is None and rule.startswith("te_"):
            conf -= 0.0
        value = {"name_as_written": base, "role": role, "alias": alias, "relation_name": rel_name, "relation_type": rel_type,
                 "age": age, "village": village, "accused_index": idx, "raw_span": name}
        f = self._fact(ctx, "person", value, start, end, conf, rule)
        ctx.used.append((start, end))
        if village and role == "accused":
            vs = ctx.doc.text.find(village, end, end + 160)
            if vs >= 0:
                self._fact(ctx, "place", {"name": village, "role": "residence", "person_ref": f.evidence.text}, vs, vs + len(village), 0.9, "residence_of_accused")
        return f

    # ---- sections
    def _sections(self, ctx: Ctx):
        t = ctx.doc.text
        for m in SECTION_LINE_RE.finditer(t):
            line, base = m.group(1), m.start(1)
            for part in V.split_section_list(line):
                ps = t.find(part, base)
                if ps < 0:
                    continue
                parsed, ok = V.parse_section(part)
                self._fact(ctx, "section", {"raw": part}, ps, ps + len(part), 0.95 if ok else 0.4, "section_header_line",
                           normalized=parsed or {}, validator_ok=ok)
        for m in PROC_INLINE_RE.finditer(t):
            parsed, ok = V.parse_section(m.group(0))
            self._fact(ctx, "section", {"raw": m.group(0)}, m.start(), m.end(), 0.9 if ok else 0.4, "section_inline_procedural",
                       normalized=parsed or {}, validator_ok=ok)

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
                    if d.doc_type == "chargesheet" and re.search(r"Date of FIR|FIR తేదీ", t[max(0, m.start() - 20):m.start() + 5], re.I):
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
        # telegraphic: "Info recd 1415 hrs" -> raid time only, date = primary
        mt = re.search(r"Info recd\s+(\d{4})\s*hrs", t)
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
            cue = PHONE_CUE_RE.search(t[max(0, m.start() - 45):m.start()])
            self._fact(ctx, "phone", {"as_written": m.group(0)}, m.start(), m.end(), 0.95 if (ok and cue) else 0.7, "phone_regex",
                       normalized={"canonical": canon}, validator_ok=ok)

    # ---- seizures
    def _seizures(self, ctx: Ctx):
        t = ctx.doc.text
        about = {m.start(): m for m in V.ABOUT_L_RE.finditer(t)}
        compound = list(V.KG_G_RE.finditer(t))
        matches = compound + [m for m in V.QTY_RE.finditer(t) if not any(c.start() <= m.start() < c.end() for c in compound)]
        for m in matches:
            # skip "(about 8.64 litres)" parentheticals — they are attached to the bottle count instead
            if any(a.start() <= m.start() < a.end() for a in about.values()):
                continue
            if m.re is V.QTY_RE and re.search(r"aged|yrs|years", t[max(0, m.start() - 10):m.end() + 6], re.I) and m.group(3).lower() in ("l", "g"):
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
    def _persons(self, ctx: Ctx):
        t = ctx.doc.text
        # 1. structured accused lists: "(A1) NAME" and chargesheet lines "A1. NAME"
        for m in re.finditer(rf"\(A(\d)\)\s*{NAME}", t):
            self._person(ctx, m.start(2), m.group(2), "accused", 0.95, "accused_A_index", idx=int(m.group(1)))
        for m in re.finditer(rf"^A(\d)\.\s*{NAME}", t, re.M):
            self._person(ctx, m.start(2), m.group(2), "accused", 0.95, "accused_chargesheet_line", idx=int(m.group(1)))
        # 2. officers / complainant (so that their names are claimed before narrative rules run)
        for pat, role, conf, rule in [
            (rf"(?:Complainant|Compl)\s*:\s*{NAME}", "complainant", 0.95, "complainant_header"),
            (rf"ఫిర్యాదుదారు\s*:\s*{NAME}", "complainant", 0.95, "te_complainant_header"),
            (rf"\bI,\s*{NAME},\s*Sub-Inspector", "complainant", 0.95, "complainant_narrative"),
            (rf"^LW1\s+{NAME}", "complainant", 0.9, "lw1_complainant"),
            (rf"Sd/-\s*{NAME}", "officer", 0.9, "signature"),
            (rf"--\s*{NAME},\s*SI", "officer", 0.9, "signature_telegraphic"),
            (rf"^{NAME},\s*(?:SI|సబ్-ఇన్‌స్పెక్టర్)\s*$", "officer", 0.85, "signature_line"),
            (rf"^{NAME}\n(?:Sub-Inspector|SI of Excise|సబ్-ఇన్‌స్పెక్టర్|Circle Inspector)", "officer", 0.85, "signature_block"),
            (rf"Submitted by\n{NAME}", "officer", 0.9, "submitted_by"),
        ]:
            for m in re.finditer(pat, t, re.M):
                self._person(ctx, m.start(1), m.group(1), role, conf, rule)
        for m in re.finditer(rf"(?:with (?:my )?staff|along with|సిబ్బంది)\s+{NAME}(?:,\s*{NAME})?(?:,\s*{NAME})?", t):
            for g in (1, 2, 3):
                if m.group(g):
                    self._person(ctx, m.start(g), m.group(g), "officer", 0.85, "staff_list")
        # 3. mediators / witnesses
        for m in re.finditer(rf"(?:[Mm]ediators|madhyavarthulu|మధ్యవర్తులు)\s+{NAME}", t):
            f1 = self._person(ctx, m.start(1), m.group(1), "witness", 0.95, "mediators_list")
            # second mediator: next "and NAME" / "మరియు NAME" / "; NAME" within the sentence
            seg_end = min(len(t), m.end() + 220)
            seg = t[m.end():seg_end]
            stop = re.search(rf"{SENT_END}|\n|సమక్షంలో", seg)
            if stop:
                seg = seg[:stop.start() + (len("సమక్షంలో") if stop.group(0) == "సమక్షంలో" else 0)]
            m2 = re.search(rf"(?:\band\b|మరియు|;)\s+{NAME}", seg)
            if m2:
                self._person(ctx, m.end() + m2.start(1), m2.group(1), "witness", 0.9, "mediators_list_second")
        for m in re.finditer(rf"^Mediators:\s*{NAME}", t, re.M):
            self._person(ctx, m.start(1), m.group(1), "witness", 0.95, "mediators_telegraphic")
            seg = t[m.end():m.end() + 160].split("\n")[0]
            m2 = re.search(rf";\s*{NAME}", seg)
            if m2:
                self._person(ctx, m.end() + m2.start(1), m2.group(1), "witness", 0.95, "mediators_telegraphic_second")
        for pat, conf, rule in [(rf"(?:Examined mediator|Statement of saakshi|Statement of witness|mediator)\s+{NAME}", 0.9, "diary_witness"),
                                (rf"సాక్షి\s+{NAME}\s*(?:వాంగ్మూలం|,|\()", 0.9, "te_diary_witness"),
                                (rf"^LW[23]\s+{NAME}", 0.9, "lw_witness")]:
            for m in re.finditer(pat, t, re.M):
                self._person(ctx, m.start(1), m.group(1), "witness", conf, rule)
        # 4. disclosed associates (supplier / owner / employer named by the accused)
        for pat, conf, rule in [
            (rf"(?:supplied by|instructions of|belongs to|works for|owner of the stock is|disclosed|admitted that|revealed that the vehicle belongs to)\s+{NAME}", 0.85, "disclosure"),
            (rf"సరుకును\s+{NAME}\s*\([^)]*\)\s*నుండి", 0.85, "te_disclosure_supplier"),
            (rf"తాను\s+{NAME}\s+కోసం", 0.85, "te_disclosure_employer"),
            (rf"వాహనం\s+{NAME}\s+కు చెందినదని", 0.85, "te_disclosure_vehicle"),
        ]:
            for m in re.finditer(pat, t):
                self._person(ctx, m.start(1), m.group(1), "disclosed_associate", conf, rule)
        # 5. narrative accused
        for pat, conf, rule in [
            (rf"^Acc:\s*{NAME}", 0.95, "accused_telegraphic"),
            (rf"(?:There we found|we found|On the spot|Sadaru vyakti|found)\s+{NAME}\s*(?:,|\(|in\b|was\b|[sSwWdD]/[oO]|aged|r/o|and\b|వయస్సు)", 0.9, "accused_found"),
            (rf"(?:apprehended|caught)\s+{NAME}", 0.9, "accused_apprehended"),
            (rf"from\s+{NAME},\s*who was apprehended", 0.9, "accused_decoy_from"),
            (rf"(?:examined the accused|nindithudu)\s+{NAME}", 0.9, "accused_diary"),
            (rf"నిందితుడు\s+{NAME}\s*(?:ను|సుమారు|మరియు|,|\()", 0.85, "te_accused"),
            (rf"అక్కడ\s+{NAME}\s*(?:,|\(|\d|మరియు)", 0.8, "te_accused_found"),
        ]:
            for m in re.finditer(pat, t, re.M):
                self._person(ctx, m.start(1), m.group(1), "accused", conf, rule)
                # co-accused in the same sentence: ", NAME" after a village/age clause, or "and NAME", "మరియు NAME"
                seg = t[m.end(1):m.end(1) + 260]
                stop = re.search(rf"{SENT_END}|\n|was found|in unlawful|vaddha|అక్రమంగా|\d+(?:\.\d+)?\s*(?:L|kg|ltrs|litres|bottles|btls|nos)", seg)
                if stop:
                    seg = seg[:stop.start()]
                for m2 in re.finditer(rf"(?:\band\b|మరియు|;\s*\(A\d\)|;|,(?=\s+{LAT_NAME}\s*\(\d))\s+{NAME}", seg):
                    self._person(ctx, m.end(1) + m2.start(1), m2.group(1), "accused", conf - 0.05, rule + "_coaccused")
        # 6. mixed-language diary list "(A1) X; (A2) Y ni vicharinchanu" already covered by rule 1.

    # ---- places
    def _places(self, ctx: Ctx):
        t = ctx.doc.text
        seen = set()
        for pat, conf in OFFENCE_PLACE_RES:
            for m in pat.finditer(t):
                name = m.group(1).strip()
                if name.split()[0] in STOP_FIRST or name in seen:
                    continue
                seen.add(name)
                self._fact(ctx, "place", {"name": name, "role": "offence_location"}, m.start(1), m.end(1), conf, "offence_place_cue")

    # ---- events (for the timeline)
    def _events(self, ctx: Ctx):
        t = ctx.doc.text
        for ev, pat in EVENT_CUES:
            m = pat.search(t)
            if m:
                self._fact(ctx, "event", {"event_type": ev, "doc_type": ctx.doc.doc_type}, m.start(), m.end(), 0.85, f"event_cue_{ev}")

    # ---- header
    def _header(self, ctx: Ctx):
        t = ctx.doc.text
        m = STATION_RE.search(t)
        if m:
            name = (m.group(1) or m.group(2)).strip()
            self._fact(ctx, "station", {"name": name}, m.start(), m.end(), 0.95, "station_header")
        m = CRNO_RE.search(t)
        if m:
            self._fact(ctx, "cr_no", {"cr_no": m.group(1)}, m.start(1), m.end(1), 0.95, "crno_header")
        m = DISTRICT_RE.search(t[:300])
        if m:
            self._fact(ctx, "district", {"name": (m.group(1) or m.group(2)).strip()}, m.start(), m.end(), 0.9, "district_header")

    # ---- entry points
    def extract_document(self, doc: Document) -> list[Fact]:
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
        return ctx.facts

    def extract_case(self, case_id: str, docs: list[Document]) -> CaseExtraction:
        ce = CaseExtraction(case_id=case_id)
        n = 0
        for d in docs:
            for f in self.extract_document(d):
                n += 1
                f.fact_id = f"{case_id}:F{n:03d}"
                ce.facts.append(f)
        st = next((f for f in ce.facts if f.field == "station"), None)
        cr = next((f for f in ce.facts if f.field == "cr_no"), None)
        di = next((f for f in ce.facts if f.field == "district"), None)
        ce.station = st.value["name"] if st else None
        ce.cr_no = cr.value["cr_no"] if cr else None
        ce.district = di.value["name"] if di else None
        return ce
