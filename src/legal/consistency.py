"""Consistency check: sections cited in the case documents vs sections the stored facts support.

Flags (all phrased for officer / prosecutor review — never as officer errors):
  cited_not_in_verified_index   the citation cannot be checked against official text (act/section/sub-clause not indexed)
  era_mismatch                  an IPC/CrPC section on a case dated on/after 1 July 2024, or a BNS/BNSS section before it
  cited_but_unsupported         a verified section is cited but no stored fact supports it
  cited_needs_supporting_fact   a cited section is on the 'conditional' list — the fact it needs is not on record yet
  supported_but_not_cited       a core charging section the stored facts support is not cited anywhere in the documents
"""
from __future__ import annotations

from dataclasses import asdict

from .facts import CaseFacts
from .index import StatuteIndex, split_section
from .suggest import CHARGING_ROLES

OLD_ACTS = {"IPC, 1860", "CrPC, 1973"}
NEW_ACTS = {"BNS, 2023", "BNSS, 2023", "BSA, 2023"}
REVIEW_PREFIX = "For officer/prosecutor review: "
REVIEW_PREFIX_TE = "అధికారి/ప్రాసిక్యూటర్ సమీక్ష కోసం: "


def _era_label(era: str) -> str:
    return "on/after 1 July 2024" if era == "new" else "before 1 July 2024"


def check_case(cf: CaseFacts, result: dict, index: StatuteIndex) -> dict:
    cards = result["suggestions"]
    by_cite: dict[tuple[str, str], dict] = {}
    for c in cards:
        by_cite.setdefault((c["act"], c["section"]), c)
    supported_bases = {(a, split_section(s)[0]) for a, s in by_cite}
    flags = []
    for cit in cf.cited:
        act, sec = cit["act"], cit["section"]
        ev = [asdict(t) for t in cit["triggers"]]
        ok, why = index.verify(act, sec)
        if not ok:
            if act in OLD_ACTS and cf.era == "new":
                flags.append(_flag("era_mismatch", act, sec, ev,
                                   f"{act} s.{sec} is cited, but the offence date is {_era_label(cf.era)}; the BNS/BNSS counterpart may be the intended citation.",
                                   f"{act} సె.{sec} ఉదహరించారు, కానీ నేర తేదీ 2024 జూలై 1 తర్వాత; బీఎన్ఎస్/బీఎన్ఎస్ఎస్ సమాన సెక్షన్ ఉద్దేశించి ఉండవచ్చు."))
                continue
            flags.append(_flag("cited_not_in_verified_index", act, sec, ev,
                               f"{act} s.{sec} is cited; it could not be checked against official text ({why}) — manual check against the statute is needed.",
                               f"{act} సె.{sec} ఉదహరించారు; అధికారిక పాఠంతో సరిపోల్చలేకపోయాం ({why}) — చట్టంతో మాన్యువల్ తనిఖీ అవసరం."))
            continue
        if (act in OLD_ACTS and cf.era == "new") or (act in NEW_ACTS and cf.era == "old"):
            flags.append(_flag("era_mismatch", act, sec, ev,
                               f"{act} s.{sec} is cited, but the offence date is {_era_label(cf.era)}; the counterpart in the other code may be the intended citation.",
                               f"{act} సె.{sec} ఉదహరించారు, కానీ నేర తేదీ {'2024 జూలై 1 తర్వాత' if cf.era == 'new' else '2024 జూలై 1కి ముందు'}; మరొక కోడ్‌లోని సమాన సెక్షన్ ఉద్దేశించి ఉండవచ్చు."))
            continue
        card = by_cite.get((act, sec))
        if card is None and (act, split_section(sec)[0]) in supported_bases and not split_section(sec)[1]:
            # bare base citation (e.g. '34') while a sub-clause of it is supported — treat as supported
            card = next(c for c in cards if (c["act"], split_section(c["section"])[0]) == (act, sec))
        if card is None:
            flags.append(_flag("cited_but_unsupported", act, sec, ev,
                               f"{act} s.{sec} is cited; the stored facts (substance, quantity, vehicle, activity, date) do not show the elements of this section — please confirm the basis or consider the suggested sections.",
                               f"{act} సె.{sec} ఉదహరించారు; నిల్వ చేసిన వాస్తవాలు (పదార్థం, పరిమాణం, వాహనం, చర్య, తేదీ) ఈ సెక్షన్ అంశాలను చూపడం లేదు — ఆధారాన్ని ధృవీకరించండి లేదా సూచించిన సెక్షన్లను పరిశీలించండి."))
        elif card["tier"] == "conditional":
            flags.append(_flag("cited_needs_supporting_fact", act, sec, ev,
                               f"{act} s.{sec} is cited; it needs: {card['requires']}.",
                               f"{act} సె.{sec} ఉదహరించారు; దీనికి అవసరం: {card['requires']}.", requires=card["requires"]))
    cited_keys = {(c["act"], c["section"]) for c in cf.cited}
    cited_bases = {(c["act"], split_section(c["section"])[0]) for c in cf.cited}
    for c in cards:
        # confiscation provisions are rarely cited in an FIR; they are shown as suggestions but not flagged as missing
        if c["tier"] != "core" or c["role"] not in CHARGING_ROLES or c["role"] == "confiscation":
            continue
        if (c["act"], c["section"]) in cited_keys or (c["act"], split_section(c["section"])[0]) in cited_bases and not split_section(c["section"])[1]:
            continue
        flags.append(_flag("supported_but_not_cited", c["act"], c["section"], c["triggering_facts"],
                           f"The stored facts support {c['act']} s.{c['section']} ({c['title']}) but it is not cited in the documents — consider adding it.",
                           f"నిల్వ చేసిన వాస్తవాలు {c['act']} సె.{c['section']} ({c['title']})ను సమర్థిస్తున్నాయి కానీ పత్రాల్లో ఉదహరించలేదు — చేర్చడాన్ని పరిశీలించండి.",
                           index_id=c["index_id"], source_url=c["source_url"]))
    counts = {}
    for f in flags:
        counts[f["type"]] = counts.get(f["type"], 0) + 1
    return {"case_id": cf.case_id, "era": cf.era, "n_cited": len(cf.cited), "flags": flags, "counts": counts}


def _flag(kind: str, act: str, section: str, evidence: list[dict], text_en: str, text_te: str, **extra) -> dict:
    return {"type": kind, "act": act, "section": section, "text_en": REVIEW_PREFIX + text_en, "text_te": REVIEW_PREFIX_TE + text_te,
            "evidence": evidence, **extra}
