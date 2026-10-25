"""P7 — verified statute index and retrieval-based legal section suggestion (C3).

* build_index.py  — fetches official text from India Code (indiacode.gov.in REST API / official PDFs) and the
                    Central Bureau of Narcotics copy of the NDPS quantity notification; writes data/statutes/index.json
                    and data/statutes/SOURCES.md. Nothing in the index is typed from memory.
* index.py        — loads the index; the ONLY place the suggestion engine can take a section from.
* retrieval.py    — small BM25 over indexed passages (no external dependency).
* rules.py        — fact → candidate-section rules read from data/statutes/offence_section_map.json.
* suggest.py      — suggestion cards (act+section, reason, triggering facts with evidence spans, passage, URL,
                    confidence, Telugu reason).
* consistency.py  — cited-vs-supported comparison, phrased for officer/prosecutor review.
* evaluate.py     — precision/recall vs the offence map, unverified-emission rate, consistency summary.
"""
