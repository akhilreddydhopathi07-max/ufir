"""Legal section suggestion — rules over stored facts, BM25 to attach the exact statute passage.

HARD RULE: a suggestion can only cite a section that exists in data/statutes/index.json (base section indexed for that act
and every sub-clause written in the citation present in the verified text). `suggest()` enforces this on every candidate,
whatever the offence map says, and reports refusals in the result so tests and the evaluation can count them (must be 0).
"""
from __future__ import annotations

import sqlite3
from dataclasses import asdict

from .facts import CaseFacts, Trigger, build_case_facts
from .index import StatuteIndex, load_map
from .retrieval import BM25

TIER_BASE = {"core": 1.0, "conditional": 0.4, "procedural": 0.8}
CHARGING_ROLES = {"prohibition", "penalty", "confiscation", "general"}


class LegalEngine:
    def __init__(self, index: StatuteIndex | None = None, offence_map: dict | None = None):
        self.index = index or StatuteIndex()
        self.map = offence_map or load_map()
        self.bm25 = BM25(self.index.all_passages())
        bands = self.map["quantity_bands"]["ganja"]
        q = self.index.quantity_bands(bands["index_id"])
        # the thresholds come from the verified notification entry, not from the map
        self.ganja_small_g = q["small_grams"] if q else bands["small_quantity_grams"]
        self.ganja_commercial_g = q["commercial_grams"] if q else bands["commercial_quantity_grams"]
        self.ganja_quantity_index_id = bands["index_id"]

    # ---------------------------------------------------------------- quantity bands (NDPS s.2(viia)/(xxiiia) reading)
    def ganja_band(self, grams: float) -> str:
        if grams < self.ganja_small_g:
            return "small"
        if grams > self.ganja_commercial_g:
            return "commercial"
        return "intermediate"

    # ---------------------------------------------------------------- rule layer
    def _match(self, entry: dict, cf: CaseFacts) -> tuple[bool, list[Trigger]]:
        w = entry.get("when", {})
        trig: list[Trigger] = []
        if "substance" in w:
            hit = [s for s in cf.seizures if s["cls"] in w["substance"]]
            if not hit:
                return False, []
            trig += [s["trigger"] for s in hit]
        if "substance_also" in w and not all(c in cf.substances for c in w["substance_also"]):
            return False, []
        if "substance_also" in w:
            trig += [s["trigger"] for s in cf.seizures if s["cls"] in w["substance_also"]]
        if "substance_not" in w and any(c in cf.substances for c in w["substance_not"]):
            return False, []
        if "activity" in w:
            acts = [a for a in w["activity"] if a in cf.activities]
            if not acts:
                return False, []
            for a in acts:
                trig += cf.activities[a]
        if "activity_not" in w and any(a in cf.activities for a in w["activity_not"]):
            return False, []
        if w.get("vehicle") is True:
            if not cf.vehicles:
                return False, []
            trig.append(cf.vehicles[0])
        if "era" in w:
            if cf.era != w["era"]:
                return False, []
            if cf.offence_date_trigger:
                trig.append(cf.offence_date_trigger)
        if "quantity_band" in w:
            g = cf.ganja_grams()
            if g is None or self.ganja_band(g) not in w["quantity_band"]:
                return False, []
            trig.append(cf.ganja_trigger())
        if "n_accused_min" in w:
            if cf.n_accused < w["n_accused_min"]:
                return False, []
            trig += [a["trigger"] for a in cf.accused]
        if w.get("prior_cases") is True:
            if not cf.prior_cases:
                return False, []
            trig += [p["trigger"] for p in cf.prior_case_triggers]
        # de-duplicate triggers, keep order
        seen, out = set(), []
        for t in trig:
            if t.fact_id not in seen:
                seen.add(t.fact_id); out.append(t)
        return True, out

    # ---------------------------------------------------------------- cards
    def _passage(self, entry: dict, cf: CaseFacts) -> dict | None:
        hint = entry.get("passage_hint", "")
        if cf.vehicles and entry.get("passage_hint_vehicle"):
            hint = entry["passage_hint_vehicle"]
        return self.bm25.best_passage(hint, entry["index_id"])

    def suggest(self, cf: CaseFacts) -> dict:
        cards, refused = [], []
        for entry in self.map["entries"]:
            ok, triggers = self._match(entry, cf)
            if not ok:
                continue
            verified, why = self.index.verify(entry["act"], entry["section"])
            if not verified:                      # HARD RULE — never emit an unverified section
                refused.append({"map_entry": entry["id"], "act": entry["act"], "section": entry["section"], "reason": why})
                continue
            ie = self.index.get(entry["index_id"])
            if ie is None or ie["act"] != entry["act"]:
                refused.append({"map_entry": entry["id"], "act": entry["act"], "section": entry["section"], "reason": "index_id does not resolve to this act"})
                continue
            tconf = min([t.confidence for t in triggers] or [1.0])
            conf = TIER_BASE[entry["tier"]] * tconf
            if any(t.status != "auto_accepted" for t in triggers):
                conf *= 0.85
            passage = self._passage(entry, cf)
            card = {
                "map_entry": entry["id"], "tier": entry["tier"], "role": entry["role"],
                "act": entry["act"], "section": entry["section"], "citation": f"{entry['act']} s.{entry['section']}",
                "index_id": entry["index_id"], "title": ie["title"],
                "reason_en": entry["reason_en"], "reason_te": entry["reason_te"], "requires": entry.get("requires"),
                "triggering_facts": [asdict(t) for t in triggers],
                "statute_passage": passage["passage"] if passage else ie["text"][:600],
                "passage_no": passage["passage_no"] if passage else None, "retrieval_score": passage["score"] if passage else None,
                "source_url": ie["source"]["url"], "source_type": ie["source"]["type"], "fetched": ie["fetched"], "sha256_text": ie["sha256_text"],
                "confidence": round(conf, 3),
            }
            if entry.get("quantity_index_id"):
                qe = self.index.get(entry["quantity_index_id"])
                g = cf.ganja_grams()
                card["quantity_band"] = {"grams": g, "band": self.ganja_band(g), "small_quantity_grams": self.ganja_small_g,
                                         "commercial_quantity_grams": self.ganja_commercial_g, "notification_index_id": qe["id"], "notification_url": qe["source"]["url"]}
            cards.append(card)
        # retrieval cross-check: global BM25 over the case description; which suggested sections also surface by retrieval
        query = " ".join(self.map["substance_classes"][c]["label_en"] for c in sorted(cf.substances)) + " " + " ".join(sorted(cf.activities)) + \
                (" vehicle conveyance" if cf.vehicles else "")
        hits = self.bm25.search(query, k=12)
        retrieved = []
        for h in hits:
            if h["index_id"] not in retrieved:
                retrieved.append(h["index_id"])
        for c in cards:
            c["retrieval_rank"] = (retrieved.index(c["index_id"]) + 1) if c["index_id"] in retrieved else None
        order = {"core": 0, "conditional": 1, "procedural": 2}
        cards.sort(key=lambda c: (order[c["tier"]], -c["confidence"], c["act"], c["section"]))
        notes = []
        if cf.era == "old":
            notes.append(self.map["old_era_procedural_note"])
        return {"case_id": cf.case_id, "era": cf.era, "offence_date": cf.offence_date, "substances": sorted(cf.substances),
                "activities": sorted(cf.activities), "vehicle": cf.has_vehicle(), "n_accused": cf.n_accused, "prior_cases": cf.prior_cases,
                "suggestions": cards, "refused_unverified": refused, "retrieval_top": retrieved[:8], "notes": notes}


def suggest_for_case(con: sqlite3.Connection, case_id: str, engine: LegalEngine | None = None, facts: list[dict] | None = None) -> tuple[CaseFacts, dict]:
    engine = engine or LegalEngine()
    cf = build_case_facts(con, case_id, engine.map, facts)
    return cf, engine.suggest(cf)


def charging(cards: list[dict], tiers=("core",)) -> set[tuple[str, str]]:
    return {(c["act"], c["section"]) for c in cards if c["tier"] in tiers and c["role"] in CHARGING_ROLES}
