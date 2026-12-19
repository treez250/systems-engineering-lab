"""Read modules/times.json and turn minutes into labels such as "about 4 h 30 min"."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load() -> dict:
    data = json.loads((ROOT / "modules" / "times.json").read_text())
    return {k: v for k, v in data.items() if not k.startswith("_")}


def total(entry: dict) -> int:
    return entry["study"] + sum(entry["stages"]) + entry["challenge"] + entry["review"]


def fmt(minutes: int) -> str:
    if minutes < 60:
        return f"{minutes} min"
    hours, rest = divmod(minutes, 60)
    return f"{hours} h" + (f" {rest} min" if rest else "")


def about(minutes: int) -> str:
    """Round to the nearest half hour for headline labels."""
    half_hours = max(1, round(minutes / 30))
    hours, half = divmod(half_hours, 2)
    if hours == 0:
        return "about 30 min"
    return f"about {hours}{' and a half' if half else ''} hour{'s' if hours > 1 or half else ''}"
