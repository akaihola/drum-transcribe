"""Create project versions from uploads or URLs; run pipelines in background.

Each version job appends to <version_dir>/pipeline.log; the web page shows
progress by rescanning which artifacts exist on reload. A job makes the
drums and drumless tracks first, then the notation if the version's
``notation`` flag file is there (the laptop's "make notation" choice).
"""

from __future__ import annotations

import http.client
import importlib.util
import ipaddress
import json
import math
import os
import re
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import unquote, urlencode, urlparse

from . import gate

AUDIO_EXTS = {".mp3", ".wav", ".m4a", ".flac", ".ogg", ".opus", ".aac", ".aiff"}
# Audio kept as it is, under the ending chosen here; re-encoding the lossy ones
# as FLAC would make them 5-10x bigger.
KEPT_CODECS = {"mp3": ".mp3", "aac": ".m4a", "opus": ".ogg", "vorbis": ".ogg",
               "flac": ".flac"}
# For ffmpeg and ffprobe: read the given file only, never an address that a
# playlist passed off as a recording names.
FILE_ONLY = ["-protocol_whitelist", "file"]
VARIANTS = ("adtof", "mdx23c", "fused")
RUNNING: set[Path] = set()  # version dirs with a job thread going (progress.py)
NOTATION = "notation"  # flag file in a version dir: make the notation too
FETCH_LIMIT = 15 * 60  # s for a recording's download, and again for its conversion
SIZE_LIMIT = 100 << 20  # bytes of a recording on the public site; Cloudflare's for uploads


def marker(what: str) -> str:
    """A stage line for pipeline.log; progress.py times the steps by it."""
    return f"== {what} == {datetime.now(UTC):%Y-%m-%dT%H:%M:%SZ}"


def start_version_job(version_dir: Path, url: str | None = None,
                      upload: Path | None = None, notation: bool = False) -> None:
    """Process on this machine's CPU (cloud jobs: coordinator.py)."""
    if notation:
        (version_dir / NOTATION).touch()
    _start(_job, version_dir, url, upload)


def _start(job, version_dir: Path, *args) -> None:
    def run():
        try:
            job(version_dir, *args)
        finally:
            RUNNING.discard(version_dir)

    RUNNING.add(version_dir)
    threading.Thread(target=run, daemon=True).start()


def _log(version_dir: Path, message: str) -> None:
    with open(version_dir / "pipeline.log", "a") as f:
        f.write(message + "\n")


def _env() -> dict[str, str]:
    cache = Path.cwd() / ".cache"
    return {
        **os.environ,
        "TORCH_HOME": str(cache / "torch"),
        "HF_HOME": str(cache / "hf"),
        "XDG_CACHE_HOME": str(cache),
        "MPLCONFIGDIR": os.environ.get("TMPDIR", "/tmp"),
    }


def _run_variant(version_dir: Path, source: Path, variant: str | None) -> None:
    """One pipeline run; ``variant`` None: only the drums and drumless tracks."""
    title = f"{version_dir.parent.name} / {version_dir.name} [{variant}]"
    with open(version_dir / "pipeline.log", "a") as logf:
        subprocess.run(
            [sys.executable, "-m", "drum_transcribe.cli", "run", str(source),
             "-o", str(version_dir),
             *(["--stems-only"] if variant is None else ["--variant", variant, "--title", title])],
            stdout=logf, stderr=logf, check=True, env=_env(),
        )


def _job(version_dir: Path, url: str | None, upload: Path | None) -> None:
    version_dir.mkdir(parents=True, exist_ok=True)
    try:
        source = _fetch(version_dir, url, upload)
        _run_variant(version_dir, source, None)
        if (version_dir / NOTATION).exists():
            for variant in VARIANTS:
                _run_variant(version_dir, source, variant)
        _log(version_dir, marker("all pipelines finished"))
    except Exception as e:  # noqa: BLE001 - surfaced via the log on the page
        _log(version_dir, f"ERROR: {e!r}")


def prepare(version_dir: Path, rec: dict) -> None:
    """Fetch a cloud GPU job's recording and publish it for the worker as
    sources/<job>/source.<ext> in the results bucket. One object upload, so
    it appears complete or not at all. Repeatable: after a restart it starts
    over from the saved link or the uploaded original."""
    version_dir.mkdir(parents=True, exist_ok=True)
    for stale in version_dir.glob("fetched.*"):  # an interrupted earlier try
        stale.unlink()
    s3, bucket = gate.results_bucket()
    if rec["upload"]:
        fetched = version_dir / Path(rec["upload"]).name
        if not fetched.exists():  # uploaded to an earlier container
            s3.download_file(bucket, rec["upload"], str(fetched))
    else:
        fetched = _download(version_dir, rec["url"])
    source = _as_source(version_dir, fetched)
    _log(version_dir, marker("handing the recording to the cloud"))
    s3.upload_file(str(source), bucket, f"sources/{rec['job']}/{source.name}")


def start_rerun_job(version_dir: Path, notation: bool = False) -> None:
    """Regenerate results after a setting change; cached stages make it fast.
    ``notation``: make every variant, for a version made without notation."""
    _start(_rerun, version_dir, notation)


def _rerun(version_dir: Path, notation: bool) -> None:
    try:
        source = next(version_dir.glob("source.*"))
        for variant in VARIANTS:
            if notation or (version_dir / variant / "onsets.json").exists():
                _run_variant(version_dir, source, variant)
        _log(version_dir, marker("all pipelines finished"))
    except Exception as e:  # noqa: BLE001 - surfaced via the log on the page
        _log(version_dir, f"ERROR: {e!r}")


def _fetch(version_dir: Path, url: str | None, upload: Path | None) -> Path:
    """Obtain the source recording as <version_dir>/source.<ext>."""
    if upload is not None:
        return _as_source(version_dir, upload)
    assert url is not None
    return _as_source(version_dir, _download(version_dir, url))


def check_url(url: str) -> str:
    """Refuse links that would make the server read its own network.

    Everything the fetchers download is served back from ``/files/…``, so a
    link is a read primitive. ``file://`` and ``ftp://`` (which urllib,
    yt-dlp and gdown all open) would hand a visitor the server's own files —
    ``/proc/self/environ`` holds every secret at once.

    On the public deployment — the one with the creation throttle switched
    on — host names are resolved too, so nobody can aim it at ``localhost``
    or a neighbour in the datacentre network. The laptop server skips that
    half: fetching from the home LAN or the tailnet is normal there.
    """
    if not url.isprintable():  # a line break could pass for a line of the log
        raise ValueError("that link has a line break or another character "
                         "that links cannot have")
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise ValueError("only http:// and https:// links can be fetched")
    if _on(url, "youtube.com", "youtu.be") and not importlib.util.find_spec("yt_dlp"):
        # the cloud site: YouTube takes its requests for a bot's (2026-10-14)
        raise ValueError("YouTube links work only on the laptop site: save the "
                         "song's sound on your phone and upload it here. "
                         "The YouTube guide on this page shows how")
    if _on(url, "drive.google.com") and not importlib.util.find_spec("gdown"):
        raise ValueError("Google Drive links work only on the laptop site: "
                         "download the file from Drive and upload it here")
    if gate.enabled():
        _public_addresses(parsed.hostname)
    return url


def title_of(url: str) -> str:
    """A name for a link's song: a YouTube video's title (from YouTube's
    oEmbed answer, without asides such as "(Official Video)"), else the
    file name in the link, else its server's name."""
    if _on(url, "youtube.com", "youtu.be"):
        oembed = "https://www.youtube.com/oembed?" + urlencode({"format": "json", "url": url})
        try:
            with urllib.request.urlopen(oembed, timeout=5) as r:
                return re.sub(r"[(\[][^)\]]*[)\]]", "", json.load(r)["title"])
        except (OSError, ValueError, KeyError, TypeError):
            return "youtube"
    path = Path(unquote(urlparse(url).path))
    return path.stem if path.suffix else urlparse(url).hostname or "song"


def _public_addresses(host: str | None) -> list[str]:
    """The addresses ``host`` resolves to, all of them out on the internet."""
    if not host:
        raise ValueError("that link has no server name")
    try:
        addresses = [info[4][0] for info in
                     socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)]
    except socket.gaierror as e:
        raise ValueError(f"cannot find the server {host}") from e
    for address in addresses:
        if not ipaddress.ip_address(address).is_global:
            raise ValueError(f"{host} is inside a private network "
                             f"({address}); links must be public")
    return addresses


class _PublicHTTP(http.client.HTTPConnection):
    """Connects to an address it has itself found public: a name could answer
    with another one if it were looked up again."""

    def connect(self) -> None:
        addresses = _public_addresses(self.host)
        for address in addresses:
            try:
                self.sock = socket.create_connection((address, self.port), self.timeout)
                return
            except OSError:
                if address == addresses[-1]:
                    raise


class _PublicHTTPS(http.client.HTTPSConnection, _PublicHTTP):
    """The same, then TLS, which checks the certificate against the name."""


class _PublicOnly(urllib.request.HTTPSHandler, urllib.request.HTTPHandler):
    def http_open(self, req):
        return self.do_open(_PublicHTTP, req)

    def https_open(self, req):
        return self.do_open(_PublicHTTPS, req)


class _CheckedRedirect(urllib.request.HTTPRedirectHandler):
    """Re-check every hop: a public link can redirect inwards."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        check_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _on(url: str, *sites: str) -> bool:
    """Whether the link's server is one of ``sites`` or under one of them
    (``youtube.com`` merely in the query doesn't count)."""
    host = urlparse(url).hostname or ""
    return any(host == site or host.endswith(f".{site}") for site in sites)


def _download(version_dir: Path, url: str) -> Path:
    check_url(url)
    # Never the name the link (or Drive) gives: /files/… would serve a .html
    # or .svg as a page of this site, with its script acting as the visitor.
    # yt-dlp names its download after the format YouTube offers (.webm, .m4a),
    # so it gets only links that really lead to YouTube.
    fetched = version_dir / "fetched.bin"
    if _on(url, "youtube.com", "youtu.be"):
        _log(version_dir, marker("downloading the recording with yt-dlp"))
        _log(version_dir, f"   {url}")
        with open(version_dir / "pipeline.log", "a") as logf:
            subprocess.run(
                [sys.executable, "-m", "yt_dlp", "-f", "bestaudio", "-x",
                 "--audio-format", "mp3", "--audio-quality", "0",
                 "-o", str(version_dir / "fetched.%(ext)s"), url],
                stdout=logf, stderr=logf, check=True, timeout=FETCH_LIMIT,
            )
        return next(version_dir.glob("fetched.*"))
    if _on(url, "drive.google.com"):
        _log(version_dir, marker("downloading the recording with gdown"))
        _log(version_dir, f"   {url}")
        import gdown

        if not gdown.download(url=url, output=str(fetched), quiet=True):
            raise RuntimeError("Google Drive download failed (is the link public?)")
        return fetched
    _log(version_dir, marker("downloading the recording"))
    _log(version_dir, f"   {url}")
    opener = urllib.request.build_opener(
        _CheckedRedirect, *([_PublicOnly] if gate.enabled() else []))
    with opener.open(url, timeout=60) as r:
        return _save(r, fetched)


def _save(r, fetched: Path) -> Path:
    """An HTTP response's body as ``fetched``, refused if it ends early or,
    on the public site, is too big; then nothing of it stays."""
    give_up = time.monotonic() + FETCH_LIMIT
    limit = SIZE_LIMIT if gate.enabled() else math.inf
    too_big = ValueError(f"the recording is over {SIZE_LIMIT >> 20} MB")
    expected = r.headers.get("Content-Length")
    if expected and int(expected) > limit:
        raise too_big
    try:
        with open(fetched, "wb") as f:
            while chunk := r.read(1 << 20):  # cut short inside a chunk: IncompleteRead
                f.write(chunk)
                if f.tell() > limit:
                    raise too_big
                if time.monotonic() > give_up:
                    raise TimeoutError(f"download took over {FETCH_LIMIT // 60} min")
            size = f.tell()
        if expected and size != int(expected):  # http.client ends quietly then
            raise ConnectionError(f"the download broke off after {size} of {expected} bytes")
    except BaseException:
        fetched.unlink(missing_ok=True)
        raise
    return fetched


def _as_source(version_dir: Path, fetched: Path) -> Path:
    """The recording's (first) audio track as <version_dir>/source.<ext>;
    ``fetched`` is used up. Only the sound: what else the file tells (names,
    the place and time of recording, pictures) stays off the public pages,
    pipeline.log included."""
    _log(version_dir, marker(f"extracting audio from {fetched.name} with ffmpeg"))
    try:
        with open(version_dir / "pipeline.log", "a") as logf:
            codec = subprocess.run(
                ["ffprobe", "-v", "error", *FILE_ONLY, "-select_streams", "a:0",
                 "-show_entries", "stream=codec_name", "-of", "csv=p=0", str(fetched)],
                stdout=subprocess.PIPE, stderr=logf, text=True, timeout=60, check=True,
            ).stdout.strip()
        if codec in KEPT_CODECS:
            source, how = version_dir / f"source{KEPT_CODECS[codec]}", ["-c:a", "copy"]
        elif codec.startswith("pcm_"):  # .wav, .aiff: FLAC would cut wide samples, or channels
            wide = re.fullmatch(r"pcm_([fs]\d\d)[lb]e", codec)  # the rest fits in 24 bits
            source, how = version_dir / "source.wav", ["-c:a", f"pcm_{wide[1] if wide else 's24'}le"]
        else:
            source, how = version_dir / "source.flac", [] if codec == "alac" else ["-ac", "2"]
        # the page plays source.* as soon as it is there, so it gets that name when whole
        part = version_dir / f"part{source.suffix}"
        with open(version_dir / "pipeline.log", "a") as logf:
            subprocess.run(
                ["ffmpeg", "-v", "error", "-y", *FILE_ONLY, "-i", str(fetched),
                 "-map", "0:a:0", "-map_metadata", "-1", "-map_chapters", "-1",
                 # the same bytes on a retry: a take recorded over them checks that
                 *how, "-fflags", "+bitexact", "-abort_on", "empty_output", str(part)],
                stdout=logf, stderr=logf, check=True, timeout=FETCH_LIMIT,
            )
        part.replace(source)
    finally:
        fetched.unlink()
        for left in version_dir.glob("part.*"):
            left.unlink()
    return source
