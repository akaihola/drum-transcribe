"""Reproducible task 35 experiment. Run audio processing on akaihola@atom.

Use --help; timings include file I/O but exclude preview encoding. Never
silently replace a missing algorithm with another one.
"""

import argparse
import hashlib
import importlib.metadata
import itertools
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

import numpy as np
import soundfile as sf  # ty: ignore[unresolved-import]  # atom's audio environment

URL = "https://youtu.be/GZOkyQx3jIw"
START, LENGTH, CONTEXT, RATE, SR = 695, 20, 5, 0.4, 44100
NATIVE_RESULTS: list[dict] = []


def command(args):
    return subprocess.run([str(a) for a in args], check=True, capture_output=True,
                          text=True)


def save_json(path, value):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(value, indent=2) + "\n")
    temporary.replace(path)


def ffmpeg(source, target, *args):
    command(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", source, *args, target])


def prepare(root):
    from drum_transcribe.ingest import _env, _from_dallape  # ty: ignore[unresolved-import]

    recording = root / "recording.bin"
    start = time.perf_counter()
    downloaded = not recording.exists()
    if not recording.exists():
        temporary = recording.with_suffix(".part")
        _from_dallape(temporary, URL, "https://dallape.vempai.men")
        temporary.replace(recording)
    download_seconds = time.perf_counter() - start
    context = root / "context.wav"
    ffmpeg(recording, context, "-ss", START - CONTEXT, "-t", LENGTH + 2 * CONTEXT,
           "-ar", SR, "-ac", 2, "-c:a", "pcm_f32le")
    start = time.perf_counter()
    subprocess.run([sys.executable, "-m", "demucs.separate", "--two-stems", "drums",
                    "--other-method", "add", "--float32", "--shifts", "0",
                    "-n", "htdemucs", "-o", str(root / "separation"), str(context)],
                   env=_env(), check=True)
    elapsed = time.perf_counter() - start
    drums = root / "separation/htdemucs/context/drums.wav"
    for source, name in [(context, "mix"), (drums, "drums")]:
        ffmpeg(source, root / f"{name}.wav", "-ss", CONTEXT, "-t", LENGTH,
               "-c:a", "pcm_f32le")
        data, rate = sf.read(root / f"{name}.wav", always_2d=True)
        assert rate == SR and data.shape == (LENGTH * SR, 2), (name, data.shape, rate)
    save_json(root / "extraction.json", {
        "model": "htdemucs", "shifts": 0, "context_seconds": LENGTH + 2 * CONTEXT,
        "seconds": elapsed, "four_minute_linear_seconds": elapsed * 240 / 30,
        "download_seconds": download_seconds, "source_was_downloaded": downloaded,
        "includes": "one model load, separation and WAV writing; excludes source download",
        "source_sha256": hashlib.sha256(recording.read_bytes()).hexdigest(),
    })


def stretch(data, length, engine):
    if not len(data) or length < 1:
        return np.zeros((max(0, length), 2))
    ratio = length / len(data)
    expected_native = length
    padded = 0
    if engine == "librosa":
        import librosa  # ty: ignore[unresolved-import]  # atom's audio environment
        result = librosa.effects.time_stretch(data.T, rate=1 / ratio).T
    elif engine == "pytsmod-wsola":
        import pytsmod  # ty: ignore[unresolved-import]  # experiment-only dependency
        result = pytsmod.wsola(data.T, ratio).T
    elif engine == "libtsm-hybrid":
        import libtsm  # ty: ignore[unresolved-import]  # experiment-only dependency
        # This reference implementation analyses each channel separately.
        result = np.column_stack([libtsm.hps_tsm(channel, alpha=ratio, Fs=SR).ravel()
                                  for channel in data.T])
    else:
        with tempfile.TemporaryDirectory(prefix="drum-slowdown-") as directory:
            source, output = Path(directory) / "in.wav", Path(directory) / "out.wav"
            # Give short-tail engines enough analysis context, without adding another hit.
            padded = max(0, 4096 - len(data))
            engine_data = np.pad(data, ((0, padded), (0, 0)))
            expected_native = round(len(engine_data) * ratio)
            sf.write(source, engine_data, SR, subtype="FLOAT" if engine != "soundtouch" else "PCM_16")
            if engine.startswith("rubberband"):
                process = command(["rubberband", "-3" if engine.endswith("r3") else "-2",
                                   *([] if engine.endswith("r3") else ["-c", "6"]),
                                   "--time", ratio, source, output])
                if "clipping detected" in (process.stdout + process.stderr).lower():
                    raise ValueError("Rubber Band reported clipping/automatic gain adjustment")
            elif engine == "soundtouch":
                command(["soundstretch", source, output, f"-tempo={(1 / ratio - 1) * 100}"])
            elif engine == "bungee":
                command(["bungee", f"--speed={1 / ratio}", source, output])
            elif engine == "sox":
                command(["sox", source, output, "tempo", "-s", 1 / ratio])
            elif engine == "ffmpeg":
                # Every factor >= 0.5; avoids atempo's sample-skipping mode.
                factors, speed = [], 1 / ratio
                while speed < 0.5:
                    factors.append("atempo=0.5")
                    speed /= 0.5
                factors.append(f"atempo={speed}")
                ffmpeg(source, output, "-af", ",".join(factors), "-c:a", "pcm_f32le")
            else:
                raise ValueError(f"Unknown engine: {engine}")
            result, rate = sf.read(output, always_2d=True)
            assert rate == SR
    NATIVE_RESULTS.append({"frames": len(result), "expected": expected_native,
                           "input_padding": padded, "trimmed": max(0, len(result)-length),
                           "output_padding": max(0, length-len(result))})
    if not len(result) or abs(len(result) - expected_native) > min(SR * 0.15, expected_native * 0.1):
        raise ValueError(f"{engine}: unexpected duration {len(result)/SR:.3f}s, wanted {expected_native/SR:.3f}s before analysis-padding removal")
    # Libraries differ slightly in end padding. Preserve the common timeline.
    return np.pad(result, ((0, max(0, length - len(result))), (0, 0)))[:length]


def detect(data, source, method):
    if method == "aubio":
        output = command(["aubioonset", "-i", source, "-O", "specflux",
                          "-B", 1024, "-H", 256, "-t", 0.3, "-M", 0.05]).stdout
        times = [float(line.split()[0]) for line in output.splitlines() if line.strip()]
    else:
        import librosa  # ty: ignore[unresolved-import]  # atom's audio environment
        times = librosa.onset.onset_detect(y=data.mean(axis=1), sr=SR, hop_length=256,
                                          backtrack=False, units="time").tolist()
    return sorted({round(t * SR) for t in times if 0.01 < t < LENGTH - 0.01})


def refine_onsets(data, candidates):
    """Move strength peaks back to preceding spectral-flux minima for slicing."""
    import librosa  # ty: ignore[unresolved-import]  # atom's audio environment
    if not candidates:
        return []
    envelope = librosa.onset.onset_strength(y=data.mean(axis=1), sr=SR, hop_length=256)
    frames = np.clip(np.rint(np.asarray(candidates) / 256).astype(int), 0, len(envelope)-1)
    backtracked = librosa.onset.onset_backtrack(frames, envelope) * 256
    # An early candidate can precede its local minimum; never jump to an older hit.
    refined = [int(t) if 0.01 * SR < t and 0 <= candidate-t <= .05*SR else candidate
               for candidate, t in zip(candidates, backtracked)]
    return sorted({int(t) for t in refined if 0.01 * SR < t < len(data) - 0.01 * SR})


def sliced(data, onsets, policy, engine="rubberband-r3"):
    """Keep 5 ms pre-attack and 30 ms attack; map actual hits without quantizing."""
    preroll, attack = round(0.005 * SR), round(0.035 * SR)
    boundaries = [0] + [max(0, t - preroll) for t in onsets] + [len(data)]
    targets = [0] + [round(t / RATE) - preroll for t in onsets] + [round(len(data) / RATE)]
    output = np.zeros((targets[-1], 2))
    for i, (begin, end) in enumerate(itertools.pairwise(boundaries)):
        piece = data[begin:end]
        size = targets[i + 1] - targets[i]
        protected = min(attack, len(piece))
        if policy == "silence" or len(piece) <= attack:
            rendered = np.zeros((size, 2))
            rendered[:min(size, len(piece))] = piece[:size]
            # Short fade only at the tail edge; leave the attack untouched.
            fade = min(round(0.003 * SR), max(0, len(piece) - protected))
            if fade:
                rendered[len(piece)-fade:len(piece)] *= np.linspace(1, 0, fade)[:, None]
        elif policy == "tail-stretch":
            tail = stretch(piece[protected:], size - protected, engine)
            blend = min(round(0.005 * SR), len(piece) - protected, len(tail))
            ramp = np.linspace(0, 1, blend)[:, None]
            tail[:blend] = piece[protected:protected+blend] * (1-ramp) + tail[:blend] * ramp
            rendered = np.concatenate((piece[:protected], tail))
        else:
            tail = piece[protected:]
            fade = min(round(0.01 * SR), len(tail) // 3)
            rendered = np.zeros((size, 2))
            rendered[:len(piece)] = piece
            position = len(piece) - fade
            while position < size:
                count = min(len(tail), size - position)
                chunk = tail[:count].copy()
                blend = min(fade, count)
                if blend:
                    ramp = np.linspace(0, 1, blend)[:, None]
                    chunk[:blend] = rendered[position:position+blend] * (1-ramp) + chunk[:blend] * ramp
                rendered[position:position+count] = chunk
                position += max(1, len(tail) - fade)
        # Tiny tail fade into each next slice, outside the protected attack.
        fade = min(round(0.003 * SR), max(0, len(rendered) - protected))
        if fade:
            rendered[-fade:] *= np.linspace(1, 0, fade)[:, None]
        output[targets[i]:targets[i+1]] = rendered
        if i:
            previous_protected = min(attack, boundaries[i] - boundaries[i-1])
            blend = min(round(0.005 * SR), begin, targets[i] - targets[i-1] - previous_protected)
            if blend > 0:
                ramp = np.linspace(0, 1, blend)[:, None]
                previous = output[targets[i]-blend:targets[i]]
                previous[:] = previous * (1-ramp) + data[begin-blend:begin] * ramp
    return output


def render(root):
    drums, rate = sf.read(root / "drums.wav", always_2d=True)
    assert rate == SR and drums.shape == (LENGTH * SR, 2)
    mix = sf.read(root / "mix.wav", always_2d=True)[0]
    input_gain = min(1, 0.5 / max(np.max(np.abs(drums)), np.max(np.abs(mix)), 1e-12))
    drums = (drums * input_gain).astype(np.float32).astype(float)
    manifest: dict[str, Any] = {"source_url": URL, "source_start": START, "input_seconds": LENGTH,
                "rate": RATE, "created": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "host": platform.node(), "platform": platform.platform(),
                "cpu": Path("/proc/cpuinfo").read_text().split("model name", 1)[-1].splitlines()[0].lstrip("\t: "),
                "logical_cpus": os.cpu_count(), "versions": {}, "renders": [], "onsets": {},
                "input_gain": input_gain,
                "onset_review": "Automatic candidate peaks backtracked at most 50 ms to spectral-flux minima; raw and refined maps retained. Not manually verified ground truth.",
                "extraction": json.loads((root / "extraction.json").read_text())}
    manifest.update(json.loads(Path(__file__).with_name("research.json").read_text()))
    manifest["parameters"] = {"sample_rate": SR, "pre_attack_ms": 5, "attack_ms": 30,
                              "tail_fade_ms": 3, "loop_crossfade_max_ms": 10,
                              "max_backtrack_ms": 50, "boundary_crossfade_ms": 5, "engine_min_input_frames": 4096,
                              "timing": "First and repeat passes per method, including internal I/O and final WAV write. Four-minute estimates use 12 times the repeat plus any positive first-pass excess once, onset detection and AAC encoding. First use can include import/JIT startup; this is not a separately isolated cold-start benchmark."}
    for package in ["numpy", "librosa", "soundfile", "demucs", "torch", "pytsmod", "libtsm"]:
        try:
            manifest["versions"][package] = importlib.metadata.version(package)
        except importlib.metadata.PackageNotFoundError:
            manifest["versions"][package] = "not installed"
    for executable, flag in [("rubberband", "--version"), ("soundstretch", "-help"),
                             ("sox", "--version"), ("ffmpeg", "-version"),
                             ("aubioonset", "--help"), ("bungee", "--help")]:
        try:
            result = subprocess.run([executable, flag], capture_output=True, text=True, check=False)
            manifest["versions"][executable] = (result.stdout + result.stderr).strip()[:350]
        except FileNotFoundError:
            manifest["versions"][executable] = "not installed"
    if binary := shutil.which("bungee"):
        manifest["bungee_binary_sha256"] = hashlib.sha256(Path(binary).read_bytes()).hexdigest()
    output = root / "renders"
    output.mkdir(exist_ok=True)

    def attempt(identifier, label, category, function):
        NATIVE_RESULTS.clear()
        start = time.perf_counter()
        row = {"id": identifier, "label": label, "category": category}
        try:
            data = function()
            assert data.ndim == 2 and data.shape[1] == 2 and np.isfinite(data).all()
            sf.write(output / f"{identifier}.wav", data, SR, subtype="FLOAT")
            first_seconds = time.perf_counter() - start
            if category != "reference":
                start = time.perf_counter()
                data = function()
                assert data.ndim == 2 and data.shape[1] == 2 and np.isfinite(data).all()
                sf.write(output / f"{identifier}.wav", data, SR, subtype="FLOAT")
            row.update(seconds=time.perf_counter() - start, duration=len(data) / SR,
                       first_seconds=first_seconds,
                       peak=float(np.max(np.abs(data))),
                       rms=float(np.sqrt(np.mean(data ** 2))), status="processed")
            if NATIVE_RESULTS:
                row["engine_frames"] = {"calls": len(NATIVE_RESULTS),
                    "zero_padded_inputs": sum(r["input_padding"] > 0 for r in NATIVE_RESULTS),
                    "min_native_fraction": min(r["frames"] / r["expected"] for r in NATIVE_RESULTS),
                    "max_output_padding": max(r["output_padding"] for r in NATIVE_RESULTS),
                    "max_trimmed": max(r["trimmed"] for r in NATIVE_RESULTS)}
        except Exception as error:  # noqa: BLE001 - each failure is a visible experiment result
            detail = error.stderr if isinstance(error, subprocess.CalledProcessError) else str(error)
            row.update(status="failed", error=detail[-1600:])
        manifest["renders"].append(row)
        save_json(root / "manifest.json", manifest)
        print(json.dumps(row), flush=True)

    attempt("mix", "Original mix · 1×", "reference", lambda: mix * input_gain)
    attempt("drums", "Extracted drums · 1×", "reference", lambda: drums)
    for engine, label in [("rubberband-r2", "Rubber Band R2 · percussion setting"), ("rubberband-r3", "Rubber Band R3"),
                          ("bungee", "Bungee · open-source engine"),
                          ("soundtouch", "SoundTouch"), ("sox", "SoX WSOLA"),
                          ("ffmpeg", "FFmpeg atempo"), ("librosa", "librosa phase vocoder"),
                          ("pytsmod-wsola", "PyTSMod WSOLA · independent L/R"),
                          ("libtsm-hybrid", "Harmonic/percussive hybrid · independent L/R")]:
        attempt(engine, label, "whole-stretch", lambda e=engine: stretch(drums, round(len(drums)/RATE), e))
    for detector in ["aubio", "librosa"]:
        start = time.perf_counter()
        try:
            raw_hits = detect(drums, root / "drums.wav", detector)
            hits = refine_onsets(drums, raw_hits)
            first_seconds = time.perf_counter() - start
            start = time.perf_counter()
            raw_hits = detect(drums, root / "drums.wav", detector)
            hits = refine_onsets(drums, raw_hits)
            manifest["onsets"][detector] = {"seconds": time.perf_counter() - start,
                                            "first_seconds": first_seconds,
                                            "raw_times": [n / SR for n in raw_hits],
                                            "times": [n / SR for n in hits]}
        except Exception as error:  # noqa: BLE001 - each detector failure is recorded
            manifest["onsets"][detector] = {"error": str(error)}
            for suffix in ["silence", "tail-loop", "tail-stretch-rubberband-r3",
                           "tail-stretch-soundtouch", "tail-stretch-bungee"]:
                manifest["renders"].append({"id": f"{detector}-{suffix}",
                    "label": f"{detector} {suffix}", "category": "slices", "status": "failed",
                    "error": f"Onset detection failed: {error}"})
            continue
        for policy in ["silence", "tail-loop", "tail-stretch"]:
            engines = ["rubberband-r3", "soundtouch", "bungee"] if policy == "tail-stretch" else ["rubberband-r3"]
            for engine in engines:
                name = f"{detector}-{policy}" + (f"-{engine}" if policy == "tail-stretch" else "")
                attempt(name, name.replace("-", " "), "slices",
                        lambda p=policy, e=engine, h=hits: sliced(drums, h, p, e))
    good = [r for r in manifest["renders"] if r["status"] == "processed"]
    gain = min(1, 0.95 / max(1e-12, max(r["peak"] for r in good)))
    manifest["common_gain"] = gain
    for row in good:
        path = output / f"{row['id']}.m4a"
        start = time.perf_counter()
        try:
            ffmpeg(output / f"{row['id']}.wav", path, "-af", f"volume={gain}",
                   "-c:a", "aac", "-b:a", "256k")
        except (OSError, subprocess.CalledProcessError) as error:
            row.update(status="failed", error=f"Preview encoding failed: {error}")
            continue
        row["status"] = "rendered"
        row["encoding_seconds"] = time.perf_counter() - start
        row["audio"] = "renders/" + path.name
        row["wav"] = "renders/" + path.with_suffix(".wav").name
        detector = row["id"].split("-", 1)[0] if row["category"] == "slices" else ""
        onset_record = manifest["onsets"].get(detector, {})
        row["onset_seconds"] = onset_record.get("seconds", 0)
        row["onset_first_excess_seconds"] = max(0, onset_record.get("first_seconds", 0)-row["onset_seconds"])
        row["first_pass_excess_seconds"] = max(0, row["first_seconds"] - row["seconds"])
        row["four_minute_linear_seconds"] = (
            (row["seconds"] + row["onset_seconds"] + row["encoding_seconds"]) * 240 / LENGTH
            + row["first_pass_excess_seconds"] + row["onset_first_excess_seconds"])
    save_json(root / "manifest.json", manifest)


def validate(root):
    manifest = json.loads((root / "manifest.json").read_text())
    assert len(manifest["renders"]) == 21
    drums, _ = sf.read(root / "drums.wav", always_2d=True)
    drums = (drums * manifest["input_gain"]).astype(np.float32).astype(float)
    records = []
    for row in manifest["renders"]:
        assert row["status"] == "rendered", row
        data, rate = sf.read(root / row["wav"], always_2d=True)
        duration = LENGTH if row["category"] == "reference" else LENGTH / RATE
        assert rate == SR and data.shape == (round(duration * SR), 2)
        assert np.isfinite(data).all() and np.max(np.abs(data)) < 1
        metadata = json.loads(command(["ffprobe", "-v", "error", "-show_entries",
                                       "format=duration", "-of", "json", root / row["audio"]]).stdout)
        assert abs(float(metadata["format"]["duration"]) - duration) < 0.1
        decoded = subprocess.run(["ffmpeg", "-v", "error", "-i", str(root / row["audio"]),
                                  "-f", "f32le", "-"], check=True, capture_output=True).stdout
        preview = np.frombuffer(decoded, dtype="<f4")
        assert preview.size and np.isfinite(preview).all() and np.max(np.abs(preview)) < 1
        preview_peak = float(np.max(np.abs(preview)))
        checked = 0
        if row["category"] == "slices":
            detector = row["id"].split("-", 1)[0]
            onsets = [round(t * SR) for t in manifest["onsets"][detector]["times"]]
            starts = [0] + [t - round(0.005 * SR) for t in onsets] + [len(drums)]
            targets = [0] + [round(t / RATE) - round(0.005 * SR) for t in onsets]
            for i, (begin, end) in enumerate(itertools.pairwise(starts)):
                length = min(round(0.035 * SR), end - begin)
                np.testing.assert_array_equal(data[targets[i]:targets[i]+length], drums[begin:begin+length])
                checked += 1
        row["audio_sha256"] = hashlib.sha256((root / row["audio"]).read_bytes()).hexdigest()
        records.append({"id": row["id"], "duration": duration, "finite_stereo": True,
                        "unclipped_wav": True, "decoded_aac_peak": preview_peak, "exact_attack_windows": checked})
    save_json(root / "validation.json", {"host": platform.node(), "results": records,
                                         "limitation": "Technical checks do not verify onset accuracy or listening quality."})
    save_json(root / "manifest.json", manifest)
    print(f"Validated {len(records)} stereo WAV/AAC pairs; slice attack windows match the source exactly.", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["prepare", "render", "validate"])
    parser.add_argument("--output", type=Path, default=Path("output/gzokyqx3jiw/slowdown-20261108"))
    args = parser.parse_args()
    if platform.node().split(".")[0] != "atom":
        parser.error("Project rule: run audio processing on akaihola@atom")
    args.output.mkdir(parents=True, exist_ok=True)
    {"prepare": prepare, "render": render, "validate": validate}[args.stage](args.output)
