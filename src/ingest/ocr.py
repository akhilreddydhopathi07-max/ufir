"""OCR stub. The prototype dataset is typed text; scanned PDFs are handled here in the pilot build.

Production path: an Indic OCR engine with Telugu + English models (e.g. Tesseract with `tel`+`eng` traineddata,
or a hosted Indic OCR service inside the State Data Centre), followed by de-skew and a per-page quality score that
feeds the extraction confidence. Nothing in the pipeline depends on the OCR engine choice — it returns text.
"""
from __future__ import annotations

from pathlib import Path


def ocr_file(path: Path) -> str:
    """Return the text of a scanned document. Not implemented in the prototype: returns an empty string and the
    caller records the document as 'ocr_pending' so the gap is visible rather than silent."""
    return ""
