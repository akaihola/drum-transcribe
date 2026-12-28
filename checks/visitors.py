"""What visitors send in stays within its bounds: simultaneous requests
share the allowance of new songs, requests have a size limit, links lead only
to public servers, recordings lose the private details stored in the file, and
no log line can break the pages. And what the site gives out: the files its
pages need, the logs and comments with a password only, and to each password
holder their own play-from-bar requests.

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
import time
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


def ask(port: int, method: str, path: str, body: bytes = b"",
        headers: dict | None = None) -> tuple[int, dict]:
    """The status and JSON of one reply; ``headers`` may lie about the length."""
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=20)
    conn.putrequest(method, path)
    for k, v in ({"Content-Length": str(len(body))} | (headers or {})).items():
        if v is not None:
            conn.putheader(k, v)
    conn.endheaders(body)
    reply = conn.getresponse()
    text = reply.read()
    is_json = reply.headers["Content-Type"] == "application/json"
    return reply.status, json.loads(text) if is_json else {}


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

# --- sizes

port, root = app()
kept.clear()
for path in ("/api/create", "/api/unlock", "/api/feedback", "/api/seek"):
    for length, status in ((None, 400), ("-1", 400), ("1_0", 400), ("9" * 30, 400),
                           (str((64 << 10) + 1), 413)):
        assert ask(port, "POST", path, headers={"Content-Length": length})[0] == status, (path, length)
for length, status in ((None, 400), (str((100 << 20) + 1), 413)):
    got = ask(port, "PUT", "/api/upload?filename=x.mp3", headers={"Content-Length": length})
    assert got[0] == status, (length, got)
assert not kept and not [*root.glob("*")], [*root.glob("*")]
print("ok  requests over the size limits leave nothing behind")


class Big(BaseHTTPRequestHandler):
    def do_GET(self):  # "/told" says its size at once, "/untold" just goes on
        self.send_response(200)
        if self.path == "/told.mp3":
            self.send_header("Content-Length", "5000")
        self.end_headers()
        if self.path == "/told.mp3" and ingest.SIZE_LIMIT < 5000 and gate.enabled():
            select.select([self.connection], [], [], 10)  # refused without waiting for the rest
        else:
            self.wfile.write(b"x" * 5000)

    def log_message(self, *args):
        pass


big = site(Big)
for name in ("told", "untold"):
    vdir = Path(tempfile.mkdtemp())
    for limit, public in ((4999, True), (5000, True), (4999, False)):
        with (patch.object(ingest, "SIZE_LIMIT", limit), patch.object(ingest, "check_url"),
              patch.object(gate, "enabled", lambda public=public: public),
              patch.object(ingest, "_PublicHTTP", http.client.HTTPConnection)):
            try:
                ingest._download(vdir, f"http://127.0.0.1:{big}/{name}.mp3")
                fits = True
            except ValueError as e:
                assert "the recording is over" in str(e), e
                fits = False
        assert fits == (limit == 5000 or not public), (name, limit, public)
        assert [p.name for p in vdir.glob("*.bin")] == ["fetched.bin"] * fits
        for p in vdir.glob("*.bin"):
            p.unlink()
print("ok  a linked recording over the size limit is refused, on the public site only")

port, root = app()
with (patch.object(ingest, "SIZE_LIMIT", 4999), patch.object(ingest, "check_url"),
      patch.object(serve, "check_url", str), patch.object(ingest, "_PublicHTTP", http.client.HTTPConnection),
      patch.object(serve, "start_version_job", ingest.start_version_job)):
    assert create(port, f"http://127.0.0.1:{big}/told.mp3") == 200
    until = time.monotonic() + 20
    while ingest.RUNNING and time.monotonic() < until:
        time.sleep(0.05)
[version] = ask(port, "GET", "/api/index")[1]["projects"][0]["versions"]
assert "the recording is over" in version["error"] and not version["source"], version
assert {p.name for p in root.glob("*/*/*")} == {"created", "source-url.txt", "pipeline.log"}, [*root.glob("*/*/*")]
print("ok  a song from such a link says so on its page, and counts as one of the day's songs")

# --- which files the site gives out

port, root = app()
FOR_ALL = ["source.mp3", "source.wav", "beats.json", "stems/htdemucs/source/drums.ogg",
           "stems/htdemucs/source/no_drums.flac", "stream/ab12/no_drums.0003.m4a",
           *(f"adtof/{name}" for name, _ in serve.DOWNLOADS if name != "feedback.json"),
           "adtof/sonification.ogg", "adtof/sonification.wav", "mdx23c/events.json", "fused/events.json"]
FOR_HOLDERS = ["pipeline.log", "adtof/feedback.json", "mdx23c/feedback.json", "fused/feedback.json"]
FOR_NOBODY = ["created", "source-url.txt", "upload.mp3", "fetched.bin", "part.wav", "keep-raw-bars",
              "notation", "x.html", "workers/1/worker.log", "other/x.json", "adtof/done",
              "adtof/mscz-problems.txt", "stems/htdemucs/source/done", "stems/mdx23c/kick.flac",
              "stream/ab12/stream.json", "source.mp3/x"]
for name in FOR_ALL + FOR_HOLDERS + FOR_NOBODY[:-1]:
    (root / "song/1" / name).parent.mkdir(parents=True, exist_ok=True)
    (root / "song/1" / name).write_text('{"events": []}')
for name in ("_experiments/slow/a.json", "x.json", "song/x.json", ".hidden/1/source.mp3"):
    (root / name).parent.mkdir(parents=True, exist_ok=True)
    (root / name).write_text("{}")
STRANGER = {"Cookie": f"{gate.COOKIE}=guess"}
for who, headers, served in [("a visitor", STRANGER, FOR_ALL),
                             ("a password holder", OWNER, FOR_ALL + FOR_HOLDERS)]:
    for name in FOR_ALL + FOR_HOLDERS + FOR_NOBODY:
        for path in (f"song/1/{name}", f"song//1/./{name}", f"song/1/adtof/../{name}",
                     f"song/1/{name}".replace("e", "%65")):
            got = ask(port, "GET", f"/files/{path}", headers=headers)[0]
            assert got == (200 if name in served else 404), (who, path, got)
    for path in ("song/1/adtof", "song/1/adtof/", "song/1", "", "x.json", "song/x.json",
                 ".hidden/1/source.mp3"):
        assert ask(port, "GET", f"/files/{path}", headers=headers)[0] == 404, (who, path)
    assert ask(port, "GET", "/files/_experiments/slow/a.json", headers=headers)[0] == 200
    index = ask(port, "GET", "/api/index", headers=headers)[1]
    [version] = index["projects"][0]["versions"]
    listed = {f"{v['name']}/{name}" for v in version["variants"] for name in v["files"]}
    assert index["locked"] is (headers is STRANGER) and bool(version["log"]) is (headers is OWNER), (who, index)
    assert listed == {name for name in served if name.split("/")[0] in serve.VARIANTS}, (who, listed)
    print(f"ok  {who} gets {len(served)} of {len(FOR_ALL + FOR_HOLDERS + FOR_NOBODY)} files")
with patch.dict(os.environ):
    del os.environ["CREATE_PASSWORDS"]
    assert all(ask(port, "GET", f"/files/song/1/{name}")[0] == 200
               for name in FOR_ALL + FOR_HOLDERS + FOR_NOBODY[:-1])
    index = ask(port, "GET", "/api/index")[1]
    assert not index["locked"] and index["projects"][0]["versions"][0]["log"]
print("ok  the laptop's own site gives all of them")

# --- play from a bar

GUEST = {"Cookie": f"{gate.COOKIE}={gate.token_for('pepper')}"}


def seek(password: str | None, bar: int = 5) -> tuple[int, dict]:
    return ask(port, "POST", "/api/seek", json.dumps(
        {"bar": bar} | ({"password": password} if password else {})).encode())


def seen(headers: dict) -> tuple:
    state = ask(port, "GET", "/api/seek", headers=headers)[1]
    return state["seq"], state["bar"], state["playing"]


with (patch.dict(serve.SEEKS, clear=True), patch("time.sleep"), patch.dict(os.environ, CREATE_PASSWORDS=(
        f"{password},{gate.hash_password('guest', 'pepper')}"))):
    assert seek(None)[0] == seek("guess")[0] == 403
    assert seen(STRANGER) == seen(OWNER) == seen(GUEST) == (0, 0, False)
    assert seek("owner")[1]["playing"] and seek("guest", 9)[0] == 200
    assert (seen(OWNER), seen(GUEST), seen(STRANGER)) == ((1, 5, True), (1, 9, True), (0, 0, False))
    seek("owner")
    assert (seen(OWNER), seen(GUEST), seen(STRANGER)) == ((2, 5, False), (1, 9, True), (0, 0, False))
    boots = {ask(port, "GET", "/api/seek", headers=h)[1]["boot"] for h in (OWNER, GUEST, STRANGER)}
    assert len(boots) == 3, boots
    del os.environ["CREATE_PASSWORDS"]
    assert seek(None, 7)[0] == 200 and seen({}) == (1, 7, True)
print("ok  a play-from-bar request reaches only the pages of the one who sent it")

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
