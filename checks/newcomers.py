"""Mocked checks of what a newcomer meets on the cloud site: personal
passwords with their own allowance of new songs (gate.py, serve.py),
songs named after their file or video, what /api/allowance tells the form,
links fetched whole or refused (ingest.py), YouTube links refused where
yt-dlp is missing, and failures that say what to do.

    uv run python checks/newcomers.py
"""

import hashlib
import hmac
import http.client
import io
import itertools
import json
import os
import tempfile
import threading
import types
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from drum_transcribe import coordinator, gate, ingest, jobs, serve

T0, DAY = 1_800_000_000, 24 * 3600
OWNER, PERSON = gate.hash_password("owner's own password"), gate.hash_password("a friend's password")
os.environ.update(CREATE_PASSWORDS=f"{OWNER},{PERSON}:2", TOKEN_SECRET="s3cret",
                  THROTTLE_MAX="1", THROTTLE_HOURS="24")
clock = types.SimpleNamespace(now=T0)
gate.time = types.SimpleNamespace(time=lambda: clock.now)
gate.keep = gate.forget = lambda *a: None  # no bucket
serve.start_version_job = lambda *a, **k: None  # no pipeline


def serve_on(handler) -> str:
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return f"127.0.0.1:{httpd.server_port}"


root = Path(tempfile.mkdtemp())
app = serve_on(partial(serve.AppHandler, root=root))
versions = itertools.count()


def request(method, path, body=b"", cookie=None):
    c = http.client.HTTPConnection(app)
    c.request(method, path, body, {"Cookie": f"{gate.COOKIE}={cookie}"} if cookie else {})
    r = c.getresponse()
    return r.status, json.loads(r.read() or b"{}")


def upload(cookie=None):
    return request("PUT", f"/api/upload?project=song&version=v{next(versions)}"
                          "&filename=a.mp3", b"x", cookie)


def old_cookie(entry: str) -> str:
    """A bypass cookie as /api/unlock made it before personal allowances."""
    return hmac.new(b"s3cret", entry.split(":")[0].encode(), hashlib.sha256).hexdigest()


def check_allowances():
    owner, person = old_cookie(OWNER), old_cookie(PERSON)
    assert gate.token_for(gate.verify_password("a friend's password")) == person
    (root / "old" / "v").mkdir(parents=True)  # made with a cookie before this change
    (root / "old" / "v" / "created").write_text(f"{T0} auth\n")

    assert upload()[0] == 200
    status, d = upload()
    assert status == 429 and d["throttled"] and d["renews"] == T0 + DAY, d
    for _ in range(2):  # anonymous visitors' allowance is not the person's
        clock.now += 60
        assert upload(person)[0] == 200
    status, d = upload(person)
    assert status == 429 and not d["throttled"] and d["renews"] == T0 + 60 + DAY, d
    for _ in range(5):
        assert upload(owner)[0] == 200, "the owner has no limit"
    print("ok  anonymous visitors share 1, the person has 2, the owner no limit")

    clock.now = T0 + 60 + DAY + 1  # the person's first song is a day old
    assert upload(person)[0] == 200
    status, d = upload(person)
    assert status == 429 and d["renews"] == T0 + 120 + DAY, d
    print("ok  a person's allowance renews a day after each song")

    assert request("POST", "/api/delete", b'{"project": "song", "version": "v0"}')[0] == 403
    status, d = request("POST", "/api/delete", b'{"project": "song", "version": "v0"}', person)
    assert status == 200, d
    print("ok  old cookies still unlock changes; no cookie does not")


def check_names_and_allowance():
    clock.now += 2 * DAY  # every allowance is whole again
    person, owner = old_cookie(PERSON), old_cookie(OWNER)
    assert request("GET", "/api/allowance")[1] == {
        "kind": "anon", "daily": 1, "left": 1, "renews": None}
    status, d = request("PUT", "/api/upload?filename=01%20H%C3%A4m%C3%A4r%C3%A4%20(live).mp3", b"x")
    assert (status, d) == (200, {"project": "01-hamara-live", "version": "1"}), d
    a = request("GET", "/api/allowance")[1]
    assert a["left"] == 0 and a["renews"] == clock.now + DAY, a
    print("ok  an upload without names is named after its file; the shared allowance counts it")

    urlopen = ingest.urllib.request.urlopen
    ingest.urllib.request.urlopen = lambda url, timeout: io.BytesIO(
        b'{"title": "Deep Purple - Highway Star (Official Audio) [2012 Remaster]"}')
    check_url, serve.check_url = serve.check_url, lambda url: url  # no DNS here
    try:
        for version in ("1", "2"):  # the same song again is its next version
            status, d = request("POST", "/api/create", json.dumps({"url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ"}).encode(), person)
            assert (status, d) == (200, {"project": "deep-purple-highway-star",
                                         "version": version}), d
    finally:
        ingest.urllib.request.urlopen, serve.check_url = urlopen, check_url
    assert ingest.title_of("https://example.org/music/My%20Song.flac?x=1") == "My Song"
    assert ingest.title_of("https://example.org/listen") == "example.org"
    print("ok  a link is named after its video's title, or its file; versions count up")

    a = request("GET", "/api/allowance", cookie=person)[1]
    assert a["kind"] == "invite" and (a["daily"], a["left"]) == (2, 0) and a["renews"], a
    assert request("GET", "/api/allowance", cookie=owner)[1] == {"kind": "owner"}
    print("ok  /api/allowance tells a person their own songs left, the owner no limit")


# ---- links -----------------------------------------------------------------

AUDIO = os.urandom(5000)


class Files(BaseHTTPRequestHandler):
    """A site with one song file, which can also break off or refuse."""
    protocol_version = "HTTP/1.1"
    mode = "ok"  # ok | short | cut-chunk | refuse

    def do_GET(self):
        self.close_connection = True
        if self.mode == "refuse":
            return self.send_error(502)
        self.send_response(200)
        if self.mode == "cut-chunk":
            self.send_header("Transfer-Encoding", "chunked")
            self.end_headers()
            self.wfile.write(b"%x\r\n" % len(AUDIO) + AUDIO[:1000])
            return
        self.send_header("Content-Length", str(len(AUDIO)))
        self.end_headers()
        self.wfile.write(AUDIO[:2000] if self.mode == "short" else AUDIO)

    def log_message(self, format, *args):
        pass


def fetch(mode: str, url: str) -> tuple[bytes | None, str]:
    """(what _download saved or None, its error message) with the site in ``mode``."""
    Files.mode = mode
    vdir = Path(tempfile.mkdtemp())
    try:
        return ingest._download(vdir, url).read_bytes(), ""
    except Exception as e:  # noqa: BLE001
        return None, str(e)


def check_links():
    os.environ.pop("CREATE_PASSWORDS")  # laptop rules: no DNS for the links below
    assert request("GET", "/api/allowance")[1] == {"kind": "open"}
    # links that merely mention YouTube are plain links: yt-dlp never sees them
    song = f"http://{serve_on(Files)}/youtube.com/a.mp3?u=https://youtu.be/x"
    assert fetch("ok", song) == (AUDIO, "")
    assert not ingest._on("https://notyoutube.com/watch?v=x", "youtube.com", "youtu.be")
    assert not ingest._on("https://youtube.com.example.org/x", "youtube.com", "youtu.be")
    print("ok  a link's file is downloaded whole, also when the link mentions YouTube")
    for mode in ("short", "cut-chunk"):
        got, why = fetch(mode, song)
        assert got is None and why, why
        print(f"ok  a download cut short ({mode}) is refused: {why}")

    rec = jobs.new("song", "link", url=song)
    gate.results_bucket = lambda: (None, "results")  # unused: the fetch fails first
    Files.mode = "refuse"
    coordinator._prepare(root / "song" / "link", rec)
    why = coordinator._prep_failed.pop(rec["job"])
    assert "502" in why, why
    rec.update(state="failed", status=f"could not get the recording: {why}")  # Job.fail
    jobs._known["song", "link"] = rec
    (v,) = [v for p in serve.scan_output(root)["projects"] if p["name"] == "song"
            for v in p["versions"] if v["name"] == "link"]
    assert v["error"] == rec["status"] and v["retry"], v
    print(f"ok  a refused link fails the job, and its page says: {v['error']}")


def check_cloud_image_refusals():
    find_spec = ingest.importlib.util.find_spec
    ingest.importlib.util.find_spec = lambda name: None  # the cloud image: no yt-dlp, no gdown
    try:
        for name, url in (("YouTube", "https://www.youtube.com/watch?v=dQw4w9WgXcQ"),
                          ("YouTube", "https://youtu.be/dQw4w9WgXcQ"),
                          ("Drive", "https://drive.google.com/file/d/x/view")):
            try:
                ingest.check_url(url)
            except ValueError as e:
                assert "upload it here" in str(e), e
                print(f"ok  on the cloud image a {name} link is refused at once: {e}")
            else:
                raise AssertionError(f"a {name} link was accepted on the cloud image")
        status, d = request("POST", "/api/create", json.dumps({"url": "https://youtu.be/dQw4w9WgXcQ"}).encode())
        assert status == 400 and "YouTube guide" in d["error"], (status, d)
        print(f"ok  the form's answer to a YouTube link points at the guide: {d['error']}")
    finally:
        ingest.importlib.util.find_spec = find_spec


def main():
    checks = [(n, f) for n, f in globals().items() if n.startswith("check_")]
    for _, f in checks:
        f()
    print(f"all {len(checks)} checks passed")


if __name__ == "__main__":
    main()
