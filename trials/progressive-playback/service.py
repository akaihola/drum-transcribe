"""Trial for task 33 (docs/progressive-playback-trial.md): the separation
service's Demucs, handing out the drums and drumless tracks in pieces.

Demucs works through a song in 7.8 s segments that overlap by a quarter;
once a segment is done, everything before the next one's start is final.
`separate` runs Demucs' own loop (apply_model with split=True, on the one
model htdemucs is made of) and yields each final stretch at once. `Stream`
encodes a track with one ffmpeg that runs for the whole song, so its pieces
are byte ranges of one continuous file: a player appends them in order and
the decoder never sees a join.

    py service.py demucs SONG OUT    # Demucs in pieces, timed; pieces in OUT
    py service.py check SONG         # the same sound as Demucs' own loop?
    py service.py tones OUT          # the browser trial's test tracks (numpy, ffmpeg)
(py: Python with the separation service's packages; the doc's details.)
"""

import itertools
import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

import numpy as np

SR = 44100  # Demucs' rate
STRIDE = int(0.75 * int(SR * 7.8)) / SR  # 5.85 s: a segment less its overlap
TYPES = {  # format: (ffmpeg muxer, encoder, MSE type); fragments of about 1 s
    "webm": ("webm", ["-c:a", "libopus", "-b:a", "220k", "-cluster_time_limit", "1000"],
             'audio/webm; codecs="opus"'),
    "mp4opus": ("mp4", ["-c:a", "libopus", "-b:a", "220k"], 'audio/mp4; codecs="opus"'),
    "mp4aac": ("mp4", ["-c:a", "aac", "-b:a", "256k"], 'audio/mp4; codecs="mp4a.40.2"'),
}
FRAGMENTS = ["-movflags", "empty_moov+default_base_moof", "-frag_duration", "1000000"]


class Stream:
    """One track, encoded while it is made: write() sound, take() new bytes."""

    def __init__(self, fmt: str):
        mux, codec, _ = TYPES[fmt]
        self.p = subprocess.Popen(
            ["ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "pipe:0",
             "-ar", "48000", *codec, *(FRAGMENTS if mux == "mp4" else []), "-f", mux, "pipe:1"],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self.out, self.lock = bytearray(), threading.Lock()
        self.reader = threading.Thread(target=self._read, daemon=True)
        self.reader.start()

    def _read(self):
        assert self.p.stdout
        while b := self.p.stdout.read1(1 << 16):
            with self.lock:
                self.out += b

    def write(self, pcm: np.ndarray) -> None:  # (2, n) float
        assert self.p.stdin
        self.p.stdin.write(np.ascontiguousarray(pcm.T, np.float32).tobytes())
        self.p.stdin.flush()

    def take(self) -> bytes:
        time.sleep(0.2)  # the encoder's few milliseconds for what was just written
        with self.lock:
            b = bytes(self.out)
            self.out.clear()
        return b

    def close(self) -> bytes:
        assert self.p.stdin
        self.p.stdin.close()
        self.reader.join()
        self.p.wait()
        return self.take()


def separate(model, wav):
    """(seconds final, drums, no_drums) after each segment: the sums of
    demucs.apply.apply_model(split=True, shifts=0), the last stretch at once."""
    import torch as th  # ty: ignore[unresolved-import]
    from demucs.apply import TensorChunk, apply_model  # ty: ignore[unresolved-import]

    ref = wav.mean(0)
    mean, std = ref.mean(), ref.std() + 1e-8  # as demucs.api: from the whole recording
    mix = ((wav - mean) / std)[None]
    n, seg = mix.shape[-1], int(model.samplerate * model.segment)
    stride = int(0.75 * seg)
    weight = th.cat([th.arange(1, seg // 2 + 1), th.arange(seg - seg // 2, 0, -1)])
    weight = weight / weight.max()
    out, total = th.zeros(1, len(model.sources), 2, n), th.zeros(n)
    d = model.sources.index("drums")
    rest = [i for i in range(len(model.sources)) if i != d]
    done = 0
    for offset in range(0, n, stride):
        y = apply_model(model, TensorChunk(mix, offset, seg), shifts=0, split=False)
        k = y.shape[-1]
        out[..., offset:offset + k] += weight[:k] * y
        total[offset:offset + k] += weight[:k]
        end = min(offset + stride, n)
        part = out[0, :, :, done:end] / total[done:end] * std + mean
        # --clip-mode rescale needs the whole track; clamp is the piecewise one
        yield end / SR, part[d].clamp(-0.99, 0.99), part[rest].sum(0).clamp(-0.99, 0.99)
        done = end


def model_and_song(song: str):
    from demucs.audio import AudioFile  # ty: ignore[unresolved-import]
    from demucs.pretrained import get_model  # ty: ignore[unresolved-import]

    model = get_model("htdemucs").models[0]  # a bag of this one model
    model.eval()
    return model, AudioFile(Path(song)).read(streams=0, samplerate=SR, channels=2)


def demucs(song: str, to: str) -> None:
    """The service's work in its order, but beats first and the tracks in
    pieces: each piece written to OUT stands for an upload."""
    import torch as th  # ty: ignore[unresolved-import]

    started = time.monotonic()
    log = lambda what: print(f"{time.monotonic() - started:6.1f} s  {what}", flush=True)
    th.set_num_threads(len(os.sched_getaffinity(0)))  # as the service's OMP_NUM_THREADS
    out = Path(to)
    out.mkdir(parents=True, exist_ok=True)
    wav_path = out / "beats.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", song, "-ac", "1", str(wav_path)], check=True)
    from beat_this.inference import File2Beats  # ty: ignore[unresolved-import]

    beats, downbeats = File2Beats(checkpoint_path="final0", device="cpu", dbn=False)(str(wav_path))
    log(f"beat grid: {len(beats)} beats, {len(downbeats)} bars")
    model, wav = model_and_song(song)
    log(f"model and song loaded: {wav.shape[-1] / SR:.1f} s of music")
    streams = {name: Stream("webm") for name in ("drums", "no_drums")}

    def upload(i: int, made: float) -> None:
        for name, s in streams.items():
            (out / f"{name}.{i:03d}.webm").write_bytes(b := s.take())
        log(f"piece {i} up: made to {made:.1f} s ({len(b) // 1000} kB drumless)")

    with th.no_grad():
        for i, (made, drums, no_drums) in enumerate(separate(model, wav)):
            streams["drums"].write(drums.numpy())
            streams["no_drums"].write(no_drums.numpy())
            # beside Demucs' next segment, as a service's upload would run
            (up := threading.Thread(target=upload, args=(i, made))).start()
    up.join()
    for name, s in streams.items():
        (out / f"{name}.last.webm").write_bytes(s.close())
    log("done")


def check(song: str) -> None:
    """The pieces against Demucs' own loop, on the song's first 40 s."""
    import torch as th  # ty: ignore[unresolved-import]
    from demucs.apply import apply_model  # ty: ignore[unresolved-import]

    model, wav = model_and_song(song)
    wav = wav[:, :40 * SR]
    with th.no_grad():
        pieces = th.cat([p[2] for p in separate(model, wav)], -1)
        ref = wav.mean(0)
        mean, std = ref.mean(), ref.std() + 1e-8
        whole = apply_model(model, ((wav - mean) / std)[None], shifts=0, split=True)[0] * std + mean
    whole = whole[[i for i, s in enumerate(model.sources) if s != "drums"]].sum(0).clamp(-0.99, 0.99)
    print(f"drumless track, pieces vs whole: largest difference {(pieces - whole).abs().max():.2e}"
          f" (the track peaks at {whole.abs().max():.2f})")


def tones(to: str) -> None:
    """Test tracks (90 s): the drumless one a 440 Hz tone, the drums 2 kHz
    blips, the original a 330 Hz tone. Each has a 30 ms mark
    every 2 s (at 1 s, 3 s, ...): the tones at half loudness, a blip in the
    drums. So any silence heard is a gap.
    In pieces of 5.85 s, each format cut from one continuous encoding; as
    short Ogg files encoded one by one; whole, as the player has them now."""
    out = Path(to)
    t = np.arange(90 * SR) / SR
    near = np.abs((t - 1) % 2 - 1) - 1  # 0 at a mark: the distance to it, negative
    shape = np.clip((near + 0.0175) / 0.0025, 0, 1)  # 1 within 15 ms, 2.5 ms edges
    mark = 0.5 - 0.5 * np.cos(np.pi * shape)
    tracks = {"no_drums": 0.3 * np.sin(2 * np.pi * 440 * t) * (1 - mark / 2),
              "drums": 0.3 * np.sin(2 * np.pi * 2000 * t) * mark}
    tracks["source"] = 0.3 * np.sin(2 * np.pi * 330 * t) * (1 - mark / 2)
    cut = [round(i * STRIDE * SR) for i in range(int(90 / STRIDE) + 1)] + [len(t)]
    for name, x in tracks.items():
        x = np.stack([x, x])
        (out / "whole").mkdir(parents=True, exist_ok=True)
        ogg(x, out / "whole" / f"{name}.ogg")
        if name == "source":
            continue
        (out / "files").mkdir(exist_ok=True)
        for i, (a, b) in enumerate(itertools.pairwise(cut)):
            ogg(x[:, a:b], out / "files" / f"{name}.{i:03d}.ogg")
        for fmt in TYPES:
            (out / fmt).mkdir(exist_ok=True)
            s = Stream(fmt)
            for i, (a, b) in enumerate(itertools.pairwise(cut)):
                s.write(x[:, a:b])
                (out / fmt / f"{name}.{i:03d}").write_bytes(s.take() + (s.close() if b == len(t) else b""))
    (out / "manifest.json").write_text(json.dumps({
        "piece": STRIDE, "count": len(cut) - 1, "types": {f: v[2] for f, v in TYPES.items()}}))


def ogg(x: np.ndarray, path: Path) -> None:  # as the service: 48 kHz Opus, 220 kbit/s
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2",
                    "-i", "pipe:0", "-ar", "48000", "-c:a", "libopus", "-b:a", "220k", str(path)],
                   input=np.ascontiguousarray(x.T, np.float32).tobytes(), check=True)


if __name__ == "__main__":
    {"demucs": demucs, "check": check, "tones": tones}[sys.argv[1]](*sys.argv[2:])
