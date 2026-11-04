"""Pipeline CLI: audio in, drum notation out, with inspectable intermediates.

    drum-transcribe run song.mp3 --variant adtof
    drum-transcribe run song.mp3 --variant mdx23c
    drum-transcribe run song.mp3 --stems-only     # drums + drumless track only
    drum-transcribe serve output

Output layout (one directory per song, one subdirectory per pipeline variant,
so results from different pipelines never mix):

    output/<song>/source.<ext>                 copy of the input recording
    output/<song>/beats.json                   beat/downbeat grid (shared)
    output/<song>/stems/htdemucs/.../drums.flac separated drums (shared)
    output/<song>/stems/htdemucs/.../no_drums.flac accompaniment (shared)
    output/<song>/stems/mdx23c/*.flac          per-drum stems (mdx23c variant)
    output/<song>/<variant>/onsets.json        detected hits
    output/<song>/<variant>/events.json        quantized events
    output/<song>/<variant>/audition.mid       quantized MIDI
    output/<song>/<variant>/sonification.ogg   original + synthetic blips (Opus)
    output/<song>/<variant>/score.musicxml     drum staff (MuseScore-ready)
    output/<song>/<variant>/score.mscz         MuseScore file (if converter found)
"""

from __future__ import annotations

import argparse
import re
import shutil
import sys
from pathlib import Path

VARIANTS = ("adtof", "mdx23c", "fused")


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="drum-transcribe", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="run the full pipeline")
    run.add_argument("audio", type=Path)
    run.add_argument("--variant", choices=VARIANTS, default="adtof",
                     help="adtof: ADTOF neural 5-class transcription; "
                          "mdx23c: 6-stem drum separation + per-stem onsets; "
                          "fused: ADTOF onsets refined with MDX23C stems "
                          "(ride/crash split, per-drum velocities)")
    run.add_argument("-o", "--outdir", type=Path, default=None,
                     help="song output dir (default: output/<song-name>)")
    run.add_argument("--title", default=None, help="score title")
    run.add_argument("--force", action="store_true",
                     help="recompute everything, ignoring cached artifacts")
    run.add_argument("--stems-only", action="store_true",
                     help="only separate the drums and the drumless track (no notation)")

    srv = sub.add_parser("serve", help="review/compare web UI for pipeline outputs")
    srv.add_argument("root", type=Path, nargs="?", default=Path("output"))
    srv.add_argument("--host", default="0.0.0.0")
    srv.add_argument("--port", type=int, default=8765)

    pw = sub.add_parser("hash-password",
                        help="make a CREATE_PASSWORDS entry for the cloud "
                             "webapp's creation throttle (see docs/webapp.md)")
    pw.add_argument("password", nargs="?", default=None,
                    help="password to hash (default: generate a passphrase)")
    pw.add_argument("--daily", type=int, metavar="N",
                    help="new songs this person may add per 24 h "
                         "(default: no limit, for the site owner)")
    pw.add_argument("--site", default="https://plokkaus.vempai.men",
                    help="the site's address, for the invite link")

    args = parser.parse_args(argv)

    if args.command == "serve":
        from .serve import serve

        serve(args.root, host=args.host, port=args.port)
        return 0

    if args.command == "hash-password":
        from urllib.parse import quote

        from .gate import generate_passphrase, hash_password

        password = args.password or generate_passphrase()
        if len(password) < 12:
            parser.error("password must be at least 12 characters")
        print(f"password: {password}")
        daily = "" if args.daily is None else f":{args.daily}"
        print(f"entry:    {hash_password(password)}{daily}")
        print(f"invite:   {args.site}/#invite={quote(password, safe='')}")
        print("Append the entry to the container's CREATE_PASSWORDS secret "
              "env var (comma-separated, one entry per person).")
        return 0

    return run_pipeline(args)


def _beat_grid(source: Path, song_dir: Path, force: bool):
    """The effective beat grid, tracked once and cached.

    beats_raw.json caches the tracker output; beats.json is the effective
    grid used everywhere: barlines repaired by default, raw if the user
    asserted (via the web UI's keep-raw-bars flag) that unequal bars are real."""
    from .beats import BeatGrid, regularize, track_beats
    from .ingest import marker

    beats_raw = song_dir / "beats_raw.json"
    beats_json = song_dir / "beats.json"
    if not beats_raw.exists() and beats_json.exists():
        shutil.copy2(beats_json, beats_raw)  # pre-repair output: beats.json was raw
    raw = None if force else _cached(BeatGrid.load, beats_raw)
    if raw is None:
        print(marker("tracking beats/downbeats (beat_this)"), flush=True)
        raw = track_beats(source)
        raw.save(beats_raw)
    keep_raw = (song_dir / "keep-raw-bars").exists()
    grid = raw if keep_raw else regularize(raw)
    grid.save(beats_json)
    print(f"   {len(grid.times)} beats, meter {grid.meter}/4"
          + (" (raw barlines kept)" if keep_raw else ""))
    return grid


def run_pipeline(args: argparse.Namespace) -> int:
    from .ingest import marker

    # "stems": progress.py reads this run as the drums stem's own task
    print(marker(f"running pipeline: {'stems' if args.stems_only else args.variant}"), flush=True)
    from .separate import separate_drums

    audio: Path = args.audio
    song_dir: Path = args.outdir or Path("output") / slugify(audio.stem)
    song_dir.mkdir(parents=True, exist_ok=True)
    source = song_dir / f"source{audio.suffix}"
    if not source.exists():
        shutil.copy2(audio, source)
    if args.stems_only:  # the beat grid too: the practice player's bars, loop and click
        print(marker("separating drums stem (Demucs htdemucs)"), flush=True)
        print(f"   {separate_drums(source, song_dir)}")
        try:
            _beat_grid(source, song_dir, args.force)
        except Exception as e:  # noqa: BLE001 - no grid, but the tracks are made
            print(f"   no beat grid: {e!r}", flush=True)
        return 0

    from .audition import write_audition_midi
    from .export import PROBLEMS, to_mscz
    from .quantize import quantize, save_events
    from .score import write_musicxml
    from .sonify import write_sonification
    from .transcribe import load_onsets, save_onsets

    vdir = song_dir / args.variant
    vdir.mkdir(exist_ok=True)
    print(f"song: {song_dir.name}  variant: {args.variant}", flush=True)

    # Only hit detection reads the drums stem, so cached hits (a rerun, or
    # a GPU host resuming another's work) skip Demucs altogether.
    onsets_json = vdir / "onsets.json"
    onsets = None if args.force else _cached(load_onsets, onsets_json)
    if onsets is None:
        print(marker("separating drums stem (Demucs htdemucs)"), flush=True)
        drums_stem = separate_drums(source, song_dir)
        print(f"   {drums_stem}")

    grid = _beat_grid(source, song_dir, args.force)

    if onsets is None:
        onsets = _detect_hits(args.variant, drums_stem, song_dir)
        save_onsets(onsets, onsets_json)
    print(f"   {len(onsets)} onsets")

    print(marker("quantizing to grid"), flush=True)
    events = quantize(onsets, grid)
    save_events(events, grid.meter, vdir / "events.json")
    big_err = [e for e in events if abs(e.error_ms) > 35]
    print(f"   {len(events)} events; {len(big_err)} with >35 ms quantization error")

    print(marker("writing outputs"), flush=True)
    write_audition_midi(events, vdir / "audition.mid")
    write_sonification(events, source, vdir / "sonification.ogg")
    title = args.title or f"{audio.stem} [{args.variant}]"
    write_musicxml(events, grid.meter, vdir / "score.musicxml", title=title)
    mscz = to_mscz(vdir / "score.musicxml", vdir / "score.mscz")
    for p in sorted(vdir.iterdir()):
        print(f"   {p}")
    if (vdir / PROBLEMS).exists():
        print("   MuseScore found problems in the score:")
        for line in (vdir / PROBLEMS).read_text().splitlines():
            print(f"     {line}")
        if mscz:
            print("   score.mscz was saved anyway; those bars may look wrong.")
    if mscz is None:
        print("   (MuseScore conversion failed; score.mscz not written; "
              "MUSESCORE_CMD sets the command, default 'musescore')")
    return 0


def _detect_hits(variant: str, drums_stem: Path, song_dir: Path) -> list:
    from .ingest import marker
    from .separate import separate_kit_mdx23c
    from .transcribe import (
        detect_onsets,
        detect_onsets_from_stems,
        estimate_velocities,
        refine_with_stems,
    )

    if variant == "mdx23c":
        print(marker("splitting kit into 6 stems (MDX23C, slow on CPU)"), flush=True)
        stems = separate_kit_mdx23c(drums_stem, song_dir, model_dir=Path(".models"))
        print(marker("detecting per-stem onsets"), flush=True)
        return detect_onsets_from_stems(stems)
    if variant == "fused":
        print(marker("splitting kit into 6 stems (MDX23C, slow on CPU)"), flush=True)
        stems = separate_kit_mdx23c(drums_stem, song_dir, model_dir=Path(".models"))
        print(marker("detecting drum hits (ADTOF)"), flush=True)
        onsets, _act = detect_onsets(drums_stem)
        print(marker("refining with per-drum stems (ride/crash, velocities)"), flush=True)
        refine_with_stems(onsets, stems)
        return onsets
    print(marker("detecting drum hits (ADTOF)"), flush=True)
    onsets, _act = detect_onsets(drums_stem)
    estimate_velocities(onsets, drums_stem)
    return onsets


def _cached(load, path: Path):
    """A stage's saved result, or None if missing or unreadable — a crash can
    leave a truncated file; recompute it rather than fail on it forever."""
    try:
        return load(path)
    except (OSError, ValueError, KeyError, TypeError):
        return None


if __name__ == "__main__":
    sys.exit(main())
