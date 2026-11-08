"""Validate the separation service's progress before exposing piece URLs."""

import json
import math
import re
from pathlib import Path

MIME = 'audio/mp4; codecs="mp4a.40.2"'


def progress(directory: Path, record: dict | None = None) -> dict | None:
    path = directory / "stream.json"
    try:
        if path.stat().st_size > 8192:
            return None
        value = json.loads(path.read_text())
        if (not isinstance(value, dict) or not re.fullmatch(r"[a-f0-9]{12}", str(value.get("id", "")))
                or type(value.get("count")) is not int or not 1 <= value["count"] <= 512
                or value.get("type") != MIME or type(value.get("done")) is not bool):
            return None
        made, duration = float(value["made"]), float(value["duration"])
        if not (math.isfinite(made) and math.isfinite(duration) and 0 <= made <= duration <= 3600):
            return None
        if record:
            attempts = record.get("splits", [])
            if not attempts or attempts[-1].get("stream") != value["id"]:
                return None
        return {k: value[k] for k in ("id", "count", "type", "done")} | {"made": made, "duration": duration}
    except (OSError, ValueError, KeyError, TypeError):
        return None
