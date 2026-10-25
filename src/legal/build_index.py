"""Build the verified statute index (P7, step 1).

    python3 -m src.legal.build_index            # fetch from official sources, write data/statutes/index.json + SOURCES.md
    python3 -m src.legal.build_index --offline  # rebuild from the cached downloads in data/statutes/raw/

Rules (from the task brief):
  * section numbers, titles and text come ONLY from official sources: the India Code portal (indiacode.gov.in — the
    Legislative Department's official repository; section records via its REST API, consolidated acts as the official
    PDFs it serves) and, for the NDPS small/commercial-quantity table, the scanned copy of notification S.O. 1055(E)
    served by the Central Bureau of Narcotics (cbn.gov.in, Department of Revenue) — see SOURCES.md for the caveat;
  * nothing is typed from memory: a section that cannot be fetched and matched against the official arrangement of
    sections is listed in SOURCES.md as "not verified — needs manual check" and kept OUT of the index;
  * every entry stores act, section, title, full text, in-force information as stated by the source, source URL,
    fetch date and the SHA-256 of the stored text (plus the SHA-256 of the PDF it was cut from, where applicable).
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import html
import json
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = ROOT / "data" / "statutes"
RAW_DIR = OUT_DIR / "raw"
API = "https://indiacode.gov.in/server/api"
PORTAL = "https://indiacode.gov.in"
UA = {"User-Agent": "Mozilla/5.0 (u-FIR prototype; statute index builder)", "Accept": "*/*"}

# ----------------------------------------------------------------------------------------------- configuration
# Canonical act names are the ones src/extract/validators.py produces for extracted section facts.
API_ACTS = {
    "NDPS_1985": {
        "act": "NDPS Act, 1985", "long": "The Narcotic Drugs and Psychotropic Substances Act, 1985 (61 of 1985)",
        "act_id": "AC_CEN_2_2_00029_198561_1517807326222", "item": "fe1456eb-e02e-41f2-8338-f134677bbe99",
        "sections": ["1", "2", "8", "20", "25", "27", "28", "29", "31", "37", "42", "43", "49", "50", "52A", "54", "57", "60"],
        "kinds": {"1": "general", "2": "definition", "8": "prohibition", "20": "offence", "25": "offence", "27": "offence", "28": "offence",
                  "29": "offence", "31": "offence", "37": "procedural", "42": "procedural", "43": "procedural", "49": "procedural",
                  "50": "procedural", "52A": "procedural", "54": "procedural", "57": "procedural", "60": "confiscation"},
        "era": "both",
    },
    "BNS_2023": {
        "act": "BNS, 2023", "long": "The Bharatiya Nyaya Sanhita, 2023 (45 of 2023)",
        "act_id": "AC_CEN_5_23_00048_2023-45_1719292564123", "item": "4bb3e636-ed67-4731-8fb1-7ebfd83e1584",
        "sections": ["1", "3", "61", "275", "292", "318", "358"],
        "kinds": {"1": "general", "3": "general", "61": "offence", "275": "offence", "292": "offence", "318": "offence", "358": "general"},
        "era": "new",
    },
    "BNSS_2023": {
        "act": "BNSS, 2023", "long": "The Bharatiya Nagarik Suraksha Sanhita, 2023 (46 of 2023)",
        "act_id": "AC_CEN_5_23_00049_202346_1719552320687", "item": "72592ac7-d084-4545-95d3-0c98dc49fac3",
        "sections": ["1", "35", "103", "105", "106", "173", "176", "180", "183", "185", "193", "531"],
        "kinds": {"1": "general", "531": "general"},   # default procedural
        "era": "new",
    },
}

# PDF-based acts: India Code serves these as consolidated PDFs (no per-section records). `hint` is the title as printed in
# the official "Arrangement of sections" of the same PDF; a section is accepted only if its heading in the body matches.
PDF_ACTS = {
    "APEA_1968": {
        "act": "A.P. Excise Act, 1968", "long": "The Andhra Pradesh Excise Act, 1968 (Act 17 of 1968)",
        "item": "73bd091b-f3f9-4bcc-81fe-d70af97ecd47", "handle": "123456789/492857", "act_id": "AC_AP_56_338_00045_00045_1638786842353",
        "bitstream": "4d106916-d870-42e7-bb42-a6808753b22a", "file": "ap_excise_act_1968.pdf", "era": "both",
        "sections": [
            ("1", "Short title, extent and commencement", "general"), ("2", "Definitions", "definition"),
            ("13", "of excisable article prohibited except under a", "prohibition"),
            ("14", "Possession of excisable articles in excess", "prohibition"),
            ("15", "Sale or buying of excisable article without licen", "prohibition"),
            ("34", "Penalties for illegal import", "offence"), ("35", "Penalty for rendering denatured spirit", "offence"),
            ("36", "Penalty for misconduct of licensees", "offence"), ("37", "Penalty for adulteration etc by licensed vendor", "offence"),
            ("37A", "Penalty for adulteration resulting in death", "offence"),
            ("39", "Manufacture sale or possession by one person on account of another", "offence"),
            ("42", "Presumption as to commission of offence", "procedural"),
            ("43A", "Punishment for allowing premises", "offence"), ("44", "Enhanced punishment after previous conviction", "offence"),
            ("45", "Liability of certain things to confiscation", "confiscation"),
            ("46", "Confiscation by Prohibition and Excise Officers", "confiscation"),
            ("50", "Penalty for abetment", "offence"), ("50B", "Penalty for Criminal Conspiracy", "offence"),
            ("53", "Power to arrest without warrant", "procedural"), ("55", "Power to search without warrant", "procedural"),
            ("57", "Report by investigating officer", "procedural"), ("60A", "Non bailable offences", "procedural"),
        ],
    },
    "APPA_1995": {
        "act": "A.P. Prohibition Act, 1995", "long": "The Andhra Pradesh Prohibition Act, 1995 (Act 17 of 1995)",
        "item": "ac7ffb7c-4f0e-4c3b-86c8-e0522caa1f34", "handle": "123456789/492847", "act_id": "AC_AP_56_338_00035_00035_1613997747373",
        "bitstream": "aeae58af-3ca8-4088-9a58-c77a3dfbf096", "file": "ap_prohibition_act_1995.pdf", "era": "both",
        "sections": [
            ("1", "Short title, extent and commencement", "general"), ("2", "Definitions", "definition"),
            ("7", "Prohibition of selling buying and consumption of liquor", "prohibition"),
            ("7A", "Prohibition of Production etc of arrack", "prohibition"),
            ("7B", "Prohibition of Boot Legging Activities", "prohibition"),
            ("8", "Punishment for buying selling consumption of liquors", "offence"),
            ("8A", "Penalty for manufacture or storage of illicitly distilled", "offence"),
            ("8B", "Penalty for sale export import and transport", "offence"), ("8C", "Penalty for Conspiracy", "offence"),
            ("11A", "Grant of bail", "procedural"), ("12", "Things liable to confiscation", "confiscation"),
            ("13", "Confiscation of things by prohibition and Excise Officers", "confiscation"),
            ("21", "Arrest of offenders and seizure of contraband liquor", "procedural"),
            ("25A", "Enhanced Punishment after previous conviction", "offence"), ("29", "Offences to be reported", "procedural"),
        ],
    },
    "IPC_1860": {
        "act": "IPC, 1860", "long": "The Indian Penal Code, 1860 (45 of 1860) — repealed by the Bharatiya Nyaya Sanhita, 2023",
        "item": "972afbe0-a2de-415d-9df5-8d70038056ad", "handle": "123456789/488475", "act_id": None,
        "bitstream": "337c7a03-60c6-4953-8dd6-90e65c343629", "file": "ipc_1860_A1860-45.pdf", "era": "old",
        "sections": [
            ("1", "Title and extent of operation of the Code", "general"),
            ("34", "Acts done by several persons in furtherance of common intention", "offence"),
            ("120B", "Punishment of criminal conspiracy", "offence"), ("273", "Sale of noxious food or drink", "offence"),
            ("290", "Punishment for public nuisance in cases not otherwise provided for", "offence"),
            ("420", "Cheating and dishonestly inducing delivery of property", "offence"),
        ],
    },
}

# Scanned official notification (Central Bureau of Narcotics copy of S.O. 1055(E), 19 Oct 2001). The scan's OCR layer is
# unreliable, so the rows below were transcribed by reading the scanned page images; the PDF SHA-256 pins the copy read.
NOTIFICATION = {
    "id_prefix": "NDPS_SO1055E_2001", "act": "NDPS Act, 1985",
    "long": "Notification S.O. 1055(E) dated 19 October 2001 (small quantity and commercial quantity under s.2(viia) and s.2(xxiiia) NDPS Act)",
    "url": "https://www.cbn.gov.in/pdf/qtynotif.pdf", "file": "ndps_quantity_notification_SO1055E_2001_cbn.pdf",
    "preamble": ("NOTIFICATION SPECIFYING SMALL QUANTITY AND COMMERCIAL QUANTITY\n"
                 "In exercise of the powers conferred by clauses (viia) and (xxiiia) of section 2 of the Narcotic Drugs and Psychotropic "
                 "Substances Act, 1985 (61 of 1985) and in supersession of Ministry of Finance, Department of Revenue Notification S.O. 527 (E) "
                 "dated 16th July, 1996, except as respects things done or omitted to be done before such supersession, the Central Government "
                 "hereby specifies the quantity mentioned in columns 5 and 6 of the Table below, in relation to the narcotic drug or psychotropic "
                 "substance mentioned in the corresponding entry in columns 2 to 4 of the said Table, as the small quantity and commercial "
                 "quantity respectively for the purposes of the said clauses of that section.\n"
                 "TABLE [See sub-clause vii(a) and xxiii(a) of section 2 of the Act]\n"
                 "Columns: Sl No. | Name of Narcotic Drug and Psychotropic Substance (International non-proprietary name (INN)) | "
                 "Other non-proprietary name | Chemical Name | Small Quantity (in gm.) | Commercial Quantity (in gm./kg.)"),
    "footnote": "1. Vide S.O. 1055 (E) dated 19th October, 2001 published in the Gazette of India, Extra., Pt. II, Sec. 3(ii) dated 19th October 2001.",
    "rows": [
        {"key": "ganja", "sl": "55", "name": "Ganja", "other": "", "chemical": "", "small_quantity": "1000 (gm.)", "commercial_quantity": "20 kg.",
         "small_quantity_grams": 1000, "commercial_quantity_grams": 20000, "page": 2},
        {"key": "cannabis_resin", "sl": "23", "name": "Cannabis and cannabis resin", "other": "CHARAS, HASHISH", "chemical": "EXTRACTS and TINCTURES OF CANNABIS",
         "small_quantity": "100 (gm.)", "commercial_quantity": "1 kg.", "small_quantity_grams": 100, "commercial_quantity_grams": 1000, "page": 1},
    ],
}

# Wanted but NOT obtainable from an official source during the build → listed in SOURCES.md, kept out of the index.
NOT_VERIFIED = [
    {"act": "CrPC, 1973", "sections": ["41", "100", "102", "154", "157", "161", "164", "165", "173"],
     "reason": "India Code (new portal) holds only a scanned copy of the Code as enacted in 1974 (OCR text, pre-amendment wording, e.g. no "
               "s.41(1)(b) conditions as amended in 2009); the consolidated 'as amended' PDF lived on the old indiacode.nic.in server, which "
               "did not respond during the build. Download the consolidated CrPC 1973 PDF (file A1974-02.pdf) from India Code or the "
               "Legislative Department once reachable, drop it into data/statutes/raw/, and re-run with --offline after adding it to PDF_ACTS."},
    {"act": "IPC→BNS / CrPC→BNSS correspondence", "sections": ["(whole table)"],
     "reason": "No section-wise correspondence table was found on India Code / legislative.gov.in / mha.gov.in. The Bureau of Police Research "
               "and Development hosts 'COMPARISON SUMMARY BNS to IPC' (https://bprd.nic.in/uploads/pdf/COMPARISON%20SUMMARY%20BNS%20to%20IPC%20.pdf) "
               "but the site refused automated fetches. The offence map therefore lists old-era and new-era sections side by side from the "
               "verified texts themselves instead of relying on a mapping table; download the BPR&D PDF manually to cross-check."},
    {"act": "NDPS quantity notification — full table", "sections": ["all rows other than Ganja and Cannabis resin"],
     "reason": "Only the two cannabis rows were transcribed from the scanned official copy; the rest of the table is not needed for this dataset."},
    {"act": "A.P. Excise Act / A.P. Prohibition Act — commencement notifications", "sections": ["s.1(3) commencement dates"],
     "reason": "Both Acts commence 'on such date as the Government may, by notification, appoint'; the A.P. Gazette notifications are not on "
               "India Code. The index records what the source states (in force; repealed = false on the India Code record as of the fetch date)."},
]


# ----------------------------------------------------------------------------------------------- helpers
def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_text(s: str) -> str:
    return sha256_bytes(s.encode("utf-8"))


def fetch(url: str, dest: Path | None = None, offline: bool = False) -> bytes:
    if dest is not None and dest.exists() and (offline or dest.stat().st_size > 0):
        return dest.read_bytes()
    if offline:
        raise FileNotFoundError(f"offline and no cached copy: {dest}")
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=180) as r:
        data = r.read()
    if dest is not None:
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
    return data


def html_to_text(h: str | None) -> str:
    if not h:
        return ""
    s = re.sub(r"<br\s*/?>", "\n", h, flags=re.I)
    s = re.sub(r"<hr[^>]*>", "", s, flags=re.I)
    s = re.sub(r"</p>", "\n", s, flags=re.I)
    s = re.sub(r"<sup>(.*?)</sup>", r"\1", s, flags=re.I)
    s = re.sub(r"<[^>]+>", "", s)
    s = html.unescape(s)
    s = re.sub(r"[ \t]+\n", "\n", s)
    s = re.sub(r"\n{3,}", "\n\n", s)
    s = re.sub(r"[ \t]{2,}", " ", s)
    return s.strip()


def norm_key(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


# ----------------------------------------------------------------------------------------------- India Code API acts
def api_sections(act_id: str, offline: bool) -> list[dict]:
    cache = RAW_DIR / f"{act_id}.sections.json"
    if cache.exists() and (offline or True):
        return json.loads(cache.read_text(encoding="utf-8"))
    recs, page = [], 0
    while True:
        url = (API + f"/discover/search/objects?sort=dc.identifier.order_number,ASC&page={page}&size=100"
               f"&f.identifier_collection=SECTION,equals&f.act_id={act_id},equals")
        j = json.loads(fetch(url).decode("utf-8"))
        sr = j["_embedded"]["searchResult"]
        for o in sr["_embedded"]["objects"]:
            it = o["_embedded"]["indexableObject"]
            rec = {"uuid": it["uuid"], "handle": it.get("handle")}
            for k, v in it.get("metadata", {}).items():
                rec[k] = [x["value"] for x in v] if len(v) > 1 else v[0]["value"]
            recs.append(rec)
        page += 1
        if page >= sr["page"]["totalPages"]:
            break
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(recs, ensure_ascii=False, indent=0), encoding="utf-8")
    return recs


def commencement_from_footnote(fn: str) -> str | None:
    """Section 1 footnotes on India Code state the commencement date and notification; return that footnote verbatim
    (the one that cites the Gazette notification), without its footnote number."""
    for line in fn.split("\n"):
        if re.search(r"notification", line, re.I) and re.search(r"gazette", line, re.I):
            return re.sub(r"^\s*\d+\.\s*", "", line).strip()
    return None


def build_api_act(key: str, cfg: dict, fetched: str, offline: bool, not_verified: list) -> list[dict]:
    recs = {r.get("dc.identifier.section_number"): r for r in api_sections(cfg["act_id"], offline)}
    s1 = recs.get("1")
    commencement = commencement_from_footnote(html_to_text(s1.get("dc.identifier.section_footnote"))) if s1 else None
    act_repealed = (s1 or {}).get("dc.identifier.act_repealed")
    entries = []
    for num in cfg["sections"]:
        r = recs.get(num)
        if not r or not r.get("dc.identifier.section_page_note"):
            not_verified.append({"act": cfg["act"], "sections": [num], "reason": "no section record with text on India Code"})
            continue
        text = html_to_text(r["dc.identifier.section_page_note"])
        footnotes = html_to_text(r.get("dc.identifier.section_footnote"))
        kind = cfg.get("kinds", {}).get(num, "procedural" if key == "BNSS_2023" else "offence")
        entries.append({
            "id": f"{key}:{num}", "act": cfg["act"], "act_long": cfg["long"], "section": num,
            "title": (r.get("dc.title") or "").strip(), "kind": kind, "era": cfg["era"],
            "text": text, "footnotes": footnotes,
            "in_force": {"commencement_as_stated": commencement,
                         "act_repealed_flag_on_source": act_repealed,
                         "section_repealed_flag_on_source": r.get("dc.identifier.repealed")},
            "source": {"type": "indiacode_api_section_record",
                       "url": f"{PORTAL}/handle/{r['handle']}" if r.get("handle") else f"{PORTAL}/act/{cfg['item']}/sections",
                       "act_page": f"{PORTAL}/act/{cfg['item']}/sections",
                       "api_url": (API + "/discover/search/objects?f.identifier_collection=SECTION,equals&f.act_id="
                                   + cfg["act_id"] + ",equals&sort=dc.identifier.order_number,ASC&size=100"),
                       "record_uuid": r["uuid"], "handle": r.get("handle"), "accessioned": r.get("dc.date.accessioned")},
            "fetched": fetched, "sha256_text": sha256_text(text),
        })
    return entries


# ----------------------------------------------------------------------------------------------- PDF acts
def pdf_page_texts(path: Path) -> list[str]:
    import pdfplumber  # local import: only needed at build time
    out = []
    with pdfplumber.open(str(path)) as pdf:
        for p in pdf.pages:
            # the India Code PDFs carry a large diagonal "IndiaCode" watermark in Helvetica-Bold; drop those glyphs
            f = p.filter(lambda o: not (o.get("object_type") == "char" and o.get("size", 0) >= 20.0 and "Helvetica" in (o.get("fontname") or "")))
            out.append(f.extract_text(x_tolerance=1.5, y_tolerance=3) or "")
    return out


HEAD_RE = re.compile(r"^\s*(?:\d+\s?\[)?[“\"]?(\d{1,3})\s*(?:[.\-–]\s*)?([A-Z]{1,2})?\s*[.\-–:]\s*(?=\S)")
FOOT_RE = re.compile(r"^\s*\d{1,2}\s*\.?\s*(?:Subs\.|Ins\.|Inserted|Substituted|Omitted|Added|Deleted|Renumbered|The |Clause|Clauses|"
                     r"Section|Sections|New section|Sub-section|Sub-clause|Explanation added|Vide|For |Word|Words|Proviso|Omitted|"
                     r"Substitued|Inserted|Added by|14 Sections)", re.I)
VERB_RE = re.compile(r"^(?:Subs\.|Ins\.|Inserted|Substituted|Omitted|Added|Deleted|Renumbered|The |Clause|Clauses|Section|Sections|New section|"
                     r"Sub-section|Sub-clause|Vide|For |Word|Words|Proviso)", re.I)


def split_num(num: str) -> tuple[int, str]:
    m = re.match(r"(\d+)([A-Z]*)$", num)
    return int(m.group(1)), m.group(2)


def cut_section(lines: list[str], num: str, hint: str) -> tuple[str, str, list[int]] | None:
    """Return (title, text, line_span) for section `num` whose heading matches `hint` (from the official arrangement of sections).
    The body occurrence (after the arrangement of sections) is the last heading line that matches."""
    base, suf = split_num(num)
    hint_k = norm_key(hint)
    starts = []
    for i, ln in enumerate(lines):
        m = HEAD_RE.match(ln)
        if not m or int(m.group(1)) != base or (m.group(2) or "") != suf:
            continue
        after = ln[m.end():]
        if VERB_RE.match(after):
            continue
        window = norm_key(" ".join(lines[i:i + 3]))
        if hint_k in window:
            starts.append((i, m))
    if not starts:
        return None
    i0, m0 = starts[-1]
    # end: next heading with a larger section number, or a CHAPTER line
    j = i0 + 1
    while j < len(lines):
        ln = lines[j]
        if re.match(r"^\s*CHAPTER\b", ln):
            break
        m = HEAD_RE.match(ln)
        if m and not VERB_RE.match(ln[m.end():]) and not FOOT_RE.match(ln):
            b2, s2 = int(m.group(1)), (m.group(2) or "")
            if (b2, s2) > (base, suf) and b2 <= base + 40:
                break
        j += 1
    body = lines[i0:j]
    # title = heading up to the first delimiter that separates title from text; headings may wrap over 2–3 lines
    head = "\n".join([body[0][m0.end():]] + body[1:3])
    tm = re.search(r"(?:\s[-–]\s|\.[—–-]|\.-|:-|—|(?<=[A-Za-z)])[-–](?=\s)|:(?=\s[A-Z(]))(?=\s*\S)", head)
    if tm:
        title = head[:tm.start()].replace("\n", " ").strip(" .,-–:")
        rest = head[tm.end():]
    else:
        title = body[0][m0.end():].strip(" .,-–:")
        rest = "\n".join(body[1:3])
    text_lines = rest.split("\n") + body[3:]
    footnotes, kept = [], []
    for ln in text_lines:
        if FOOT_RE.match(ln):
            footnotes.append(ln.strip())
        elif re.fullmatch(r"\s*\d{1,3}\s*", ln):   # page numbers
            continue
        else:
            kept.append(ln)
    while kept and re.fullmatch(r"\s*(?:Of|OF)\s[A-Za-z ,]+\s*", kept[-1]):   # trailing group heading of the NEXT section
        kept.pop()
    text = "\n".join(ln.strip() for ln in kept).strip()
    text = re.sub(r"\n{3,}", "\n\n", text)
    return title, (text, "\n".join(footnotes)), [i0 + 1, j]


def build_pdf_act(key: str, cfg: dict, fetched: str, offline: bool, not_verified: list) -> tuple[list[dict], dict]:
    dest = RAW_DIR / cfg["file"]
    url = f"{API}/core/bitstreams/{cfg['bitstream']}/content"
    data = fetch(url, dest, offline)
    pdf_sha = sha256_bytes(data)
    cache = RAW_DIR / (cfg["file"] + ".pages.json")
    if cache.exists():
        pages = json.loads(cache.read_text(encoding="utf-8"))
    else:
        pages = pdf_page_texts(dest)
        cache.write_text(json.dumps(pages, ensure_ascii=False), encoding="utf-8")
    lines, page_of = [], []
    for pi, p in enumerate(pages, 1):
        for ln in p.split("\n"):
            lines.append(ln); page_of.append(pi)
    # repealed/in-force statement from the item record (India Code metadata) — cached alongside
    meta_cache = RAW_DIR / (cfg["file"] + ".item.json")
    if meta_cache.exists():
        item = json.loads(meta_cache.read_text(encoding="utf-8"))
    else:
        item = json.loads(fetch(f"{API}/core/items/{cfg['item']}").decode("utf-8"))
        meta_cache.write_text(json.dumps(item, ensure_ascii=False), encoding="utf-8")
    md = {k: [x["value"] for x in v] for k, v in item.get("metadata", {}).items()}
    in_force = {"item_title_on_source": (md.get("dc.title") or [None])[0],
                "enact_date_on_source": (md.get("dc.date.enact_date") or md.get("dc.date.issued") or [None])[0],
                "act_repealed_flag_on_source": (md.get("dc.identifier.repealed") or [None])[0]}
    entries = []
    for num, hint, kind in cfg["sections"]:
        cut = cut_section(lines, num, hint)
        if not cut:
            not_verified.append({"act": cfg["act"], "sections": [num], "reason": f"heading '{hint}' not found in the official PDF text layer"})
            continue
        title, (text, foot), (l0, l1) = cut
        pg = sorted({page_of[l0 - 1], page_of[min(l1, len(lines)) - 1]})
        entries.append({
            "id": f"{key}:{num}", "act": cfg["act"], "act_long": cfg["long"], "section": num, "title": title, "kind": kind,
            "era": cfg["era"], "text": text, "footnotes": foot,
            "in_force": dict(in_force, commencement_as_stated=None),
            "source": {"type": "indiacode_official_pdf", "url": f"{PORTAL}/handle/{cfg['handle']}", "pdf_url": url,
                       "pdf_sha256": pdf_sha, "pdf_pages": pg, "item_uuid": cfg["item"], "handle": cfg["handle"],
                       "extraction": "pdfplumber text layer, watermark glyphs removed; cut at the section heading matching the official arrangement of sections"},
            "fetched": fetched, "sha256_text": sha256_text(text),
        })
    # commencement statements from section 1 text (as stated by the source itself)
    s1 = next((e for e in entries if e["section"] == "1"), None)
    if s1:
        m = re.search(r"\(3\)\s*It shall come into force[^\n]*(?:\n[^\n]*){0,2}", s1["text"])
        for e in entries:
            e["in_force"]["commencement_as_stated"] = (m.group(0).replace("\n", " ").strip() if m else None)
    return entries, {"pdf_sha256": pdf_sha, "pdf_url": url, "pages": len(pages)}


# ----------------------------------------------------------------------------------------------- notification
def build_notification(fetched: str, offline: bool) -> tuple[list[dict], dict]:
    cfg = NOTIFICATION
    dest = RAW_DIR / cfg["file"]
    data = fetch(cfg["url"], dest, offline)
    pdf_sha = sha256_bytes(data)
    entries = []
    for row in cfg["rows"]:
        text = (f"{cfg['preamble']}\n\nRow {row['sl']}: {row['name']}"
                + (f" | {row['other']}" if row["other"] else "") + (f" | {row['chemical']}" if row["chemical"] else "")
                + f" | Small Quantity: {row['small_quantity']} | Commercial Quantity: {row['commercial_quantity']}\n\n{cfg['footnote']}")
        entries.append({
            "id": f"{cfg['id_prefix']}:{row['key']}", "act": cfg["act"], "act_long": cfg["long"], "section": f"S.O. 1055(E) row {row['sl']}",
            "title": f"Small and commercial quantity — {row['name']}", "kind": "quantity_notification", "era": "both",
            "text": text, "footnotes": "",
            "small_quantity_grams": row["small_quantity_grams"], "commercial_quantity_grams": row["commercial_quantity_grams"],
            "in_force": {"commencement_as_stated": "published in the Gazette of India, Extraordinary, Pt. II, Sec. 3(ii), 19th October 2001 (per the notification's own footnote)",
                         "act_repealed_flag_on_source": None},
            "source": {"type": "scanned_official_copy", "url": cfg["url"], "pdf_sha256": pdf_sha, "pdf_pages": [row["page"]],
                       "host": "Central Bureau of Narcotics (cbn.gov.in), Department of Revenue, Ministry of Finance",
                       "extraction": "row transcribed by reading the scanned page image (OCR layer unusable); confirm against the eGazette copy"},
            "fetched": fetched, "sha256_text": sha256_text(text),
        })
    return entries, {"pdf_sha256": pdf_sha, "pdf_url": cfg["url"]}


# ----------------------------------------------------------------------------------------------- SOURCES.md
def render_sources(index: dict, pdf_info: dict, not_verified: list) -> str:
    L = ["# Statute sources — what was verified and what was not", "",
         f"Built {index['built']} by `python3 -m src.legal.build_index`. Every entry in `index.json` was fetched from the source named "
         "below on that date; nothing was typed from memory. `sha256_text` is the SHA-256 of the stored section text; `pdf_sha256` pins the "
         "exact official PDF a section was cut from. Raw downloads are kept in `data/statutes/raw/` (not committed; re-fetch and compare hashes).", "",
         "## Official sources used", "",
         "| Act / document | Source | How the text was obtained | Fetched |", "|---|---|---|---|"]
    for key, cfg in API_ACTS.items():
        L.append(f"| {cfg['long']} | India Code (Legislative Dept.) section records — {PORTAL}/act/{cfg['item']}/sections | "
                 f"REST API `{API}/discover/search/objects?f.identifier_collection=SECTION,equals&f.act_id={cfg['act_id']},equals` → "
                 f"`dc.identifier.section_page_note` (text) and `dc.identifier.section_footnote` (amendment / commencement notes), HTML stripped | {index['built']} |")
    for key, cfg in PDF_ACTS.items():
        info = pdf_info.get(key, {})
        L.append(f"| {cfg['long']} | India Code official PDF — {PORTAL}/handle/{cfg['handle']} | PDF `{info.get('pdf_url','')}` "
                 f"(SHA-256 `{info.get('pdf_sha256','')}`, {info.get('pages','?')} pages); text layer read with pdfplumber, watermark removed, "
                 f"sections cut at headings matching the PDF's own arrangement of sections | {index['built']} |")
    info = pdf_info.get("NOTIFICATION", {})
    L.append(f"| {NOTIFICATION['long']} | Central Bureau of Narcotics (Dept. of Revenue) scanned copy — {NOTIFICATION['url']} | "
             f"scanned PDF (SHA-256 `{info.get('pdf_sha256','')}`); the Ganja and Cannabis-resin rows were transcribed from the page images because the "
             f"OCR layer is unreadable. **Official but not one of the three named sources; confirm against the eGazette copy before pilot.** | {index['built']} |")
    L += ["", "## Verified sections (in `index.json`)", "", "| Index id | Act | Section | Title | Kind | Era | Source page / record |", "|---|---|---|---|---|---|---|"]
    for e in index["entries"]:
        src = e["source"]
        loc = (f"PDF p.{'-'.join(map(str, src['pdf_pages']))}" if src.get("pdf_pages") else f"record `{src.get('record_uuid','')[:8]}`")
        L.append(f"| `{e['id']}` | {e['act']} | {e['section']} | {e['title'][:70]} | {e['kind']} | {e['era']} | {loc} |")
    L += ["", "## In-force information, exactly as the source states it", ""]
    seen = set()
    for e in index["entries"]:
        if e["act"] in seen:
            continue
        seen.add(e["act"])
        inf = e["in_force"]
        L.append(f"* **{e['act']}** — commencement: {inf.get('commencement_as_stated') or 'not stated on the fetched record'}; "
                 f"repealed flag on the India Code record: {inf.get('act_repealed_flag_on_source')}"
                 + (f"; item title on source: {inf['item_title_on_source']}" if inf.get("item_title_on_source") else "")
                 + (f"; enactment date on source: {inf['enact_date_on_source']}" if inf.get("enact_date_on_source") else "") + ".")
    L += ["", "The IPC→BNS / CrPC→BNSS switch date used by the engine (1 July 2024) is taken from the Section 1 footnotes of the BNS and BNSS "
          "records on India Code (notifications S.O. 850(E) and S.O. 848(E) of 23 February 2024), quoted in `index.json` under `BNS_2023:1` and `BNSS_2023:1`.",
          "", "## Not verified — needs manual check (kept OUT of the index)", ""]
    for nv in not_verified:
        L.append(f"* **{nv['act']}** — sections {', '.join(nv['sections'])}: {nv['reason']}")
    L += ["", "## Offence → section map", "",
          "`offence_section_map.json` was **drafted from the statute text above; to be validated by the Department's legal cell before pilot.** "
          "It only ever points at index ids, so a section that is not verified cannot be suggested.", ""]
    return "\n".join(L)


# ----------------------------------------------------------------------------------------------- main
def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true", help="rebuild from cached downloads in data/statutes/raw/")
    args = ap.parse_args(argv)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    fetched = dt.date.today().isoformat()
    not_verified = list(NOT_VERIFIED)
    entries, pdf_info = [], {}
    for key, cfg in API_ACTS.items():
        entries += build_api_act(key, cfg, fetched, args.offline, not_verified)
    for key, cfg in PDF_ACTS.items():
        es, info = build_pdf_act(key, cfg, fetched, args.offline, not_verified)
        entries += es
        pdf_info[key] = info
    es, info = build_notification(fetched, args.offline)
    entries += es
    pdf_info["NOTIFICATION"] = info
    index = {"built": fetched, "builder": "src/legal/build_index.py", "n_entries": len(entries),
             "acts": sorted({e["act"] for e in entries}), "entries": entries, "not_verified": not_verified}
    (OUT_DIR / "index.json").write_text(json.dumps(index, ensure_ascii=False, indent=1), encoding="utf-8")
    (OUT_DIR / "SOURCES.md").write_text(render_sources(index, pdf_info, not_verified), encoding="utf-8")
    print(f"index: {len(entries)} entries across {len(index['acts'])} acts; not verified: {len(not_verified)} items")
    for e in entries:
        print(f"  {e['id']:<28} {e['title'][:60]!r:<64} {len(e['text']):>6} chars")
    for nv in not_verified:
        print("  NOT VERIFIED:", nv["act"], nv["sections"])


if __name__ == "__main__":
    main()
