from __future__ import annotations

import re
from pathlib import Path


SNACK_MARKERS = ("oat bars", "fruit puree", "oat-bar-12", "puree-pch-24", "rm38.00", "rm62.00")
WORKSHOP_MARKERS = ("little food school", "food-play", "60-minute")


def write_drafts(ranked: list[dict], offer: dict, output_dir: Path) -> list[dict]:
    draft_dir = output_dir / "drafts"
    draft_dir.mkdir(parents=True, exist_ok=True)
    for old in draft_dir.glob("*.txt"):
        old.unlink()

    drafts = []
    top = [item for item in ranked if item.get("in_top8")]
    top.sort(key=lambda item: item.get("priority_rank") or 99)
    for item in top:
        text = build_draft(item, offer)
        problems = check_draft(text, item, offer)
        venue_id = item["venue"]["venue_id"]
        path = draft_dir / f"{venue_id}.txt"
        path.write_text(text, encoding="utf-8")
        drafts.append(
            {
                "venue_id": venue_id,
                "path": str(path),
                "text": text,
                "grounding_ok": not problems,
                "grounding_problems": problems,
            }
        )
    return drafts


def build_draft(item: dict, offer: dict) -> str:
    venue = item["venue"]
    offer_angle = item["offer_angle"]
    channel = preferred_channel(venue)
    lines = [f"Suggested channel: {channel}. Do not send automatically.", ""]
    if channel == "email":
        lines.append(f"Subject: {_subject(venue['name'], offer_angle)}")
        lines.append("")
    lines.append(f"Hello {venue['name']} team,")
    lines.append("")
    lines.append(
        f"I am writing from HaruPlate about a possible partnership with your {venue['type_raw']} in {venue['area']}."
    )
    if offer_angle in {"both", "snacks only"}:
        snack_bits = [
            f"{snack['name']} ({snack['sku']}, {snack['pack']}, {snack['price_myr']})"
            for snack in offer["snacks"]
        ]
        lines.append(
            "We supply kids' snacks that a venue can stock at its counter or put on its cafe menu: "
            + "; ".join(snack_bits)
            + "."
        )
    if offer_angle in {"both", "workshop only"}:
        workshop = offer["workshop"]
        lead = "We also run" if offer_angle == "both" else "We run"
        lines.append(
            f"{lead} {workshop['name']}, a {workshop['duration_minutes']}-minute hands-on food-play session "
            f"for children aged {workshop['age_min']} to {workshop['age_max']}. {workshop['pilot']}"
        )
    if venue.get("cafe_model") == "in-house" and offer_angle in {"both", "snacks only"}:
        lines.append("Your listing shows an in-house cafe, which is why snacks may be relevant.")
    elif venue.get("cafe_model") == "unknown":
        lines.append("Your listing does not say who runs the cafe, so this note focuses on the workshop.")
    elif (venue.get("cafe_model") or "").startswith("none"):
        lines.append("Your listing shows no cafe, so this note focuses on the workshop.")
    lines.append("If this is of interest, we would be glad to share more details.")
    lines.append("")
    lines.append("Best regards,")
    lines.append("HaruPlate")
    lines.append("")
    lines.append("[Draft only. Not sent.]")
    return "\n".join(lines) + "\n"


def check_draft(text: str, item: dict, offer: dict) -> list[str]:
    venue = item["venue"]
    offer_angle = item["offer_angle"]
    channel = preferred_channel(venue)
    problems = []
    allowed_numbers = _allowed_numbers(venue, offer, offer_angle)
    for number in re.findall(r"\d+(?:\.\d+)?", text):
        if number not in allowed_numbers:
            problems.append(f"unexpected_number:{number}")

    lowered = text.lower()
    if venue["name"] not in text:
        problems.append("missing_venue_name")
    if venue.get("area") and venue["area"] not in text:
        problems.append("missing_venue_area")
    if venue.get("type_raw") and venue["type_raw"] not in text:
        problems.append("missing_venue_type")

    mentions_snacks = any(marker in lowered for marker in SNACK_MARKERS)
    mentions_workshop = any(marker in lowered for marker in WORKSHOP_MARKERS)
    if offer_angle == "workshop only" and mentions_snacks:
        problems.append("snacks_mentioned_for_workshop_only")
    if offer_angle == "snacks only" and mentions_workshop:
        problems.append("workshop_mentioned_for_snacks_only")
    if offer_angle == "workshop only" and not mentions_workshop:
        problems.append("missing_workshop_offer")
    if offer_angle == "snacks only" and not mentions_snacks:
        problems.append("missing_snack_offer")
    if offer_angle == "both" and not (mentions_snacks and mentions_workshop):
        problems.append("missing_both_offer_parts")

    if channel == "email":
        expected_subject = f"Subject: {_subject(venue['name'], offer_angle)}"
        if expected_subject not in text:
            problems.append("subject_mismatch")
    elif "Subject:" in text:
        problems.append("subject_on_non_email_channel")

    if venue.get("cafe_model") == "unknown" and "in-house cafe" in lowered:
        problems.append("invented_in_house_cafe")
    if (venue.get("cafe_model") or "").startswith("none") and "in-house cafe" in lowered:
        problems.append("invented_in_house_cafe")

    for banned in (
        "weekly visitors",
        "household income",
        "priority rank",
        "instagram 18k",
        "enrolled students",
    ):
        if banned in lowered:
            problems.append(f"banned_claim:{banned}")

    note = venue.get("source_note") or ""
    for number in re.findall(r"\d+(?:\.\d+)?", note):
        if number in allowed_numbers:
            continue
        if re.search(rf"\b{re.escape(number)}\b", text):
            problems.append(f"copied_source_note_number:{number}")
    return problems


def preferred_channel(venue: dict) -> str:
    channels = venue.get("contact_channels") or []
    for channel in ("email", "whatsapp", "instagram", "phone", "web"):
        if channel in channels:
            return channel
    return "record_contact"


def _subject(name: str, offer_angle: str) -> str:
    if offer_angle == "workshop only":
        return f"Workshop partnership with {name}"
    if offer_angle == "snacks only":
        return f"Snack partnership with {name}"
    return f"Snack and workshop partnership with {name}"


def _allowed_numbers(venue: dict, offer: dict, offer_angle: str) -> set[str]:
    chunks = [
        venue.get("name", ""),
        venue.get("type_raw", ""),
        venue.get("area", ""),
        venue.get("cafe_model", ""),
    ]
    if offer_angle in {"both", "workshop only"}:
        chunks.extend(
            [
                str(offer["workshop"]["duration_minutes"]),
                str(offer["workshop"]["age_min"]),
                str(offer["workshop"]["age_max"]),
                offer["workshop"]["pilot"],
            ]
        )
    if offer_angle in {"both", "snacks only"}:
        for snack in offer["snacks"]:
            chunks.extend([snack["sku"], snack["pack"], snack["price_myr"]])
    blob = " ".join(chunks)
    return set(re.findall(r"\d+(?:\.\d+)?", blob))
