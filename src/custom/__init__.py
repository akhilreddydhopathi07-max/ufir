"""Jury round: station-level custom Department forms (src/custom/forms.py) and the report builder (src/custom/report.py).

Both sit on the existing service layer: every read is scoped by the caller's role and jurisdiction exactly as the other
endpoints are, and every generated document or saved template writes ONE entry to the existing hash-chained audit log
(counts and names only, never case content)."""
