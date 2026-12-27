"""What visitors send in stays within its bounds: simultaneous requests
share the allowance of new songs, links lead only to public servers,
recordings lose the private details stored in the file, and no log line can
break the pages.

    LD_LIBRARY_PATH=$NIX_LD_LIBRARY_PATH uv run python checks/visitors.py
"""

import http.client
import json
import os
import select
import socket
import subprocess
import tempfile
import threading
import urllib.request
import wave
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

from drum_transcribe import gate, ingest, progress, serve

password = gate.hash_password("owner", "salt")
os.environ.update(CREATE_PASSWORDS=password, TOKEN_SECRET="t", THROTTLE_MAX="3")
OWNER = {"Cookie": f"{gate.COOKIE}={gate.token_for('salt')}"}
kept = []  # what goes to the bucket
gate.keep = lambda path, root: kept.append(path.relative_to(root).as_posix())
serve.start_version_job = lambda *a, **k: None  # no pipeline
getaddrinfo = socket.getaddrinfo


def site(handler) -> int:
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd.server_port


def app() -> tuple[int, Path]:
    root = Path(tempfile.mkdtemp())
    return site(partial(serve.AppHandler, root=root)), root


def together(n: int, request) -> list[int]:
    """The statuses of ``n`` requests sent at the same moment."""
    statuses, start = [], threading.Barrier(n)

    def one(i: int) -> None:
        start.wait()
        statuses.append(request(i))

    threads = [threading.Thread(target=one, args=(i,)) for i in range(n)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    return sorted(statuses)


def create(port: int, url: str, headers: dict | None = None, **data) -> int:
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=20)
    conn.request("POST", "/api/create", json.dumps({"url": url, **data}), headers or {})
    return conn.getresponse().status


def upload(port: int, name: str, headers: dict | None = None, whole: bool = True) -> int:
    """Send half a file, and the rest a moment later unless refused by then."""
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=20)
    conn.putrequest("PUT", f"/api/upload?filename={name}")
    for k, v in ({"Content-Length": "2000"} | (headers or {})).items():
        conn.putheader(k, v)
    conn.endheaders(b"x" * 1000)
    if not select.select([conn.sock], [], [], .5)[0]:
        if whole:
            conn.send(b"x" * 1000)
        else:
            conn.sock.shutdown(socket.SHUT_WR)
    return conn.getresponse().status


def markers(root: Path) -> int:
    return len([*root.glob("*/*/created")])


def answers(*hosts: str):
    """A name server that gives each of these addresses in turn, then the last."""
    left = list(hosts)

    def look_up(host, port, *args, **kwargs):
        if host != "song.example":
            return getaddrinfo(host, port, *args, **kwargs)
        address = left.pop(0) if len(left) > 1 else left[0]
        return getaddrinfo(address, port, *args, **kwargs)
    return patch("socket.getaddrinfo", look_up)


# --- the allowance of new songs

port, root = app()
assert together(5, lambda i: upload(port, f"song{i}.mp3")) == [200] * 3 + [429] * 2
assert markers(root) == 3 and len(kept) == 3, kept
print("ok  of 5 uploads at the same moment 3 fit the allowance")
assert upload(port, "late.mp3", OWNER) == 200
print("ok  the owner is not limited")

port, root = app()
kept.clear()
with answers("93.184.215.14"):
    link = "http://song.example/x.mp3"
    assert together(5, lambda i: create(port, link)) == [200] * 3 + [429] * 2
assert sorted(p.parent.name for p in root.glob("*/*/created")) == ["1", "2", "3"]
assert sorted(kept) == sorted(f"x/{n}/{f}" for n in "123" for f in ("created", "source-url.txt"))
print("ok  of 5 links to one song at the same moment 3 fit, each its own version")

port, root = app()
kept.clear()
assert create(port, "http://127.0.0.1/x.mp3") == 400
assert upload(port, "song.txt") == 400
assert upload(port, "song.mp3", whole=False) == 400
assert not kept and not [*root.glob("*/*")], [*root.glob("*/*")]
assert together(3, lambda i: upload(port, f"song{i}.mp3")) == [200] * 3
print("ok  refused links and broken uploads use up nothing")

# --- links lead only to public servers

hits = []


class Inside(BaseHTTPRequestHandler):
    def do_GET(self):
        hits.append(self.path)
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"inside")

    def log_message(self, *args):
        pass


inside = site(Inside)
vdir = Path(tempfile.mkdtemp())
with answers("93.184.215.14", "127.0.0.1"):
    try:
        ingest._download(vdir, f"http://song.example:{inside}/x.mp3")
    except ValueError as e:
        assert "private network" in str(e), e
    else:
        raise AssertionError("fetched from a private address")
assert not hits, hits
print("ok  a name that changes its answer to a private address is refused")

for scheme in ("http", "https"):
    with answers("93.184.215.14"), patch("socket.create_connection") as connect:
        connect.side_effect = ConnectionRefusedError
        try:
            ingest._download(vdir, f"{scheme}://song.example/x.mp3")
        except OSError:
            pass
        assert connect.call_args[0][0] == ("93.184.215.14", 443 if scheme == "https" else 80)
print("ok  the download goes to the very address that was checked")

address = f"http://127.0.0.1:{inside}/a.mp3"
for text in (f"#EXTM3U\n#EXT-X-TARGETDURATION:9\n#EXTINF:9,\n{address}\n#EXT-X-ENDLIST\n",
             f"ffconcat version 1.0\nfile {address}\n"):
    for name in ("fetched.bin", "upload.mp3"):
        (vdir / name).write_text(text)
        try:
            ingest._as_source(vdir, vdir / name)
        except subprocess.CalledProcessError:
            pass
        else:
            raise AssertionError(f"{name}: a playlist became a recording")
        progress._duration(vdir / name, 0)
# ffmpeg 4.4 to 9.0 refuse these by default too, so this passes without FILE_ONLY
assert not hits and not [*vdir.glob("source.*"), *vdir.glob("part.*")], hits
print("ok  a playlist's addresses are not opened")

# --- private details stored in a recording

GPS = "+60.1699+024.9384/"
TONE = ["-f", "lavfi", "-i", "sine=d=2"]
for name, how in [
    ("upload.mp3", [*TONE, "-c:a", "libmp3lame"]),
    ("upload.m4a", [*TONE, "-c:a", "aac"]),
    ("upload.ogg", [*TONE, "-c:a", "libvorbis"]),
    ("upload.opus", [*TONE, "-c:a", "libopus"]),
    ("upload.flac", TONE),
    ("upload.wav", TONE),
    ("upload.aiff", [*TONE, "-c:a", "pcm_s24be", "-write_id3v2", "1"]),
    ("upload.wav", ["-f", "lavfi", "-i", "aevalsrc=1.5*sin(2*PI*440*t):d=2",  # over full scale
                    "-c:a", "pcm_f32le"]),
    ("upload.wav", ["-f", "lavfi", "-i", "aevalsrc=0|0|0|sin(2*PI*50*t)|0|0:c=5.1:d=2"]),  # bass only
    ("upload.wav", ["-f", "lavfi", "-i", f"aevalsrc={'|'.join(['sin(2*PI*50*t)'] * 12)}:d=2",
                    "-c:a", "pcm_s24le"]),
    ("upload.aiff", [*TONE, "-c:a", "pcm_s8", "-write_id3v2", "1"]),
    ("upload.wav", [*TONE, "-ac", "6", "-c:a", "pcm_alaw"]),
    ("upload.m4a", [*TONE, "-c:a", "alac"]),
    ("upload.mov", ["-f", "lavfi", "-i", "testsrc=d=2:s=64x64", *TONE, "-c:a", "aac",
                    "-c:v", "mpeg4", "-movflags", "use_metadata_tags"]),
]:
    vdir = Path(tempfile.mkdtemp())
    subprocess.run(["ffmpeg", "-v", "error", *how, "-metadata", "title=Pirkko",
                    "-metadata", f"location={GPS}",
                    "-metadata", f"com.apple.quicktime.location.ISO6709={GPS}",
                    "-metadata", "creation_time=2026-01-02T03:04:05Z",
                    "-metadata:s:a", "title=Pirkko", str(vdir / name)], check=True)
    raw = (vdir / name).read_bytes()
    assert b"Pirkko" in raw or GPS.encode() in raw, name

    def sound(path: Path) -> list[bytes]:
        """Channels and rate, then every sample, all channels, nothing rounded."""
        return [subprocess.run([*how, str(path), *out], check=True, capture_output=True).stdout
                for how, out in [
                    (["ffprobe", "-v", "error", "-select_streams", "a:0", "-of", "csv=p=0",
                      "-show_entries", "stream=channels,sample_rate"], []),
                    (["ffmpeg", "-v", "error", "-i"], ["-map", "0:a:0", "-f", "f64le", "-"])]]

    def converted(*args, run=subprocess.run, vdir=vdir, **kwargs):
        done = run(*args, **kwargs)
        assert not [*vdir.glob("source.*")], "the page could play a part of it"
        return done

    before = sound(vdir / name)
    with patch("subprocess.run", converted):
        source = ingest._as_source(vdir, vdir / name)
    assert {p.name for p in vdir.iterdir()} == {source.name, "pipeline.log"}, [*vdir.iterdir()]
    first = source.read_bytes()
    (vdir / name).write_bytes(raw)  # a retry
    assert ingest._as_source(vdir, vdir / name).read_bytes() == first, name
    for text in (source.read_bytes(), (vdir / "pipeline.log").read_bytes()):
        for private in (b"Pirkko", b"60.1699", b"2026-01-02", b"com.apple", b"creation_time"):
            assert private not in text, (name, private)
    assert sound(source) == before, name
    print(f"ok  {name} becomes {source.name}, the same sound without its details")

vdir = Path(tempfile.mkdtemp())
with wave.open(str(vdir / "upload.wav"), "wb") as w:
    w.setparams((2, 2, 44100, 0, "NONE", ""))
try:
    ingest._as_source(vdir, vdir / "upload.wav")
except subprocess.CalledProcessError:
    assert [p.name for p in vdir.iterdir()] == ["pipeline.log"], [*vdir.iterdir()]
else:
    raise AssertionError("a file without sound became a recording")
print("ok  a file without sound is refused")

# --- log lines

port, root = app()
with answers("93.184.215.14"):
    assert create(port, "http://song.example/x\n== running pipeline: x == soon Z.mp3") == 400
    for blank in ("\r", "\u2028", "\x85", "\x00"):
        assert create(port, f"http://song.example/a{blank}b.mp3", project="x") == 400, repr(blank)
assert not [*root.glob("*/*")]
print("ok  a link with a line break is refused")

vdir = root / "song" / "1"
vdir.mkdir(parents=True)
for line in ("== running pipeline: stems == not-a-dateZ", "== downloading == 2026-99-99T00:00:00Z",
             f"== loading the transcription software == {'9' * 40}Z",
             "host downloads at 0 Mbit/s", f"host downloads at {'9' * 5000} Mbit/s",
             f"== renting a cloud GPU (attempt {'9' * 5000} of 5) == 2026-12-27T00:00:00Z"):
    (vdir / "pipeline.log").write_text(
        f"{ingest.marker('renting a cloud GPU (attempt 1 of 5)')}\n"
        f"{ingest.marker('loading the transcription software')}\n{line}\n")
    serve.RUNNING.add(vdir)
    for path in ("/", "/p/song/1", "/api/index", "/api/progress?project=song"):
        with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}") as r:
            assert r.status == 200, (path, line[:60])
print("ok  a garbled log line breaks no page")
