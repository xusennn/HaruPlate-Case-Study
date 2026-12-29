from __future__ import annotations

from venue_agent.decide import CORE_TYPES


PLAY_TYPES = {
    "play cafe",
    "family cafe",
    "indoor playground",
    "trampoline / playground",
    "indoor climbing and play",
}


def rank_venues(decisions: list[dict], area_scores: dict) -> list[dict]:
    fit_rows = [item for item in decisions if item["decision"] == "fit"]
    area_values = []
    for item in fit_rows:
        area_name = item["venue"].get("area_clean")
        area = area_scores["by_name"].get(area_name)
        if area:
            area_values.append(area["score"])
    max_area = max(area_values) if area_values else 1.0

    ranked = []
    for item in decisions:
        venue = item["venue"]
        area_name = venue.get("area_clean")
        area = area_scores["by_name"].get(area_name)
        area_score = area["score"] if area else None
        priority = None
        venue_match = None
        completeness = _completeness(venue)
        if item["decision"] == "fit" and area_score is not None:
            area_score_n = area_score / max_area if max_area else 0.0
            venue_match = round(_venue_match(venue), 4)
            priority = round(0.50 * area_score_n + 0.30 * venue_match + 0.20 * completeness, 4)
        ranked.append(
            {
                **item,
                "area_score": area_score,
                "venue_match": venue_match,
                "data_completeness": completeness,
                "priority": priority,
            }
        )

    fit_ranked = sorted(
        [item for item in ranked if item["decision"] == "fit" and item["priority"] is not None],
        key=lambda item: item["priority"],
        reverse=True,
    )
    for index, item in enumerate(fit_ranked, start=1):
        item["priority_rank"] = index
    top_ids = {item["venue"]["venue_id"] for item in fit_ranked[:8]}
    for item in ranked:
        item.setdefault("priority_rank", "")
        item["in_top8"] = item["venue"]["venue_id"] in top_ids
    return ranked


def _venue_match(venue: dict) -> float:
    type_clean = venue.get("type_clean") or ""
    score = 0.0
    if type_clean in PLAY_TYPES:
        score += 0.5
    elif type_clean in CORE_TYPES:
        score += 0.4
    age_min = venue.get("age_min")
    age_max = venue.get("age_max")
    if age_min is not None and age_max is not None:
        if age_min <= 4 and age_max >= 10:
            score += 0.3
        elif age_min <= 10 and age_max >= 4:
            score += 0.15
    if (venue.get("cafe_model") or "").lower() == "in-house":
        score += 0.2
    return min(score, 1.0)


def _completeness(venue: dict) -> float:
    fields = ("price_note", "weekly_visitors_est", "contact", "age_range")
    filled = sum(1 for field in fields if venue.get(field))
    return round(filled / len(fields), 4)
