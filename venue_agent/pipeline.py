from __future__ import annotations

import csv
import json
import os
from pathlib import Path

from venue_agent.clean import clean_areas, clean_venues
from venue_agent.cluster import score_areas
from venue_agent.decide import decide_all
from venue_agent.draft import write_drafts
from venue_agent.env import load_env
from venue_agent.extract import extract_all
from venue_agent.load import DATA_DIR, ROOT, load_inputs
from venue_agent.rank import rank_venues


OUTPUT_DIR = ROOT / "output"


def resolve_llm_mode(requested: str) -> str:
    if requested in {"cache", "openai"}:
        return requested
    if os.environ.get("OPENAI_API_KEY"):
        return "openai"
    return "cache"


def run(llm_mode: str = "auto", data_dir: Path | None = None, output_dir: Path | None = None) -> dict:
    load_env()
    mode = resolve_llm_mode(llm_mode)
    print(f"Starting venue_agent with llm mode: {mode}", flush=True)
    inputs = load_inputs(data_dir or DATA_DIR)
    venues = clean_venues(inputs["venues"])
    areas = clean_areas(inputs["areas"])
    extracts = extract_all(venues, inputs["llm_cache"], mode)
    area_names = {area["area"] for area in areas}
    decisions = decide_all(venues, extracts, area_names)
    clusters = score_areas(areas)
    ranked = rank_venues(decisions, clusters)
    out = output_dir or OUTPUT_DIR
    out.mkdir(parents=True, exist_ok=True)
    drafts = write_drafts(ranked, inputs["offer"], out)
    _write_venues(ranked, out / "venues_scored.csv")
    _write_areas(clusters, out / "areas_ranked.csv")
    _write_needs_human(ranked, out / "needs_human.csv")
    comparison = _compare_manual(ranked, (data_dir or DATA_DIR) / "venues_manual.csv")
    if comparison:
        _write_comparison(comparison, out / "label_comparison.csv")
    status_counts = {
        "openai": sum(1 for item in extracts if item.get("llm_status") == "openai"),
        "cache": sum(1 for item in extracts if item.get("llm_status") == "cache"),
        "llm_fallback": sum(1 for item in extracts if item.get("llm_status") == "llm_fallback"),
        "skipped_empty_note": sum(1 for item in extracts if item.get("llm_status") == "skipped_empty_note"),
    }
    cache_fallbacks = sum(1 for item in extracts if item.get("cache_fallback"))
    actual_mode = _actual_llm_mode(mode, status_counts, cache_fallbacks)
    summary = {
        "requested_llm_mode": mode,
        "llm_mode": actual_mode,
        "openai_successes": status_counts["openai"],
        "cache_hits": status_counts["cache"],
        "cache_fallbacks": cache_fallbacks,
        "rule_fallbacks": status_counts["llm_fallback"],
        "venue_count": len(ranked),
        "fit": sum(1 for item in ranked if item["decision"] == "fit"),
        "not_fit": sum(1 for item in ranked if item["decision"] == "not_fit"),
        "needs_human": sum(1 for item in ranked if item["decision"] == "needs_human"),
        "top8": [item["venue"]["venue_id"] for item in ranked if item.get("in_top8")],
        "cluster_top5": clusters["top5"],
        "cluster_alt_top5": clusters["alt_top5"],
        "cluster_top5_changed": clusters["top5_changed"],
        "drafts": len(drafts),
        "drafts_grounded": all(item["grounding_ok"] for item in drafts),
        "manual_disagreements": sum(1 for row in comparison if row["agree"] == "no"),
    }
    (out / "run_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"Wrote outputs to {out}", flush=True)
    return {"summary": summary, "ranked": ranked, "clusters": clusters, "drafts": drafts, "comparison": comparison}


def _actual_llm_mode(requested: str, status_counts: dict, cache_fallbacks: int) -> str:
    if requested == "openai" and status_counts["openai"] and not cache_fallbacks and not status_counts["llm_fallback"]:
        return "openai"
    if requested == "openai" and cache_fallbacks:
        return "openai_failed_used_cache"
    if requested == "openai" and status_counts["llm_fallback"]:
        return "openai_failed_used_rules"
    if status_counts["cache"] and not status_counts["openai"]:
        return "cache"
    return requested


def _write_venues(ranked: list[dict], path: Path) -> None:
    fieldnames = [
        "venue_id",
        "name",
        "name_clean",
        "type_raw",
        "type_clean",
        "area",
        "area_clean",
        "cafe_model",
        "age_range",
        "age_min",
        "age_max",
        "price_note",
        "weekly_visitors_est",
        "contact",
        "contact_channels",
        "source_note",
        "decision",
        "reason",
        "confidence",
        "offer_angle",
        "flags",
        "closed_status",
        "decision_maker",
        "exclusive_fnb",
        "cafe_operator",
        "notes_language",
        "llm_status",
        "llm_error",
        "area_score",
        "venue_match",
        "data_completeness",
        "priority",
        "priority_rank",
        "in_top8",
    ]
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for item in ranked:
            venue = item["venue"]
            facts = item["extract"]["facts"]
            writer.writerow(
                {
                    "venue_id": venue.get("venue_id", ""),
                    "name": venue.get("name", ""),
                    "name_clean": venue.get("name_clean", ""),
                    "type_raw": venue.get("type_raw", ""),
                    "type_clean": venue.get("type_clean", ""),
                    "area": venue.get("area", ""),
                    "area_clean": venue.get("area_clean", ""),
                    "cafe_model": venue.get("cafe_model", ""),
                    "age_range": venue.get("age_range", ""),
                    "age_min": venue.get("age_min", ""),
                    "age_max": venue.get("age_max", ""),
                    "price_note": venue.get("price_note", ""),
                    "weekly_visitors_est": venue.get("weekly_visitors_est", ""),
                    "contact": venue.get("contact", ""),
                    "contact_channels": "|".join(venue.get("contact_channels") or []),
                    "source_note": venue.get("source_note", ""),
                    "decision": item["decision"],
                    "reason": item["reason"],
                    "confidence": item["confidence"],
                    "offer_angle": item["offer_angle"],
                    "flags": "|".join(item["flags"]),
                    "closed_status": facts.get("closed_status", ""),
                    "decision_maker": facts.get("decision_maker", ""),
                    "exclusive_fnb": facts.get("exclusive_fnb", ""),
                    "cafe_operator": facts.get("cafe_operator", ""),
                    "notes_language": facts.get("notes_language", ""),
                    "llm_status": item["extract"].get("llm_status", ""),
                    "llm_error": item["extract"].get("llm_error", ""),
                    "area_score": item.get("area_score", ""),
                    "venue_match": item.get("venue_match", ""),
                    "data_completeness": item.get("data_completeness", ""),
                    "priority": item.get("priority", ""),
                    "priority_rank": item.get("priority_rank", ""),
                    "in_top8": item.get("in_top8", False),
                }
            )


def _write_areas(clusters: dict, path: Path) -> None:
    fieldnames = [
        "rank",
        "area",
        "district",
        "household_income_band_myr_per_month",
        "young_family_density_1_to_10",
        "listed_family_venues",
        "data_note",
        "data_quality",
        "score",
        "alt_score",
        "alt_rank",
        "rank_change",
    ]
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for item in clusters["areas"]:
            writer.writerow({key: item.get(key, "") for key in fieldnames})


def _write_needs_human(ranked: list[dict], path: Path) -> None:
    rows = [item for item in ranked if item["decision"] == "needs_human"]
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["venue_id", "name", "reason", "flags"])
        writer.writeheader()
        for item in rows:
            writer.writerow(
                {
                    "venue_id": item["venue"]["venue_id"],
                    "name": item["venue"]["name"],
                    "reason": item["reason"],
                    "flags": "|".join(item["flags"]),
                }
            )


def _compare_manual(ranked: list[dict], path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8-sig", newline="") as handle:
        manual = {row["venue_id"]: row for row in csv.DictReader(handle)}
    comparison = []
    for item in ranked:
        venue_id = item["venue"]["venue_id"]
        label = manual.get(venue_id, {})
        my_decision = (label.get("my_decision") or "").strip()
        my_type = (label.get("my_type") or "").strip()
        agree = my_decision == item["decision"] and my_type == item["offer_angle"]
        comparison.append(
            {
                "venue_id": venue_id,
                "my_decision": my_decision,
                "module_decision": item["decision"],
                "my_type": my_type,
                "module_offer": item["offer_angle"],
                "agree": "yes" if agree else "no",
                "module_reason": item["reason"],
            }
        )
    return comparison


def _write_comparison(rows: list[dict], path: Path) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
