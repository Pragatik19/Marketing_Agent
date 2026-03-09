from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List


def ensure_tmp_dir(path: Path) -> None:
    """Create the temporary directory if it does not exist."""
    path.mkdir(parents=True, exist_ok=True)


def parse_formats_field(raw: str) -> List[str]:
    """
    Parse the `formats` field from the /generate endpoint.

    Accepts either:
    - A JSON array string, e.g. '["LinkedIn Post","Reel Script"]'
    - A comma-separated string, e.g. "LinkedIn Post,Reel Script"
    """
    raw = (raw or "").strip()
    if not raw:
        return []

    # Try JSON first
    if raw.startswith("["):
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ValueError("formats field is not valid JSON.") from exc
        if not isinstance(parsed, list):
            raise ValueError("formats JSON must be a list.")
        return [str(item) for item in parsed]

    # Fallback: comma-separated string
    parts = [p.strip() for p in raw.split(",") if p.strip()]
    return parts


def extract_json_from_text(text: str) -> str | None:
    """
    Try to extract the first JSON object from a block of text.

    This is resilient to models that wrap JSON in prose or markdown fences.
    """
    if not text:
        return None

    # Simple heuristic: find first '{' and last '}' and attempt to parse.
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        return None

    candidate = text[start : end + 1]

    # As an additional guard, strip any markdown fences around the JSON.
    candidate = re.sub(r"^```(?:json)?", "", candidate.strip(), flags=re.IGNORECASE | re.MULTILINE)
    candidate = re.sub(r"```$", "", candidate.strip(), flags=re.MULTILINE)

    return candidate.strip()


def safe_parse_slides_json(payload: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    Validate and normalize the slide JSON returned by the model.

    Ensures:
    - Top-level `slides` is a list of objects
    - Each slide has a title (string), duration (float), speech (string)
    """
    if "slides" not in payload or not isinstance(payload["slides"], list):
        raise ValueError("JSON must contain a 'slides' list.")

    normalized: List[Dict[str, Any]] = []
    for idx, slide in enumerate(payload["slides"]):
        if not isinstance(slide, dict):
            raise ValueError(f"Slide at index {idx} is not an object.")

        title = slide.get("title")
        duration = slide.get("duration")
        speech = slide.get("speech")

        if title is None or speech is None or duration is None:
            raise ValueError(f"Slide at index {idx} is missing required fields.")

        try:
            duration_val = float(duration)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Slide at index {idx} has invalid duration.") from exc

        normalized.append(
            {
                "title": str(title),
                "duration": max(duration_val, 0.5),
                "speech": str(speech),
            }
        )
    return normalized


def compute_slide_timestamps(slides: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Given a list of slides with `duration`, compute a `timestamp` field
    representing the cumulative start time in seconds.
    """
    current_time = 0.0
    with_timestamps: List[Dict[str, Any]] = []
    for slide in slides:
        slide_copy = dict(slide)
        slide_copy["timestamp"] = round(current_time, 2)
        current_time += float(slide["duration"])
        with_timestamps.append(slide_copy)
    return with_timestamps

