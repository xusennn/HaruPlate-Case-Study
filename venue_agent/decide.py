from __future__ import annotations

from venue_agent.clean import information_score, missing_minimum_fields


CORE_TYPES = {
    "play cafe",
    "family cafe",
    "indoor playground",
    "trampoline / playground",
    "indoor climbing and play",
    "enrichment centre",
    "enrichment centre (art and cooking)",
    "enrichment centre (cooking)",
}

BORDERLINE_TYPES = {
    "tuition / enrichment",
    "sports / gym",
    "childcare",
    "playgroup",
    "birthday party and play venue",
    "nature play school",
    "outdoor playground",
}

PLAY_LIKE_TYPES = {
    "play cafe",
    "family cafe",
    "indoor playground",
    "trampoline / playground",
    "indoor climbing and play",
    "mall playground",
    "outdoor playground",
}


def decide_all(venues: list[dict], extracts: list[dict], area_names: set[str]) -> list[dict]:
    extract_by_id = {item["venue_id"]: item for item in extracts}
    duplicate_ids = find_duplicate_copies(venues)
    decided = []
    for venue in venues:
        extract = extract_by_id[venue["venue_id"]]
        decided.append(decide_one(venue, extract, area_names, duplicate_ids))
    return decided


def find_duplicate_copies(venues: list[dict]) -> set[str]:
    groups: dict[tuple[str, str], list[dict]] = {}
    for venue in venues:
        key = (venue.get("name_norm") or "", venue.get("area_clean") or "")
        if not key[0]:
            continue
        groups.setdefault(key, []).append(venue)

    copies: set[str] = set()
    for group in groups.values():
        if len(group) < 2:
            continue
        keeper = sorted(
            group,
            key=lambda item: (-information_score(item), item.get("venue_id", "")),
        )[0]
        for venue in group:
            if venue["venue_id"] != keeper["venue_id"]:
                copies.add(venue["venue_id"])
    return copies


def decide_one(venue: dict, extract: dict, area_names: set[str], duplicate_ids: set[str]) -> dict:
    facts = extract["facts"]
    flags = collect_flags(venue, facts, area_names, duplicate_ids, extract)
    missing = missing_minimum_fields(venue)
    used_note = False

    if missing:
        return _result(venue, extract, "not_fit", f"Missing minimum fields: {', '.join(missing)}.", "", flags, "low", False)

    if venue["venue_id"] in duplicate_ids:
        used_note = _note_says_duplicate(venue)
        return _result(
            venue,
            extract,
            "not_fit",
            "Duplicate copy of another listing.",
            "",
            flags,
            _confidence(extract, used_note, missing),
            used_note,
        )

    if _permanently_closed(venue, facts):
        used_note = "permanently closed" in (venue.get("source_note") or "").lower()
        return _result(venue, extract, "not_fit", "Permanently closed.", "", flags, _confidence(extract, used_note, missing), used_note)

    if _clearly_outside_target(venue):
        type_clean = venue.get("type_clean") or ""
        used_note = type_clean not in {"tuition", "baby spa"}
        return _result(venue, extract, "not_fit", "Clearly outside the target venue types.", "", flags, _confidence(extract, used_note, missing), used_note)

    human_reason = _needs_human_reason(venue, facts, area_names)
    if human_reason:
        used_note = _human_decision_used_note(venue, facts)
        return _result(venue, extract, "needs_human", human_reason, "", flags, _confidence(extract, used_note, missing), used_note)

    offer = choose_offer(venue, facts)
    type_clean = venue.get("type_clean") or ""
    area_ok = venue.get("area_clean") in area_names
    if type_clean in CORE_TYPES and area_ok and offer:
        reason = f"Core target venue; offer angle is {offer}."
        if "cafe_unknown" in flags:
            reason = "Core target venue; cafe operator is unknown so snacks are blocked, workshop is still possible."
        used_note = False
        return _result(venue, extract, "fit", reason, offer, flags, _confidence(extract, used_note, missing), used_note)

    if type_clean in CORE_TYPES and not offer:
        return _result(venue, extract, "needs_human", "Core target venue, but no offer can be made from the current record.", "", flags, "high", False)

    return _result(venue, extract, "needs_human", "Could not classify this venue with the current rules.", "", flags, "low", True)


def choose_offer(venue: dict, facts: dict) -> str:
    snacks = _can_offer_snacks(venue, facts)
    workshop = _can_offer_workshop(venue)
    if snacks and workshop:
        return "both"
    if workshop:
        return "workshop only"
    if snacks:
        return "snacks only"
    return ""


def collect_flags(venue: dict, facts: dict, area_names: set[str], duplicate_ids: set[str], extract: dict) -> list[str]:
    flags: list[str] = []
    if venue["venue_id"] in duplicate_ids:
        flags.append("duplicate")
    if _permanently_closed(venue, facts) or _temporarily_closed(venue, facts):
        flags.append("closed")
    type_clean = venue.get("type_clean") or ""
    note = (venue.get("source_note") or "").lower()
    if "franchise" in type_clean or "franchise outlet" in note or type_clean == "franchisor head office":
        flags.append("franchise")
    cafe_model = (venue.get("cafe_model") or "").lower()
    if "mall" in type_clean or "mall" in cafe_model or "mall management" in note or facts.get("decision_maker") == "mall":
        flags.append("mall_controlled")
    if "exclusive" in note or facts.get("exclusive_fnb"):
        flags.append("exclusive_supplier")
    if venue.get("area_clean") and venue.get("area_clean") not in area_names:
        flags.append("area_unmatched")
    if (venue.get("cafe_model") or "").lower() == "unknown":
        flags.append("cafe_unknown")
    if venue.get("instagram_only"):
        flags.append("instagram_only")
    if extract.get("llm_status") == "llm_fallback":
        flags.append("llm_fallback")
    return flags


def _needs_human_reason(venue: dict, facts: dict, area_names: set[str]) -> str:
    type_clean = venue.get("type_clean") or ""
    note = venue.get("source_note") or ""
    lowered = note.lower()
    cafe_model = (venue.get("cafe_model") or "").lower()

    if _temporarily_closed(venue, facts):
        return "Temporarily closed."
    if "franchise" in type_clean or "franchise outlet" in lowered:
        return "Franchise outlet; decisions sit with head office."
    if type_clean == "franchisor head office":
        return "Franchisor head office, not a single venue operator."
    if "mall" in type_clean or "mall" in cafe_model or "mall management" in lowered or facts.get("decision_maker") == "mall":
        return "Mall-controlled venue; mall management decides."
    if "exclusive" in lowered or facts.get("exclusive_fnb"):
        return "Exclusive F&B contract; snacks are blocked and a founder should decide."
    if venue.get("area_clean") not in area_names:
        return "Area is not in the neighbourhood table."
    if type_clean in BORDERLINE_TYPES:
        return f"Borderline venue type: {venue.get('type_raw')}."
    if "runs its own food workshops" in lowered:
        return "Venue already runs its own food workshops."
    return ""


def _clearly_outside_target(venue: dict) -> bool:
    type_clean = venue.get("type_clean") or ""
    note = (venue.get("source_note") or "").lower()
    if type_clean == "tuition" or "exam tuition only" in note:
        return True
    age_max = venue.get("age_max")
    cafe_model = (venue.get("cafe_model") or "").lower()
    no_cafe = cafe_model in {"", "none", "n/a"} or cafe_model.startswith("none")
    if type_clean == "baby spa":
        return True
    if age_max is not None and age_max < 4 and no_cafe:
        return True
    return False


def _permanently_closed(venue: dict, facts: dict) -> bool:
    note = (venue.get("source_note") or "").lower()
    return "permanently closed" in note or facts.get("closed_status") == "permanent"


def _temporarily_closed(venue: dict, facts: dict) -> bool:
    note = (venue.get("source_note") or "").lower()
    return "temporarily closed" in note or facts.get("closed_status") == "temporary"


def _can_offer_snacks(venue: dict, facts: dict) -> bool:
    cafe_model = (venue.get("cafe_model") or "").lower()
    note = (venue.get("source_note") or "").lower()
    if cafe_model != "in-house":
        return False
    if "exclusive" in note or facts.get("exclusive_fnb"):
        return False
    return True


def _can_offer_workshop(venue: dict) -> bool:
    age_min = venue.get("age_min")
    age_max = venue.get("age_max")
    if age_min is None or age_max is None:
        return False
    if not (age_min <= 10 and age_max >= 4):
        return False
    type_clean = venue.get("type_clean") or ""
    cafe_model = (venue.get("cafe_model") or "").lower()
    if type_clean in CORE_TYPES or type_clean in PLAY_LIKE_TYPES:
        return True
    if "teaching kitchen" in cafe_model:
        return True
    return False


def _note_says_duplicate(venue: dict) -> bool:
    note = (venue.get("source_note") or "").lower()
    return "second directory" in note or "same venue" in note


def _human_decision_used_note(venue: dict, facts: dict) -> bool:
    type_clean = venue.get("type_clean") or ""
    note = (venue.get("source_note") or "").lower()
    cafe_model = (venue.get("cafe_model") or "").lower()
    if type_clean in BORDERLINE_TYPES:
        return False
    if type_clean == "franchisor head office" or "franchise" in type_clean or "mall" in type_clean:
        return False
    if "mall" in cafe_model:
        return False
    if "temporarily closed" in note or "exclusive" in note or "runs its own food workshops" in note:
        return True
    if "franchise outlet" in note or "mall management" in note:
        return True
    if facts.get("closed_status") == "temporary" or facts.get("exclusive_fnb") or facts.get("decision_maker") in {"mall", "franchise_hq"}:
        return True
    return False


def _confidence(extract: dict, used_note: bool, missing: list[str]) -> str:
    if extract.get("llm_status") == "llm_fallback" or missing:
        return "low"
    if used_note:
        return "medium"
    return "high"


def _result(venue: dict, extract: dict, decision: str, reason: str, offer: str, flags: list[str], confidence: str, used_note: bool) -> dict:
    return {
        "venue": venue,
        "extract": extract,
        "decision": decision,
        "reason": reason,
        "offer_angle": offer if decision == "fit" else "",
        "flags": flags,
        "confidence": confidence,
        "used_note": used_note,
    }
