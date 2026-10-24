"""Telugu-script → Latin transliteration and a phonetic key for Indian names (used for blocking in P6).

Transliteration uses the indic-transliteration library when installed (TELUGU → ITRANS, then simplified);
without it, Telugu text is returned unchanged so the pipeline still runs.
"""
from __future__ import annotations

import re
import unicodedata

try:
    from indic_transliteration import sanscript
    _HAS_INDIC = True
except Exception:   # pragma: no cover
    _HAS_INDIC = False

_TELUGU = re.compile(r"[ఀ-౿]")

# ITRANS artefacts → plain Latin as officers would type it
_ITRANS_FIX = [
    (r"\.n", "n"), (r"\.N", "n"), (r"~N", "n"), (r"~n", "n"), (r"M(?=[kgcjtdnsvKGCJTDNSV])", "n"), (r"M", "m"),
    (r"\.t", "t"), (r"\.T", "t"), (r"\.d", "d"), (r"\.D", "d"), (r"\.h", "h"), (r"\.a", "a"), (r"\.l", "l"),
    (r"RRi", "ri"), (r"R\^i", "ri"), (r"LLi", "li"), (r"shh", "sh"), (r"Sh", "sh"), (r"S", "s"),
    (r"chh", "ch"), (r"aa", "a"), (r"ii", "i"), (r"uu", "u"), (r"\^", ""), (r"\.", ""), (r"'", ""),
    (r"ravu\b", "rao"), (r"\bvè", "ve"), (r"è", "e"), (r"ò", "o"), (r"ā", "a"), (r"ī", "i"), (r"ū", "u"), (r"ṁ", "m"), (r"ṃ", "m"), (r"ñ", "n"),
]


def has_telugu(text: str) -> bool:
    return bool(_TELUGU.search(text))


def telugu_to_latin(text: str) -> str:
    """'వెంకటేష్ కొత్త' -> 'venkatesh kotta' (approximately; good enough for phonetic keys)."""
    if not has_telugu(text):
        return text
    if not _HAS_INDIC:
        return text
    out = sanscript.transliterate(text, sanscript.TELUGU, sanscript.ITRANS)
    out = unicodedata.normalize("NFKD", out)
    for pat, rep in _ITRANS_FIX:
        out = re.sub(pat, rep, out)
    # ITRANS writes a trailing virama-less consonant as e.g. 'Sh' -> handled; collapse case
    out = re.sub(r"[^A-Za-z .@]", "", out).lower()
    out = re.sub(r"ravu\b", "rao", out)                 # -రావు is written "Rao" in Latin
    return re.sub(r"\s+", " ", out).strip()


_PHONETIC_RULES = [
    # spelling variation common in Telugu names written in Latin (order matters)
    (r"[^a-z]", ""),
    (r"^sree|^shree|^sri", "sri"),
    (r"x", "ks"), (r"ph", "f"), (r"th", "t"), (r"dh", "d"), (r"bh", "b"), (r"gh", "g"), (r"kh", "k"), (r"chh", "ch"),
    (r"sh", "s"), (r"zh", "z"), (r"w", "v"), (r"ck", "k"),
    (r"(.)\1", r"\1"),                    # double consonants / vowels
    (r"(ayya|aiah|ayah|ayah|iah|ulu|udu|amma|arlu|swarlu|varlu)$", ""),   # honorific / case suffixes
    (r"(ee|ii)", "i"), (r"(oo|uu)", "u"), (r"aa", "a"), (r"ai", "e"), (r"au|ou", "o"), (r"ei", "e"), (r"y", "i"),
    (r"(.)\1", r"\1"),
    (r"[aeiou]+$", ""),                     # trailing vowel (Ramu / Rama / Ramudu -> ram)
]


def phonetic_key(name: str) -> str:
    """Language-agnostic key for blocking: 'Venkatesh' / 'Venkatesu' / 'Venkatesam' / 'వెంకటేష్' -> 'venkates'.
    Not a full match rule — only a blocking key; scoring happens in src/resolve."""
    s = telugu_to_latin(name).lower()
    s = re.sub(r"@.*$|\balias\b.*$", "", s)             # drop alias part
    s = re.sub(r"\b[a-z]\.\s*", "", s)                  # drop initials
    tokens = [t for t in re.split(r"\s+", s) if t]
    keys = []
    for t in tokens:
        k = t
        for pat, rep in _PHONETIC_RULES:
            k = re.sub(pat, rep, k)
        if k:
            keys.append(k)
    return " ".join(keys)


def skeleton_key(name: str) -> str:
    """Coarser than phonetic_key: keeps the first letter and the consonant skeleton of each token, so that
    'Hanumantha Rao' / 'Hanmanth' / 'హనుమంతరావు' share 'hnmnt'. Used for within-case grouping only."""
    toks = []
    for t in phonetic_key(name).split():
        if len(t) < 2:
            continue
        toks.append(t[0] + re.sub(r"[aeiou]", "", t[1:]))
    return " ".join(toks)
