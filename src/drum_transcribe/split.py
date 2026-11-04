"""The drums and drumless tracks made by a separation service instead of a
rented GPU: the cloud web app's side of the `scaleway`, `modal` and
`replicate` backends (SEPARATOR, coordinator.py).

Every backend gets a link to fetch the recording and an upload link per
track (presigned, so the service holds no bucket key) and returns once
both tracks are uploaded, or raises with what went wrong: Unusable when
trying again can't help. Errors go to public pages and logs, so they name
no address and no link.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

LIMIT = 15 * 60  # s one try may take, the service's start-up included
REPLICATE = "https://api.replicate.com/v1/predictions"


class Unusable(RuntimeError):
    """The backend refused the request or answered in a shape we can't use."""


class _CredentialsStayHome(urllib.request.HTTPRedirectHandler):
    """A redirect to another host gets none of our headers (urllib's own
    handler would hand the tokens on); Modal's 303 stays on its host."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        new = super().redirect_request(req, fp, code, msg, headers, newurl)
        if new is not None and urlparse(newurl).hostname != urlparse(req.full_url).hostname:
            new.headers.clear()
        return new


_open = urllib.request.build_opener(_CredentialsStayHome).open


def run(backend: str, source: str, puts: dict[str, str]) -> None:
    """``puts``: upload link per track, "drums" and "no_drums" (Opus), and
    "beats" for the raw beat grid (beats_raw.json), which only our own
    service makes."""
    try:
        if backend == "replicate":
            _replicate(source, {k: v for k, v in puts.items() if k != "beats"})
        else:  # our own service, deploy/separator.py, on Scaleway or Modal
            # SEPARATOR_HEADERS: the platform's own access check (a JSON object)
            _call(os.environ["SEPARATOR_URL"], os.environ["SEPARATOR_TOKEN"],
                  {"source": source, **puts},
                  json.loads(os.environ.get("SEPARATOR_HEADERS") or "{}"))
    except Exception as e:  # only its words, without links, go on
        text = re.sub(r"https?://\S+", "<link>", str(e) or repr(e))[:400]
        raise (Unusable if isinstance(e, Unusable) else RuntimeError)(text) from e


def _call(url: str, token: str, body: dict | None = None,
          headers: dict | None = None, wait: bool = False) -> dict:
    """POST ``body`` (GET without one) as JSON; the JSON answer."""
    req = urllib.request.Request(
        url, data=None if body is None else json.dumps(body).encode(),
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json",
                 **({"Prefer": "wait=60"} if wait else {}), **(headers or {})})
    try:
        with _open(req, timeout=LIMIT) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        why = f"answered HTTP {e.code}: {e.read()[:300].decode(errors='replace')}"
        raise (Unusable if 400 <= e.code < 500 and e.code not in (408, 429)
               else RuntimeError)(why) from e
    except OSError as e:  # no connection, timeout
        raise RuntimeError(f"no answer ({e})") from e


def _replicates(url: str) -> bool:
    """Is ``url`` Replicate's own (its API, its file delivery), the only
    place its token may go?"""
    u = urlparse(url)
    host = u.hostname or ""
    return u.scheme == "https" and (host == "api.replicate.com" or host == "replicate.delivery"
                                    or host.endswith(".replicate.delivery"))


def _replicate(source: str, puts: dict[str, str]) -> None:
    """Replicate's hosted htdemucs: ryan5453/demucs v1.0.0, whose other
    defaults match the project's (shifts 1, overlap 0.25, rescaled) and
    whose isolate_stem answers "drums" and "no_drums", the sum of the other
    stems (unblend/api.py at commit 64fd0216). As FLAC, made Opus here like
    the project's own copies."""
    token = os.environ["REPLICATE_API_TOKEN"]
    p = _call(REPLICATE, token, {"version": os.environ["REPLICATE_VERSION"], "input": {
        "audio": source, "isolate_stem": "drums", "format": "flac"}}, wait=True)
    give_up = time.monotonic() + LIMIT
    while p["status"] in ("starting", "processing"):
        if not _replicates(p["urls"]["get"]):
            raise Unusable("Replicate pointed elsewhere to wait for the result")
        if time.monotonic() > give_up:
            raise RuntimeError(f"Replicate took over {LIMIT // 60} min")
        time.sleep(3)
        p = _call(p["urls"]["get"], token)
    if p["status"] != "succeeded":
        raise RuntimeError(f"Replicate: {p['status']}, {p.get('error')}")
    out = p.get("output")
    if not isinstance(out, dict) or not set(puts) <= set(out):
        raise Unusable(f"Replicate's answer has no {' and '.join(puts)} tracks: "
                       f"{sorted(out) if isinstance(out, dict) else type(out).__name__}")
    with tempfile.TemporaryDirectory() as tmp:
        for name, put in puts.items():
            flac, ogg = Path(tmp) / f"{name}.flac", Path(tmp) / f"{name}.ogg"
            req = urllib.request.Request(out[name], headers={
                "Authorization": f"Bearer {token}"} if _replicates(out[name]) else {})
            with _open(req, timeout=300) as r:
                flac.write_bytes(r.read())
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(flac), "-ar", "48000",
                            "-c:a", "libopus", "-b:a", "220k", str(ogg)],
                           check=True, timeout=300)
            _open(urllib.request.Request(put, data=ogg.read_bytes(), method="PUT",
                                         headers={"Content-Type": "audio/ogg"}),
                  timeout=300).close()
