"""Audit trail (P9a): append-only, hash-chained log of every AI output and every officer action. See log.py."""
from .log import append, append_many, head, rows, verify_chain  # noqa: F401
