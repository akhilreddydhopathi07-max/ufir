"""Build the Department-supplied index from the PDFs the Department gave with the test data, read in place.

    python -m src.rules.build                    # looks for the folder "Datasets for u-FIR" (or UFIR_RULES_DIR)
    python -m src.rules.build <folder> <out.json>

Acts with a text layer are cut into sections, driven by the Act's own arrangement of sections; other documents (Government
Orders, a scanned Act) are indexed page by page. The index is written beside the test stores (data/testdata/dept_rules.json,
not committed) and can be rebuilt at any time. The verified index (data/statutes/index.json) is never read or written here."""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data" / "testdata" / "dept_rules.json"
LABEL = "Department-supplied text: taken from the file as given, not checked against the official gazette"
CRPC_NOTE = "refers to CrPC; BNSS in force from 1 July 2024 — for legal-cell review"
# file name pattern -> (document id, title, how to cut it)
DOCS = [(r"17_of_1968.*excise", "APEA_1968", "A.P. Excise Act, 1968", "sections"),
        (r"act_no_17_of_1995", "APPA_1995", "A.P. Prohibition Act, 1995", "sections"),
        (r"narcotic", "NDPS_1985", "NDPS Act, 1985 (scanned copy: reading errors likely)", "pages"),
        # P20b: the two sets of licence rules are cut rule by rule; the three amending orders stay page by page, as issued
        (r"MS210", "GO_MS210_2024", "A.P. Excise (Grant of Licence of Selling by Shop and Conditions of Licence) Rules, 2024 — G.O.Ms.No.210, dated 30.09.2024", "rules"),
        (r"MS276", "GO_MS276_2025", "A.P. Excise (Grant of Licence of Selling by Bar and Conditions of Licence) Rules, 2025 — G.O.Ms.No.276, dated 13.08.2025", "rules"),
        (r"MS387", "GO_MS387_2026", "Amendments to the Shop licence rules, 2024 — G.O.Ms.No.387, dated 27-06-2026", "pages"),
        (r"MS388", "GO_MS388_2026", "Amendments to the Bar licence rules, 2025 — G.O.Ms.No.388, dated 27-06-2026", "pages"),
        (r"MS580", "GO_MS580_2026", "Amendments to the Shop licence rules, 2024 — G.O.Ms.No.580, dated 11-09-2026", "pages")]
AMENDED_BY = {"GO_MS210_2024": ["GO_MS387_2026", "GO_MS580_2026"], "GO_MS276_2025": ["GO_MS388_2026"]}        # as stated in each amending order's abstract
NOT_CONSOLIDATED = "text as first issued, not consolidated: amended later by {x}, supplied here as separate entries"
AMENDMENT_NOTE = "an amending order: read it with the rules as first issued ({x}); u-FIR does not merge the two"
MUST_HAVE = [("APEA_1968", "31"), ("APEA_1968", "41"), ("APEA_1968", "59"), ("APPA_1995", "9"), ("APPA_1995", "23")]
_TOC_LINE = re.compile(r"^\s*(\d{1,3}\s?-?[A-Z]{0,2})\.\s+(\S.*)$")
_BODY_START = re.compile(r"(?m)^\s*1\.\s+Short\s+title[^\n]*?(?:\.\s?[—–-]+|\s[-–—]\s)")


def find_folder() -> Path | None:
    home = Path.home()
    cands = [os.environ.get("UFIR_RULES_DIR"), home / "Downloads" / "Datasets for u-FIR", home / "Desktop" / "Datasets for u-FIR", home / "mnt" / "Datasets for u-FIR"]
    return next((Path(c) for c in cands if c and Path(c).is_dir() and any(Path(c).glob("*.pdf"))), None)


def page_texts(path: Path) -> list[str]:
    import pdfplumber
    with pdfplumber.open(str(path)) as pdf:
        return [p.extract_text() or "" for p in pdf.pages]


def _num(s: str) -> str:
    return re.sub(r"[\s-]", "", s).upper()


def cut_sections(pages: list[str]) -> tuple[list[dict], int]:
    """-> (sections, number of entries in the arrangement of sections). Each section: number, title, text, page."""
    offsets, text = [], ""
    for i, p in enumerate(pages):
        offsets.append(len(text))
        text += p + "\n"
    m = _BODY_START.search(text)
    if not m:
        return [], 0
    body_at = m.start()
    toc, seen = [], set()
    for line in text[:body_at].splitlines():
        t = _TOC_LINE.match(line)
        if t and _num(t.group(1)) not in seen and re.match(r"[A-Z]", t.group(2)):
            seen.add(_num(t.group(1)))
            toc.append((_num(t.group(1)), t.group(2).strip()))
    found, cursor = [], body_at
    for num, title in toc:
        words = re.findall(r"[A-Za-z]+", title)[:2]
        if not words:
            continue
        n = re.sub(r"(\d+)([A-Z]+)", r"\1\\s?-?\\s?\2", num)
        # the heading may carry a footnote mark, bracket or quotation mark before the number ("1[7-A. ...", "3[“7-B. ..."), a loose
        # full stop, and a footnote mark between the number and the title ("25. 1[Cognizance ...")
        tail = r"[\s,]+".join(re.escape(w[:5]) + r"\w*" for w in words)
        pre = r"(?mi)^\s*(?:\d{1,2}\s*)?[\[(]?\s*[“\"']?\s*"
        rx = re.compile(pre + n + r"(?:\s*[.:]\s*[-–]?\s*|\s+[-–]?\s*)(?:\d{1,2}\s*\[\s*)?" + tail)
        hit = rx.search(text, cursor) or re.compile(pre + n + r"\s*[.:]\s*(?:\d{1,2}\s*\[\s*)?" + re.escape(words[0][:4])).search(text, cursor)
        if hit:
            lead = len(hit.group(0)) - len(hit.group(0).lstrip())       # the match may begin on the blank line before the heading
            found.append((num, title, hit.start() + lead))
            cursor = hit.end()
    out = []
    for k, (num, title, at) in enumerate(found):
        end = found[k + 1][2] if k + 1 < len(found) else len(text)
        page = max(i for i, o in enumerate(offsets) if o <= at) + 1
        out.append({"number": num, "title": title.rstrip(". "), "text": re.sub(r"[ \t]+", " ", text[at:end]).strip(), "page": page})
    return out, len(toc)


def cut_rules(pages: list[str]) -> list[dict]:
    """Numbered rules of a set of rules issued by a Government Order: "1. Short title ...:", "2. Definitions: -" ... in order.
    Each rule: number, title, text, page. Rules are taken in sequence, so a numbered line inside a rule is not mistaken for one."""
    offsets, text = [], ""
    for i, p in enumerate(pages):
        offsets.append(len(text))
        text += p + "\n"
    start = re.search(r"(?mi)^\s*1\.\s+Short\s+title", text)
    if not start:
        return []
    found, cursor, n, misses = [], start.start(), 1, 0
    while misses < 3:
        m = re.compile(r"(?m)^\s*" + str(n) + r"\.\s+([A-Z][^\n]{2,140})").search(text, cursor)
        if m:
            lead = len(m.group(0)) - len(m.group(0).lstrip())
            title = re.split(r"\s*[:.]\s*[-–—]|:\s|:$|\.\s*[-–—]", m.group(1))[0].strip()
            found.append((str(n), title[:120], m.start() + lead))
            cursor, misses = m.end(), 0
        else:
            misses += 1
        n += 1
    out = []
    for k, (num, title, at) in enumerate(found):
        end = found[k + 1][2] if k + 1 < len(found) else len(text)
        if k + 1 == len(found):                               # the last rule ends where the appended forms begin (the forms are not indexed)
            annex = re.compile(r"(?m)^\s*(?:FORM|ANNEXURE|SCHEDULE|APPENDIX)\b").search(text, at)
            end = annex.start() if annex else end
        out.append({"number": num, "title": title, "text": re.sub(r"[ \t]+", " ", text[at:end]).strip(), "page": max(i for i, o in enumerate(offsets) if o <= at) + 1})
    return out


def build(folder: Path, out: Path = OUT) -> dict:
    entries, report = [], []
    for pdf in sorted(folder.glob("*.pdf")):
        doc = next(((d, t, how) for rx, d, t, how in DOCS if re.search(rx, pdf.name, re.I)), None)
        pages = page_texts(pdf)
        sha = hashlib.sha256(pdf.read_bytes()).hexdigest()
        if doc and doc[2] == "sections":
            secs, n_toc = cut_sections(pages)
            for s in secs:
                note = CRPC_NOTE if re.search(r"Code\s+of\s+Criminal\s+Procedure|Cr\.?\s?P\.?\s?C\b", s["text"], re.I) else ""
                entries.append({"id": f"{doc[0]}:{s['number']}", "doc": doc[0], "doc_title": doc[1], "kind": "section", "number": s["number"], "title": s["title"],
                                "text": s["text"], "page": s["page"], "file": pdf.name, "file_sha256": sha, "note": note})
            report.append({"file": pdf.name, "doc": doc[0], "cut": "sections", "pages": len(pages), "sections_in_arrangement": n_toc, "sections_found": len(secs)})
        elif doc and doc[2] == "rules":
            rules = cut_rules(pages)
            names = {d: t.split(" — ")[-1] for _, d, t, _ in DOCS}
            note = NOT_CONSOLIDATED.format(x="; ".join(names[a] for a in AMENDED_BY.get(doc[0], []))) if AMENDED_BY.get(doc[0]) else ""
            for r in rules:
                entries.append({"id": f"{doc[0]}:{r['number']}", "doc": doc[0], "doc_title": doc[1], "kind": "rule", "number": r["number"], "title": r["title"],
                                "text": r["text"], "page": r["page"], "file": pdf.name, "file_sha256": sha, "note": note})
            report.append({"file": pdf.name, "doc": doc[0], "cut": "rules", "pages": len(pages), "rules_found": len(rules), "amended_by": AMENDED_BY.get(doc[0], [])})
        else:
            did, title = (doc[0], doc[1]) if doc else ("GO_" + re.sub(r"\W+", "_", pdf.stem)[:40], _go_title(pages, pdf.stem))
            parent = next((p for p, kids in AMENDED_BY.items() if did in kids), None)
            pnote = AMENDMENT_NOTE.format(x=next(t.split(" — ")[-1] for _, d, t, _ in DOCS if d == parent)) if parent else ""
            n = 0
            for i, p in enumerate(pages, 1):
                if len(p.strip()) >= 80:
                    n += 1
                    entries.append({"id": f"{did}:p{i}", "doc": did, "doc_title": title, "kind": "page", "number": f"p{i}", "title": f"page {i}",
                                    "text": re.sub(r"[ \t]+", " ", p).strip(), "page": i, "file": pdf.name, "file_sha256": sha, "note": pnote})
            report.append({"file": pdf.name, "doc": did, "cut": "pages", "pages": len(pages), "pages_indexed": n, "amends": parent})
    have = {(e["doc"], e["number"]) for e in entries if e["text"]}
    missing = [f"{d} s.{n}" for d, n in MUST_HAVE if (d, n) not in have]
    if missing:
        raise SystemExit("Department-supplied index: required sections not found: " + ", ".join(missing))
    index = {"label": LABEL, "built": dt.date.today().isoformat(), "n_entries": len(entries), "documents": report, "entries": entries}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(index, ensure_ascii=False, indent=1), encoding="utf-8")
    return {"out": str(out), "entries": len(entries), "documents": report, "must_have": [f"{d} s.{n}" for d, n in MUST_HAVE]}


def _go_title(pages: list[str], stem: str) -> str:
    head = (pages[0] if pages else "")[:1200]
    m = re.search(r"G\.?O\.?\s?Ms\.?\s?No\.?\s*(\d+)", head, re.I)
    d = re.search(r"Dated\s*[:.]?\s*([\d.\-/]+)", head, re.I)
    r = re.search(r"(?:Rules|Act|Order)\s*[–-]\s*(.{10,160}?)\s*[–-]\s*(?:Notification|Amendment|Orders)", " ".join(head.split()), re.I)
    return (f"G.O.Ms.No.{m.group(1)}" if m else stem) + (f", dated {d.group(1)}" if d else "") + (f" — {r.group(1)}" if r else "")


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    folder = Path(argv[0]) if argv else find_folder()
    if not folder:
        raise SystemExit('The folder "Datasets for u-FIR" with the Department\'s PDFs was not found. Set UFIR_RULES_DIR or pass the folder.')
    print(json.dumps(build(folder, Path(argv[1]) if len(argv) > 1 else OUT), indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
