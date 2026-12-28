"""PCM fallback, including real playback with Ogg decoding disabled.

Run on atom: uv run --with playwright python checks/compatible-playback.py
"""

import hashlib
import io
import json
import os
import subprocess
import tempfile
import threading
import wave
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from playwright.sync_api import sync_playwright
from until import until

from drum_transcribe import playback, serve

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    version = root / "song" / "test"
    stems = version / "stems" / "htdemucs" / "source"
    stems.mkdir(parents=True)
    source = version / "source.ogg"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=d=4",
                    "-ac", "2", "-c:a", "libopus", str(source)], check=True)
    encoded = source.read_bytes()
    for stem in ("drums", "no_drums"):
        (stems / f"{stem}.ogg").write_bytes(encoded)
    httpd = ThreadingHTTPServer(("0.0.0.0", 0), partial(serve.AppHandler, root=root))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    app = f"http://localhost:{httpd.server_port}"
    url = app + "/files/song/test/source.ogg?playback=wav"

    with urlopen(url) as response:
        assert response.headers["Content-Type"] == "audio/wav"
        assert response.headers["X-Content-Type-Options"] == "nosniff"
        assert "sandbox" in response.headers["Content-Security-Policy"]
        wav = response.read()
    with wave.open(io.BytesIO(wav)) as audio:
        assert audio.getnframes() == 4 * 48000
        assert audio.getnchannels() == 2
    assert source.read_bytes() == encoded
    with patch.object(playback.subprocess, "run", side_effect=AssertionError("cache miss")):
        assert urlopen(url).read() == wav
    print("PASS WAV fallback: full duration, stereo, sandboxed; original unchanged; cached")

    aac_url = url.replace("playback=wav", "playback=m4a")
    with urlopen(aac_url) as response:
        assert response.headers["Content-Type"] == "audio/mp4"
        aac = response.read()
    with urlopen(Request(aac_url, headers={"Range": "bytes=0-1"})) as response:
        assert response.status == 206 and response.read() == aac[:2]
        assert response.headers["Content-Range"] == f"bytes 0-1/{len(aac)}"
    with patch.object(playback.subprocess, "run", side_effect=AssertionError("cache miss")):
        assert urlopen(aac_url).read() == aac
    assert source.read_bytes() == encoded
    print("PASS native AAC playback: correct media type, cached, byte ranges; original unchanged")

    webm_url = url.replace("playback=wav", "playback=webm")
    with urlopen(webm_url) as response:
        assert response.headers["Content-Type"] == "audio/webm"
        webm = response.read()
    # The Opus packets are copied, not re-encoded: decoded samples stay identical.
    def pcm(data):
        return subprocess.check_output(["ffmpeg", "-v", "error", "-i", "pipe:0",
                                        "-f", "s16le", "-"], input=data)
    assert pcm(webm) == pcm(encoded)
    with urlopen(Request(webm_url, headers={"Range": "bytes=0-1"})) as response:
        assert response.status == 206 and response.read() == webm[:2]
    print("PASS WebM rewrap: exact decoded samples and byte-range playback")

    # Empty cloud stand-ins fetch only the validated key through the bucket SDK.
    source.write_bytes(b"")
    class Bucket:
        calls = 0

        def get_object(self, **args):
            assert args == {"Bucket": "test", "Key": "song/test/source.ogg"}
            self.calls += 1
            return {"ContentLength": len(encoded), "Body": io.BytesIO(encoded)}

    bucket = Bucket()
    with patch.object(playback.gate, "results_bucket", return_value=(bucket, "test")):
        assert urlopen(url).read() == wav
        assert bucket.calls == 1
    source.write_bytes(encoded)
    print("PASS changed source invalidates cache; cloud stand-in uses the correct bucket key")

    (version / "evil.html").write_text("<script>alert(1)</script>")
    (version / "other.ogg").write_bytes(encoded)
    outside = root / "outside.ogg"
    outside.write_bytes(encoded)
    (version / "source.opus").symlink_to(outside)
    for name in ("evil.html", "other.ogg", "source.opus", "missing.ogg"):
        try:
            urlopen(app + f"/files/song/test/{name}?playback=wav")
        except HTTPError as error:
            assert error.code == 404, (name, error.code)
        else:
            raise AssertionError(name)
    (version / "source.flac").write_text("#EXTM3U\nhttp://127.0.0.1/private\n")
    try:
        urlopen(app + "/files/song/test/source.flac?playback=wav")
    except HTTPError as error:
        assert error.code == 503
    else:
        raise AssertionError("playlist accepted")
    (version / "source.flac").unlink()
    (version / "source.opus").unlink()
    print("PASS unrelated files, symlinks and disguised playlists rejected")

    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
        for reject_ogg in (True, False):
            page = browser.new_page(viewport={"width": 1280, "height": 900})
            requests = []
            page.on("request", lambda r, requests=requests: requests.append(r.url) if "playback=wav" in r.url else None)
            if reject_ogg:
                page.add_init_script("""const decode = AudioContext.prototype.decodeAudioData;
                  AudioContext.prototype.decodeAudioData = function(bytes, ...args) {
                    if (new TextDecoder().decode(bytes.slice(0, 4)) === 'OggS')
                      return Promise.reject(new DOMException('Decoding failed', 'EncodingError'));
                    return decode.call(this, bytes, ...args);
                  };""")
            page.goto(app + "/p/song/test")
            until(page, "document.querySelector('section[data-song=test]')?.recording")
            result = page.evaluate("""async () => {
              const r = document.querySelector('section[data-song=test]').recording;
              const results = [];
              for (const key of ['drumless', 'drums', 'src']) {
                await r.requestBacking(key, true);
                await new Promise(resolve => setTimeout(resolve, 300));
                const data = new Float32Array(r.backingMeter.fftSize);
                r.backingMeter.getFloatTimeDomainData(data);
                results.push({key, selected:r.selected, playing:r.playing,
                  position:r.current(), peak:Math.max(...data.map(Math.abs)), duration:r.duration});
                await r.pause();
              }
              return {results, identity:r.sourceIdentity};
            }""")
            assert result["identity"] == "sha256:" + hashlib.sha256(encoded).hexdigest(), result
            for item in result["results"]:
                assert item["key"] == item["selected"] and item["playing"], item
                assert item["position"] > .1 and item["peak"] > .01, item
                assert abs(item["duration"] - 4) < .02, item
            assert bool(requests) == reject_ogg, requests
            print("PASS", "Ogg rejected" if reject_ogg else "native Ogg", json.dumps(result))
            if os.environ.get("PLAYBACK_SCREENSHOT") and reject_ogg:
                page.screenshot(path=os.environ["PLAYBACK_SCREENSHOT"], full_page=True)
            if not reject_ogg:
                handover = page.evaluate("""async () => {
                  const section = document.querySelector('section[data-song=test]');
                  const p = section.practice, r = section.recording;
                  await p.play(0);
                  await r.requestBacking('drums', true);
                  const oldOnly = r.playing && !p.playing && p.main.paused && p.drums.paused;
                  await p.play(0);
                  const newOnly = p.playing && !r.playing;
                  p.pause();
                  return {oldOnly, newOnly};
                }""")
                assert handover == {"oldOnly": True, "newOnly": True}, handover
                print("PASS old and new players pause each other, including practice recovery timer")
                loading = Path(__file__).with_name("recording-loading.js").read_text()
                print("PASS recording loading regressions", page.evaluate(loading.replace("taustanauha", "test")))
            page.close()
        browser.close()
    httpd.shutdown()
