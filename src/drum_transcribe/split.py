"""The drums and drumless tracks made by a separation service instead of a
rented GPU: the cloud web app's side of the `scaleway`, `modal` and
`replicate` backends (SEPARATOR, coordinator.py).

Every backend gets a link to fetch the recording and an upload link per
track (presigned, so the service holds no bucket key) and returns once
both tracks are uploaded, or raises with what went wrong.
"""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

LIMIT = 15 * 60  # s one try may take, the service's start-up included
REPLICATE = "https://api.replicate.com/v1/predictions"


def run(backend: str, source: str, puts: dict[str, str]) -> None:
    """``puts``: upload link per track, "drums" and "no_drums" (Opus)."""
    if backend == "replicate":
        _replicate(source, puts)
    else:  # our own service, deploy/separator.py, on Scaleway or Modal
        _call(os.environ["SEPARATOR_URL"], os.environ["SEPARATOR_TOKEN"],
              {"source": source, **puts})


def _call(url: str, token: str, body: dict | None = None, wait: bool = False) -> dict:
    """POST ``body`` (GET without one) as JSON; the JSON answer."""
    req = urllib.request.Request(
        url, data=None if body is None else json.dumps(body).encode(),
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json",
                 **({"Prefer": "wait=60"} if wait else {})})
    try:
        with urllib.request.urlopen(req, timeout=LIMIT) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"{url} answered HTTP {e.code}: "
                           f"{e.read()[:300].decode(errors='replace')}") from e
    except OSError as e:  # no connection, timeout
        raise RuntimeError(f"no answer from {url} ({e})") from e


def _replicate(source: str, puts: dict[str, str]) -> None:
    """Replicate's hosted htdemucs (ryan5453/demucs v1.0.0, whose other
    defaults match the project's: shifts 1, overlap 0.25, rescaled), as
    FLAC, made Opus here like the project's own copies."""
    token = os.environ["REPLICATE_API_TOKEN"]
    p = _call(REPLICATE, token, {"version": os.environ["REPLICATE_VERSION"], "input": {
        "audio": source, "isolate_stem": "drums", "format": "flac"}}, wait=True)
    give_up = time.monotonic() + LIMIT
    while p["status"] in ("starting", "processing"):
        if time.monotonic() > give_up:
            raise RuntimeError(f"Replicate took over {LIMIT // 60} min")
        time.sleep(3)
        p = _call(p["urls"]["get"], token)
    if p["status"] != "succeeded":
        raise RuntimeError(f"Replicate: {p['status']}, {p.get('error')}")
    with tempfile.TemporaryDirectory() as tmp:
        for name, put in puts.items():
            flac, ogg = Path(tmp) / f"{name}.flac", Path(tmp) / f"{name}.ogg"
            req = urllib.request.Request(p["output"][name],
                                         headers={"Authorization": f"Bearer {token}"})
            with urllib.request.urlopen(req, timeout=300) as r:
                flac.write_bytes(r.read())
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(flac), "-ar", "48000",
                            "-c:a", "libopus", "-b:a", "220k", str(ogg)],
                           check=True, timeout=300)
            urllib.request.urlopen(urllib.request.Request(
                put, data=ogg.read_bytes(), method="PUT",
                headers={"Content-Type": "audio/ogg"}), timeout=300).close()
