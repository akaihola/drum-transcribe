"""The separation service: the drums and drumless tracks of one recording,
for the cloud web app's `scaleway` and `modal` backends
(src/drum_transcribe/split.py, docs/operations.md).

POST with "Authorization: Bearer $SEPARATOR_TOKEN" and the JSON
{"source": link to fetch the recording, "drums": upload link,
"no_drums": upload link}. It runs Demucs with the project's options
(htdemucs, two stems, the drumless track as the sum of the rest), encodes
both tracks as Opus with ffmpeg, uploads them and answers {"seconds": N}
once both are up. A failure answers 500 with what went wrong. One song at
a time per instance.

Standalone on purpose: its image holds torch, demucs and ffmpeg, none of
the notation software.

    SEPARATOR_TOKEN=... python separator.py     # listens on $PORT (8080)
"""

import hmac
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path


def handle(authorization: str, body: bytes) -> tuple[int, dict]:
    """(HTTP status, answer) for one request, the same on Scaleway and Modal."""
    if not hmac.compare_digest(authorization.encode(),
                               f"Bearer {os.environ['SEPARATOR_TOKEN']}".encode()):
        return 401, {"error": "wrong token"}
    try:
        return 200, separate(json.loads(body))
    except Exception as e:  # noqa: BLE001 - the caller logs it and tries again
        return 500, {"error": str(e)[-500:] or repr(e)}


def separate(links: dict) -> dict:
    started = time.monotonic()
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "source"  # Demucs and ffmpeg tell the format by its content
        with urllib.request.urlopen(links["source"], timeout=300) as r:
            src.write_bytes(r.read())
        _run([sys.executable, "-m", "demucs.separate", "--two-stems", "drums",
              "--other-method", "add", "-n", "htdemucs", "-o", tmp, str(src)],
             env=os.environ | {"OMP_NUM_THREADS": str(_cpus())})
        for name in ("drums", "no_drums"):
            ogg = Path(tmp) / f"{name}.ogg"
            # 48 kHz, ~110 kbps a channel: the project's own Opus copies
            _run(["ffmpeg", "-v", "error", "-y", "-i", f"{tmp}/htdemucs/source/{name}.wav",
                  "-ar", "48000", "-c:a", "libopus", "-b:a", "220k", str(ogg)])
            urllib.request.urlopen(urllib.request.Request(
                links[name], data=ogg.read_bytes(), method="PUT",
                headers={"Content-Type": "audio/ogg"}), timeout=300).close()
    return {"seconds": round(time.monotonic() - started, 1)}


def _run(cmd: list[str], **kw) -> None:
    r = subprocess.run(cmd, check=False, capture_output=True, text=True, **kw)
    if r.returncode:  # its own words, not just the exit code
        raise RuntimeError(f"{Path(cmd[0]).name} failed: {r.stderr.strip()[-400:]}")


def _cpus() -> int:
    """The processors this instance may use. A serverless container's quota
    hides behind the host's count, and torch would start a thread per
    host processor."""
    try:
        quota, period = Path("/sys/fs/cgroup/cpu.max").read_text().split()
        return max(1, round(int(quota) / int(period)))
    except (OSError, ValueError):  # no cgroup v2 file, or "max": no quota
        return len(os.sched_getaffinity(0))


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):  # a health check, or a wake-up call
        self.send_response(200)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_POST(self):
        status, answer = handle(self.headers.get("Authorization", ""),
                                self.rfile.read(int(self.headers.get("Content-Length", 0))))
        body = json.dumps(answer).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    os.environ["SEPARATOR_TOKEN"]  # refuse to start without one
    print(f"separator: {_cpus()} processors, port {os.environ.get('PORT', '8080')}", flush=True)
    HTTPServer(("", int(os.environ.get("PORT", "8080"))), Handler).serve_forever()
