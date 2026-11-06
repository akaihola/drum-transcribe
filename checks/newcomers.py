"""Mocked checks of what a newcomer meets on the cloud site: personal
passwords with their own allowance of new songs (gate.py, serve.py),
songs named after their file or video, what /api/allowance tells the form,
YouTube links fetched and searched through a fake Dallapé (ingest.py), and
failures that say what to do.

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
from urllib.parse import parse_qs, urlparse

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
            status, d = request("POST", "/api/create", json.dumps({"url": YOUTUBE}).encode(), person)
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


# ---- YouTube through Dallapé ---------------------------------------------

FORMATS = [{"format_id": "139", "acodec": "mp4a.40.5", "abr": 48.8},
           {"format_id": "250", "acodec": "opus", "abr": 70.1},
           {"format_id": "251", "acodec": "opus", "abr": 135.2},
           {"format_id": "140", "acodec": "mp4a.40.2", "abr": 129.5},
           {"format_id": "x", "acodec": "flac", "abr": 900.0}]
AUDIO = os.urandom(5000)
FOUND = [{"id": "qmOLtTGvsbM", "title": "Toto - Rosanna", "channel": "TOTO", "duration": 332,
          "thumbnail": "https://i.ytimg.com/vi/qmOLtTGvsbM/hq720.jpg"},
         {"id": '"><img src=x onerror=alert(1)>', "title": "not a video id"},
         {"id": "UCuAXFkgsw1L7xaCfnd5JJOw", "title": "a channel"}]
ASKED: list[tuple[str, dict]] = []  # the fake Dallapé's requests


class Dallape(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    mode = "ok"  # ok | short | cut-chunk | refuse

    def do_GET(self):
        u = urlparse(self.path)
        ASKED.append((u.path, parse_qs(u.query)))
        self.close_connection = True
        if self.headers["User-Agent"].startswith("Python-urllib"):
            return self.send_error(403)  # Cloudflare's "error code: 1010"
        if self.mode == "refuse":  # what Dallapé says when YouTube refuses it
            return self.send_error(502)
        body = {"/api/formats": json.dumps({"formats": FORMATS}).encode(),
                "/api/search": json.dumps({"results": FOUND}).encode()}.get(u.path, AUDIO)
        self.send_response(200)
        if u.path == "/api/audio" and self.mode == "cut-chunk":
            self.send_header("Transfer-Encoding", "chunked")
            self.end_headers()
            self.wfile.write(b"%x\r\n" % len(AUDIO) + AUDIO[:1000])
            return
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body[:2000] if u.path == "/api/audio" and self.mode == "short" else body)

    def log_message(self, format, *args):
        pass


YOUTUBE = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"


def fetch(mode: str, url: str = YOUTUBE) -> tuple[bytes | None, str]:
    """(what _download saved or None, its error message) with Dallapé in ``mode``."""
    Dallape.mode, ASKED[:] = mode, []
    vdir = Path(tempfile.mkdtemp())
    try:
        return ingest._download(vdir, url).read_bytes(), ""
    except Exception as e:  # noqa: BLE001
        return None, str(e)


def check_dallape():
    os.environ.pop("CREATE_PASSWORDS")  # laptop rules: no DNS for the links below
    assert request("GET", "/api/allowance")[1] == {"kind": "open"}
    os.environ["DALLAPE_URL"] = "http://" + serve_on(Dallape)
    assert fetch("ok") == (AUDIO, "")
    (formats, q1), (audio, q2) = ASKED
    assert formats == "/api/formats" and q1 == {"url": [YOUTUBE]}, ASKED
    assert audio == "/api/audio" and q2 == {"url": [YOUTUBE], "format": ["251"]}, q2
    print("ok  the best Opus or AAC format (251) is downloaded whole")
    for mode in ("short", "cut-chunk"):
        got, why = fetch(mode)
        assert got is None and why.endswith("Upload the song's audio file instead"), why
        print(f"ok  a download cut short ({mode}) is refused: {why}")

    rec = jobs.new("song", "yt", url=YOUTUBE)
    gate.results_bucket = lambda: (None, "results")  # unused: the fetch fails first
    Dallape.mode = "refuse"
    coordinator._prepare(root / "song" / "yt", rec)
    why = coordinator._prep_failed.pop(rec["job"])
    assert why.startswith("YouTube did not hand over this video's sound (HTTP Error 502"), why
    rec.update(state="failed", status=f"could not get the recording: {why}")  # Job.fail
    jobs._known["song", "yt"] = rec
    (v,) = [v for p in serve.scan_output(root)["projects"] if p["name"] == "song"
            for v in p["versions"] if v["name"] == "yt"]
    assert v["error"] == rec["status"] and v["retry"], v
    print(f"ok  a refused video fails the job, and its page says: {v['error']}")


def check_other_links_skip_dallape():
    site = Path(tempfile.mkdtemp())
    (site / "youtube.com").mkdir()
    (site / "youtube.com" / "a.mp3").write_bytes(AUDIO)
    files = serve_on(partial(serve.SimpleHTTPRequestHandler, directory=str(site)))
    for url in (f"http://{files}/youtube.com/a.mp3?v=youtube.com",
                f"http://{files}/youtube.com/a.mp3?u=https://youtu.be/x"):
        assert fetch("ok", url) == (AUDIO, "") and not ASKED, ASKED
    assert not ingest._on("https://notyoutube.com/watch?v=x", "youtube.com", "youtu.be")
    assert not ingest._on("https://youtube.com.example.org/x", "youtube.com", "youtu.be")
    print("ok  links that merely mention YouTube never go to Dallapé")

    find_spec = ingest.importlib.util.find_spec
    ingest.importlib.util.find_spec = lambda name: None  # the cloud image: no gdown
    try:
        ingest.check_url("https://drive.google.com/file/d/x/view")
    except ValueError as e:
        print(f"ok  without gdown a Drive link is refused at once: {e}")
    else:
        raise AssertionError("a Drive link was accepted without gdown")
    finally:
        ingest.importlib.util.find_spec = find_spec


def check_search():
    os.environ.pop("DALLAPE_URL", None)  # the laptop site
    assert request("GET", "/api/search?q=toto+rosanna") == (503, {
        "error": "Searching YouTube works only on the cloud site. Here, paste a link to the song"})
    print("ok  the laptop site says plainly that it can't search YouTube")
    os.environ["DALLAPE_URL"] = "http://" + serve_on(Dallape)
    Dallape.mode, ASKED[:] = "ok", []
    assert request("GET", "/api/search?q=toto+rosanna") == (200, {"results": [
        {"id": "qmOLtTGvsbM", "title": "Toto - Rosanna", "channel": "TOTO", "duration": 332}]})
    assert ASKED == [("/api/search", {"q": ["toto rosanna"]})], ASKED
    print("ok  words are searched through Dallapé; only well-formed video ids come back")
    Dallape.mode = "refuse"
    status, d = request("GET", "/api/search?q=toto+rosanna")
    assert status == 503 and d["error"].startswith("YouTube search did not answer (HTTP Error 502") \
        and d["error"].endswith("Try again, or paste a link"), (status, d)
    print(f"ok  a failed search says what to do: {d['error']}")


def main():
    checks = [(n, f) for n, f in globals().items() if n.startswith("check_")]
    for _, f in checks:
        f()
    print(f"all {len(checks)} checks passed")


if __name__ == "__main__":
    main()
