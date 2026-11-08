"""Demucs overlap-add and continuous AAC encoding for early practice playback.

The algorithm was compared with Demucs in trials/progressive-playback/service.py.
Only the part before the next overlapping segment is final and may be published.
"""

import json
import os
import subprocess
import threading
import time
from concurrent.futures import ThreadPoolExecutor


class Stream:
    """One encoder per track: published pieces concatenate to one MP4 file."""

    def __init__(self):
        self.process = subprocess.Popen(
            ["ffmpeg", "-v", "error", "-f", "f32le", "-ar", "44100", "-ac", "2",
             "-i", "pipe:0", "-ar", "48000", "-c:a", "aac", "-b:a", "128k",
             "-movflags", "empty_moov+default_base_moof", "-frag_duration", "1000000",
             "-f", "mp4", "pipe:1"],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.data, self.lock = bytearray(), threading.Lock()
        self.reader = threading.Thread(target=self.read, daemon=True)
        self.reader.start()

    def read(self):
        assert self.process.stdout is not None
        while data := os.read(self.process.stdout.fileno(), 65536):
            with self.lock:
                self.data.extend(data)

    def write(self, pcm):
        import numpy as np

        assert self.process.stdin is not None
        self.process.stdin.write(np.ascontiguousarray(pcm.T, dtype=np.float32).tobytes())
        self.process.stdin.flush()

    def take(self):
        time.sleep(0.1)
        with self.lock:
            data = bytes(self.data)
            self.data.clear()
        return data

    def close(self):
        assert self.process.stdin is not None
        self.process.stdin.close()
        self.reader.join(timeout=120)
        if self.process.wait(timeout=120):
            raise RuntimeError("AAC encoding failed")
        return self.take()

    def abort(self):
        if self.process.poll() is None:
            self.process.kill()
        self.process.wait()
        self.reader.join(timeout=5)


def pieces(model, wav):
    import torch  # ty: ignore[unresolved-import]
    from demucs.apply import TensorChunk, apply_model  # ty: ignore[unresolved-import]

    ref = wav.mean(0)
    mean, std = ref.mean(), ref.std() + 1e-8
    mix = ((wav - mean) / std)[None]
    size, segment = mix.shape[-1], int(model.samplerate * model.segment)
    stride = int(0.75 * segment)
    weight = torch.cat([torch.arange(1, segment // 2 + 1, device=wav.device),
                        torch.arange(segment - segment // 2, 0, -1, device=wav.device)])
    weight = weight / weight.max()
    output = torch.zeros(1, len(model.sources), 2, size, device=wav.device)
    total = torch.zeros(size, device=wav.device)
    drums = model.sources.index("drums")
    others = [i for i in range(len(model.sources)) if i != drums]
    for offset in range(0, size, stride):
        part = apply_model(model, TensorChunk(mix, offset, segment), shifts=0, split=False)
        length = part.shape[-1]
        output[..., offset:offset + length] += weight[:length] * part
        total[offset:offset + length] += weight[:length]
        end = min(offset + stride, size)
        final = output[0, :, :, offset:end] / total[offset:end] * std + mean
        yield end / model.samplerate, final[drums].clamp(-0.99, 0.99), final[others].sum(0).clamp(-0.99, 0.99)


def render(source, directory, grants, put):
    """Write final WAVs and publish paired pieces before their manifest entry."""
    import soundfile  # ty: ignore[unresolved-import]
    import torch  # ty: ignore[unresolved-import]
    from demucs.audio import AudioFile  # ty: ignore[unresolved-import]
    from demucs.pretrained import get_model  # ty: ignore[unresolved-import]

    device = "cuda" if torch.cuda.is_available() else "cpu"
    model = get_model("htdemucs").models[0].to(device)
    model.eval()
    wav = AudioFile(source).read(streams=0, samplerate=model.samplerate, channels=2).to(device)
    duration = wav.shape[-1] / model.samplerate
    streams = {name: Stream() for name in ("drums", "no_drums")}
    target = directory / "htdemucs" / "source"
    target.mkdir(parents=True, exist_ok=True)
    writers = {name: soundfile.SoundFile(target / f"{name}.wav", "w", samplerate=44100,
                                        channels=2, subtype="FLOAT") for name in streams}
    manifest = {"id": grants["id"], "duration": duration, "count": 0, "made": 0,
                "type": 'audio/mp4; codecs="mp4a.40.2"', "done": False}
    previous = None

    def publish(data, made, done=False):
        index = int(manifest["count"])
        if index >= len(grants["drums"]):
            return  # keep making the full files when a duration estimate was short
        for name in streams:
            put(grants[name][index], data[name], "audio/mp4")
        manifest.update(count=index + 1, made=made, done=done)
        put(grants["manifest"], json.dumps(manifest).encode(), "application/json")

    try:
        with torch.no_grad(), ThreadPoolExecutor(max_workers=1) as uploads:
            for made, drums, music in pieces(model, wav):
                if previous:
                    previous.result()
                for name, pcm in (("drums", drums), ("no_drums", music)):
                    samples = pcm.cpu().numpy()
                    writers[name].write(samples.T)
                    streams[name].write(samples)
                data = {name: stream.take() for name, stream in streams.items()}
                previous = uploads.submit(publish, data, made)
            if previous:
                previous.result()
            publish({name: stream.close() for name, stream in streams.items()}, duration, True)
    finally:
        for writer in writers.values():
            writer.close()
        for stream in streams.values():
            stream.abort()
