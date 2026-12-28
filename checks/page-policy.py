"""The pages load only what they should, from where they should (Chromium,
computer and phone sizes, on generated songs with the public site's rules).

Every page: nothing refused by the page's own policy header, nothing asked
from another host. Then the parts most likely to break under such a policy: a
drawn score, its comments behind the password, a recording with its WAV
export, audio that lives in the bucket, and YouTube's player, which is loaded
only when asked for (a stand-in here). And the page Cloudflare shows while the
site wakes up, under its own stricter policy.

    uv run --with "$(grep -E '^playwright[=<>~!]' "$UV_CONSTRAINT")" python checks/page-policy.py [--shots DIR] [NAME...]
"""

import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import urlparse
from urllib.request import urlopen

from playwright.sync_api import sync_playwright
from until import until

from drum_transcribe import gate, serve

PASSWORD = "bodaki-fesupa-lomira-tavedo"
os.environ.update(CREATE_PASSWORDS=gate.hash_password(PASSWORD), TOKEN_SECRET="s3cret")
gate.keep = gate.forget = lambda *a: None
SHOTS = Path(sys.argv[sys.argv.index("--shots") + 1]) if "--shots" in sys.argv else None
SIZES = {"computer": {"viewport": {"width": 1280, "height": 900}},
         "phone": {"viewport": {"width": 390, "height": 664}, "is_mobile": True, "has_touch": True}}
PAGES = ["/", "/p/score/1", "/p/bucket/1", "/p/video/1", "/style", "/player-layouts",
         "/guide/youtube-android", "/experiments/audio-timing", "/experiments/drum-slowdown"]
WATCH = """document.addEventListener("securitypolicyviolation", e =>
  (window.refused ??= []).push(`${e.violatedDirective} ${e.blockedURI} ${e.sourceFile}:${e.lineNumber}`));"""
NOTE = ('<note><unpitched><display-step>C</display-step><display-octave>5</display-octave></unpitched>'
        '<duration>1</duration><type>quarter</type></note>')
SCORE = f"""<?xml version="1.0" encoding="UTF-8"?><score-partwise version="4.0"><part-list>
<score-part id="P1"><part-name>Percussion</part-name></score-part></part-list><part id="P1">
<measure number="1"><attributes><divisions>1</divisions><time><beats>4</beats><beat-type>4</beat-type></time>
<clef><sign>percussion</sign></clef></attributes>{NOTE * 4}</measure>
<measure number="2">{NOTE * 4}</measure></part></score-partwise>"""
# What the page uses of YouTube's player, with every call written down
YOUTUBE = """window.calls = []; window.YT = {PlayerState: {PLAYING: 1, PAUSED: 2, BUFFERING: 3, ENDED: 0},
  Player: class { constructor(el, o) { this.o = o; this.t = 0; window.yt = this;
      setTimeout(() => window.hold || o.events.onReady());
      const f = document.createElement("iframe"); f.src = "https://www.youtube.com/embed/" + o.videoId; el.replaceWith(f); }
    say(state) { this.o.events.onStateChange({data: state}); }
    seekTo(t) { calls.push(`seek ${Math.round(t)}`); this.t = t; }
    cueVideoById(id, t) { calls.push(`cue ${Math.round(t)}`); this.t = t; }
    playVideo() { calls.push("play"); this.say(1); } pauseVideo() { calls.push("pause"); this.say(2); }
    getCurrentTime() { return this.t; } setVolume() {} destroy() {} }}; onYouTubeIframeAPIReady();"""

root = Path(tempfile.mkdtemp())
bucket = Path(tempfile.mkdtemp())
for name in ("score", "bucket", "video"):
    stems = root / name / "1/stems/htdemucs/source"
    stems.mkdir(parents=True)
    (root / name / "1/beats.json").write_text(json.dumps(
        {"times": [i / 2 for i in range(40)], "positions": [i % 4 + 1 for i in range(40)]}))
    (root / name / "1/pipeline.log").write_text("== done ==\n")
tone = root / "score/1/source.ogg"
subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=d=20", "-c:a", "libopus", str(tone)], check=True)
for name in ("score", "video"):
    for path in ("source.ogg", "stems/htdemucs/source/drums.ogg", "stems/htdemucs/source/no_drums.ogg"):
        if not (root / name / "1" / path).exists():
            shutil.copy(tone, root / name / "1" / path)
for path in ("source.ogg", "stems/htdemucs/source/drums.ogg", "stems/htdemucs/source/no_drums.ogg"):
    (root / "bucket/1" / path).touch()  # the cloud's stand-in: the audio stays in the bucket
    (bucket / "results/bucket/1" / path).parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(tone, bucket / "results/bucket/1" / path)
(root / "video/1/source-url.txt").write_text("https://youtu.be/aqz-KE-bpKQ\n")  # Big Buck Bunny
adtof = root / "score/1/adtof"
adtof.mkdir()
(adtof / "events.json").write_text('{"events": []}')
(adtof / "score.musicxml").write_text(SCORE)
(adtof / "feedback.json").write_text(json.dumps({"1:0": {"labels": ["extra note"], "text": "said before"}}))
shutil.copy(tone, adtof / "sonification.ogg")


class Bucket(SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")  # as the real one lets this site in
        super().end_headers()

    def log_message(self, *args):
        pass


httpd = ThreadingHTTPServer(("127.0.0.1", 0), partial(Bucket, directory=str(bucket)))
threading.Thread(target=httpd.serve_forever, daemon=True).start()
store = f"http://localhost:{httpd.server_port}"
s3 = SimpleNamespace(meta=SimpleNamespace(endpoint_url=store), generate_presigned_url=lambda op, Params, ExpiresIn:
                     f"{store}/{Params['Bucket']}/{Params['Key']}")
gate.results_bucket = lambda: (s3, "results")
# started as the cloud's container starts it, but with nothing that rents GPUs
os.environ["S3_ACCESS_KEY"] = "key"
serve.AppHandler.log_message = lambda *args: None
with socket.create_server(("127.0.0.1", 0)) as free:
    port = free.getsockname()[1]
threading.Thread(target=serve.serve, args=(root, "127.0.0.1", port), daemon=True).start()
app = f"http://localhost:{port}"


def visit(browser, size: str, path: str, script: str | None = YOUTUBE):
    """An open page, the hosts it has asked and what has gone wrong on it."""
    page = browser.new_context(**SIZES[size], permissions=["microphone"]).new_page()
    page.hosts, page.errors = set(), []
    page.on("request", lambda r: page.hosts.add(urlparse(r.url).netloc))
    page.on("pageerror", lambda e: page.errors.append(str(e)))
    page.add_init_script(WATCH)
    if script is not None:
        page.context.route("https://www.youtube.com/**", lambda route: route.fulfill(
            content_type="text/javascript" if "api" in route.request.url else "text/html", body=script))
    page.goto(app + path)
    return page


def fine(page, *hosts: str) -> None:
    refused = page.evaluate("window.refused ?? []")
    others = page.hosts - {urlparse(app).netloc, urlparse(store).netloc, "", *hosts}
    assert not refused and not page.errors and not others, (page.url, refused, page.errors, others)


def shot(page, name: str) -> None:
    if SHOTS:
        SHOTS.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=SHOTS / f"{name}.png", full_page=True)


def every_page(browser) -> None:
    with urlopen(app) as r:  # browsers must keep to HTTPS on the public site
        assert r.headers["Strict-Transport-Security"] == "max-age=31536000", r.headers
    for size in SIZES:
        for path in PAGES:
            page = visit(browser, size, path)
            page.wait_for_timeout(1000)  # it builds itself; audio may stay open, so never idle
            asks = page.evaluate("getComputedStyle(document.body).fontFamily.includes('Alegreya')")
            assert not asks or page.evaluate("document.fonts.load('17px \"Alegreya Sans\"').then(f => f.length)"), path
            fine(page)
            shot(page, f"{size}{path.replace('/', '-')}")
            page.context.close()
        print(f"ok  {size}: {len(PAGES)} pages in their own fonts, nothing refused, no other host asked")


def score(browser) -> None:
    for size in SIZES:
        page = visit(browser, size, "/p/score/1")
        if size == "phone":
            page.click('.mtabs button:has-text("Score")')
        page.wait_for_selector(".score svg g.measure")
        assert page.locator(".score g.measure").count() == 2
        width = page.evaluate("""async () => {  // the later size wins, whichever is drawn last
          const app = document.getElementById("app"), one = renderScores(app);
          SCORE_SCALE = 90; await Promise.all([one, renderScores(app)]);
          return document.querySelector(".score svg").getAttribute("width"); }""")
        assert width == page.evaluate("""renderScores(document.getElementById("app")).then(
          () => document.querySelector(".score svg").getAttribute("width"))"""), width
        assert not page.locator(".score .has-fb, .score .fb").count()
        asked = []
        page.on("dialog", lambda d, asked=asked: (asked.append(d.type), d.accept(PASSWORD)))
        page.click(".tabpanel.active .comment-toggle")
        page.locator(".score g.note .notehead").first.click(force=True)
        page.wait_for_selector("#fbmenu")
        assert "said before" in page.eval_on_selector("#fbmenu", "m => m.querySelector('textarea').value")
        assert asked == ["prompt"], asked
        shot(page, f"{size}-comment")
        page.click('#fbmenu [data-act="cancel"]')
        for link in ("feedback.json", "pipeline.log"):
            assert page.locator(f'a[href$="/{link}"]').count(), link
        fine(page)
        print(f"ok  {size}: the score is drawn; opening a comment asks for the password, then shows it")

        for redraw in ("location.reload()", "renderScores(document.getElementById('app'))"):  # as zooming does
            page.route("**/feedback.json", lambda route: route.fulfill(status=503))
            with page.expect_response("**/feedback.json"):
                page.evaluate(redraw)
            if "reload" in redraw:
                if size == "phone":
                    page.click('.mtabs button:has-text("Score")')
                page.wait_for_selector(".score svg g.measure")
                page.click(".tabpanel.active .comment-toggle")
            with page.expect_event("dialog"):
                page.locator(".score g.note .notehead").first.click(force=True)
            assert asked.pop() == "alert" and asked == ["prompt"] and not page.query_selector("#fbmenu"), asked
            page.unroute("**/feedback.json")
            page.locator(".score g.note .notehead").first.click(force=True)
            page.wait_for_selector("#fbmenu")
            assert "said before" in page.eval_on_selector("#fbmenu", "m => m.querySelector('textarea').value")
            page.click('#fbmenu [data-act="cancel"]')
        page.context.close()
        print(f"ok  {size}: comments that cannot be loaded are not opened as empty; the next try shows them")
    page = visit(browser, "computer", "/p/score/1")
    page.on("dialog", lambda d: d.accept(PASSWORD))
    page.wait_for_selector("[data-piece=adtof] practice-audio", state="attached")
    page.evaluate("(window.row = document.querySelector('[data-piece=adtof] practice-audio')).play()")
    until(page, "row.currentTime > .5")
    page.click("#gear-btn")
    page.click("#gearmenu button")
    until(page, "document.querySelector('#gearmenu a')?.href.endsWith('/pipeline.log')")
    until(page, "document.querySelector('[data-piece=adtof] a[href$=\"/feedback.json\"]')")
    at = page.evaluate("row.currentTime")
    until(page, f"row.isConnected && row.currentTime > {at} + .5", 5000)
    page.context.close()
    print("ok  the gear menu asks for the password, then links the log and the comments, and the music goes on")

    page = browser.new_context(**SIZES["computer"]).new_page()
    page.route("**/verovio-*", lambda route: route.abort())
    page.goto(app + "/p/score/1")
    page.wait_for_selector(".score:has-text('could not be drawn')")
    page.click('.rec-bar [data-action="play"]')
    until(page, "document.querySelector('section[data-song]').recording.current() > .5")
    page.context.close()
    page = visit(browser, "computer", "/p/video/1")
    page.wait_for_selector('.rec-bar [data-action="play"]')
    page.wait_for_timeout(500)
    assert not page.evaluate("'verovio' in window")
    page.context.close()
    print("ok  without Verovio the rest works, and a song without a score does not fetch it")


def record(browser) -> None:
    for song in ("score", "bucket"):
        page = visit(browser, "computer", f"/p/{song}/1")
        page.click('.rec-bar [data-action="record"]')
        page.wait_for_selector(".local-recording.armed")
        page.click('.rec-bar [data-action="play"]')
        until(page, "document.querySelector('section[data-song]').recording.current() > 1")
        page.click('.rec-bar [data-action="play"]')
        until(page, "document.querySelector('section[data-song]').recording.track.segments.length")
        page.click('.rec-bar [data-action="menu"]')
        with page.expect_download() as download:
            page.click('[data-action="download"]')
        assert Path(download.value.path()).read_bytes()[:4] == b"RIFF"
        fine(page)
        assert (urlparse(store).netloc in page.hosts) == (song == "bucket"), page.hosts
        page.context.close()
    print("ok  a recording over the site's or the bucket's audio is made and exported")


SHOW = '[data-action="video"]'
STATE = """() => { const r = document.querySelector('section[data-song]').recording;
  return [r.playing, !!r.videoActive, Math.round(r.current()), document.querySelector('[data-status]').textContent]; }"""


def youtube(browser) -> None:
    page = visit(browser, "computer", "/p/video/1")
    page.click('.rec-bar [data-action="play"]')
    until(page, "document.querySelector('section[data-song]').recording.current() > 2")
    assert page.evaluate(STATE)[:2] == [True, False]
    fine(page)
    print("ok  a song from YouTube plays its downloaded sound without asking YouTube anything")
    shot(page, "youtube-offered")
    page.click(SHOW)
    until(page, "window.calls?.includes('play')")
    playing, active, at, _ = page.evaluate(STATE)
    assert playing and active and page.evaluate("calls") == [f"seek {at}", "play"], (at, page.evaluate("calls"))
    assert not page.is_visible(SHOW) and page.is_visible("backing-video iframe")
    page.click('.rec-bar [data-action="play"]')
    assert page.evaluate("calls.at(-1)") == "pause" and page.evaluate(STATE)[:3] == [False, False, at]
    fine(page, "www.youtube.com")
    page.reload()
    page.wait_for_selector(SHOW)
    assert not page.query_selector("backing-video")
    page.context.close()
    print("ok  YouTube's player takes over at the same place, pauses, and is gone after a reload")

    page = visit(browser, "computer", "/p/video/1")
    page.wait_for_selector(SHOW)
    page.evaluate("document.querySelector('section[data-song]').recording.requestSeek(7)")
    until(page, "Math.round(document.querySelector('section[data-song]').recording.current()) === 7")
    page.evaluate("hold = true")
    page.click(SHOW)
    until(page, "window.yt")
    page.evaluate("yt.o.events.onReady()")
    assert page.evaluate("calls") == ["cue 7"], page.evaluate("calls")
    page.click('.rec-bar [data-action="play"]')
    until(page, "calls.at(-1) === 'play'")
    page.evaluate("yt.o.events.onAutoplayBlocked()")
    until(page, "document.querySelector('[data-status]').textContent.includes('Press Play in the YouTube player')")
    assert page.evaluate(STATE)[:2] == [False, False]
    page.evaluate("yt.say(1)")  # pressed there
    until(page, "document.querySelector('section[data-song]').recording.videoActive")
    page.evaluate("yt.o.events.onError()")
    until(page, "document.querySelector('[data-status]').textContent.includes('Using the downloaded audio')")
    assert page.evaluate(STATE)[:2] == [True, False]
    fine(page, "www.youtube.com")
    page.context.close()
    print("ok  paused it waits at the same place; blocked it says what to do; broken it falls back")


def waking(browser) -> None:
    worker = (Path(__file__).parent.parent / "deploy/cloudflare/worker.js").read_text()
    page = browser.new_context().new_page()
    page.route("https://worker.example/", lambda route: route.fulfill(
        body=worker, content_type="text/javascript", headers={"Access-Control-Allow-Origin": "*"}))
    status, headers, body = page.evaluate("""async () => {  // a page load the app does not answer
      const answer = await (await import("https://worker.example/")).default.fetch(
        {headers: {get: () => "navigate"}}, {}, {waitUntil() {}});
      return [answer.status, Object.fromEntries(answer.headers), await answer.text()]; }""")
    assert status == 503 and headers["strict-transport-security"], (status, headers)
    assert headers["content-security-policy"].startswith("default-src 'none'"), headers
    page.add_init_script(WATCH)
    page.route(app + "/", lambda route: route.fulfill(status=status, headers=headers, body=body))
    page.route("**/api/seek", lambda route: route.abort())
    page.goto(app)
    until(page, "document.getElementById('t').textContent === '1 s'")
    assert page.evaluate("getComputedStyle(document.body).display") == "grid"
    assert not page.evaluate("window.refused"), page.evaluate("window.refused")
    page.unroute("**/api/seek")
    page.unroute(app + "/")
    page.wait_for_selector("form")
    page.context.close()
    print("ok  the 'Starting up' page counts, asks for nothing else and gives way to the site")


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=[
            "--autoplay-policy=no-user-gesture-required", "--use-fake-device-for-media-stream",
            "--use-fake-ui-for-media-stream"])
        until_up = time.monotonic() + 20
        while socket.socket().connect_ex(("127.0.0.1", port)) and time.monotonic() < until_up:
            time.sleep(0.05)
        checks = (every_page, score, record, youtube, waking)
        for check in [c for c in checks if c.__name__ in sys.argv] or checks:
            check(browser)
        browser.close()
    print("all of these page-policy checks passed")
