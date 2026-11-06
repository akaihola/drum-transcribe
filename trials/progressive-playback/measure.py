"""Plays player.html's trials in Chromium and WebKit and analyses what
reached the speakers (task 33, docs/progressive-playback-trial.md): gaps
and skips at the joins of pieces, the pitch at 85 %, how far the drums
sit from the drumless track, and what is heard when the player switches
between the drumless track and the original.

    uv run --no-project --with numpy python service.py tones TONES
    . ./webkit-env.sh                   # WebKit only, outside the sandbox
    uv run --no-project --with numpy --with "$(grep -E '^playwright[=<>~!]' "$UV_CONSTRAINT")" \
      python measure.py TONES chromium webkit
    ... python measure.py TONES again ENGINE     # analyse saved recordings again
    ... python measure.py TONES serve 8790       # for a phone: http://HOST:8790/player.html?phone
"""

import base64
import io
import json
import re
import sys
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import numpy as np
from playwright.sync_api import sync_playwright

HERE = Path(__file__).parent
GROW = {"speed": 0.85, "feed": 1.2, "secs": 40}  # Scaleway made the tracks 1.2 times faster than the music
RUNS = [  # what, ?fmt=, trial, its settings
    ("whole files (today's player)", "whole", "grow", GROW | {"secs": 30}),
    ("MSE, WebM/Opus pieces", "webm", "grow", GROW),
    ("MSE, MP4/Opus pieces", "mp4opus", "grow", GROW),
    ("MSE, MP4/AAC pieces", "mp4aac", "grow", GROW),
    ("short Ogg files, next on 'ended'", "files", "grow", GROW),
    ("short Ogg files, next 20 ms early", "files&lead=0.02", "grow", GROW),
    ("MSE, WebM/Opus pieces at 125 %", "webm", "grow", GROW | {"speed": 1.25}),
    *[(f"switching, {f} pieces", f, "swap", {"speed": 0.85, "feed": 2, "count": 8,
                                             "jumpAt": 5, "jumpTo": 30, "secs": 28})
      for f in ("webm", "mp4opus", "mp4aac")],
]


class Files(SimpleHTTPRequestHandler):
    """The test tracks and the page, with byte ranges (Chromium can't seek without)."""

    def translate_path(self, path):
        return str(HERE / "player.html") if path.startswith("/player.html") else super().translate_path(path)

    def send_head(self):
        rng = re.fullmatch(r"bytes=(\d+)-(\d*)", self.headers.get("Range", ""))
        path = Path(self.translate_path(self.path))
        if not (rng and path.is_file()):
            return super().send_head()
        data = path.read_bytes()
        a, b = int(rng[1]), min(int(rng[2] or len(data) - 1), len(data) - 1)
        self.send_response(206)
        self.send_header("Content-Type", self.guess_type(str(path)))
        self.send_header("Content-Range", f"bytes {a}-{b}/{len(data)}")
        self.send_header("Content-Length", str(b - a + 1))
        self.end_headers()
        return io.BytesIO(data[a:b + 1])

    def do_POST(self):  # what a phone heard (player.html?phone): saved and analysed
        r = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        heard = np.stack([np.frombuffer(base64.b64decode(d), np.float32) for d in r.pop("data")])
        n = len(list(Path(self.directory).glob("phone-*.npy"))) + 1
        np.save(Path(self.directory) / f"phone-{n}.npy", heard)
        r |= {"what": f"phone, {r['fmt']}", "trial": "grow", "settings": {"speed": 0.85}}
        (Path(self.directory) / f"phone-{n}.json").write_text(json.dumps(r))
        print(json.dumps({"what": r["what"], "ua": r["probe"]["ua"], **analyse(r, heard)}), flush=True)
        self.send_response(204)
        self.end_headers()

    def log_message(self, format, *args):
        pass


def ms_rms(x, rate):  # loudness per millisecond
    n = rate // 1000
    return np.sqrt((x[:len(x) // n * n].reshape(-1, n) ** 2).mean(1))


def spans(mask):  # (starts, ends) of the runs where mask holds
    d = np.diff(np.r_[0, mask.astype(np.int8), 0])
    return np.flatnonzero(d == 1), np.flatnonzero(d == -1)


def grown(rate, music, drums, speed, joins):
    """Gaps, skips, pitch and drift in a recording of the drumless track
    (a 440 Hz tone, at half loudness for 30 ms every 2 s of the song) and
    the drums (2 kHz blips at the same moments); each odd thing at its song
    time and with the nearest join, where a piece ended when it was appended."""
    e = ms_rms(music, rate)
    loud = np.flatnonzero(e > 0.1)
    a, b = loud[0], loud[-1]  # ms: from the first sound to the last
    g0, g1 = spans(e[a:b] < 0.03)
    m0, m1 = spans((e[a:b] > 0.05) & (e[a:b] < 0.15))
    dur, mid = (m1 - m0) / 1000, (a + (m0 + m1) / 2) / 1000
    marks = mid[np.abs(dur - 0.031 / speed) < 0.02]  # WebKit's slow-down smears them more
    song = 1 + 2 * np.r_[0, np.cumsum(np.round(np.diff(marks) * speed / 2))]  # their song times
    def where(t):  # song time and the nearest join (s)
        s = float(np.interp(t, marks, song)) + speed * (min(t - marks[0], 0) + max(t - marks[-1], 0))
        return [round(s, 2), round(min((s - j for j in joins), key=abs), 2) if joins else None]
    spacing = (np.diff(marks) - 2 / speed * np.diff(song) / 2) * 1000
    b0, b1 = spans(ms_rms(drums, rate) > 0.05)
    blips = ((b0 + b1) / 2000)[b1 - b0 >= 10]  # not a blip's crumbs
    drift = [(t - marks[np.abs(marks - t).argmin()]) * 1000 for t in blips]
    x = music[a * rate // 1000:b * rate // 1000]
    seg = x[:4 * rate] * np.hanning(min(len(x), 4 * rate))
    spec = np.abs(np.fft.rfft(seg))
    k = 200 * len(seg) // rate + spec[200 * len(seg) // rate:1000 * len(seg) // rate].argmax()
    y0, y1, y2 = np.log(spec[k - 1:k + 2])
    return {"played_s": round((b - a) / 1000, 1), "song_s": [song[0], song[-1]],
            "pitch_hz": round((k + 0.5 * (y0 - y2) / (y0 - 2 * y1 + y2)) * rate / len(seg), 1),
            "marks": len(marks), "lost_marks": int(np.sum(np.diff(song) > 2)),
            "spacing_ms": [round(spacing.min(), 1), round(spacing.max(), 1)],
            # silences: [song s, from the nearest join s, ms]
            "gaps": [[*where((a + (u + v) / 2) / 1000), int(v - u)] for u, v in zip(g0, g1, strict=True)],
            # marks too early (a skip) or late (a stall or repeat) by over 30 ms
            "skips": [[*where(m), round(v)] for m, v in zip(marks[1:], spacing, strict=True) if abs(v) > 30],
            "drift_ms": [round(min(drift), 1), round(float(np.median(drift)), 1), round(max(drift), 1)]
            if drift else None}


def switched(rate, music, speed):
    """Which tone is heard, 20 ms at a time: the original (330 Hz), the
    drumless track (440 Hz), both, or neither (a gap); and the marks'
    spacing, which shows a jump in the song at a switch."""
    n = rate // 50
    x = music[:len(music) // n * n].reshape(-1, n) * np.hanning(n)
    t = np.arange(n) / rate
    amp = {f: np.abs(x @ np.exp(-2j * np.pi * f * t)) * 4 / n for f in (330, 440)}
    o, d = amp[330] > 0.08, amp[440] > 0.08
    label = np.where(o & d, "both", np.where(o, "original", np.where(d, "drumless", "-")))
    runs, start = [], 0
    for i in range(1, len(label) + 1):
        if i == len(label) or label[i] != label[start]:
            runs.append([str(label[start]), start / 50, (i - start) / 50])
            start = i
    while runs and runs[0][0] == "-":  # before the music starts
        runs.pop(0)
    e = ms_rms(music, rate)
    m0, m1 = spans((e > 0.05) & (e < 0.15))
    dur, mid = (m1 - m0) / 1000, (m0 + m1) / 2000
    marks = mid[np.abs(dur - 0.031 / speed) < 0.02]
    return {"heard": [f"{w} {s:.2f}+{d:.2f}s" for w, s, d in runs],
            "spacing_ms": [[round(m, 2), round(v)] for m, v in zip(marks[1:], (np.diff(marks) - 2 / speed) * 1000,
                                                                  strict=True) if abs(v) > 30]}


def analyse(r: dict, heard: np.ndarray) -> dict:
    events = [f"{t:.1f} {w}" for t, w in r["log"] if "arrives" not in w and not w.startswith("made")]
    if r["trial"] == "swap":
        return {**switched(r["rate"], heard[0], r["settings"]["speed"]), "events": events}
    joins = [float(w.split()[1]) for _, w in r["log"] if w.startswith("made")]
    return {**grown(r["rate"], *heard, r["settings"]["speed"], joins), "events": events}


def run(pw, engine: str, base: str, tones: Path) -> list[dict]:
    kind = getattr(pw, engine)
    browser = kind.launch(**({"args": ["--autoplay-policy=no-user-gesture-required"]}
                             if engine == "chromium" else {}))
    page = browser.new_page()
    page.goto(f"{base}/player.html?fmt=webm")
    page.wait_for_function("window.trial")
    results = [{"engine": engine, "probe": page.evaluate("trial.probe()")}]
    print(json.dumps(results[0]), flush=True)
    for what, fmt, trial, settings in RUNS:
        page = browser.new_page()
        page.on("pageerror", lambda e: print(f"   page error: {e}"))
        page.goto(f"{base}/player.html?fmt={fmt}")
        page.wait_for_function("window.trial")
        page.click("#go")
        rate = page.wait_for_function("window.ready").json_value()
        try:
            r = page.evaluate(f"trial.{trial}({json.dumps(settings)})")
        except Exception as e:  # noqa: BLE001 - e.g. a format the engine refuses
            results.append({"what": what, "error": str(e).splitlines()[0]})
            print(f"{engine:8} {what}: {results[-1]['error']}", flush=True)
            page.close()
            continue
        heard = np.stack([np.frombuffer(base64.b64decode(d), np.float32) for d in r["data"]])
        np.save(tones / f"rec-{engine}-{len(results)}.npy", heard)  # for analysing again
        results.append({"what": what, "trial": trial, "settings": settings, "rate": rate,
                        "log": r["log"], **({"ranges": r["ranges"]} if r.get("ranges") is not None else {})})
        results[-1].update(analyse(results[-1], heard))
        print(f"{engine:8} " + json.dumps({k: v for k, v in results[-1].items() if k not in ("log", "settings")}),
              flush=True)
        page.close()
    browser.close()
    return results


if __name__ == "__main__":
    tones = Path(sys.argv[1])
    if sys.argv[2] == "serve":
        print(json.dumps(json.loads((tones / "manifest.json").read_text())), flush=True)
        ThreadingHTTPServer(("0.0.0.0", int(sys.argv[3])), partial(Files, directory=str(tones))).serve_forever()
    if sys.argv[2] == "again":  # analyse saved recordings again: ... again ENGINE
        saved = json.loads((tones / f"results-{sys.argv[3]}.json").read_text())
        for i, r in enumerate(saved[1:], 1):
            if "trial" in r:
                r.update(analyse(r, np.load(tones / f"rec-{sys.argv[3]}-{i}.npy")))
                print(json.dumps({k: v for k, v in r.items() if k not in ("log", "settings")}))
        sys.exit()
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), partial(Files, directory=str(tones)))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    with sync_playwright() as pw:
        for engine in sys.argv[2:]:
            out = run(pw, engine, f"http://127.0.0.1:{httpd.server_port}", tones)
            (tones / f"results-{engine}.json").write_text(json.dumps(out, indent=1))
