"""Compatible copies of published audio; originals stay untouched."""

import hashlib
import re
import shutil
import subprocess
import tempfile
import threading
from pathlib import Path

from . import gate

FORMATS = {".ogg": "ogg", ".opus": "ogg", ".flac": "flac", ".mp3": "mp3",
           ".m4a": "mov", ".wav": "wav", ".aac": "aac", ".aiff": "aiff"}
PUBLISHED = re.compile(
    r"[a-z0-9-]+/[a-z0-9-]+/(?:source\.[a-z0-9]+|"
    r"stems/htdemucs/source/(?:drums|no_drums)\.[a-z0-9]+|"
    r"(?:adtof|mdx23c|fused)/sonification\.ogg)")
LIMIT = 256 * 1024 * 1024
_cache = tempfile.TemporaryDirectory(prefix="drum-playback-")
_lock = threading.Lock()


def open_audio(source: Path, root: Path, kind: str = "wav"):
    """Open cached PCM, AAC or WebM; callers own the handle after eviction."""
    if kind not in {"wav", "m4a", "webm"}:
        raise ValueError("Unsupported playback format")
    root, source = root.resolve(), source.resolve()
    if (not source.is_relative_to(root) or not source.is_file()
            or source.suffix not in FORMATS
            or not PUBLISHED.fullmatch(source.relative_to(root).as_posix())):
        raise ValueError("Not a published audio track")
    if not _lock.acquire(timeout=95):
        raise RuntimeError("Audio preparation is busy. Please try again.")
    try:
        stat = source.stat()
        if stat.st_size > LIMIT:
            raise RuntimeError("This track is too large for compatible playback.")
        key = hashlib.sha256(
            f"{source}:{stat.st_mtime_ns}:{stat.st_size}".encode()).hexdigest()
        target = Path(_cache.name) / f"{key}.{kind}"
        if not target.exists():
            with tempfile.TemporaryDirectory(dir=_cache.name) as work:
                original = source
                if not stat.st_size:  # cloud audio is represented by empty files
                    original = Path(work) / "input"
                    s3, bucket = gate.results_bucket()
                    obj = s3.get_object(Bucket=bucket, Key=source.relative_to(root).as_posix())
                    try:
                        if obj["ContentLength"] > LIMIT:
                            raise RuntimeError("This track is too large for compatible playback.")
                        with original.open("wb") as output:
                            shutil.copyfileobj(obj["Body"], output)
                    finally:
                        obj["Body"].close()
                converted = Path(work) / f"audio.{kind}"
                codec = {"wav": ["-c:a", "pcm_s16le"],
                         "m4a": ["-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart"],
                         "webm": ["-c:a", "copy"]}[kind]
                # Force the expected demuxer: never follow an uploaded playlist.
                subprocess.run([
                    "ffmpeg", "-v", "error", "-nostdin", "-protocol_whitelist", "file,pipe",
                    "-f", FORMATS[source.suffix], "-i", str(original), "-map", "0:a:0",
                    "-vn", "-map_metadata", "-1", "-threads", "1",
                    *codec, "-fs", str(LIMIT), str(converted),
                ], check=True, capture_output=True, timeout=90)
                if converted.stat().st_size >= LIMIT:
                    raise RuntimeError("This track is too large for compatible playback.")
                # Keep at most 512 MiB per web process; originals stay untouched.
                cached = sorted((p for p in Path(_cache.name).iterdir() if p.is_file()),
                                key=lambda p: p.stat().st_mtime)
                size = sum(p.stat().st_size for p in cached) + converted.stat().st_size
                for old in cached:
                    if size <= 2 * LIMIT:
                        break
                    size -= old.stat().st_size
                    old.unlink()
                converted.replace(target)
        target.touch()
        return target.open("rb")
    finally:
        _lock.release()
