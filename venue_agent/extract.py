from __future__ import annotations

import hashlib
import json
import os
import random
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from venue_agent.load import DATA_DIR


ALLOWED = {
    "closed_status": {"open", "temporary", "permanent", "unknown"},
    "decision_maker": {"venue", "franchise_hq", "mall", "unknown"},
    "cafe_operator": {"in-house", "outsourced", "none", "unknown"},
    "notes_language": {"en", "ms", "other"},
}

DEFAULT_MODEL = "gpt-5.4-mini"
CACHE_PATH = DATA_DIR / "llm_cache.json"
CALL_GAP_SECONDS = 0.3
RETRY_ATTEMPTS = 5
RETRY_PASSES = 2
LIVE_MODE = "openai"

EXTRACTION_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "closed_status": {"type": "string", "enum": ["open", "temporary", "permanent", "unknown"]},
        "decision_maker": {"type": "string", "enum": ["venue", "franchise_hq", "mall", "unknown"]},
        "exclusive_fnb": {"type": "boolean"},
        "cafe_operator": {"type": "string", "enum": ["in-house", "outsourced", "none", "unknown"]},
        "notes_language": {"type": "string", "enum": ["en", "ms", "other"]},
        "evidence": {"type": "array", "items": {"type": "string"}},
    },
    "required": [
        "closed_status",
        "decision_maker",
        "exclusive_fnb",
        "cafe_operator",
        "notes_language",
        "evidence",
    ],
}

PROMPT = """Extract structured facts from this venue note.
Return JSON only, with exactly these keys:
- closed_status: open | temporary | permanent | unknown
- decision_maker: venue | franchise_hq | mall | unknown
- exclusive_fnb: true | false
- cafe_operator: in-house | outsourced | none | unknown
- notes_language: en | ms | other
- evidence: array of short quotes copied from the note

Use only the note. Do not guess missing facts. If a fact is not stated, use unknown or false.

Venue name: {name}
Cafe model field: {cafe_model}
Note: {note}
"""


def note_sha256(note: str) -> str:
    return hashlib.sha256((note or "").encode("utf-8")).hexdigest()


def extract_all(venues: list[dict], cache: dict, mode: str) -> list[dict]:
    results: list[dict] = []
    total = len(venues)
    for index, venue in enumerate(venues, start=1):
        result = _extract_and_store(venue, cache, mode, index, total)
        results.append(result)
        if mode == LIVE_MODE and index < total:
            time.sleep(CALL_GAP_SECONDS)

    if mode == LIVE_MODE:
        for pass_no in range(2, RETRY_PASSES + 1):
            failed = [
                index
                for index, result in enumerate(results)
                if result.get("llm_status") == "llm_fallback" and _is_retryable(result.get("llm_error", ""))
            ]
            if not failed:
                break
            print(
                f"Retry pass {pass_no}: {len(failed)} venues still waiting on OpenAI...",
                flush=True,
            )
            time.sleep(12)
            for offset, index in enumerate(failed, start=1):
                results[index] = _extract_and_store(
                    venues[index], cache, mode, index + 1, total, retry_pass=pass_no
                )
                if offset < len(failed):
                    time.sleep(CALL_GAP_SECONDS)
        save_cache(cache)
    return results


def _extract_and_store(
    venue: dict,
    cache: dict,
    mode: str,
    index: int,
    total: int,
    retry_pass: int = 1,
) -> dict:
    venue_id = venue.get("venue_id", "")
    prefix = f"[{index}/{total}]"
    if retry_pass > 1:
        prefix = f"{prefix} pass {retry_pass}"
    print(f"{prefix} extracting {venue_id} via {mode}...", flush=True)
    result = extract_one(venue, cache, mode)
    print(f"{prefix} {venue_id} -> {result.get('llm_status')}", flush=True)
    if mode == LIVE_MODE and result.get("llm_status") == LIVE_MODE:
        cache[venue_id] = {
            "note_sha256": note_sha256(venue.get("source_note", "")),
            "facts": result["facts"],
        }
        save_cache(cache)
    return result


def extract_one(venue: dict, cache: dict, mode: str) -> dict:
    venue_id = venue.get("venue_id", "")
    note = venue.get("source_note", "")
    fallback = keyword_extract(venue)
    record = {
        "venue_id": venue_id,
        "facts": fallback,
        "llm_status": "rules",
        "llm_error": "",
        "cache_fallback": False,
    }

    if not note:
        record["llm_status"] = "skipped_empty_note"
        return record

    raw = None
    error = ""
    cache_hit = lookup_cache(cache, venue_id, note)

    if mode == LIVE_MODE:
        raw, error = _call_openai_with_retry(venue)
        if raw is None:
            if cache_hit is not None:
                raw = cache_hit
                error = f"openai_failed_used_cache: {error}"
                record["cache_fallback"] = True
            else:
                error = error or "openai_failed_no_cache"
    else:
        raw = cache_hit
        if raw is None:
            error = "missing_or_stale_cache_entry"

    parsed, parse_error = validate_extraction(raw) if raw is not None else (None, error or "empty_model_output")
    if parsed is None:
        record["facts"] = fallback
        record["llm_status"] = "llm_fallback"
        record["llm_error"] = parse_error
        return record

    record["facts"] = merge_conservative(venue, parsed, fallback)
    if mode == LIVE_MODE and not record["cache_fallback"]:
        record["llm_status"] = LIVE_MODE
    else:
        record["llm_status"] = "cache"
    record["llm_error"] = error
    return record


def lookup_cache(cache: dict, venue_id: str, note: str) -> dict | None:
    entry = cache.get(venue_id)
    if not isinstance(entry, dict):
        return None
    expected = note_sha256(note)
    stored = entry.get("note_sha256")
    facts = entry.get("facts") if "facts" in entry else entry
    if stored and stored != expected:
        return None
    if not stored:
        return None
    return facts


def save_cache(cache: dict, path: Path | None = None) -> None:
    target = path or CACHE_PATH
    target.write_text(json.dumps(cache, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def validate_extraction(raw: Any) -> tuple[dict | None, str]:
    if isinstance(raw, str):
        text = raw.strip()
        if text.startswith("```"):
            text = text.strip("`")
            text = text.replace("json", "", 1).strip()
        try:
            raw = json.loads(text)
        except json.JSONDecodeError as exc:
            return None, f"invalid_json: {exc}"
    if not isinstance(raw, dict):
        return None, "output_is_not_object"

    facts = {}
    for key, allowed in ALLOWED.items():
        value = raw.get(key)
        if value not in allowed:
            return None, f"invalid_{key}"
        facts[key] = value

    exclusive = raw.get("exclusive_fnb")
    if isinstance(exclusive, str):
        exclusive = exclusive.strip().lower() == "true"
    if not isinstance(exclusive, bool):
        return None, "invalid_exclusive_fnb"
    facts["exclusive_fnb"] = exclusive

    evidence = raw.get("evidence")
    if not isinstance(evidence, list) or any(not isinstance(item, str) for item in evidence):
        return None, "invalid_evidence"
    facts["evidence"] = evidence
    return facts, ""


def keyword_extract(venue: dict) -> dict:
    note = venue.get("source_note", "")
    lowered = note.lower()
    cafe_model = (venue.get("cafe_model") or "").lower()

    if "permanently closed" in lowered:
        closed = "permanent"
    elif "temporarily closed" in lowered:
        closed = "temporary"
    elif note:
        closed = "open"
    else:
        closed = "unknown"

    if "mall management" in lowered or "mall" in (venue.get("type_raw") or "").lower():
        maker = "mall"
    elif "franchisor" in lowered or "franchise outlet" in lowered or "head office" in lowered:
        maker = "franchise_hq"
    elif note:
        maker = "venue"
    else:
        maker = "unknown"

    if "in-house" in cafe_model:
        cafe = "in-house"
    elif "outsourced" in cafe_model or "food court" in cafe_model:
        cafe = "outsourced"
    elif cafe_model.startswith("none"):
        cafe = "none"
    elif cafe_model in {"unknown", "n/a", ""}:
        cafe = "unknown"
    else:
        cafe = "unknown"

    language = "ms" if _looks_malay(note) else ("en" if note else "other")
    evidence = [note] if note else []
    return {
        "closed_status": closed,
        "decision_maker": maker,
        "exclusive_fnb": "exclusive" in lowered,
        "cafe_operator": cafe,
        "notes_language": language,
        "evidence": evidence,
    }


def merge_conservative(venue: dict, model_facts: dict, fallback: dict) -> dict:
    merged = dict(model_facts)
    note = (venue.get("source_note") or "").lower()
    cafe_model = (venue.get("cafe_model") or "").lower()

    if "permanently closed" in note:
        merged["closed_status"] = "permanent"
    elif "temporarily closed" in note:
        merged["closed_status"] = "temporary"

    if "exclusive" in note:
        merged["exclusive_fnb"] = True

    if "mall management" in note or "mall" in (venue.get("type_raw") or "").lower():
        merged["decision_maker"] = "mall"
    elif "franchise outlet" in note or "franchisor" in note or (venue.get("type_raw") or "") == "franchisor head office":
        merged["decision_maker"] = "franchise_hq"

    if cafe_model == "unknown":
        merged["cafe_operator"] = "unknown"
    elif cafe_model.startswith("none"):
        merged["cafe_operator"] = "none"
    elif "outsourced" in cafe_model:
        merged["cafe_operator"] = "outsourced"
    elif cafe_model == "in-house":
        merged["cafe_operator"] = "in-house"

    if merged["closed_status"] == "unknown":
        merged["closed_status"] = fallback["closed_status"]
    return merged


def _call_openai_with_retry(venue: dict) -> tuple[Any, str]:
    last_error = ""
    venue_id = venue.get("venue_id", "")
    attempt = 0
    while True:
        attempt += 1
        raw, error, retry_after = _call_openai(venue)
        parsed, parse_error = validate_extraction(raw) if raw is not None else (None, error)
        if parsed is not None:
            return parsed, ""
        last_error = parse_error or error
        if attempt >= RETRY_ATTEMPTS or not _is_retryable(last_error):
            break
        wait = _retry_wait(attempt, last_error, retry_after)
        print(
            f"  {venue_id} OpenAI busy or invalid ({last_error[:80]}), waiting {wait:.0f}s before retry {attempt + 1}/{RETRY_ATTEMPTS}...",
            flush=True,
        )
        time.sleep(wait)
    return None, last_error


def _is_rate_limited(error: str) -> bool:
    return "HTTP Error 429" in error


def _is_retryable(error: str) -> bool:
    if not error:
        return False
    if "missing_openai_api_key" in error:
        return False
    if any(code in error for code in ("HTTP Error 400", "HTTP Error 401", "HTTP Error 403", "HTTP Error 404")):
        return False
    if _is_rate_limited(error):
        return True
    retry_markers = (
        "HTTP Error 500",
        "HTTP Error 502",
        "HTTP Error 503",
        "HTTP Error 504",
        "timed out",
        "TimeoutError",
        "openai_response_missing_text",
        "invalid_json",
        "output_is_not_object",
        "invalid_",
        "openai_request_failed",
    )
    return any(marker in error for marker in retry_markers)


def _retry_wait(attempt: int, error: str, retry_after: float | None) -> float:
    if retry_after and retry_after > 0:
        return min(30.0, retry_after)
    if _is_rate_limited(error):
        return min(20.0, 2.0 * (2 ** (attempt - 1))) + random.uniform(0.0, 0.8)
    return 1.5


def _call_openai(venue: dict) -> tuple[Any, str, float | None]:
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        return None, "missing_openai_api_key", None
    model = os.environ.get("OPENAI_MODEL", DEFAULT_MODEL)
    prompt = PROMPT.format(
        name=venue.get("name", ""),
        cafe_model=venue.get("cafe_model", ""),
        note=venue.get("source_note", ""),
    )
    payload = {
        "model": model,
        "messages": [
            {
                "role": "developer",
                "content": "Extract structured facts from the venue note. Return JSON only.",
            },
            {"role": "user", "content": prompt},
        ],
        "reasoning_effort": "none",
        "temperature": 0.1,
        "response_format": {
            "type": "json_schema",
            "json_schema": {
                "name": "venue_note_facts",
                "strict": True,
                "schema": EXTRACTION_SCHEMA,
            },
        },
    }
    request = urllib.request.Request(
        "https://api.openai.com/v1/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=45) as response:
            body = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:180].replace("\n", " ")
        retry_after = _parse_retry_after(exc.headers.get("Retry-After") if exc.headers else None)
        return None, f"openai_request_failed: HTTP Error {exc.code}: {detail}", retry_after
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        return None, f"openai_request_failed: {exc}", None

    try:
        text = body["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError):
        return None, "openai_response_missing_text", None
    if isinstance(text, list):
        text = "".join(
            part.get("text", "") if isinstance(part, dict) else str(part) for part in text
        )
    return text, "", None


def _parse_retry_after(value: str | None) -> float | None:
    if not value:
        return None
    try:
        seconds = float(value)
    except ValueError:
        return None
    if seconds <= 0:
        return None
    return seconds


def _looks_malay(note: str) -> bool:
    markers = ("kafe", "snek", "kanak-kanak", "ruang bermain", "dalaman")
    lowered = note.lower()
    return any(marker in lowered for marker in markers)
