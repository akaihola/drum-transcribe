"""Hear the player from fetching through original, early and finished audio.

Run on atom with the main environment, Playwright, numpy and ffmpeg.
Uses generated tones and local HTTP only; it never submits a cloud song.
An optional first argument is the directory for phone/desktop screenshots.
"""

import base64
import json
import subprocess
import sys
import tempfile
import threading
import time
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path

import numpy as np
from playwright.sync_api import sync_playwright

from drum_transcribe import serve, streaming
from drum_transcribe.beats import BeatGrid

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "deploy"))
from progressive import Stream

evidence = Path(sys.argv[1]) if len(sys.argv) > 1 else None
if evidence:
    evidence.mkdir(parents=True, exist_ok=True)
root = Path(tempfile.mkdtemp())
version = root / "early-song" / "1"
directory = version / "stream" / "deadbeefcafe"
directory.mkdir(parents=True)
sr = 44100
t = np.arange(30 * sr) / sr
tones = {"source": 0.2 * np.sin(2 * np.pi * 330 * t),
         "no_drums": 0.2 * np.sin(2 * np.pi * 440 * t),
         "drums": 0.2 * np.sin(2 * np.pi * 2000 * t)}
for name, tone in tones.items():
    target = version / ("source.ogg" if name == "source" else name + ".ogg")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(sr),
                    "-ac", "1", "-i", "pipe:0", "-c:a", "libopus", str(target)],
                   input=tone.astype(np.float32).tobytes(), check=True)
    if name == "source":
        continue
    encoder = Stream()
    try:
        for i in range(6):
            pcm = np.stack([tone[i * 5 * sr:(i + 1) * 5 * sr]] * 2)
            encoder.write(pcm)
            data = encoder.take()
            if i == 5:
                data += encoder.close()
            (directory / f"{name}.{i:04d}.m4a").write_bytes(data)
    finally:
        encoder.abort()

metadata = {"id": "deadbeefcafe", "duration": 30, "made": 10, "count": 2,
            "type": streaming.MIME, "done": False}
manifest = version / "stream.json"


def publish(count, made, done=False):
    metadata.update(count=count, made=made, done=done)
    manifest.write_text(json.dumps(metadata))


publish(2, 10)
BeatGrid(np.arange(0, 30, 0.5), np.tile([1, 2, 3, 4], 15)).save(version / "beats.json")
class Handler(serve.AppHandler):
    def do_GET(self):
        # Force finished drums to load before music, as on a real network.
        if self.path.split("?", 1)[0].endswith("/stems/htdemucs/source/no_drums.ogg"):
            time.sleep(0.4)
        super().do_GET()


httpd = ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, root=root))
threading.Thread(target=httpd.serve_forever, daemon=True).start()
url = f"http://localhost:{httpd.server_port}"

record = """async seconds => {
 const p=document.querySelector('section[data-song]').practice;
 const chunks=[], tap=p.ctx.createScriptProcessor(4096,1,1);
 const gains=[...p.gains, ...(p.partial?.gain ? [p.partial.gain] : [])];
 gains.forEach(g=>g.connect(tap));tap.connect(p.ctx.destination);
 tap.onaudioprocess=e=>chunks.push(new Float32Array(e.inputBuffer.getChannelData(0)));
 await new Promise(r=>setTimeout(r,seconds*1000));
 gains.forEach(g=>g.disconnect(tap));tap.disconnect();
 const pcm=new Float32Array(chunks.reduce((n,c)=>n+c.length,0));
 chunks.reduce((n,c)=>(pcm.set(c,n),n+c.length),0);
 const bytes=new Uint8Array(pcm.buffer);let value='';
 for(let i=0;i<bytes.length;i+=32768)value+=String.fromCharCode(...bytes.subarray(i,i+32768));
 return {pcm:btoa(value),sampleRate:p.ctx.sampleRate};
}"""


def sound(page, frequency, seconds=2):
    captured = page.evaluate(record, seconds)
    pcm = np.frombuffer(base64.b64decode(captured["pcm"]), np.float32)
    assert len(pcm) > captured["sampleRate"], "no Web Audio output"
    bins = np.abs(np.fft.rfft(pcm * np.hanning(len(pcm))))
    pitch = np.argmax(bins) * captured["sampleRate"] / len(pcm)
    assert abs(pitch - frequency) < 3, (pitch, frequency)
    windows = pcm[:len(pcm) // 480 * 480].reshape(-1, 480)
    rms = np.sqrt(np.mean(windows ** 2, axis=1))
    assert rms.min() > 0.01, ("gap or silence", float(rms.min()), np.flatnonzero(rms <= 0.01).tolist())
    print(f"ok early audio {pitch:.1f} Hz, no silent 10 ms windows", flush=True)


def check(browser, width):
    manifest.unlink(missing_ok=True)
    source = version / "source.ogg"
    pending = root / "pending.ogg"
    source.rename(pending)
    context = browser.new_context(viewport={"width": width, "height": 760})
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(url + "/p/early-song/1")
    page.wait_for_selector(".pp-play")
    assert page.locator(".pp-play").is_disabled(), "fetching should show a disabled practice transport"
    page.evaluate("window.initialPractice = document.querySelector('section[data-song]').practice")
    pending.rename(source)
    page.evaluate("refreshVersion('1')")
    page.wait_for_function("initialPractice.main.readyState >= 3")
    assert page.evaluate("!initialPractice.partial && !initialPractice.v.stream")
    if width > 640:
        assert page.evaluate("initialPractice.el.parentElement === document.querySelector('section[data-song]')")
    page.evaluate("initialPractice.set({speed:0.85})")
    page.click(".pp-play")
    page.wait_for_function("!initialPractice.main.paused && !initialPractice.main.seeking")
    if evidence:
        page.screenshot(path=str(evidence / f"original-{width}.png"), full_page=True)
    sound(page, 330)
    page.evaluate("initialPractice.move(18)")
    publish(2, 10)
    page.evaluate("refreshVersion('1')")
    page.wait_for_function("initialPractice.partial?.next === 2")
    page.wait_for_selector('[data-act="ready"]:visible')
    assert page.locator('.pp-row input').is_disabled(), "original fallback must not offer an inaudible mix"
    assert "Original at this position" in page.locator('.pp-source').inner_text()
    if evidence:
        page.screenshot(path=str(evidence / f"fallback-{width}.png"), full_page=True)
    sound(page, 330)
    page.click('[data-act="ready"]')
    assert page.evaluate("initialPractice === document.querySelector('section[data-song]').practice && initialPractice.playing")
    page.wait_for_function("document.querySelector('section[data-song]').practice.partial.available")
    if evidence:
        page.screenshot(path=str(evidence / f"early-{width}.png"), full_page=True)
    sound(page, 440)
    # A join around 5 s belongs to one continuous encoding, without silence.
    page.evaluate("document.querySelector('section[data-song]').practice.move(4)")
    page.wait_for_timeout(500)
    sound(page, 440, 2.5)
    page.evaluate("document.querySelector('section[data-song]').practice.set({drums:2})")
    sound(page, 2000)
    page.evaluate("document.querySelector('section[data-song]').practice.move(18)")
    page.wait_for_function("!document.querySelector('section[data-song]').practice.partial.available")
    sound(page, 330)
    publish(6, 30, True)
    page.evaluate("refreshVersion('1')")
    page.wait_for_function("document.querySelector('section[data-song]').practice.partial.next === 6")
    page.wait_for_function("document.querySelector('section[data-song]').practice.partial.available")
    sound(page, 2000)
    stems = version / "stems" / "htdemucs" / "source"
    stems.mkdir(parents=True, exist_ok=True)
    for name in ("drums", "no_drums"):
        (stems / (name + ".ogg")).write_bytes((version / (name + ".ogg")).read_bytes())
    page.evaluate("refreshVersion('1')")
    page.wait_for_function("!!document.querySelector('section[data-song]').practice.v.drumless")
    position = page.evaluate("document.querySelector('section[data-song]').practice.main.currentTime")
    page.click(".pp-play")
    page.wait_for_function("!document.querySelector('section[data-song]').practice.partial")
    # A paused source change must finish loading and seeking before sound is measured.
    page.wait_for_function("""() => {
      const p=document.querySelector('section[data-song]').practice;
      return [p.main,p.drums].every(e=>e.readyState>=3&&!e.seeking)
        && Math.abs(p.main.currentTime-p.drums.currentTime)<0.05;
    }""")
    resumed = page.evaluate("document.querySelector('section[data-song]').practice.main.currentTime")
    assert abs(resumed - position) < 0.2, ("handover lost position", position, resumed)
    page.click(".pp-play")
    page.wait_for_function("""() => {
      const p=document.querySelector('section[data-song]').practice;
      return [p.main,p.drums].every(e=>!e.paused&&!e.seeking&&e.readyState>=3)
        && Math.abs(p.main.currentTime-p.drums.currentTime)<0.05;
    }""")
    sound(page, 2000)
    page.click(".pp-play")
    page.reload()
    page.wait_for_selector(".pp-play")
    page.wait_for_function("document.querySelector('section[data-song]').practice?.main.readyState >= 3")
    assert page.evaluate("""() => {
      const p=document.querySelector('section[data-song]').practice;
      return !p.partial && !!p.v.drumless && p.s.speed===0.85 && p.s.drums===2;
    }""")
    if evidence:
        page.screenshot(path=str(evidence / f"finished-{width}.png"), full_page=True)
    assert not errors, errors
    print(f"ok {width}px: original-only start, live transition, pitch, joins, fallback, final handover and finished reload", flush=True)
    for name in ("drums", "no_drums"):
        (stems / (name + ".ogg")).unlink()
    context.close()


try:
    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
        for width in (390, 1280):
            check(browser, width)
        browser.close()
finally:
    httpd.shutdown()

print("all progressive playback checks passed")
