"""The phone flow in an iPhone-sized Chromium (390 × 664 points, touch):
the front page's one field, picking a file, invite links, searching
YouTube (a fake Dallapé) and the used-up allowance; the practice player on generated test tracks (pitch kept when
slowed down, the drums slider, count-in, loop), the wait while the drums
are taken out, the ⋯ menu's downloads, and Your songs coming back with
their place and settings. Needs ffmpeg. With --shots DIR
it saves a screenshot of each screen there.

    uv run --with "$(grep -E '^playwright[=<>~!]' "$UV_CONSTRAINT")" python checks/phone-flow.py [--shots DIR]
"""

import base64
import http.client
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import numpy as np
from playwright.sync_api import sync_playwright

from drum_transcribe import gate, ingest, serve

INVITE = "bodaki-fesupa-lomira-tavedo"
os.environ.update(CREATE_PASSWORDS=gate.hash_password(INVITE) + ":5",
                  TOKEN_SECRET="s3cret", THROTTLE_MAX="3")
gate.keep = gate.forget = lambda *a: None  # no bucket
serve.start_version_job = lambda *a, **k: None  # no pipeline
SHOTS = Path(sys.argv[sys.argv.index("--shots") + 1]) if "--shots" in sys.argv else None
PHONE = {"viewport": {"width": 390, "height": 664}, "device_scale_factor": 2,
         "is_mobile": True, "has_touch": True}

root = Path(tempfile.mkdtemp())
httpd = ThreadingHTTPServer(("127.0.0.1", 0), partial(serve.AppHandler, root=root))
threading.Thread(target=httpd.serve_forever, daemon=True).start()
app = f"http://localhost:{httpd.server_port}"  # Secure cookies work on localhost


def shot(page, name: str) -> None:
    if SHOTS:
        SHOTS.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=SHOTS / f"{name}.png")


def note(page) -> str:
    page.wait_for_selector("form.create .allowance:not([hidden])")
    return " ".join(page.text_content("form.create .allowance").split())


def front_page(browser):
    page = browser.new_context(**PHONE).new_page()
    page.goto(app + "/")
    assert "3 songs left for everyone" in note(page), note(page)
    for name in ("project", "version", "password"):
        assert not page.is_visible(f"input[name={name}]"), f"{name} field on show"
    small = page.evaluate("""[...document.querySelectorAll('form.create :is(button, input)')]
      .filter(e => e.offsetParent && e.type !== 'checkbox' && e.getBoundingClientRect().height < 44)
      .map(e => e.outerHTML.slice(0, 60))""")
    assert not small, small
    shot(page, "1-first-visit")
    print("ok  the front page asks for no names, and every control is at least 44 points")

    page.goto(app + "/?title=Highway%20Star&text=Watch%20https%3A%2F%2Fyoutu.be%2FdQw4w9WgXcQ%20now")
    assert page.input_value("input[name=url]") == "https://youtu.be/dQw4w9WgXcQ"
    assert page.url == app + "/", page.url  # waiting for one tap, not started
    manifest = page.evaluate("fetch('/manifest.webmanifest').then(r => r.json())")
    assert manifest["share_target"]["params"]["text"] == "text" and len(manifest["icons"]) == 2
    print("ok  a link shared from another app waits in the field for one tap")

    page.set_input_files("input[name=file]", files=[
        {"name": "Highway Star.mp3", "mimeType": "audio/mpeg", "buffer": b"x"}])
    page.wait_for_url("**/p/highway-star/1")
    assert (root / "highway-star" / "1" / "upload.mp3").read_bytes() == b"x"
    print("ok  picking a file starts at once, named after the file")


def invite_link(browser):
    context = browser.new_context(**PHONE)
    page = context.new_page()
    page.goto(f"{app}/#invite={INVITE}")
    assert note(page).startswith("Invite accepted: this browser remembers you for a year. "
                                  "Your invite: 5 of 5 songs left"), note(page)
    assert page.url == app + "/", page.url
    assert any(c["name"] == gate.COOKIE for c in context.cookies())
    shot(page, "6-invite-link")
    print("ok  an invite link unlocks this browser and leaves the address")
    page.goto(app + "/#invite=wrong-password-here")  # the server takes a second to refuse
    page.wait_for_function("document.querySelector('form.create .allowance')"
                           ".textContent.startsWith('This invite link did not work')")
    assert page.url == app + "/", page.url
    print("ok  a wrong invite link says so")


FOUND = [{"id": "qmOLtTGvsbM", "title": "Toto - Rosanna <img src=x onerror=window.pwned=1>",
          "channel": "TOTO", "duration": 332},
         {"id": "S-CXfoveDFw", "title": "Toto - Rosanna (40 Tours Around The Sun)",
          "channel": "GIGS", "duration": 493},
         {"id": "3tWts0Nrceg", "title": "Rosanna drum cover", "channel": None, "duration": None}]


class Dallape(BaseHTTPRequestHandler):
    """Dallapé's /api/search answer (~/prg/dallape, docs/audio-contract.md)."""

    def do_GET(self):
        body = json.dumps({"results": FOUND}).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        pass


def search(browser):
    page = browser.new_context(**PHONE).new_page()
    icon = (Path(serve.__file__).parent / "static" / "icon-192.png").read_bytes()
    page.route("https://i.ytimg.com/**", lambda r: r.fulfill(body=icon, content_type="image/png"))
    page.goto(f"{app}/#invite={INVITE}")  # its own allowance: used_up counts the shared one
    assert note(page).startswith("Invite accepted"), note(page)
    page.fill("input[name=url]", "toto rosanna")
    page.get_by_role("button", name="Make drumless track").click()
    page.wait_for_selector("form.create .search-status:has-text('works only on the cloud site')")
    print("ok  without Dallapé (the laptop site) words say plainly that search isn't there")

    dallape = ThreadingHTTPServer(("127.0.0.1", 0), Dallape)
    threading.Thread(target=dallape.serve_forever, daemon=True).start()
    os.environ["DALLAPE_URL"] = f"http://127.0.0.1:{dallape.server_port}"
    titled = []
    check_url, title_of = serve.check_url, serve.title_of
    serve.check_url = lambda url: url  # no DNS here
    serve.title_of = lambda url: titled.append(url) or "Toto - Rosanna"  # YouTube's oEmbed: newcomers.py
    try:
        page.press("input[name=url]", "Enter")  # tap 1: the keyboard's Go, as Make drumless track
        page.wait_for_selector("form.create .hits button")
        page.wait_for_timeout(500)  # time for a planted <img> to fail and fire
        hits = page.eval_on_selector_all("form.create .hits button", "bs => bs.map(b => b.innerText.split('\\n'))")
        assert hits == [[FOUND[0]["title"], "TOTO · 5:32"], [FOUND[1]["title"], "GIGS · 8:13"],
                        ["Rosanna drum cover"]], hits
        assert page.evaluate("window.pwned") is None
        small = page.evaluate("""[...document.querySelectorAll('form.create .hits button')]
          .filter(e => e.getBoundingClientRect().height < 44).length""")
        assert not small, small
        shot(page, "2-search")
        print("ok  words show YouTube's videos as text (a title's <img> stays text), each 44 points or more")
        page.click("form.create .hits button >> nth=0")  # tap 2: the video
        page.wait_for_url("**/p/toto-rosanna/1")
        assert titled == ["https://www.youtube.com/watch?v=qmOLtTGvsbM"], titled
        assert (root / "toto-rosanna" / "1" / "source-url.txt").read_text() == titled[0] + "\n"
        print("ok  a tap on a video starts its drumless track, named after its title: 2 taps from the words")
    finally:
        serve.check_url, serve.title_of = check_url, title_of
        del os.environ["DALLAPE_URL"]
        dallape.shutdown()


def used_up(browser):
    page = browser.new_context(**PHONE).new_page()
    page.goto(app + "/")
    for name in ("b", "c"):  # the third and last shared song of the day
        assert page.evaluate(f"""fetch('/api/upload?filename={name}.mp3',
          {{method: 'PUT', body: 'x'}}).then(r => r.status)""") == 200
    page.reload()
    assert note(page).startswith("Today's free songs are used up"), note(page)
    assert page.is_visible("input[name=password]")
    shot(page, "6-used-up")
    page.fill("input[name=url]", "https://example.org/song.mp3")
    page.get_by_role("button", name="Make drumless track").click()
    page.wait_for_function("document.querySelector('form.create .allowance').textContent"
                           ".includes('used up')")
    assert page.url == app + "/", page.url
    print("ok  when the shared songs are used up, the page says so and asks for a password")


def song(name: str, drumless: bool = True, seconds: int = 30) -> Path:
    """A test song (30 s) at 120 beats a minute, 4 to the bar: the drumless
    track a steady 440 Hz tone, the drums a 2 kHz blip on every beat."""
    vdir = root / name / "1"
    stems = vdir / "stems" / "htdemucs" / "source"
    stems.mkdir(parents=True)
    tone, blips = "0.5*sin(2*PI*440*t)", "0.5*sin(2*PI*2000*t)*lt(mod(t\\,0.5)\\,0.05)"
    for path, expr in [(vdir / "source.ogg", f"{tone}+{blips}"),
                       *([(stems / "no_drums.ogg", tone), (stems / "drums.ogg", blips)] if drumless else [])]:
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"aevalsrc={expr}:s=48000:d={seconds}",
                        "-c:a", "libopus", "-b:a", "96k", str(path)], check=True)
    if drumless:
        (vdir / "beats.json").write_text(json.dumps({"times": [i / 2 for i in range(2 * seconds)],
                                                     "positions": [i % 4 + 1 for i in range(2 * seconds)]}))
    return vdir


RECORD = """async secs => {  // what the player sends to the speakers, without its clicks
  const p = document.querySelector('section[data-song]').practice, chunks = [];
  const sp = p.ctx.createScriptProcessor(4096, 1, 1);
  p.gains.forEach(g => g.connect(sp));
  sp.connect(p.ctx.destination);
  sp.onaudioprocess = e => chunks.push(new Float32Array(e.inputBuffer.getChannelData(0)));
  await new Promise(r => setTimeout(r, secs * 1000));
  p.gains.forEach(g => g.disconnect(sp));
  sp.disconnect();
  const all = new Float32Array(chunks.reduce((n, c) => n + c.length, 0));
  chunks.reduce((o, c) => (all.set(c, o), o + c.length), 0);
  const b = new Uint8Array(all.buffer);
  let s = "";
  for (let i = 0; i < b.length; i += 0x8000) s += String.fromCharCode(...b.subarray(i, i + 0x8000));
  return [p.ctx.sampleRate, btoa(s)];
}"""


def heard(page, secs: float = 2.5) -> tuple[float, float]:
    """(the loudest frequency, the 2 kHz drums' level) of what plays."""
    rate, data = page.evaluate(RECORD, secs)
    x = np.frombuffer(base64.b64decode(data), np.float32)[rate // 2:]
    spec = np.abs(np.fft.rfft(x * np.hanning(len(x))))
    freqs = np.fft.rfftfreq(len(x), 1 / rate)
    return float(freqs[spec.argmax()]), float(spec[np.abs(freqs - 2000) < 30].max() / spec.max())


def state(page) -> dict:
    return page.evaluate("""() => { const p = document.querySelector('section[data-song]').practice;
      return { t: p.main.currentTime, playing: !p.main.paused, gain: p.gains?.[0].gain.value,
               clickedTo: p.clickedTo, anchorOff: p.ctx && Math.abs(p.anchor + p.main.currentTime
                 / p.s.speed - p.ctx.currentTime) }; }""")


def player(browser):
    song("practice-song")
    page = browser.new_context(**PHONE).new_page()
    page.goto(app + "/p/practice-song")
    page.wait_for_selector(".pp-where b")  # the beat grid is in: bar numbers
    assert not page.is_visible(".mtabs") and not page.is_visible(".vpick") and not page.query_selector(".pad")
    assert not page.is_visible("#help-btn") and page.is_visible(".mmore")
    small = page.evaluate("""[...document.querySelectorAll('.pp :is(button, input), .mhead :is(a, button)')]
      .filter(e => e.offsetParent && Math.min(e.getBoundingClientRect().height,
                                              e.getBoundingClientRect().width) < 44)
      .map(e => e.outerHTML.slice(0, 60))""")
    assert not small, small
    print("ok  a song opens as the player: no pads, no tab bar for one tab, controls 44 points or more")

    page.click(".pp-play")
    shown = page.text_content(".pp-where")
    page.wait_for_timeout(1200)
    assert page.text_content(".pp-where") != shown, shown  # the time and bar move while playing
    for _ in range(3):
        page.click('[data-act="slower"]')
    page.wait_for_timeout(500)
    hz, off = heard(page)
    assert abs(hz - 440) < 5, hz
    page.fill(".pp input[type=range]", "1")
    hz, on = heard(page)
    assert abs(hz - 440) < 5 and on > 10 * off, (hz, off, on)
    assert state(page)["anchorOff"] < 0.06, state(page)
    assert page.text_content(".pp label output") == "original"
    print(f"ok  at 85 % the tone stays at {hz:.0f} Hz (pitch kept); the slider brings the drums in")
    page.fill(".pp input[type=range]", "2")  # on past the original: the drums alone
    alone, _ = heard(page)
    assert abs(alone - 2000) < 30 and page.text_content(".pp label output") == "drums only", alone
    page.fill(".pp input[type=range]", "1")
    print("ok  the slider's far end plays the drums alone")

    page.click('[data-act="toggle"]')  # pause
    page.click('[data-act="countIn"]')
    page.evaluate("document.querySelector('section[data-song]').practice.move(4)")  # bar 3
    page.click('[data-act="toggle"]')
    page.wait_for_timeout(700)
    s = state(page)
    assert 2 <= s["t"] < 4 and s["gain"] == 0, s  # bar 2 plays silently under the clicks
    page.wait_for_timeout(2200)
    s = state(page)
    assert s["t"] > 4 and s["gain"] == 1, s
    print("ok  count-in: a bar of clicks with the music silent, then the music from bar 3")

    page.click('[data-act="toggle"]')
    page.evaluate("document.querySelector('section[data-song]').practice.move(0)")
    page.click('[data-act="toggle"]')
    page.wait_for_timeout(1000)
    s = state(page)
    assert s["t"] == 0 and s["clickedTo"] > -1.5, s  # before 0:00 the clicks count alone
    page.wait_for_timeout(1700)
    assert state(page)["t"] > 0.05, state(page)  # a bar at 85 % lasts 2.35 s
    print("ok  count-in before the song's first bar: clicks first, then the music from 0:00")

    # a loop at bar 1 with count-in: every pass counts in before 0:00
    page.click('[data-act="toggle"]')
    page.evaluate("""() => { const p = document.querySelector('section[data-song]').practice;
      p.set({ speed: 1, loop: [1, 2] }); p.move(0); }""")
    page.click('[data-act="toggle"]')
    page.wait_for_timeout(4500)  # 2 s count-in, bar 1 (2 s), then the next count-in
    s = state(page)
    assert s["t"] == 0 and s["gain"] == 0, s
    page.wait_for_timeout(2600)
    s = state(page)
    assert 0.2 < s["t"] < 1.2 and s["gain"] == 1 and s["anchorOff"] < 0.06, s
    print("ok  a loop at bar 1 counts in before every pass, then plays bar 1")
    page.evaluate("document.querySelector('section[data-song]').practice.set({ speed: 0.85, loop: null })")

    page.click('[data-act="countIn"]')
    page.click('[data-act="click"]')
    page.click('[data-act="loop"]')  # the 4 bars around the playhead: bars 1-4
    page.wait_for_timeout(300)
    assert "bars 1–4" in page.text_content('[data-act="loop"]')
    page.evaluate("document.querySelector('section[data-song]').practice.set({loop: [2, 3]})")
    page.evaluate("document.querySelector('section[data-song]').practice.move(3.5)")
    page.wait_for_timeout(1800)
    s = state(page)
    assert 2 <= s["t"] < 4 and s["playing"], s  # bar 2 is 2-4 s: it came round again
    page.click('[data-act="toggle"]')
    page.evaluate("document.querySelector('section[data-song]').practice.set({loop: [5, 9]})")
    page.evaluate("document.querySelector('section[data-song]').practice.move(10.5)")
    shot(page, "4-practice-player")
    print("ok  the loop snaps to 4 bars and comes round again")

    page.click(".mmore")
    href = page.get_attribute('a.frow:has-text("Download drumless track")', "href")
    assert href.endswith("?download=practice-song-1-without-drums.ogg"), href
    shot(page, "4-more-menu")
    c = http.client.HTTPConnection("localhost", httpd.server_port)
    c.request("GET", href)
    r = c.getresponse()
    r.read()
    assert r.getheader("Content-Disposition") == 'attachment; filename="practice-song-1-without-drums.ogg"'
    c.request("GET", href.split("?")[0] + "?download=x%22%0d%0aSet-Cookie:%20a=b.ogg")
    r = c.getresponse()
    r.read()
    assert r.getheader("Content-Disposition") is None and r.getheader("Set-Cookie") is None
    print("ok  ⋯ offers the drumless track as a download that saves")


def slow_network(browser):
    """A jump on a phone-like network (as measured on the live site, 2026-11-06)
    into a part not loaded yet: the drums follow once, instead of restarting
    their seek every few ticks and never arriving."""
    song("long-song", seconds=300)
    page = browser.new_context(**PHONE).new_page()
    cdp = page.context.new_cdp_session(page)
    cdp.send("Network.enable")
    cdp.send("Network.emulateNetworkConditions", {"offline": False, "latency": 300,
                                                  "downloadThroughput": 500_000, "uploadThroughput": 125_000})
    drums = []
    page.on("request", lambda r: r.url.split("?")[0].endswith("/drums.ogg") and drums.append(r.url))
    page.goto(app + "/p/long-song")
    page.wait_for_selector(".pp-where b", timeout=60_000)
    page.click(".pp-play")
    page.wait_for_function("document.querySelector('section[data-song]').practice.main.currentTime > 0.5",
                           timeout=30_000)
    drums.clear()
    page.evaluate("document.querySelector('section[data-song]').practice.move(250)")
    page.wait_for_timeout(10_000)
    s = page.evaluate("""() => { const p = document.querySelector('section[data-song]').practice;
      return { main: p.main.currentTime, drums: p.drums.currentTime, seeking: p.drums.seeking }; }""")
    assert len(drums) < 15 and not s["seeking"] and abs(s["main"] - s["drums"]) < 0.1, (len(drums), s)
    print(f"ok  on a slow network a jump brings the drums along in step ({len(drums)} requests for them)")


def recovery_and_opening(browser):
    """A drum stall must hold the other stem, then resume without chasing it."""
    vdir = song("recovery-song")
    # A detected pickup: the first downbeat is 1.24 s, as in Wasting Love.
    (vdir / "beats.json").write_text(json.dumps({
        "times": [.36 + i * .88 for i in range(33)],
        "positions": [(i + 3) % 4 + 1 for i in range(33)]}))
    context = browser.new_context(**PHONE)
    # Exercise Apple source selection without pretending Chromium is iOS WebKit.
    context.add_init_script("""
      Object.defineProperty(navigator, 'vendor', {get: () => 'Apple Computer, Inc.'});
      Object.defineProperty(navigator, 'platform', {get: () => 'MacIntel'});
      Object.defineProperty(navigator, 'maxTouchPoints', {get: () => 5});
    """)
    page = context.new_page()
    page.goto(app + "/p/recovery-song")
    page.wait_for_function("document.querySelector('section[data-song]')?.practice?.grid")
    page.click(".pp-play")
    page.wait_for_function("document.querySelector('section[data-song]').practice.main.currentTime > 1")
    page.evaluate("""() => {
      window.p = document.querySelector('section[data-song]').practice;
      p.set({drums: 1, speed: 1});
      if (![p.main, p.drums].every(el => el.src.endsWith('?playback=m4a')))
        throw Error('Apple mixer must use AAC, even when WebM decoding is available');
    }""")
    # Inspect the mixed signal, not just AudioParam values or media positions.
    for mix in (0, 1, 2):
        page.evaluate("mix => p.set({drums: mix})", mix)
        hz, drums = heard(page)
        if mix == 0:
            assert abs(hz - 440) < 5 and drums < .001, (mix, hz, drums)
        elif mix == 1:
            assert abs(hz - 440) < 5 and drums > .01, (mix, hz, drums)
        else:
            assert abs(hz - 2000) < 5, (mix, hz, drums)
    print("ok  Apple AAC selection: drumless, mixed, drums-only signals at 100 %")
    page.evaluate("""() => {
      p.set({drums: 1, speed: .85});
      const ready = Object.getOwnPropertyDescriptor(HTMLMediaElement.prototype, 'readyState');
      window.stalled = true;
      Object.defineProperty(p.drums, 'readyState', {get() {return stalled ? 2 : ready.get.call(this)}});
      p.drums.pause();
    }""")
    page.wait_for_function("p.main.paused && p.drums.paused", timeout=3000)
    held = page.evaluate("p.main.currentTime")
    page.wait_for_timeout(1800)
    assert abs(page.evaluate("p.main.currentTime") - held) < .02
    page.evaluate("p.drums.currentTime = Math.max(0, p.main.currentTime - .6); window.stalled = false")
    page.wait_for_function("!p.main.paused && !p.drums.paused && !p.drums.seeking && Math.abs(p.main.currentTime - p.drums.currentTime) < .04")
    hz, drums = heard(page, 4)
    assert abs(hz - 440) < 5 and drums > .01, (hz, drums)
    print(f"ok  AAC pair holds during a drum stall, resumes together, and sounds at 85 % ({hz:.0f} Hz)")
    page.click(".pp-play")
    page.evaluate("p.move(10)")
    page.wait_for_function("!p.main.seeking && !p.drums.seeking")
    box = page.locator('.pp-ruler').bounding_box()
    page.mouse.click(box['x'] + .01, box['y'] + box['height'] / 2)
    page.wait_for_function("!p.main.seeking && p.main.currentTime < .01")
    assert page.evaluate("p.resumeAt") == 0
    page.evaluate("p.move(p.grid.barStart(1))")
    page.wait_for_function("!p.main.seeking && p.main.currentTime > 1")
    page.click('[data-act="back"]')
    page.wait_for_function("!p.main.seeking && p.main.currentTime < .01")
    print("ok  far-left drag and back from bar 1 reach 0:00 despite a later detected downbeat")
    context.close()


def wait(browser):
    vdir = song("waiting-song", drumless=False)
    (vdir / "pipeline.log").write_text(f"{ingest.marker('running pipeline: stems')}\n"
                                       f"{ingest.marker('separating drums stem (Demucs htdemucs)')}\n")
    ingest.RUNNING.add(vdir)
    page = browser.new_context(**PHONE).new_page()
    page.goto(app + "/p/waiting-song")
    page.wait_for_selector(".pp-wait:not([hidden])")
    assert page.text_content(".pp-wait b") == "Taking out the drums"
    assert page.is_enabled(".pp-play") and page.is_disabled(".pp input[type=range]")
    shot(page, "3-the-wait")
    print("ok  while the drums are taken out: one bar, three steps, the original playable")
    assert page.eval_on_selector(".pp-wait i", "i => i.style.width") == "10%"  # fetched: its tenth
    bar = page.eval_on_selector(".pp-wait i + i", "i => i.style.width")
    try:  # the estimate moves with time; the page polls every 2 s
        page.wait_for_function(f"document.querySelector('.pp-wait i + i').style.width !== {bar!r}",
                               timeout=8000)
    except Exception as e:
        raise AssertionError(f"the wait card's bar stayed at {bar}") from e
    print("ok  the wait card's bar: fetching its first tenth, then taking out the drums moves on")
    (vdir / ingest.NOTATION).touch()  # notation asked for: the Score tab joins Practice
    page.reload()
    page.wait_for_selector(".mtabs")
    tabs = page.eval_on_selector_all(".mtabs button:not([hidden])", "bs => bs.map(b => b.textContent.trim())")
    assert tabs == ["Practice", "Score"], tabs
    print("ok  with notation the tab bar shows Practice and Score")
    ingest.RUNNING.discard(vdir)


def your_songs(browser):
    context = browser.new_context(**PHONE)
    page = context.new_page()
    page.goto(app + "/p/practice-song")
    page.wait_for_selector(".pp-where b")
    page.evaluate("""() => { const p = document.querySelector('section[data-song]').practice;
      p.set({ speed: 0.85, drums: 0.5, loop: [5, 9] }); p.move(10.5); }""")
    failed = song("live-take", drumless=False)
    (failed / "pipeline.log").write_text("ERROR: the file has no sound. Pick another.\n")
    waiting = root / "waiting-song" / "1"
    ingest.RUNNING.add(waiting)
    for name in ("waiting-song", "live-take"):
        page.goto(f"{app}/p/{name}")
        page.wait_for_selector(".pp")
    page.goto(app + "/")
    page.wait_for_selector("#mine:not([hidden])")
    rows = page.eval_on_selector_all("#mine .song", "rows => rows.map(r => r.innerText.split('\\n'))")
    assert [r[1] for r in rows] == ["live take", "waiting song", "practice song"], rows
    assert rows[2][2:] == ["bars 5–8 loop · 85 % · drums 50 % · today", "ready"], rows[2]
    assert "min left" in rows[1][-1] and rows[0][2:] == ["the file has no sound. Pick another.", "failed"], rows
    shot(page, "5-your-songs")
    print("ok  Your songs: newest first, ready ones with their loop, speed and drums")

    page.click('#mine .song:has-text("practice song") .play')
    page.wait_for_url(app + "/p/practice-song/1")
    page.wait_for_timeout(1500)
    s = state(page)
    assert s["playing"] and 10.5 < s["t"] < 12 and s["anchorOff"] < 0.06, s
    assert page.evaluate("document.querySelector('section[data-song]').practice.s.loop") == [5, 9]
    print("ok  its ▶ carries on from the same place with the same settings (2 taps from the front page)")
    ingest.RUNNING.discard(waiting)

    os.environ["PHONE_SONGS"] = "mine"
    page.goto(app + "/")
    page.wait_for_selector("#mine:not([hidden])")
    assert not page.is_visible("#projects")
    desktop = browser.new_page(viewport={"width": 1200, "height": 800})
    desktop.goto(app + "/")
    assert desktop.is_visible("#projects")
    del os.environ["PHONE_SONGS"]
    print("ok  PHONE_SONGS=mine: phones list only their own songs, computers everyone's")


def library_versions(browser):
    first = song("library-song")
    for version in ("2", "3"):
        shutil.copytree(first, first.parent / version, dirs_exist_ok=True)
    for width in (390, 1280):
        context = browser.new_context(viewport={"width": width, "height": 760})
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda error, errors=errors: errors.append(str(error)))
        page.goto(app + "/p/library-song/3")
        page.wait_for_selector("#v--3 .pp-where b")
        page.wait_for_function("document.querySelector('#v--3 section').practice.main.readyState >= 3")
        page.evaluate("""() => {
          const p = document.querySelector('#v--3 section').practice;
          p.set({speed: 0.85, drums: 0.5, loop: [5, 9]}); p.move(10.5);
        }""")
        if width == 390:
            page.select_option(".vpick select", "v--1")
        else:
            page.click('.vtabs > .tabbar [data-target="v--1"]')
        page.wait_for_function("document.querySelector('#v--1 section').practice.main.readyState >= 3")
        # Switching versions is enough to add the selected version, without pressing Play.
        keys = page.evaluate("Object.keys(localStorage).filter(k => k.startsWith('practice:')).sort()")
        assert keys == ["practice:library-song/1", "practice:library-song/3"], keys
        page.click("#v--1 .pp-play")
        page.wait_for_function("!document.querySelector('#v--1 section').practice.main.paused")
        page.click("#v--1 .pp-play")
        page.evaluate("""() => {
          const p = document.querySelector('#v--1 section').practice;
          p.set({speed: 0.95, drums: 2, loop: [1, 5]}); p.move(5.5);
        }""")
        page.goto(app + "/")
        page.wait_for_selector("#mine:not([hidden])")
        rows = page.locator("#mine .song .name b").all_text_contents()
        assert rows == ["library song (1)", "library song (3)"], rows
        assert "bars 1–4 loop · 95 % · drums 200 %" in page.locator("#mine .song").first.inner_text()
        shot(page, f"library-versions-{width}")
        for version, speed, drums, loop, position in (
                ("1", 0.95, 2, [1, 5], 5.5), ("3", 0.85, 0.5, [5, 9], 10.5)):
            page.goto(f"{app}/p/library-song/{version}")
            page.wait_for_function(f"document.querySelector('#v--{version} section').practice.main.readyState >= 3")
            page.wait_for_function(f"!document.querySelector('#v--{version} section').practice.main.seeking")
            saved = page.evaluate(f"""() => {{
              const p = document.querySelector('#v--{version} section').practice;
              return {{s: p.s, t: p.main.currentTime}};
            }}""")
            assert saved["s"]["speed"] == speed and saved["s"]["drums"] == drums, saved
            assert saved["s"]["loop"] == loop and abs(saved["t"] - position) < 0.1, saved
        assert not errors, errors
        context.close()
        print(f"ok  library {width}px: selected versions only, newest first; each restores its own settings", flush=True)


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
        checks = (library_versions,) if "--persistence" in sys.argv else (
            front_page, invite_link, search, used_up, player, slow_network,
            recovery_and_opening, wait, your_songs, library_versions)
        for check in checks:
            check(browser)
        browser.close()
    print("all library persistence checks passed" if "--persistence" in sys.argv else "all phone-flow checks passed")
