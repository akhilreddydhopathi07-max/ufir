"""Language detection and transliteration tests on real document snippets (dev set)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.ingest.language import detect_language  # noqa: E402
from src.ingest.translit import phonetic_key, skeleton_key, telugu_to_latin  # noqa: E402


def test_detect_english():
    t = "I, Nalluri Suresh, Sub-Inspector of Excise, Guntur East, submit that on April 26, 2021 at about 1415 hours, on receipt of credible information, I proceeded with my staff to Sangadigunta and conducted a raid."
    assert detect_language(t) == "english"


def test_detect_mixed():
    t = "On January 15, 2021 at sumaru 1115 hrs credible samacharam andindi regarding illegal activity at Palagummi. Nenu with staff went there and dadi chesaamu. Sadaru vyakti was found vaddha 40000 grams ganjayi."
    assert detect_language(t) == "mixed"


def test_detect_telugu():
    t = "తేదీ 7-8-22 న సుమారు 2345 గంటలకు విశ్వసనీయ సమాచారం అందిన మేరకు, నేను సిబ్బంది తో కలిసి Bhatlapalem వద్దకు వెళ్లి దాడి చేశాము."
    assert detect_language(t) == "telugu"


def test_transliteration_and_keys():
    assert telugu_to_latin("వెంకటేష్ కొత్త").startswith("venkatesh")
    assert phonetic_key("Venkatesh") == phonetic_key("Venkatesu") == phonetic_key("వెంకటేష్")
    assert phonetic_key("Lakshmaiah") == phonetic_key("Laxmaiah") == phonetic_key("లక్ష్మయ్య")
    assert phonetic_key("Kondaiah") == phonetic_key("Kondayya") == phonetic_key("Konda")
    assert skeleton_key("Hanumantha Rao") .split()[0] == skeleton_key("Hanmanth").split()[0]
    assert "@" not in phonetic_key("Kotha Ramu @ Pandu")
