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
# Lossy audio taken out of a link's download or a video as it is, under the
# ending chosen here; re-encoding it as FLAC would make it 5-10x bigger.
KEPT_CODECS = {"mp3": ".mp3", "aac": ".m4a", "opus": ".ogg"}
VARIANTS = ("adtof", "mdx23c", "fused")
RUNNING: set[Path] = set()  # version dirs with a job thread going (progress.py)
NOTATION = "notation"  # flag file in a version dir: make the notation too
FETCH_LIMIT = 15 * 60  # s for a recording's download, and again for its conversion
DALLAPE_WAIT = 120  # s for each of Dallapé's answers: its container may need a minute to wake
YOUTUBE_ID = re.compile(r"[A-Za-z0-9_-]{11}")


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
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise ValueError("only http:// and https:// links can be fetched")
    if _on(url, "drive.google.com") and not importlib.util.find_spec("gdown"):
        raise ValueError("Google Drive links work only on the laptop site: "
                         "download the file from Drive and upload it here")
    if gate.enabled():
        _check_public_host(parsed.hostname)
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


def _check_public_host(host: str | None) -> None:
    """Every address ``host`` resolves to must be out on the internet."""
    if not host:
        raise ValueError("that link has no server name")
    try:
        addresses = {info[4][0] for info in socket.getaddrinfo(host, None)}
    except socket.gaierror as e:
        raise ValueError(f"cannot find the server {host}") from e
    for address in addresses:
        if not ipaddress.ip_address(address).is_global:
            raise ValueError(f"{host} is inside a private network "
                             f"({address}); links must be public")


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
        dallape = os.environ.get("DALLAPE_URL")  # set on the cloud site
        _log(version_dir, marker("downloading the recording " +
                                 ("through Dallapé" if dallape else "with yt-dlp")))
        _log(version_dir, f"   {url}")
        if dallape:
            return _from_dallape(fetched, url, dallape)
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
    opener = urllib.request.build_opener(_CheckedRedirect)
    with opener.open(url, timeout=60) as r:
        return _save(r, fetched)


def _from_dallape(fetched: Path, url: str, dallape: str) -> Path:
    """A YouTube video's sound, its best-bitrate Opus or AAC format, through
    Dallapé (~/prg/dallape; HTTP contract in its docs/audio-contract.md).
    YouTube took the cloud site's own requests for a bot's (2026-10-14)."""
    q = {"url": url}
    try:
        with _ask_dallape(dallape, "formats", q) as r:
            formats = json.load(r)["formats"]
        best = max((f for f in formats if (f["acodec"] or "").startswith(("opus", "mp4a"))),
                   key=lambda f: f["abr"] or 0, default=None)
        if best is None:
            raise ValueError("no Opus or AAC sound on offer")
        _log(fetched.parent, f"   format {best['format_id']}: {best['acodec']}, "
                             f"{best['abr']} kbps")
        q["format"] = best["format_id"]
        with _ask_dallape(dallape, "audio", q) as r:
            return _save(r, fetched)
    except (OSError, http.client.HTTPException, ValueError, KeyError) as e:
        raise RuntimeError(f"YouTube did not hand over this video's sound ({e}). "
                           "Upload the song's audio file instead") from e


def search_youtube(words: str) -> list[dict]:
    """A few YouTube videos for ``words``, as ``{id, title, channel,
    duration}``, from Dallapé's search. Only well-formed video ids pass:
    the page makes each video's link and picture from its id."""
    dallape = os.environ.get("DALLAPE_URL")  # set on the cloud site
    if not dallape:
        raise RuntimeError("Searching YouTube works only on the cloud site. "
                           "Here, paste a link to the song")
    try:
        with _ask_dallape(dallape, "search", {"q": words}) as r:
            found = json.load(r)["results"]
        return [{k: v.get(k) for k in ("id", "title", "channel", "duration")}
                for v in found if YOUTUBE_ID.fullmatch(str(v.get("id")))]
    except (OSError, http.client.HTTPException, ValueError, KeyError) as e:
        raise RuntimeError(f"YouTube search did not answer ({e}). "
                           "Try again, or paste a link") from e


def _ask_dallape(dallape: str, endpoint: str, q: dict):
    # Cloudflare in front of Dallapé turns away urllib's own User-Agent
    # ("error code: 1010", 2026-11-04)
    return urllib.request.urlopen(urllib.request.Request(
        f"{dallape}/api/{endpoint}?{urlencode(q)}",
        headers={"User-Agent": "drum-transcribe"}), timeout=DALLAPE_WAIT)


def _save(r, fetched: Path) -> Path:
    """An HTTP response's body as ``fetched``, refused if it ends early."""
    give_up = time.monotonic() + FETCH_LIMIT
    with open(fetched, "wb") as f:
        while chunk := r.read(1 << 20):  # cut short inside a chunk: IncompleteRead
            f.write(chunk)
            if time.monotonic() > give_up:
                raise TimeoutError(f"download took over {FETCH_LIMIT // 60} min")
        size, expected = f.tell(), r.headers.get("Content-Length")
    if expected and size != int(expected):  # http.client ends quietly then
        raise ConnectionError(f"the download broke off after {size} of {expected} bytes")
    return fetched


def _as_source(version_dir: Path, fetched: Path) -> Path:
    """The recording as <version_dir>/source.<ext>; ``fetched`` is used up."""
    if fetched.suffix.lower() in AUDIO_EXTS:  # an upload's, or yt-dlp's .mp3
        source = version_dir / f"source{fetched.suffix.lower()}"
        if fetched != source:
            fetched.rename(source)
        return source

    # a video, or a link's fetched.bin: take out its (first) audio track
    _log(version_dir, marker(f"extracting audio from {fetched.name} with ffmpeg"))
    try:
        codec = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries",
             "stream=codec_name", "-of", "csv=p=0", str(fetched)],
            capture_output=True, text=True, timeout=60, check=False,  # ffmpeg says why
        ).stdout.strip()
        if codec in KEPT_CODECS:
            source, how = version_dir / f"source{KEPT_CODECS[codec]}", ["-c:a", "copy"]
        else:  # lossless: a link may well be a .wav
            source, how = version_dir / "source.flac", ["-ac", "2"]
        with open(version_dir / "pipeline.log", "a") as logf:
            subprocess.run(
                ["ffmpeg", "-y", "-i", str(fetched), "-map", "0:a:0", *how, str(source)],
                stdout=logf, stderr=logf, check=True, timeout=FETCH_LIMIT,
            )
    finally:
        fetched.unlink()
    return source
