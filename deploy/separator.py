"""The separation service: the drums and drumless tracks of one recording,
for the cloud web app's `scaleway` and `modal` backends
(src/drum_transcribe/split.py, docs/operations.md).

Behind the platform's own access check (a private Scaleway container, a
Modal endpoint with proxy auth), so strangers can't even start an
instance. POST with "Authorization: Bearer $SEPARATOR_TOKEN" and the JSON
{"source": link to fetch the recording, "drums": upload link,
"no_drums": upload link, "beats": upload link (optional)}. It runs Demucs
with the project's options (htdemucs, two stems, the drumless track as
the sum of the rest). Given a "beats" link, beat_this then finds the beats
and barlines (the practice player's bars, loop and click) and uploads them
as the project's beats_raw.json, first: a failure there only leaves the
song without them. Then it encodes both tracks as Opus with ffmpeg and
uploads them. It answers {"seconds": N} once all is up. A
failure answers 500 with what went wrong. One song at a time per
instance; health checks (GET) are answered meanwhile.

Standalone on purpose: its image holds torch, demucs, beat_this and
ffmpeg, none of the notation software.

    SEPARATOR_TOKEN=... python separator.py     # listens on $PORT (8080)
"""

import hmac
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

MAX_BODY = 512 * 1024  # bounded grants for the two progressive tracks
_ONE = threading.Lock()  # one separation at a time: each takes the instance's processors


def authorized(header: str) -> bool:
    token = os.environ.get("SEPARATOR_TOKEN", "")
    return bool(token) and hmac.compare_digest(header.encode(), f"Bearer {token}".encode())


def handle(authorization: str, body: bytes) -> tuple[int, dict]:
    """(HTTP status, answer) for one request, the same on Scaleway and Modal."""
    if not authorized(authorization):
        return 401, {"error": "wrong token"}
    if len(body) > MAX_BODY:
        return 413, {"error": "request too large"}
    with _ONE:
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
        progressive = links.get("stream")
        os.environ.setdefault("OMP_NUM_THREADS", str(_cpus()))
        # the beat grid goes up before the tracks: the web app takes a job
        # as finished once the tracks are there, and never looks again
        if "beats" in links:
            try:
                _put(links["beats"], json.dumps(beats(src, Path(tmp))).encode(), "application/json")
            except Exception as e:  # noqa: BLE001 - no grid, but the tracks still count
                print(f"no beat grid: {e!r}", file=sys.stderr, flush=True)
        if progressive:
            import torch  # ty: ignore[unresolved-import]
            from progressive import render

            torch.set_num_threads(_cpus())
            render(src, Path(tmp), progressive, _put)
        else:
            _run([sys.executable, "-m", "demucs.separate", "--two-stems", "drums",
                  "--other-method", "add", "-n", "htdemucs", "-o", tmp, str(src)],
                 env=os.environ | {"OMP_NUM_THREADS": str(_cpus())})
        for name in ("drums", "no_drums"):
            ogg = Path(tmp) / f"{name}.ogg"
            # 48 kHz, ~110 kbps a channel: the project's own Opus copies
            _run(["ffmpeg", "-v", "error", "-y", "-i", f"{tmp}/htdemucs/source/{name}.wav",
                  "-ar", "48000", "-c:a", "libopus", "-b:a", "220k", str(ogg)])
            _put(links[name], ogg.read_bytes(), "audio/ogg")
    return {"seconds": round(time.monotonic() - started, 1)}


def beats(src: Path, tmp: Path) -> dict:
    """The project's beats_raw.json: beat times and each beat's place in its
    bar (1 = downbeat), as drum_transcribe.beats.track_beats makes them."""
    from beat_this.inference import File2Beats  # ty: ignore[unresolved-import]

    wav = tmp / "beats.wav"  # beat_this reads WAV; Demucs took any format
    _run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-ac", "1", str(wav)])
    times, downbeats = File2Beats(checkpoint_path="final0", device=_device(), dbn=False)(str(wav))
    down, pos, positions = set(downbeats.tolist()), 0, []
    for t in times.tolist():
        pos = 1 if t in down else pos + 1
        positions.append(pos)
    return {"times": times.tolist(), "positions": positions}


def _device() -> str:
    import torch  # ty: ignore[unresolved-import]

    return "cuda" if torch.cuda.is_available() else "cpu"


def _put(link: str, data: bytes, ctype: str) -> None:
    urllib.request.urlopen(urllib.request.Request(
        link, data=data, method="PUT", headers={"Content-Type": ctype}), timeout=300).close()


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
    timeout = 60  # s a client may take to send its request: none hogs a thread

    def do_GET(self):  # a health check, or a wake-up call; answers which build runs
        version = os.environ.get("VERSION", "").encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(version)))
        self.end_headers()
        self.wfile.write(version)

    def do_POST(self):
        auth, length = self.headers.get("Authorization", ""), int(self.headers.get("Content-Length", 0))
        if not authorized(auth) or length > MAX_BODY:  # refused before its body is read
            self.close_connection = True
            return self.answer(413 if authorized(auth) else 401, {"error": "refused"})
        self.answer(*handle(auth, self.rfile.read(length)))

    def answer(self, status: int, answer: dict) -> None:
        body = json.dumps(answer).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    if not os.environ.get("SEPARATOR_TOKEN"):
        raise SystemExit("SEPARATOR_TOKEN is not set")
    print(f"separator: {_cpus()} processors, port {os.environ.get('PORT', '8080')}", flush=True)
    ThreadingHTTPServer(("", int(os.environ.get("PORT", "8080"))), Handler).serve_forever()
