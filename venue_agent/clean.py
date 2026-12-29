from __future__ import annotations

import re
import unicodedata


def clean_venues(rows: list[dict[str, str]]) -> list[dict]:
    return [clean_venue(row) for row in rows]


def clean_venue(row: dict[str, str]) -> dict:
    cleaned = {key: _strip(value) for key, value in row.items()}
    age_min, age_max = parse_age_range(cleaned.get("age_range", ""))
    channels = detect_channels(cleaned.get("contact", ""))
    cleaned.update(
        {
            "name_clean": cleaned.get("name", ""),
            "name_norm": normalize_name(cleaned.get("name", "")),
            "type_clean": cleaned.get("type_raw", "").lower(),
            "area_clean": cleaned.get("area", ""),
            "age_min": age_min,
            "age_max": age_max,
            "contact_channels": channels,
            "instagram_only": channels == ["instagram"],
        }
    )
    return cleaned


def clean_areas(rows: list[dict[str, str]]) -> list[dict]:
    cleaned_rows = []
    for row in rows:
        item = {key: _strip(value) for key, value in row.items()}
        item["young_family_density_1_to_10"] = _to_float(item.get("young_family_density_1_to_10"))
        item["listed_family_venues"] = _to_float(item.get("listed_family_venues"))
        cleaned_rows.append(item)
    return cleaned_rows


def normalize_name(name: str) -> str:
    text = unicodedata.normalize("NFKD", name or "")
    text = "".join(char for char in text if not unicodedata.combining(char))
    text = text.lower()
    text = re.sub(r"\([^)]*\)", " ", text)
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def parse_age_range(value: str) -> tuple[int | None, int | None]:
    match = re.search(r"(\d+)\s*-\s*(\d+)", value or "")
    if not match:
        return None, None
    return int(match.group(1)), int(match.group(2))


def detect_channels(contact: str) -> list[str]:
    text = contact or ""
    lowered = text.lower()
    channels: list[str] = []
    if re.search(r"[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}", lowered):
        channels.append("email")
    if "whatsapp" in lowered:
        channels.append("whatsapp")
    if "instagram" in lowered or lowered.startswith("@"):
        channels.append("instagram")
    already_whatsapp = "whatsapp" in channels
    if re.search(r"\+60|\b0\d", text) and not already_whatsapp:
        channels.append("phone")
    if "http" in lowered or ".example/" in lowered:
        channels.append("web")
    return channels


def missing_minimum_fields(venue: dict) -> list[str]:
    missing = []
    for field in ("name", "type_raw", "area", "contact"):
        if not venue.get(field):
            missing.append(field)
    return missing


def information_score(venue: dict) -> int:
    score = 0
    for field in ("price_note", "weekly_visitors_est", "contact", "age_range", "cafe_model"):
        if venue.get(field):
            score += 1
    return score


def _strip(value: str | None) -> str:
    return (value or "").strip()


def _to_float(value: str | None) -> float:
    return float(value) if value not in (None, "") else 0.0
