"""Name normalisation and a phonetic key tuned for Telugu names (Latin or Telugu script).

    normalise_name("Kotha Ramu @ Pandu")  -> NameParts(tokens=['kotha','ramu'], initials=[], alias='pandu', ...)
    phonetic_key("Venkatesh") == phonetic_key("Venkatesu") == phonetic_key("Venkatesam") == phonetic_key("వెంకటేష్")

Honesty: no gazetteer. Only generic honorifics / suffixes are listed.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from ..ingest.translit import has_telugu, telugu_to_latin

HONORIFICS = {"sri", "shri", "smt", "kumari", "mr", "mrs", "ms", "dr", "late", "sh", "श्री"}
# name-suffix tokens that are written attached or detached ("Subba Rao" / "Subbarao", "Ravi Kumar" / "Ravi"): they are
# compared as part of the preceding token and ignored on their own
SUFFIX_TOKENS = ("rao", "rayudu", "babu", "kumar", "amma", "naidu", "reddy", "chowdary", "choudary", "varma", "sarma", "sharma", "swamy", "bhai")
GENDER_FEMALE_RELATIONS = {"w/o", "d/o", "husband"}
GENDER_MALE_RELATIONS = {"s/o", "father"}


@dataclass
class NameParts:
    raw: str
    latin: str                       # transliterated, lower-cased, punctuation-free
    tokens: list[str]                # full tokens (honorifics removed, suffix tokens merged into the preceding token)
    initials: list[str]              # single-letter initials ('k' from 'K.')
    alias: str | None = None
    keys: list[str] = field(default_factory=list)       # phonetic key per full token
    joined_key: str = ""                                 # phonetic key of all tokens concatenated (order-free sort)
    script: str = "latin"


_PHON = [
    (r"[^a-z]", ""),
    (r"^sree|^shree|^sri", "sri"),
    (r"x", "ks"), (r"ph", "f"), (r"bh", "b"), (r"th", "t"), (r"dh", "d"), (r"kh", "k"), (r"gh", "g"), (r"chh", "ch"),
    (r"sh", "s"), (r"zh", "z"), (r"w", "v"), (r"ck", "k"), (r"q", "k"), (r"z", "j"),
    (r"(.)\1", r"\1"),                                             # double letters
    (r"(ee|ii|ea)", "i"), (r"(oo|uu)", "u"), (r"aa", "a"), (r"ai", "e"), (r"au|ou", "o"), (r"ei", "e"), (r"y", "i"),
    (r"(.)\1", r"\1"),
]
# endings stripped only while at least 3 letters remain (longest first)
_ENDINGS = ["esvarlu", "esvara", "esvar", "ammaa", "amma", "aiah", "ayah", "aya", "iah", "ulu", "udu", "arlu", "am", "an", "a", "u", "i", "e", "o"]


def _strip_endings(t: str) -> str:
    changed = True
    while changed and len(t) > 3:
        changed = False
        for e in _ENDINGS:
            if t.endswith(e) and len(t) - len(e) >= 3:
                t = t[: -len(e)]
                changed = True
                break
    return t


def phonetic_key(token: str) -> str:
    """Phonetic key for ONE name token (Latin or Telugu script)."""
    t = telugu_to_latin(token).lower()
    t = re.sub(r"[^a-z]", "", t)
    for suf in SUFFIX_TOKENS:
        if t.endswith(suf) and len(t) > len(suf) + 2:
            t = t[: -len(suf)]                                        # subbarao -> subba ; ravikumar -> ravi
            break
    for pat, rep in _PHON[:7]:            # consonant normalisation + double letters
        t = re.sub(pat, rep, t)
    t = _strip_endings(t)                 # endings before vowel merging (so 'aiah' is still visible)
    for pat, rep in _PHON[7:]:
        t = re.sub(pat, rep, t)
    t = _strip_endings(t)
    t = re.sub(r"(.)\1", r"\1", t)
    return t


def normalise_name(name: str) -> NameParts:
    raw = name
    script = "telugu" if has_telugu(name) else "latin"
    # Telugu initials ("చ. భాస్కర్"): a one-syllable Telugu token with a dot becomes a Latin initial
    pre_initials = []
    raw_toks = []
    for t in name.split():
        if has_telugu(t) and t.endswith(".") and len(t.rstrip(".")) <= 2:
            lat = re.sub(r"[^a-z]", "", telugu_to_latin(t.rstrip(".")).lower())
            if lat:
                pre_initials.append(lat[0])
            continue
        raw_toks.append(t)
    s = telugu_to_latin(" ".join(raw_toks))
    s = s.lower()
    alias = None
    m = re.search(r"\s*(?:@|\balias\b|అలియాస్)\s*(.+)$", s)
    if m:
        alias = re.sub(r"[^a-z\s]", "", m.group(1)).strip() or None
        s = s[: m.start()]
    s = re.sub(r"\b([swd])\s?/\s?o\b.*$", "", s)                    # drop a trailing relation clause if present
    s = re.sub(r"[,;:()\-]", " ", s)
    toks_raw = [t for t in s.split() if t]
    tokens, initials = [], list(pre_initials)
    for t in toks_raw:
        t2 = t.strip(".")
        if not t2 or t2 in HONORIFICS:
            continue
        if len(t2) == 1 and re.fullmatch(r"[a-z]", t2):
            initials.append(t2)
            continue
        t2 = re.sub(r"[^a-z]", "", t2)
        if not t2:
            continue
        if t2 in SUFFIX_TOKENS and tokens:
            tokens[-1] = tokens[-1] + t2                               # "subba rao" -> "subbarao"
            continue
        if t2 in SUFFIX_TOKENS:
            continue
        tokens.append(t2)
    keys = [phonetic_key(t) for t in tokens]
    keys = [k for k in keys if k]
    joined = phonetic_key("".join(tokens))          # order-sensitive concatenation key ("peddi raju" == "peddiraju")
    return NameParts(raw=raw, latin=" ".join(tokens), tokens=tokens, initials=initials, alias=alias, keys=keys,
                     joined_key=joined, script=script)


def gender_from_relation(relation_type: str | None) -> str | None:
    if relation_type in GENDER_FEMALE_RELATIONS:
        return "F"
    if relation_type in GENDER_MALE_RELATIONS:
        return "M"
    return None
