from __future__ import annotations

import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def read_json(path: Path):
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def load_inputs(data_dir: Path | None = None) -> dict:
    folder = data_dir or DATA_DIR
    venues = read_csv(folder / "venues.csv")
    areas = read_csv(folder / "areas.csv")
    offer = read_json(folder / "offer.json")
    cache_path = folder / "llm_cache.json"
    cache = read_json(cache_path) if cache_path.exists() else {}
    _require_columns(venues, ["venue_id", "name", "type_raw", "area", "cafe_model", "age_range", "price_note", "weekly_visitors_est", "contact", "source_note"], "venues.csv")
    _require_columns(areas, ["area", "district", "household_income_band_myr_per_month", "young_family_density_1_to_10", "listed_family_venues", "data_note"], "areas.csv")
    return {"venues": venues, "areas": areas, "offer": offer, "llm_cache": cache}


def _require_columns(rows: list[dict[str, str]], columns: list[str], label: str) -> None:
    if not rows:
        raise ValueError(f"{label} is empty")
    missing = [column for column in columns if column not in rows[0]]
    if missing:
        raise ValueError(f"{label} is missing columns: {', '.join(missing)}")
