"""Rule-based script / language-mode detection for Excise documents: english | mixed | telugu."""
from __future__ import annotations

import re

TELUGU_RANGE = re.compile(r"[ఀ-౿]")
LATIN_LETTERS = re.compile(r"[A-Za-z]")

# Transliterated-Telugu cue words that appear in "mixed" station writing. Deliberately a short,
# generic list (function words and Excise vocabulary), not names or places.
TRANSLIT_CUES = [
    "nindithudu", "nindithulu", "naatu", "natu sara", "saara", "sara ", "samacharam", "andindi", "vaddha",
    "swadheenam", "chesukunnamu", "chesaamu", "chesanu", "madhyavarthulu", "vicharinchanu", "vahanam",
    "grama", "sadaru", "ee roju", "saakshi", "cheppadu", "oppukunnadu", "dadi", "nenu", "sumaru",
    "paaripoyaru", "paaripoyadu", "teesukocchamu", "saruku", "madyam", "ganjayi", "bellam", "vyakti",
    "akkadikakkade", "dhwamsam", "lekunda", "ammakam", "vaasi", "kattani",
]


def telugu_ratio(text: str) -> float:
    te = len(TELUGU_RANGE.findall(text))
    la = len(LATIN_LETTERS.findall(text))
    return te / (te + la) if (te + la) else 0.0


def translit_cue_count(text: str) -> int:
    low = " " + text.lower() + " "
    return sum(low.count(c) for c in TRANSLIT_CUES)


def detect_language(text: str) -> str:
    """Return 'telugu' when Telugu script dominates, 'mixed' when transliterated Telugu cues are present,
    else 'english'. Thresholds were set on the 2021–2023 dev set only."""
    r = telugu_ratio(text)
    if r >= 0.30:
        return "telugu"
    cues = translit_cue_count(text)
    if cues >= 3:
        return "mixed"
    return "english"
