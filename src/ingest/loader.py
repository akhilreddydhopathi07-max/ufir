"""Load raw case documents from data/raw_documents/<case_id>/*.txt — the only input the pipeline reads."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterator

from .language import detect_language
from .ocr import ocr_file

ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = ROOT / "data" / "raw_documents"

DOC_TYPE_BY_NAME = [("fir", "fir"), ("case_diary", "case_diary"), ("diary", "case_diary"),
                    ("chargesheet", "chargesheet"), ("charge_sheet", "chargesheet"), ("progress", "progress_report"),
                    ("court", "court_document")]


@dataclass
class Document:
    doc_id: str
    case_id: str
    file: str
    text: str
    doc_type: str
    language: str
    source: str = "typed"      # typed | ocr
    meta: dict = field(default_factory=dict)


def guess_doc_type(filename: str, text: str) -> str:
    low = filename.lower()
    for key, t in DOC_TYPE_BY_NAME:
        if key in low:
            return t
    head = text[:400].lower()
    if "first information" in head or "ప్రథమ సమాచార" in head or "// fir //" in head:
        return "fir"
    if "case diary" in head or "కేసు డైరీ" in head:
        return "case_diary"
    if "charge sheet" in head or "chargesheet" in head or "అభియోగ పత్రం" in head:
        return "chargesheet"
    return "unknown"


def load_case(case_dir: Path) -> list[Document]:
    docs = []
    for f in sorted(case_dir.iterdir()):
        if f.suffix.lower() == ".txt":
            text = f.read_text(encoding="utf-8")
            source = "typed"
        elif f.suffix.lower() == ".pdf":
            text = ocr_file(f)
            source = "ocr"
        else:
            continue
        docs.append(Document(doc_id=f"{case_dir.name}/{f.name}", case_id=case_dir.name, file=f.name, text=text,
                             doc_type=guess_doc_type(f.name, text), language=detect_language(text), source=source))
    return docs


def iter_cases(raw_dir: Path = RAW_DIR, years: set[int] | None = None) -> Iterator[tuple[str, list[Document]]]:
    """Yield (case_id, documents). `years` filters by the year embedded in the case_id (STATION_YEAR_NNN) so the
    dev/test split can be enforced without reading any ground truth."""
    for d in sorted(p for p in raw_dir.iterdir() if p.is_dir()):
        m = re.search(r"_(\d{4})_", d.name)
        if years and (not m or int(m.group(1)) not in years):
            continue
        yield d.name, load_case(d)


DEV_YEARS = {2021, 2022, 2023}
TEST_YEARS = {2024, 2025, 2026}
