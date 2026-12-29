from __future__ import annotations

INCOME_MAP = {
    "25,000+": 5.0,
    "20,000+": 4.0,
    "12,000-20,000": 3.0,
    "10,000-15,000": 2.0,
    "8,000-12,000": 1.5,
    "6,000-10,000": 1.0,
}

DEFAULT_WEIGHTS = {"income": 0.40, "density": 0.35, "venues": 0.25}
ALT_WEIGHTS = {"income": 0.25, "density": 0.50, "venues": 0.25}


def score_areas(areas: list[dict]) -> dict:
    unknown = [
        area["area"]
        for area in areas
        if area["household_income_band_myr_per_month"] not in INCOME_MAP
    ]
    if unknown:
        raise ValueError(f"Unknown income band for: {', '.join(unknown)}")
    max_income = max(INCOME_MAP[area["household_income_band_myr_per_month"]] for area in areas)
    max_density = max(area["young_family_density_1_to_10"] for area in areas)
    max_venues = max(area["listed_family_venues"] for area in areas)

    scored = []
    for area in areas:
        income = INCOME_MAP[area["household_income_band_myr_per_month"]]
        income_n = income / max_income
        density_n = area["young_family_density_1_to_10"] / max_density
        venues_n = area["listed_family_venues"] / max_venues
        quality = data_quality(area.get("data_note", ""))
        raw = (
            DEFAULT_WEIGHTS["income"] * income_n
            + DEFAULT_WEIGHTS["density"] * density_n
            + DEFAULT_WEIGHTS["venues"] * venues_n
        )
        alt_raw = (
            ALT_WEIGHTS["income"] * income_n
            + ALT_WEIGHTS["density"] * density_n
            + ALT_WEIGHTS["venues"] * venues_n
        )
        scored.append(
            {
                **area,
                "income_score": income,
                "income_n": round(income_n, 4),
                "density_n": round(density_n, 4),
                "venues_n": round(venues_n, 4),
                "data_quality": quality,
                "raw_score": round(raw, 4),
                "score": round(raw * quality, 4),
                "alt_score": round(alt_raw * quality, 4),
            }
        )

    ranked = sorted(scored, key=lambda item: item["score"], reverse=True)
    alt_ranked = sorted(scored, key=lambda item: item["alt_score"], reverse=True)
    for index, item in enumerate(ranked, start=1):
        item["rank"] = index
    alt_rank = {item["area"]: index for index, item in enumerate(alt_ranked, start=1)}
    for item in ranked:
        item["alt_rank"] = alt_rank[item["area"]]
        item["rank_change"] = item["alt_rank"] - item["rank"]

    top5 = [item["area"] for item in ranked[:5]]
    alt_top5 = [item["area"] for item in alt_ranked[:5]]
    return {
        "areas": ranked,
        "by_name": {item["area"]: item for item in ranked},
        "top5": top5,
        "alt_top5": alt_top5,
        "top5_changed": top5 != alt_top5,
    }


def data_quality(note: str) -> float:
    text = (note or "").lower()
    quality = 1.0
    if any(token in text for token in ("estimate", "mixed-income", "wide range")):
        quality = min(quality, 0.90)
    if any(token in text for token in ("student-heavy", "family density varies")):
        quality = min(quality, 0.85)
    if "2023" in text:
        quality = min(quality, 0.80)
    return quality
