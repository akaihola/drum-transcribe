"""Web app: create transcription projects and review/compare the results.

- `/` lists projects and takes a new recording (file upload or public URL —
  direct link, or on the laptop YouTube or a Google Drive share link). Submitting starts the
  pipelines in the background.
- `/p/<project>` shows one project: each uploaded/linked version of the piece
  in its own tab, with audio players, per-pipeline sonifications, download
  links and scores (rendered by Verovio). Reload to see progress.
"""

from __future__ import annotations

import contextlib
import itertools
import json
import os
import re
import shutil
import threading
import time
import unicodedata
from functools import partial
from http.cookies import SimpleCookie
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from . import atomic, coordinator, gate, ingest, jobs, playback
from .beats import BeatGrid, regularize
from .export import PROBLEMS
from .ingest import (
    AUDIO_EXTS,
    NOTATION,
    RUNNING,
    VARIANTS,
    check_url,
    marker,
    start_rerun_job,
    start_version_job,
    title_of,
)
from .progress import playback_stem, version_progress, wants_notation
from .streaming import progress as stream_progress

DOWNLOADS = [
    ("score.mscz", "MuseScore file"),
    ("score.musicxml", "MusicXML"),
    ("audition.mid", "MIDI"),
    ("events.json", "events (JSON)"),
    ("onsets.json", "raw hits (JSON)"),
    ("feedback.json", "feedback (JSON)"),
]
UPLOAD_EXTS = AUDIO_EXTS | {".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v"}

STATIC_ASSETS = {f"/static/{name}" for name in (
    "musescore.svg", "musicxml.png", "local-recording.js",
    "recording-core.js", "recording-worklet.js", "recording-store.js",
    "recording-wav.js", "recording-export.js", "recording-grid.js",
    "mobile.css", "mobile.js", "practice.js", "track-layout.css", "track-layout.js",
    "icon-192.png", "icon-512.png", "progressive.js", "progressive-desktop.js",
    "audio-timing.js", "timing-pulses.m4a", "verovio-6.5.0.js", "fonts/fonts.css",
)} | {f"/static/{f.relative_to(Path(__file__).parent / 'static')}"
      for pattern in ("ytdlnis-guide/**/*.png",  # the phone guide's screenshots, English and fi/
                      "fonts/*.woff2")
      for f in (Path(__file__).parent / "static").glob(pattern)}
# Big, and never changed under the same name: browsers keep them.
KEPT_ASSET = re.compile(r"/static/(verovio-[\d.]+\.js|fonts/.+\.woff2)")
# What the pages may load, and from where; {bucket} is where the public site's
# audio is. Inline scripts stay allowed: the pages are made of them.
POLICY = ("default-src 'self'; script-src 'self' 'unsafe-inline' 'wasm-unsafe-eval' "
          "https://www.youtube.com; style-src 'self' 'unsafe-inline'; font-src 'self' data:; "
          "img-src 'self' data:; media-src 'self' data: blob:{bucket}; connect-src 'self' blob:{bucket}; "
          "frame-src 'self' https://www.youtube.com; object-src 'none'; base-uri 'none'; "
          "form-action 'self'; frame-ancestors 'self'")
# "Add to Home screen": the icon's name and picture, opening on the front
# page; once added on Android, the site is in other apps' Share menus, and a
# shared link arrives as /?url=…&text=…&title=… (the link is often in text).
MANIFEST = {
    "name": "drum-transcribe", "short_name": "Drumless", "start_url": "/",
    "display": "standalone", "background_color": "#FAF9F6", "theme_color": "#FAF9F6",
    "icons": [{"src": f"/static/icon-{n}.png", "sizes": f"{n}x{n}", "type": "image/png",
               "purpose": "any maskable"} for n in (192, 512)],
    "share_target": {"action": "/", "method": "GET",
                     "params": {"title": "title", "text": "text", "url": "url"}},
}

# Visual language: docs/style-guide.md ("ink on a drumhead"; live specimen
# at /style). Teal is reserved for "sound happens here". FONTS also
# carries the home-screen links every page shares.
FONTS = """
<link rel="manifest" href="/manifest.webmanifest">
<link rel="apple-touch-icon" href="/static/icon-192.png">
<link rel="stylesheet" href="/static/fonts/fonts.css">
"""

STYLE = """
  :root {
    --paper: #FAF9F6; --ink: #232019; --ink-quiet: #6E675C;
    --teal: #0E7386; --teal-deep: #0A5766; --brass: #A66300;
    --signal: #C40000; --hairline: #E2DDD2; --card: #FFFFFF;
    --serif: "Alegreya", Georgia, serif;
    --sans: "Alegreya Sans", system-ui, sans-serif;
  }
  body { font-family: var(--sans); font-size: 17px; line-height: 1.5;
         background: var(--paper); color: var(--ink); margin: 1rem 2rem; }
  h1, h2, h3, h4 { font-family: var(--serif); font-weight: 500; line-height: 1.15; }
  h2 { border-top: 1px solid var(--hairline); padding-top: 1.2rem; margin-top: 1.8rem; }
  a { color: var(--teal-deep); }
  body > p, dialog#help p { max-width: 65ch; }
  summary { cursor: pointer; }
  [hidden] { display: none !important; }  /* even where a rule sets display */
  :focus-visible { outline: 3px solid var(--teal); outline-offset: 2px; }
  .player { margin: 0; background: var(--card); border-radius: 8px;
            border: 1px solid var(--hairline); border-left: 4px solid var(--teal);
            padding: .6rem .8rem .7rem; }
  .player figcaption, .sonihead { font-size: .85rem; color: var(--ink-quiet);
                                  margin-bottom: .4rem; }
  .player figcaption b, .sonihead b { color: var(--ink); font-size: 1rem; }
  .player audio { display: block; width: 100%; height: 2rem; }
  .drumless figcaption { display: flex; flex-wrap: wrap;
                        align-items: center; gap: .3rem; }
  .drumless figcaption b { white-space: nowrap; }
  .drumless .download { margin-left: auto; white-space: nowrap; }
  /* Chromium: volume lives in the one shared slider (.vol), not per player */
  audio::-webkit-media-controls-mute-button,
  audio::-webkit-media-controls-volume-slider,
  audio::-webkit-media-controls-volume-control-container { display: none; }
  .vol { margin-left: auto; display: flex; align-items: center; gap: .4rem;
         color: var(--ink-quiet); font-size: .9rem; }
  .vol input { accent-color: var(--teal); width: 8rem; }
  .player audio::-webkit-media-controls-enclosure { background: var(--paper);
                                                    border-radius: 999px; }
  .ic { width: 1.25em; height: 1.25em; vertical-align: -.3em; margin-right: .25em; }
  .grouplbl { display: block; font-weight: 500; color: var(--ink-quiet);
              margin: 1.4rem 0 .4rem; }
  /* Rows: original; Demucs outputs; adtof, mdx23c; fused. */
  .flow { position: relative; display: grid; margin: .8rem 0 0;
          grid-template-columns: repeat(4, minmax(0, 1fr));
          gap: 3rem 4rem; align-items: start; }
  .flow > .player { grid-column: span 2; }
  .flow > .node-src, .flow > .soni[data-name="fused"] { grid-column: 2 / span 2; }
  svg.arrows { position: absolute; inset: 0; overflow: visible;
               pointer-events: none; color: var(--ink-quiet); }
  .soniline { display: flex; align-items: center; gap: .6rem; }
  .soniline > :first-child { flex: 1; min-width: 0; }
  .sonihead { display: flex; gap: .8rem; align-items: baseline; margin-bottom: .35rem; }
  .waiting .dimmable { opacity: .4; pointer-events: none; }
  .player.waiting { border-left-color: var(--hairline); }  /* teal = plays */
  /* Progress bar standing in for a player until its file exists: brass
     while working, hatched and still while queued ("dead"), red on error. */
  .prog { position: relative; padding: .3rem 0 .1rem; border-radius: 4px; }
  .progtrack { height: 6px; border-radius: 999px; background: var(--hairline);
               overflow: hidden; }
  .progtrack i { display: block; height: 100%; width: 0; border-radius: inherit;
                 background: var(--brass); transition: width 2s linear; }
  .prog.running .progtrack i, .prog.arriving .progtrack i { animation: sheen 2.4s linear infinite;
    background: linear-gradient(90deg, var(--brass) 40%, #D09540 50%, var(--brass) 60%)
                0 0 / 250% 100%; }
  @keyframes sheen { from { background-position: 100% 0; } to { background-position: -150% 0; } }
  .prog.queued .progtrack { background: repeating-linear-gradient(-45deg,
    var(--hairline) 0 3px, transparent 3px 7px); box-shadow: inset 0 0 0 1px var(--hairline); }
  .prog.failed .progtrack { background: rgba(196,0,0,.25); }
  .prog.finishing .progtrack i { width: 100% !important; transition-duration: .4s; }
  .progcap { display: flex; justify-content: space-between; gap: .8rem;
             margin-top: .3rem; font-size: .8rem; color: var(--ink-quiet); }
  .progcap .act { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .progcap .eta { white-space: nowrap; font-variant-numeric: tabular-nums; }
  .prog.queued .progcap, .prog.absent .progcap { font-style: italic; }
  .prog.failed .progcap { color: var(--signal); }
  .prog:hover::after, .prog:focus-visible::after {
    content: attr(data-tip); position: absolute; left: 0; bottom: calc(100% + .35rem);
    z-index: 5; width: max-content; max-width: 22rem; white-space: pre-line;
    background: var(--ink); color: var(--paper); font-size: .8rem; line-height: 1.4;
    padding: .4rem .65rem; border-radius: 6px; pointer-events: none; }
  .prog.absent:hover::after { content: none; }
  .gpu { display: flex; align-items: center; gap: .9rem; margin: .4rem 0 0;
         padding: .6rem .8rem; background: var(--card); border-radius: 8px;
         border: 1px solid var(--hairline); border-left: 4px solid var(--brass); }
  .gpu > b { font-weight: 500; white-space: nowrap; }
  .gpu .prog { flex: 1; }
  .arrived { animation: arrive .7s ease-out; }
  @keyframes arrive { from { opacity: .35; } }
  .mbusy { font-size: .8rem; color: var(--brass); font-style: italic; }
  @media (prefers-reduced-motion: reduce) {
    .prog .progtrack i, .arrived { animation: none; }
    .progtrack i { transition: none; }
  }
  .docs { display: flex; gap: .35rem; }
  a.doc { display: grid; place-items: center; width: 1.7rem; height: 1.7rem;
          border-radius: 6px; font-size: .85rem; font-weight: 700;
          color: var(--ink-quiet); text-decoration: none; }
  a.doc img, a.doc svg { width: 1.35rem; height: 1.35rem; }
  a.doc:hover { background: var(--paper); color: var(--teal-deep); }
  a.doc.warn { position: relative; }
  a.doc.warn::after { content: "!"; position: absolute; right: -2px; top: -2px;
    width: .8rem; height: .8rem; border-radius: 50%; background: var(--signal);
    color: #fff; font-size: .6rem; line-height: .8rem; text-align: center; }
  .stats { font-size: .85rem; color: var(--ink-quiet); max-width: 75ch; }
  .pending { color: var(--brass); font-style: italic; }
  .error { color: var(--signal); }
  .tabbar { display: flex; flex-wrap: wrap; gap: .4rem; margin: 1.2rem 0 .8rem; }
  .tabbar button { font: inherit; background: none; color: var(--ink);
                   border: 1.5px solid var(--hairline); border-radius: 999px;
                   padding: .4rem 1.2rem; cursor: pointer; }
  .tabbar button:hover { border-color: var(--ink-quiet); }
  .tabbar button.active { background: var(--ink); border-color: var(--ink); color: var(--paper); }
  .tabbar button.add { border-style: dashed; color: var(--ink-quiet); }
  .tabbar button.add.active { border-style: solid; color: var(--paper); }
  .vtabs > .tabpanel.active { border: 1px solid var(--hairline); border-radius: 12px;
                              background: #F0EDE5;
                              padding: 1rem 1.4rem 1.4rem; }
  .seg { gap: 0; margin: 0; }
  .seg button { border-radius: 0; margin-left: -1.5px; }
  .seg button:first-child { border-radius: 999px 0 0 999px; margin-left: 0; }
  .seg button:last-child { border-radius: 0 999px 999px 0; }
  .tabpanel { display: none; }
  .tabpanel.active { display: block; }
  .tabpanel svg { max-width: 100%; height: auto; }
  .score { background: var(--card); border: 1px solid var(--hairline);
           border-radius: 8px; padding: .5rem; }
  g.measure.now * { color: var(--teal); fill: var(--teal); stroke: var(--teal); }
  .score svg { cursor: pointer; }
  form.create { border: 1px solid var(--hairline); background: var(--card);
                border-radius: 8px; padding: 1rem 1.5rem; max-width: 34rem; margin: 1rem 0; }
  form.create label { display: block; margin: .8rem 0 .25rem; font-size: .9rem; }
  form.create input[type=text] { font: inherit; width: 100%; padding: .45rem .7rem;
    border: 1.5px solid var(--hairline); border-radius: 8px; }
  form.create input[type=text]:focus { border-color: var(--teal); outline: none; }
  form.create button { margin-top: 1rem; font: inherit; font-weight: 500; cursor: pointer;
    background: var(--teal); color: #fff; border: none; border-radius: 999px;
    padding: .45rem 1.4rem; }
  form.create button:hover { background: var(--teal-deep); }
  form.create > b:empty { display: none; }
  form.create .link { display: flex; gap: .5rem; margin-top: .4rem; }
  form.create .link input { flex: 1; min-width: 0; box-sizing: border-box; }
  form.create .link button, form.create button.pick { margin-top: 0; color: var(--ink);
    background: none; border: 1.5px solid var(--hairline); }
  form.create .link button:hover, form.create button.pick:hover { background: none;
    border-color: var(--ink-quiet); }
  form.create .or { display: block; margin: .4rem 0; color: var(--ink-quiet); }
  form.create .from-youtube { margin: .5rem 0 .2rem; font-size: .9rem; color: var(--ink-quiet); }
  form.create label.check { display: flex; gap: .6rem; align-items: start; font-size: 1rem; }
  form.create small { display: block; color: var(--ink-quiet); font-size: .85rem; }
  form.create .allowance { margin: 1rem 0 0; padding: .5rem .8rem; font-size: .95rem;
    border-left: 4px solid var(--brass); background: var(--paper); }
  .brand { margin: 0; font-family: var(--serif); color: var(--ink-quiet); }
  .quiet { color: var(--ink-quiet); font-size: .9rem; }
  ul.songs { list-style: none; padding: 0; margin: 0; max-width: 34rem;
             border-top: 1px solid var(--hairline); }
  .song { display: flex; align-items: center; gap: .7rem; min-height: 64px;
          border-bottom: 1px solid var(--hairline); }
  .song .play { flex: none; display: grid; place-items: center; width: 48px; height: 48px;
    border-radius: 50%; background: var(--teal); color: #fff; text-decoration: none; }
  .song .play:is(.busy, .fail) { background: var(--hairline); color: var(--ink-quiet); }
  .song .name { flex: 1; min-width: 0; color: var(--ink); text-decoration: none; }
  .song .name b { display: block; font-weight: 500; overflow: hidden; white-space: nowrap;
                  text-overflow: ellipsis; }
  .song small { display: block; color: var(--ink-quiet); font-size: .85rem; }
  .chip { font-size: .8rem; border-radius: 999px; padding: .1rem .55rem; white-space: nowrap;
          border: 1px solid var(--teal); color: var(--teal-deep); }
  .chip.busy { border-color: var(--brass); color: var(--brass); }
  .chip.fail { border-color: var(--signal); color: var(--signal); }
  ul.projects li { margin: .3rem 0; }
  .scorehead { display: flex; align-items: center; gap: 1rem; flex-wrap: wrap;
               margin: 1.6rem 0 1.1rem; }
  .scorehead .grouplbl { margin: 0; }
  .comment-toggle { font: inherit; cursor: pointer; min-height: 44px;
    padding: .4rem .8rem; border: 1.5px solid var(--hairline);
    border-radius: 999px; background: none; color: var(--ink-quiet); }
  .comment-toggle[aria-pressed="true"] { border-color: var(--brass);
    color: var(--brass); background: rgba(166,99,0,.1); }
  .meter { display: flex; align-items: center; gap: .5rem; margin-left: auto; }
  .meter .mopt { padding: .3rem .55rem; }
  .meter .mopt svg { display: block; }
  .meter .mopt:disabled { opacity: .4; cursor: default; }
  .minfo { width: 1.6rem; height: 1.6rem; border-radius: 50%; font: inherit;
           font-size: .85rem; border: 1.5px solid var(--hairline);
           background: none; color: var(--ink-quiet); cursor: pointer; }
  .minfo:hover { border-color: var(--ink-quiet); }
  .minfo.sm { width: 1.3rem; height: 1.3rem; font-size: .7rem; padding: 0;
              margin-left: .15rem; vertical-align: .1em; font-style: italic;
              font-family: var(--serif); }
  .popcard { background: var(--card); border: 1px solid var(--hairline);
             border-radius: 8px; box-shadow: 0 6px 24px rgba(35,32,25,.18);
             padding: .8rem 1rem; font-size: .9rem; max-width: 26rem;
             box-sizing: border-box; }
  .popcard a { display: block; margin: .25rem 0; }
  #gear-btn { position: fixed; top: 1rem; right: 4.2rem; width: 2.4rem; height: 2.4rem;
              border-radius: 50%; border: 1.5px solid var(--hairline);
              background: var(--card); color: var(--ink-quiet); cursor: pointer;
              box-shadow: 0 2px 8px rgba(35,32,25,.12); }
  #gear-btn:hover { border-color: var(--ink-quiet); }
  #gear-btn svg { vertical-align: middle; }
  #gearmenu { position: fixed; inset: 3.9rem 1.2rem auto auto; margin: 0; }
  .delver { display: block; margin: 1.4rem 0 0 auto; font: inherit; font-size: .85rem;
            background: none; color: var(--ink-quiet); cursor: pointer;
            border: 1.5px solid var(--hairline); border-radius: 999px; padding: .3rem 1rem; }
  /* local recording: arrange view (toolbar, bar ruler, backing and drum lanes) */
  .local-recording { margin: 1.2rem 0; background: var(--card); border: 1px solid var(--hairline); border-radius: 8px; }
  .local-recording button { font: inherit; color: var(--ink); cursor: pointer; }
  .local-recording button:disabled { opacity: .35; cursor: default; }
  .local-recording input { accent-color: var(--teal); }
  .local-recording output { font-variant-numeric: tabular-nums; }
  .local-recording svg { width: 18px; height: 18px; fill: currentColor; }
  .rec-bar { position: relative; display: flex; flex-wrap: wrap; align-items: center; gap: .6rem .9rem;
    padding: .55rem .8rem; border-bottom: 1px solid var(--hairline); }
  .rec-key { width: 40px; height: 40px; flex: none; display: inline-grid; place-items: center; padding: 0;
    border-radius: 50%; border: 1px solid var(--hairline); background: var(--card); }
  .rec-key:hover:not(:disabled) { border-color: var(--ink-quiet); }
  .local-recording .play { background: var(--teal); border-color: var(--teal); color: white; }
  .local-recording .rec { color: var(--signal); }
  .local-recording.armed .rec { animation: rec-blink 1s steps(1) infinite; }
  @keyframes rec-blink { 50% { background: var(--signal); border-color: var(--signal); color: white; } }
  @media (prefers-reduced-motion: reduce) { .local-recording.armed .rec { animation: none; background: #F6D6D2; } }
  /* tabular digits in fixed-width slots: the ticking counter never resizes */
  .rec-count { flex: none; display: flex; align-items: baseline; gap: .6rem; padding: .15rem .8rem; border-radius: 6px;
    background: var(--paper); border: 1px solid var(--hairline); font-variant-numeric: tabular-nums; }
  .rec-count b { font-size: 1.5rem; line-height: 1.1; width: 3.2em; }
  .rec-count span { width: 13ch; }  /* "−10:00.0 / 10:00" */
  .rec-count span, .rec-bar output { font-size: .85rem; color: var(--ink-quiet); }
  .local-recording.recording .rec-count { border-color: var(--signal); }
  .local-recording.recording .rec-count b, .local-recording.armed [data-status] { color: var(--signal); }
  .rec-view { display: flex; border: 1px solid var(--hairline); border-radius: 999px; overflow: hidden; }
  .rec-view button { border: 0; background: none; padding: .25rem .8rem; font-size: .82rem; color: var(--ink-quiet); }
  .rec-view [aria-pressed=true] { background: var(--ink); color: white; }
  .rec-bar [data-status] { flex: 1 1 16rem; min-width: 0; overflow: hidden; white-space: nowrap; text-overflow: ellipsis; }
  .rec-menu { position: absolute; z-index: 20; top: calc(100% + 4px); right: .6rem; width: 23rem; display: grid;
    padding: .35rem; background: var(--card); border: 1px solid var(--hairline); border-radius: 8px;
    box-shadow: 0 10px 30px rgba(35,32,25,.18); }
  .rec-menu > * { display: grid; gap: .1rem; text-align: left; background: none; border: 0; border-radius: 6px; padding: .5rem .65rem; }
  .rec-menu > button:hover { background: var(--paper); }
  .rec-menu span, .rec-menu output { font-size: .8rem; color: var(--ink-quiet); }
  .rec-menu input { width: 4.5em; font: inherit; font-size: .85rem; }
  .rec-menu .danger b { color: var(--signal); }
  .rec-grid { display: grid; grid-template-columns: 19rem 1fr; }
  .rec-grid canvas { display: block; width: 100%; height: 80px; border-bottom: 1px solid var(--hairline); cursor: text;
    touch-action: pan-y; }  /* vertical swipes scroll; the rest is ours (pinch zoom) */
  .rec-grid canvas[data-draw=ruler] { height: 26px; }
  .rec-grid canvas[data-draw=track] { height: 110px; border-bottom: 0; }
  .rec-head { position: relative; display: grid; gap: .3rem; align-content: start; padding: .45rem 1.9rem .45rem .6rem;
    font-size: .85rem; border-right: 1px solid var(--hairline); border-bottom: 1px solid var(--hairline); border-left: 4px solid transparent; }
  .rec-head.ruler { color: var(--ink-quiet); font-size: .72rem; text-transform: uppercase; letter-spacing: .08em; padding-top: .3rem; }
  .rec-head.you { border-bottom: 0; border-radius: 0 0 0 8px; }
  .local-recording.armed .rec-head.you { border-left-color: var(--signal); background: #FFF7F6; }
  .rec-head > b { display: flex; justify-content: space-between; align-items: center; }
  .rec-head select { font: inherit; font-size: .85rem; padding: .15rem .3rem; border: 1px solid var(--hairline);
    border-radius: 6px; background: var(--paper); color: var(--ink); }
  .rec-fader { display: flex; align-items: center; gap: .4rem; }
  .rec-fader input { flex: 1; min-width: 0; }
  .rec-fader output { font-size: .8rem; color: var(--ink-quiet); min-width: 4.4em; }
  .rec-fader span { color: var(--ink-quiet); width: 1.8rem; }
  .rec-t { width: 26px; height: 22px; display: inline-grid; place-items: center; padding: 0; margin-left: .25rem;
    border-radius: 5px; border: 1px solid var(--hairline); background: var(--paper); font-size: .75rem; font-weight: 700; }
  .local-recording .rec-t { color: var(--ink-quiet); }
  .local-recording .rec-t.rec { color: var(--signal); }
  .local-recording.recording .rec { animation: none; background: var(--signal); border-color: var(--signal); color: white; }
  .rec-t svg { width: 12px; height: 12px; }
  .local-recording [data-action=mute][aria-pressed=true] { background: var(--brass); border-color: var(--brass); color: white; }
  .local-recording [data-action=solo][aria-pressed=true] { background: var(--teal); border-color: var(--teal); color: white; }
  .local-recording .rec-clip { font-size: .6rem; font-weight: 700; letter-spacing: .06em; padding: .2rem .3rem;
    border-radius: 3px; border: 1px solid var(--hairline); background: var(--paper); color: #CFC8BB; }
  .local-recording .rec-clip.on { background: var(--signal); border-color: var(--signal); color: white; }
  .rec-meter { position: absolute; right: .5rem; top: .5rem; bottom: .5rem; width: 8px; overflow: hidden;
    border-radius: 2px; background: #EEEAE2; }
  .rec-meter i { position: absolute; inset: 0; clip-path: inset(calc(100% - var(--lv, 0) * 100%) 0 0 0);
    background: linear-gradient(0deg, #2E9E5B 0 75%, #D9A400 75% 94%, var(--signal) 94%); }
  .rec-meter::after { content: ""; position: absolute; inset: 0;
    background: repeating-linear-gradient(0deg, transparent 0 3px, var(--card) 3px 4px); }
  /* flow-diagram cards choose the backing */
  practice-audio, .soniline > practice-audio:first-child { flex: 0 0 auto; margin-right: auto; }
  practice-audio button { display: inline-flex; align-items: center; gap: .45rem; font: inherit; font-size: .85rem;
    color: var(--ink-quiet); background: var(--card); border: 1px solid var(--hairline); border-radius: 999px;
    padding: .2rem .8rem .2rem .45rem; margin-top: .3rem; cursor: pointer; }
  practice-audio button::before { content: ""; width: .8rem; height: .8rem; box-sizing: border-box;
    border-radius: 50%; border: 2px solid currentColor; }
  practice-audio button:hover { border-color: var(--teal); color: var(--teal-deep); }
  practice-audio.on button { color: white; background: var(--teal); border-color: var(--teal); }
  practice-audio.on button::before { background: white; border-color: white; box-shadow: inset 0 0 0 2px var(--teal); }
  practice-audio.on button[aria-busy=true]::before { background: none; box-shadow: none;
    border-color: #ffffff60; border-top-color: white; animation: backing-spin .8s linear infinite; }
  practice-audio.on button[data-progress]::before { border: 0; animation: none;
    background: conic-gradient(white var(--backing-progress), #ffffff60 0);
    mask: radial-gradient(farthest-side, transparent calc(100% - 2px), #000 0); }
  @keyframes backing-spin { to { transform: rotate(360deg); } }
  @media (prefers-reduced-motion: reduce) { practice-audio.on button[aria-busy=true]::before { animation: none; } }
  .player:has(practice-audio.on) { box-shadow: 0 0 0 2px var(--teal); background: #F1F7F8; }
  .delver:hover { color: var(--signal); border-color: var(--signal); }
  .score.placeholder { color: var(--ink-quiet); font-size: .9rem; padding: 1rem; }
  .score.placeholder .prog { max-width: 30rem; margin-top: .5rem; }
  @media (max-width: 64rem) {
    .flow { grid-template-columns: 1fr; gap: 1rem; }
    .flow > .player, .flow > .node-src,
    .flow > .soni[data-name="fused"] { grid-column: auto; }
    svg.arrows { display: none; }
    .rec-grid { grid-template-columns: 12rem 1fr; }
  }
  #help-btn { position: fixed; top: 1rem; right: 1.2rem; width: 2.4rem;
              height: 2.4rem; border-radius: 50%; border: 1.5px solid var(--hairline);
              background: var(--card); color: var(--ink); font: inherit;
              font-size: 1.2rem; cursor: pointer;
              box-shadow: 0 2px 8px rgba(35,32,25,.12); }
  #help-btn:hover { border-color: var(--ink-quiet); }
  #help-btn, #gear-btn { z-index: 20; }
  dialog#help { max-width: 32rem; max-height: 80vh; overflow-y: auto;
                color: var(--ink); background: var(--card);
                border: 1px solid var(--hairline); border-radius: 8px;
                padding: 1rem 1.6rem; box-shadow: 0 6px 24px rgba(35,32,25,.18); }
  dialog#help::backdrop { background: rgba(35,32,25,.4); }
  dialog#help .close { float: right; border: none; background: none;
                       font-size: 1.4rem; cursor: pointer; color: var(--ink-quiet); }
  .score g.note, .score g.rest, .score g.pgHead { cursor: pointer; }
  .score g.note.fb *, .score g.rest.fb *, .score g.pgHead.fb *,
  .score g.measure.fb > g.barLine *, .score g.measure.fb > g.mNum * {
    color: var(--brass); fill: var(--brass); stroke: var(--brass); }
  .comment-mode .score g.note:hover *, .comment-mode .score g.rest:hover *,
  .comment-mode .score g.pgHead:hover * {
    color: var(--brass); fill: var(--brass); stroke: var(--brass); }
  #fbmenu { position: absolute; z-index: 10; background: var(--card);
            border: 1px solid var(--hairline); border-radius: 8px; padding: .8rem 1rem;
            box-shadow: 0 6px 24px rgba(35,32,25,.18); font-size: .9rem;
            box-sizing: border-box; width: min(22rem, calc(100vw - 1rem));
            max-height: calc(100dvh - 1rem); overflow-y: auto; }
  #fbmenu label { display: block; margin: .15rem 0; }
  #fbmenu textarea { font: inherit; width: 100%; margin-top: .4rem;
                     border: 1.5px solid var(--hairline); border-radius: 8px; }
  #fbmenu .row { margin-top: .6rem; display: flex; gap: .6rem; }
  #fbmenu .row button { font: inherit; cursor: pointer; border-radius: 999px;
                        padding: .25rem .9rem; border: 1.5px solid var(--hairline);
                        background: none; }
  #fbmenu .row button[data-act="save"] { background: var(--teal);
                                         border-color: var(--teal); color: #fff; }
  /* phones: the base; the phone layout itself is static/mobile.css */
  @media (max-width: 40rem) {
    body { margin: .75rem; }
    form.create { padding: .8rem 1rem; box-sizing: border-box; max-width: none; }
    form.create input[type=text], form.create input[type=password] {
      min-height: 48px; box-sizing: border-box; font-size: 17px; }
    form.create input[type=file] { min-height: 48px; max-width: 100%; font: inherit;
      font-size: .9rem; color: var(--ink-quiet); }
    form.create input[type=file]::file-selector-button { font: inherit; color: var(--ink);
      min-height: 44px; padding: 0 1.1rem; margin-right: .7rem; border-radius: 999px;
      border: 1.5px solid var(--hairline); background: var(--card); }
    form.create button { min-height: 48px; width: 100%; }
    form.create .link button { width: auto; }
    form.create .or { text-align: center; }
    form.create .names { display: none; }  /* phones: names come from the song */
    .not-on-phones { display: none; }
    form.create label:has(input[type=checkbox]) { display: flex; gap: .6rem;
      align-items: center; min-height: 48px; }
    form.create input[type=checkbox] { width: 22px; height: 22px; }
    ul.projects { padding: 0; list-style: none; }
    ul.projects li { position: relative; margin: 0; padding: .7rem 0;
                     border-bottom: 1px solid var(--hairline); color: var(--ink-quiet); }
    ul.projects a { font-size: 1.15rem; font-weight: 500; }
    ul.projects a::after { content: ""; position: absolute; inset: 0; }  /* whole row taps */
    dialog#help { max-width: none; width: calc(100vw - 1.5rem); box-sizing: border-box;
                  padding: 1rem 1.1rem; max-height: 88dvh; }
    dialog#help svg { max-width: 100%; height: auto; }
    .rec-grid { grid-template-columns: 9.5rem 1fr; }
  }
"""

HELP_HTML = """
<button id="help-btn" title="Help" onclick="document.getElementById('help').showModal()">?</button>
<dialog id="help">
  <button class="close" onclick="document.getElementById('help').close()">×</button>
  <h2>How to use this site</h2>
  <p><b>On a phone</b> a song opens as a practice player for the track
  without drums: the bar ruler (tap or drag to move), <b>Drums</b> to bring
  the drums back in, <b>Speed</b> without changing the pitch, <b>Loop</b>
  (the 4 bars around the playhead; drag the teal band's edges), <b>Click</b>
  (even clicks; turn <b>Accent</b> on for a higher beat one) and
  <b>Count-in</b> (a bar of clicks before playing and before each loop
  pass), and the big &#9654;. A Bluetooth pedal's Space and arrow keys work
  too. <b>&#8943;</b> at the top holds the downloads, the notation, recording
  yourself, all files, the technical log and this help. A <b>Score</b> tab
  appears when the song has notation. The front page then lists <b>Your
  songs</b>, the ones this phone opened: their &#9654; carries on where you
  stopped, with the same loop, speed and drums. Everything below also applies; where
  it says to point at something, the phone shows the same information in
  the Files list.</p>

  <h3>1. Add a song</h3>
  <p>On the front page, paste a public link (a direct link to a music
  file, or on the laptop a YouTube or Google Drive share link) and press
  <b>Make drumless track</b>, or press <b>Pick a song file</b>: choosing
  the file starts it at once. The cloud site cannot fetch from YouTube:
  <a href="/guide/youtube-android">the YouTube guide</a> shows how to save
  a song's sound on an Android phone and upload it. The song is named after the video's title or
  the file's name; adding it again makes its next version. Processing starts immediately in the
  background. First come the <b>drums stem</b> and the track <b>without
  drums</b>, in a few minutes. The drum notation is made only if you tick
  <b>Also write drum notation</b>, or later <b>Make the drum
  notation</b> under the version's players; it takes from minutes up to
  ~10&times; the length of the recording. The project page updates by
  itself: until a result is ready, its player is replaced by a
  <b>progress bar</b> saying what is being done and roughly how long is
  left. A hatched, empty bar is waiting its turn. Point at a bar for the
  estimated percentage — it is an estimate from how long each step usually
  takes. (The full technical log is behind the gear button, top right.) On
  the cloud site the notation is made on a rented cloud graphics card (a
  few cents); an extra bar at the top shows the machine starting up, which
  usually takes 2&ndash;10 minutes, and each pipeline's results appear as
  soon as they are ready. You may close the page: the site keeps working
  for about a quarter of an hour after the last visit, and picks up where
  it left off at the next one. A machine that fails is replaced by
  another, up to five; after that the page offers <b>Try again</b>.</p>

  <h3>2. Versions and pipelines</h3>
  <svg viewBox="0 0 340 70" width="340">
    <rect x="5" y="5" width="90" height="24" rx="12" fill="#232019"/>
    <text x="50" y="21" fill="#FAF9F6" text-anchor="middle" font-size="12">backing track</text>
    <rect x="100" y="5" width="90" height="24" rx="12" fill="none" stroke="#E2DDD2" stroke-width="1.5"/>
    <text x="145" y="21" text-anchor="middle" font-size="12">album take</text>
    <rect x="5" y="38" width="330" height="26" rx="4" fill="#fff" stroke="#E2DDD2"/>
    <text x="15" y="55" font-size="12">players &middot; downloads &middot; scores of the selected version</text>
  </svg>
  <p>Each <b>version</b> of the piece (e.g. the backing track and the album
  recording) has its own tab, with its own address to bookmark or share, and
  a <b>Delete this version</b> button at the bottom. Inside it, independent transcription
  <b>pipelines</b> are compared: <b>adtof</b> (a neural network reading the
  drum mix; most reliable), <b>mdx23c</b> (splits the kit into six
  per-drum tracks first; can tell ride from crash but over-detects), and
  <b>fused</b> (adtof's hits, plus the per-drum tracks to tell ride from
  crash and judge how hard each hit was — the best of both).</p>

  <h3>3. Checking by ear: the sonification</h3>
  <svg viewBox="0 0 340 60" width="340">
    <polyline points="5,30 25,18 45,42 65,25 85,35 105,20 125,40 145,28 165,32 185,22 205,38 225,30"
              fill="none" stroke="#888"/>
    <g fill="#c40000"><circle cx="45" cy="12" r="4"/><circle cx="105" cy="12" r="4"/>
    <circle cx="165" cy="12" r="4"/><circle cx="225" cy="12" r="4"/></g>
    <text x="240" y="16" font-size="11" fill="#c40000">blips = transcribed hits</text>
    <text x="240" y="34" font-size="11" fill="#555">wave = original music</text>
  </svg>
  <p>The <b>sonification</b> is the original recording with a synthetic blip
  added at every transcribed hit (low thump = kick, snappy noise = snare,
  high ticks = hi-hat/cymbals). A missing blip means a missed hit, a blip
  with no drum under it is a false detection, a wrong-sounding blip is the
  wrong drum.</p>

  <h3>4. Following the score</h3>
  <p>While any player is playing, the bar you are hearing is
  <span style="color:#0E7386"><b>highlighted in teal</b></span> in the scores
  of the same version.</p>
  <p>It also works the other way: <b>tap or click anywhere in any bar</b>,
  including a note or rest, and the recording plays from that bar.
  It uses whichever player is already playing, or the one you listened to
  last, or the original.</p>

  <p>Above the score, a small two-option switch shows the piece's meter:
  <b>steady</b> (the detected time signature, barlines straightened — the
  default) or <b>changing</b> (keep the detected barlines exactly as heard).
  It can be switched only when the beat detector actually heard bars of
  unequal length; the <b>?</b> next to it explains the details.</p>

  <h3>5. Downloads</h3>
  <p>Each pipeline's result files are the small icons to the right of its
  sonification player (point at one to see its name) — click one to
  download it, or drag it straight into your file manager. The green
  <b>MusicXML</b> logo opens directly in MuseScore (File &rarr; Open) and is
  always available; the purple <b>MuseScore</b> logo appears when automatic
  conversion succeeded. The round plug is <b>MIDI</b>, which plays the
  transcription; the { } braces are JSON files with the raw detection
  data.</p>

  <h3>Local drum recording</h3>
  <p>Each version can keep your own drum track in this browser. Use wired
  headphones. Choose what to play along to with <b>Use as backing</b> in the
  diagram or in the Backing lane below it. Press &#9679; and then &#9654; (or R,
  then Space): playback starts two bars early and recording starts at the
  playhead. From the very beginning you get a two-bar metronome count-in.
  Pressing &#9679; while playing punches in at once; pressing it again punches
  out. Pause keeps recording armed; jumping elsewhere disarms it. Only the
  passage the playhead crosses is replaced, and &#8630; undoes the last one.
  M mutes your track, S plays it alone. You never hear the microphone itself.</p>
  <p>The &#8943; menu exports the whole song as a WAV with the mix you last
  listened to (the menu shows it), imports an audio file as your track, sets
  the latency correction (60&nbsp;ms is a starting guess; changing it moves
  all your takes, so adjust it by ear while one plays) and clears your track. The volume slider changes only what you hear.
  Recordings are separate for each address, port and browser profile, and
  need HTTPS or localhost. Keys: Space play/pause, R record, M mute, S solo,
  Home back to start, Ctrl+Z undo.</p>
  <p>On a touch screen, pinch the lanes with two fingers to zoom in and out,
  and tap or drag sideways to move the playhead. On a phone, Undo is in the
  &#8943; menu.</p>

  <h3>6. Giving feedback on the score</h3>
  <p>Turn on <b>Comment on symbols</b> above the score. Tap or click a note
  or rest to record what is wrong there (extra note, missing note, wrong
  rhythm&hellip; or free text). Tap empty space in a bar to comment on the
  whole bar, such as a wrong time signature or a missing symbol. These
  touches never start playback. Turn the switch off to play from bars again.</p>
  <p>With a mouse, <b>right-click reverses the action</b>: it opens a symbol
  or bar comment in playback mode, and plays from the bar in comment mode.
  This does not change the switch.</p>
  <p>Notes with saved feedback are tinted orange; bars with feedback have
  orange barlines. Hover to read the comment, or use the commenting action
  again to edit or remove it. Commenting on the score's title takes general
  feedback about the whole transcription. Feedback is stored with
  the other result files (feedback.json). On the public cloud site, reading
  or saving feedback, opening the pipeline log, switching the meter and
  deleting a version ask for the site's password once per browser.</p>
  <p>The source code is on <a href="https://github.com/akaihola/drum-transcribe">GitHub</a>.</p>
</dialog>
"""

CREATE_FORM = """
<form class="create" onsubmit="submitCreate(this); return false">
  <b>__FORM_TITLE__</b>
  <div class="link"><input type="text" name="url" autocapitalize="off"
    autocomplete="off" spellcheck="false" placeholder="Link to a song"
    aria-label="A link to a song (a music file; on the laptop also YouTube)">
    <button type="button" class="paste" hidden onclick="pasteLink(this.form)">Paste</button></div>
  <span class="or">or</span>
  <button type="button" class="pick" onclick="this.form.file.click()">Pick a song file</button>
  <p class="from-youtube">A song from YouTube, on an Android phone?
    <a href="/guide/youtube-android">The YouTube guide</a> shows how.</p>
  <input type="file" name="file" accept="audio/*,video/*" hidden
    onchange="this.files.length && submitCreate(this.form)">
  <button>Make drumless track</button>
  <label class="check"><input type="checkbox" name="notation"><span>Also write drum
    notation <small>Slower; you can also ask for it later.</small></span></label>
  <div class="names">__PROJECT_FIELD__
    <label>Version name (optional; else 1, 2, 3…)</label>
    <input type="text" name="version"></div>
  <p class="allowance" hidden></p>
  <label class="unlock" hidden>Got an invite? Open its link once on this phone
    or computer, and it remembers you for a year. Only have the password?
    Type it here, then add your song:
    <input type="password" name="password" autocomplete="current-password"></label>
  <span class="pending"></span>
</form>
<script>
const unlock = password => fetch("/api/unlock", { method: "POST",
  headers: { "Content-Type": "application/json" }, body: JSON.stringify({ password }) });

async function pasteLink(form) {
  try { form.url.value = (await navigator.clipboard.readText()).trim(); }
  catch (e) { form.url.focus(); }  // refused: the visitor pastes by hand
}

// How many new songs this browser may add today, in words; the password
// field only when the shared ones are used up.
async function showAllowance(form, said = "") {
  const a = await fetch("/api/allowance").then(r => r.json()).catch(() => ({}));
  const when = new Date(a.renews * 1000).toLocaleString("en-GB",
    { weekday: "short", hour: "2-digit", minute: "2-digit" });
  const songs = n => `${n} song${n === 1 ? "" : "s"}`;
  const note = form.querySelector(".allowance");
  note.textContent = said + ({
    anon: a.left ? `No account needed. Today the site has ${songs(a.left)} left for
      everyone without an invite. Got an invite link? Open it once and this
      browser can add your own songs.`
      : `Today's free songs are used up. The next one fits after ${when}.`,
    invite: a.left ? `Your invite: ${a.left} of ${songs(a.daily)} left today.`
      : `You have added all ${songs(a.daily)} of your invite for now. The next one fits after ${when}.`,
    owner: "Unlocked: no daily limit.",
  }[a.kind] || "");
  note.hidden = !note.textContent;
  form.querySelector(".unlock").hidden = !(a.kind === "anon" && !a.left);
}

async function submitCreate(form) {
  const status = form.querySelector(".pending");
  const file = form.file.files[0], url = form.url.value.trim();
  if (!file && !url) {
    status.textContent = "Paste a link first, or pick a song file.";
    form.url.focus();
    return;
  }
  const names = { project: form.project ? form.project.value.trim() : PROJECT,
                  version: form.version.value.trim() };
  const notation = form.notation.checked;
  try {
    if (form.password.value && !(await unlock(form.password.value)).ok)
      throw new Error("that password did not work");
    let resp;
    if (file) {
      status.textContent = "uploading…";
      resp = await fetch("/api/upload?" + new URLSearchParams({ ...names,
        filename: file.name, ...(notation ? { notation: 1 } : {}) }), { method: "PUT", body: file });
    } else {
      status.textContent = "starting…";
      resp = await fetch("/api/create", { method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ...names, url, notation }) });
    }
    if (resp.status === 413)  // from us or, without JSON, from Cloudflare
      throw new Error("the file is too big. The site takes files of up to 100 MB.");
    const d = await resp.json();
    if (resp.status === 429) {  // the note says why, and when
      status.textContent = "";
      form.file.value = "";
      await showAllowance(form);
      form.querySelector(".allowance").scrollIntoView({ block: "center" });
      return;
    }
    if (!resp.ok) throw new Error(d.error || resp.statusText);
    location.href = `/p/${d.project}/${d.version}`;
  } catch (e) {
    status.textContent = "Failed: " + e.message;
    form.file.value = "";
  }
}

for (const b of document.querySelectorAll("form.create .paste"))
  b.hidden = !navigator.clipboard?.readText;
</script>
"""

MAIN_HTML = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover, interactive-widget=resizes-content">
<title>drum-transcribe</title>__FONTS__<style>__STYLE__</style></head>
<body>
__HELP__
<p class="brand">drum-transcribe</p>
<h1>Play along without the drums</h1>
<p>Give us a song: in a few minutes it plays here without its drums. Drum
sheet music too, if you ask for it.</p>
__CREATE_FORM__
<section id="mine" hidden><h2>Your songs</h2><ul class="songs"></ul>
<p class="quiet">&#9654; carries on where you stopped, with the same loop, speed
and drums.</p></section>
<section class="everyone __EVERYONE__"><h2>Everyone's songs</h2>
<ul class="projects" id="projects"><li>loading…</li></ul></section>
<script>
const PROJECT = "";
const esc = s => String(s).replace(/[&<>"]/g, c => `&#${c.charCodeAt(0)};`);
// Your songs: the ones this browser opened, newest first, each with the
// place and settings its player remembers (practice.js, localStorage).
function yourSongs(d) {
  const known = new Map(d.projects.flatMap(p => p.versions.map(v =>
    [`practice:${p.name}/${v.name}`, { p, v }])));
  const rows = Object.keys(localStorage).filter(k => known.has(k))
    .map(k => ({ ...known.get(k), ...JSON.parse(localStorage[k]) }))
    .sort((a, b) => b.at - a.at).map(({ p, v, s, at }) => {
      const t = v.progress.tasks[v.source ? "drums" : "src"] || {}, busy = !v.drumless && !v.error;
      const chip = v.error ? ["fail", "failed"] : v.drumless ? ["ready", "ready"]
        : ["busy", t.eta != null ? `${Math.max(1, Math.round(t.eta / 60))} min left` : "working"];
      const day = new Date(at).toDateString() === new Date().toDateString() ? "today"
        : new Date(at).toLocaleDateString("en-GB", { day: "numeric", month: "short" });
      const how = v.error ? esc(v.error) : busy ? `added ${day}` : [s.loop && `bars ${s.loop[0]}–${s.loop[1] - 1} loop`,
        `${Math.round(s.speed * 100)} %`, s.drums && `drums ${Math.round(s.drums * 100)} %`, day].filter(Boolean).join(" · ");
      const url = `/p/${p.name}/${v.name}`, name = p.name.replaceAll("-", " ") +
        (p.versions.length > 1 ? ` (${v.name})` : "");
      return `<li class="song"><a class="play ${chip[0]}" href="${url}#play" aria-label="Play ${name}">&#9654;</a>
        <a class="name" href="${url}"><b>${name}</b><small>${how}</small></a>
        <span class="chip ${chip[0]}">${chip[1]}</span></li>`;
    });
  const mine = document.getElementById("mine");
  mine.querySelector("ul").innerHTML = rows.join("");
  mine.hidden = !rows.length;
  if (rows.length) document.querySelector("h1").after(mine);  // coming back: the songs first
  return d.projects.some(p => p.versions.some(v => !v.drumless && !v.error));
}
(function songs() {
  fetch("/api/index").then(r => r.json()).then(d => {
    const ul = document.getElementById("projects");
    ul.innerHTML = d.projects.map(p =>
      `<li><a href="/p/${p.name}">${p.name}</a> — ` +
      p.versions.map(v => v.name).join(", ") + `</li>`).join("")
      || "<li>none yet</li>";
    if (yourSongs(d)) setTimeout(songs, 10000);  // a song is being made: keep its time fresh
  });
})();
// An invite link carries its password after "#invite=": the address bar
// drops it at once, and the browser is unlocked for a year. The link may
// also arrive while this page is open (only the part after # changes).
const form = document.querySelector("form.create");
function takeInvite() {
  const invite = new URLSearchParams(location.hash.slice(1)).get("invite");
  if (invite === null) return showAllowance(form);
  history.replaceState(null, "", location.pathname + location.search);
  unlock(invite).then(r => showAllowance(form, r.ok ? "Invite accepted: this browser remembers you for a year. "
    : "This invite link did not work; ask for a new one. "));
}
takeInvite();
addEventListener("hashchange", takeInvite);
// A link shared from another app (Android, after Add to Home screen): it
// waits in the field for one tap, so no other site can start a song here.
const shared = new URLSearchParams(location.search);
const link = shared.get("url") ||
  (shared.get("text") || "").split(/[ \\n]/).find(w => /^https?:/.test(w));
if (link) {
  form.url.value = link;
  history.replaceState(null, "", "/");
  form.querySelector(".pending").textContent = "Shared link: tap Make drumless track.";
}
</script>
</body></html>
"""

PROJECT_HTML = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover, interactive-widget=resizes-content">
<title>drum-transcribe</title>__FONTS__<style>__STYLE__</style>
<link rel="stylesheet" href="/static/track-layout.css?v=20261228-video">
<script src="/static/track-layout.js?v=20261228-video"></script>
<script>
// Phones get their own layout (static/mobile.css + .js, the practice player;
// bump ?v= when changing them or practice.js: the CDN keeps old copies); the
// page announces every (re)render of a version with a "rendered" event.
const NARROW = matchMedia("(max-width: 40rem)").matches;
if (NARROW) {
  document.documentElement.classList.add("mobile");
  document.write(`<link rel="stylesheet" href="/static/mobile.css?v=20261225-failed">
    <script type="module" src="/static/mobile.js?v=20261228-unlock"><\\/script>`);
} else {
  document.write(`<script type="module" src="/static/progressive-desktop.js?v=20261110-library"><\\/script>`);
}
</script>
</head>
<body>
__HELP__
<button id="gear-btn" title="Advanced: pipeline logs" popovertarget="gearmenu">
  <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor"
       stroke-width="1.8" stroke-linecap="round"><circle cx="12" cy="12" r="3.4"/>
  <path d="M12 2.5v3M12 18.5v3M2.5 12h3M18.5 12h3M5.3 5.3l2.2 2.2M16.5 16.5l2.2 2.2M18.7 5.3l-2.2 2.2M7.5 16.5l-2.2 2.2"/></svg>
</button>
<div popover id="gearmenu" class="popcard"></div>
<p><a href="/">&larr; all projects</a></p>
<h1 id="title"></h1>
<div id="app">loading…</div>
<div id="addform" hidden>
__CREATE_FORM__
</div>
<script type="module" src="/static/local-recording.js?v=20261228-video"></script>
<script>
// Each version has its own address, /p/<project>/<version>.
const [PROJECT, VERSION] = location.pathname.split("/").slice(2).map(decodeURIComponent);
const DOWNLOADS = __DOWNLOADS__;
const VARIANTS = __VARIANTS__;
document.getElementById("title").textContent = PROJECT;

const IC_WAVE = `<svg class="ic" viewBox="0 0 26 24" fill="none" stroke="currentColor"
  stroke-width="2" stroke-linecap="round"><path d="M3 10v4M7 7v10M11 4v16M15 8v8M19 5v14M23 10v4"/></svg>`;
const IC_DRUM = `<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor"
  stroke-width="1.6" stroke-linecap="round"><path d="M3.5 2.5 11 9M20.5 2.5 13 9"/>
  <ellipse cx="12" cy="12" rx="8.5" ry="3"/>
  <path d="M3.5 12v5.5c0 1.8 3.8 3.2 8.5 3.2s8.5-1.4 8.5-3.2V12"/></svg>`;
const IC_CLOUD = `<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor"
  stroke-width="1.6" stroke-linejoin="round"><path d="M7 18.5h10.5a4 4 0 0 0 .6-7.95
  A6 6 0 0 0 6.6 9.3 4.6 4.6 0 0 0 7 18.5z"/></svg>`;

const INFO = {
  original: "The recording this version was made from — the sound of your upload or link. In songs added since the end of 2026, titles, pictures, and the place and time of recording stored in the file are left out. For a song from a YouTube link, Show YouTube's player plays it from YouTube instead: only then does this page connect to YouTube.",
  drums: "Only the drums, pulled out of the full mix by Demucs, a neural network that separates instruments. All transcription starts from this.",
  drumless: "The rest of the band, with the drums removed by Demucs. Play along on your own kit. Some drum sound may remain. Download it to play along away from this page.",
  sonis: "The original recording with a synthetic blip added at every transcribed hit: low thump = kick, snappy noise = snare, high ticks = hi-hat and cymbals. A missing blip is a missed hit; a blip with nothing under it is a false detection. Each pipeline gets its own sonification so you can compare them by ear.",
  adtof: "A neural network trained to read a full drum mix straight into notes. The most reliable pipeline, and the first to finish.",
  mdx23c: "First splits the drums into six per-drum tracks (kick, snare, toms, hi-hat, ride, crash), then detects hits in each track separately. Can tell ride from crash, but tends to over-detect.",
  fused: "adtof's hits, checked against the six per-drum tracks to tell ride from crash and to judge how hard each hit was — the best of both pipelines.",
};

function infoBtn(vname, key, id = key) {
  return `<button class="minfo sm" popovertarget="i--${vname}--${id}"
    title="what is this?">i</button>
    <div popover id="i--${vname}--${id}" class="popcard">${INFO[key]}</div>`;
}

// An info note opens just above its button (below when there is no room
// above), centred on it but kept inside the surrounding tab panel.
// Placed in the frame before its first paint, so it never flashes centred.
document.addEventListener("beforetoggle", e => {
  const pop = e.target, btn = pop.previousElementSibling;
  if (e.newState === "open" && btn?.classList.contains("minfo"))
    requestAnimationFrame(() => placeNote(pop, btn));
}, true);
function placeNote(pop, btn) {
  const m = 8, b = btn.getBoundingClientRect();
  const area = btn.closest(".tabpanel").getBoundingClientRect();
  const lo = Math.max(area.left, 0) + m, hi = Math.min(area.right, innerWidth) - m;
  Object.assign(pop.style, {inset: "auto", margin: 0, maxWidth: `min(26rem, ${hi - lo}px)`});
  const p = pop.getBoundingClientRect();
  const x = Math.min(Math.max(b.left + b.width / 2 - p.width / 2, lo), hi - p.width);
  const y = b.top - p.height - m >= 0 ? b.top - p.height - m : b.bottom + m;
  Object.assign(pop.style, {left: `${x}px`, top: `${y}px`});
}

// Stands in for a player until its file exists; showProgress fills it in
// from the server's estimates (task = src, drums, gpu or a pipeline name).
function progBar(task) {
  return `<div class="prog" data-task="${task}" role="progressbar" tabindex="0"
    aria-valuemin="0" aria-valuemax="100"><div class="progtrack"><i></i></div>
    <div class="progcap"><span class="act"></span><span class="eta"></span></div></div>`;
}

const audioTag = url => url && `<audio controls preload="none" src="${url}"></audio>`;

// One source/derived audio node in the flow diagram; a progress bar until
// its player exists.
function node(task, cls, icon, label, info, player, download = "") {
  return `<figure class="player node ${cls} ${player ? "" : "waiting"}" data-piece="${task}">
    <figcaption>${icon}<b>${label}</b>${info}${download}</figcaption>
    ${player || progBar(task)}
  </figure>`;
}

// YouTube's own embedded player, for the recorder's Backing lane (Show
// YouTube's player) with the parts of the <audio> interface it relies on
// (paused, currentTime, volume, play(), pause() and the events).
let ytApi;
customElements.define("backing-video", class extends HTMLElement {
  connectedCallback() {
    if (this.firstChild) return;
    ytApi ??= new Promise((resolve, reject) => {
      window.onYouTubeIframeAPIReady = resolve;
      document.head.append(Object.assign(document.createElement("script"),
        { src: "https://www.youtube.com/iframe_api", onerror: reject }));
    });
    this.innerHTML = `<div></div>`;
    this.playing = false;
    ytApi.then(() => { if (!this.isConnected) return; this.yt = new YT.Player(this.firstChild, {
      videoId: this.getAttribute("video"),
      playerVars: { playsinline: 1, rel: 0, origin: location.origin },
      events: {
        onReady: () => {
          this.ready = true;
          this.volume = this.vol ?? 1;
          // seekTo starts a video that has not played yet, so only when wanted
          if (this.playing) { this.yt.seekTo(this.start ?? 0, true); this.yt.playVideo(); }
          else this.yt.cueVideoById(this.getAttribute("video"), this.start ?? 0);
        },
        onStateChange: e => {
          clearInterval(this.timer);
          if (e.data === YT.PlayerState.PLAYING) {
            this.playing = true;
            this.dispatchEvent(new Event("play"));
            this.timer = setInterval(() => this.dispatchEvent(new Event("timeupdate")), 250);
          } else if (e.data !== YT.PlayerState.BUFFERING) {
            this.playing = false;
            if (e.data === YT.PlayerState.PAUSED) this.dispatchEvent(new Event("pause"));
            if (e.data === YT.PlayerState.ENDED) this.dispatchEvent(new Event("ended"));
          }
        },
        onError: () => this.dispatchEvent(new Event("error")),
        onAutoplayBlocked: () => this.dispatchEvent(new Event("blocked")),
      },
    }); }).catch(() => this.dispatchEvent(new Event("error")));
  }
  disconnectedCallback() { clearInterval(this.timer); this.yt?.destroy(); }
  get paused() { return !this.playing; }
  get readyState() { return 1; }  // seeks before the player is ready are queued
  get currentTime() { return this.ready ? this.yt.getCurrentTime() : this.start ?? 0; }
  set currentTime(t) { if (this.ready) this.yt.seekTo(t, true); else this.start = t; }
  get volume() { return this.vol ?? 1; }
  set volume(v) { this.vol = +v; if (this.ready) this.yt.setVolume(this.vol * 100); }
  play() { this.playing = true; if (this.ready) this.yt.playVideo(); }
  pause() { this.playing = false; if (this.ready) this.yt.pauseVideo(); }
});
const MEDIA = "audio, practice-audio";

function dragFile(e, name, url) {
  e.dataTransfer.setData("DownloadURL",
    `application/octet-stream:${name}:${location.origin}${url}`);
}

// One small download tile per file: the MuseScore and MusicXML logos, the
// MIDI 5-pin DIN plug, braces for JSON; the tooltip names the file.
const FILE_LOGOS = {
  mscz: `<img src="/static/musescore.svg" alt="">`,
  musicxml: `<img src="/static/musicxml.png" alt="">`,
  mid: `<svg viewBox="0 0 32 32"><circle cx="16" cy="16" r="11" fill="none"
    stroke="currentColor" stroke-width="2"/><g fill="currentColor">
    <circle cx="9.5" cy="18.5" r="1.8"/><circle cx="12" cy="12" r="1.8"/>
    <circle cx="16" cy="9.5" r="1.8"/><circle cx="20" cy="12" r="1.8"/>
    <circle cx="22.5" cy="18.5" r="1.8"/></g></svg>`,
  json: `{ }`,
};

const esc = s => String(s).replace(/[&"<]/g,
  c => ({"&": "&amp;", '"': "&quot;", "<": "&lt;"})[c]);

// problems: MuseScore's complaints when it only saved the file when forced.
function docIcon(file, label, url, problems) {
  const warn = problems ? `\n\n⚠ MuseScore found problems and saved the file ` +
    `anyway, so these bars may look wrong:\n${esc(problems)}` : "";
  return `<a class="doc${problems ? " warn" : ""}" href="${url}" download
    title="${file}: ${label} — click to download, or drag into a folder${warn}"
    ondragstart="dragFile(event, '${file}', '${url}')"
    >${FILE_LOGOS[file.split(".").pop()] || FILE_LOGOS.json}</a>`;
}

function soniRow(v, name) {
  const variant = v.variants.find(x => x.name === name);
  const url = variant && variant.files["sonification.ogg"];
  let inner = `<div class="sonihead"><b>${name}</b>${infoBtn(v.name, name)}
    <span class="stats">sonification${infoBtn(v.name, "sonis", "sonis-" + name)}` +
    (variant ? ` · ${variant.n_events} hits, ${variant.n_suspect} suspect` : "") +
    `</span></div><div class="soniline">` +
    (audioTag(url) || progBar(name));
  if (variant)
    inner += `<div class="docs dimmable">` + DOWNLOADS.map(([file, label]) =>
      variant.files[file] ? docIcon(file, label, variant.files[file],
        file === "score.mscz" && variant.mscz_problems) : "").join("") + `</div>`;
  inner += `</div>`;
  return `<div class="player soni ${url ? "" : "waiting"}" data-name="${name}"
    data-piece="${name}">${inner}</div>`;
}

// Three miniature bars on a one-line staff; sigs = [[num, den], ...] with
// one entry (steady meter) or one per bar (changing meter).
function meterSvg(sigs) {
  let s = `<svg viewBox="0 0 100 28" width="100" height="28" aria-hidden="true"
    stroke="currentColor" fill="currentColor">
    <line x1="1" y1="14" x2="99" y2="14" stroke-width="1"/>`;
  for (const x of [1, 33, 65, 98])
    s += `<line x1="${x}" y1="4" x2="${x}" y2="24" stroke-width="${x === 98 ? 3 : 1}"/>`;
  sigs.forEach(([n, d], i) => {
    const x = [5, 37, 69][i];
    s += `<text x="${x}" y="13" font-size="11" font-weight="700" stroke="none"
            class="${i === 0 ? "msig-num" : ""}">${n}</text>
          <text x="${x}" y="25" font-size="11" font-weight="700" stroke="none">${d}</text>`;
  });
  return s + `</svg>`;
}

function setMeter(version, raw, btn) {
  if (btn.classList.contains("active") || btn.disabled) return;
  for (const b of btn.closest(".mseg").querySelectorAll(".mopt"))
    b.classList.toggle("active", b === btn);
  setRawBars(version, raw);
}

function meterCtl(v) {
  const toggleable = v.irregular || v.raw_bars;
  return `<div class="meter ${v.tracked ? "" : "waiting"}" data-version="${v.name}"
    ${v.tracked ? "" : `title="available once the beats and barlines are found"`}>
    <div class="tabbar seg mseg dimmable">
      <button class="mopt ${v.raw_bars ? "" : "active"}"
        title="Steady meter: barlines straightened to the piece&#39;s usual bar length"
        onclick="setMeter('${v.name}', false, this)">${meterSvg([[4, 4]])}</button>
      <button class="mopt ${v.raw_bars ? "active" : ""}" ${toggleable ? "" : "disabled"}
        title="${toggleable
          ? "Changing meter: keep the detected barlines exactly as heard"
          : "No uneven bars were detected in this piece"}"
        onclick="setMeter('${v.name}', true, this)">${meterSvg([[4, 4], [7, 8], [3, 4]])}</button>
    </div>
    <button class="minfo" popovertarget="mx--${v.name}" title="What is this?">?</button>
    <div popover id="mx--${v.name}" class="popcard">
      If the beat detector hears bars of unequal length, the barlines are
      straightened automatically to the piece&#39;s usual bar length (left
      option, showing the detected time signature). Choose the right option
      only if the piece genuinely changes meter — the detected barlines are
      then kept exactly as heard. Switching recomputes the scores, which
      takes about a minute; the page updates by itself. Bar numbers can
      shift, which orphans feedback already given.</div>
    <span class="mbusy" hidden>recomputing…</span>
  </div>`;
}

// Derivation arrows: original -(Demucs)-> without drums and drums stem;
// drums stem -> adtof, mdx23c;
// both of those -> fused. Drawn as an SVG overlay from live element
// positions, so it survives any wrapping; redrawn on tab switches and
// resizes (hidden panels have no layout).
function drawArrows(panel) {
  TrackLayout.draw(panel?.querySelector(".track-grid"));
}
// Show a version tab's contents: arrows, and the players' durations (fetched
// only for the visible version, to spare bandwidth).
function showPanel(panel) {
  drawArrows(panel);
  panel?.querySelector("section[data-song]")?.practice?.remember();
  panel?.querySelector("section[data-song]")?.recording?.loadMetadata();
  panel?.querySelectorAll("audio").forEach(a => a.preload = "metadata");
}
window.addEventListener("resize", () =>
  document.querySelectorAll(".vtabs > .tabpanel.active").forEach(drawArrows));

// Verovio, which draws the scores: 8 MB, so only for a page that has one.
let verovioReady, drawn = 0;
const loadVerovio = () => verovioReady ??= new Promise((resolve, reject) =>
  document.head.append(Object.assign(document.createElement("script"), {
    src: "/static/verovio-6.5.0.js",
    onload: () => verovio.module.onRuntimeInitialized = resolve,
    onerror: () => { verovioReady = null; reject(); } })));
let SCORE_SCALE = +(localStorage.scoreScale || 45);  // phones; % of Verovio size

// Changing existing results, and seeing the logs and comments, needs the
// unlock password where the server is throttled (the public site). The
// cookie /api/unlock sets lasts a year, so this happens once per browser.
let locked = false;  // the server's word (/api/index): no password given yet
async function askPassword() {
  const password = prompt("This needs a password — ask the site " +
                          "owner for one. It is remembered on this browser.");
  if (!password) return false;
  locked = !(await unlock(password)).ok;
  if (locked) alert("Wrong password.");
  else {  // what only password holders see appears: comments, their download, the logs
    await Promise.all(Object.keys(rendered).map(refreshVersion)).catch(() => {});  // offline
    await Promise.all([...document.querySelectorAll(".score[data-url]")].map(loadFeedback));
  }
  return !locked;
}

async function postGated(url, body) {
  const send = () => fetch(url, { method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body) });
  const r = await send();
  return r.status === 403 && await askPassword() ? send() : r;
}

async function deleteVersion(version) {
  if (!confirm(`Delete the version "${version}" and all its results? ` +
               "This cannot be undone.")) return;
  const r = await postGated("/api/delete", { project: PROJECT, version });
  if (r.ok) location.href = `/p/${PROJECT}`;
  else alert("Deleting failed: " + ((await r.json()).error || r.statusText));
}

async function retryVersion(version) {
  const r = await postGated("/api/retry", { project: PROJECT, version });
  if (r.ok) { await refreshVersion(version); pollProgress(); }
  else alert("Trying again failed: " + ((await r.json()).error || r.statusText));
}

async function makeNotation(version, box) {
  box.disabled = true;
  const r = await postGated("/api/notation", { project: PROJECT, version });
  if (r.ok) location.reload();  // the notation's players and bars appear
  else {
    box.checked = box.disabled = false;
    alert("Starting the notation failed: " + ((await r.json()).error || r.statusText));
  }
}

async function setRawBars(version, raw) {
  const r = await postGated("/api/rawbars", { project: PROJECT, version, raw });
  if (r.ok) pollProgress();
  else alert("Changing the setting failed.");
}

// A version's panel as separately replaceable pieces (each root element
// carries data-piece), so a result that becomes ready swaps in on its own
// without touching players that are playing.
function versionPieces(v) {
  const pieces = {
    err: `<p class="error" data-piece="err" ${v.error ? "" : "hidden"}>Processing
      failed: ${esc(v.error)}
      <span class="errdo">${v.retry ? `<button onclick="retryVersion('${v.name}')">Try again</button>` : ""}
      ${NARROW ? `<button onclick="deleteVersion('${v.name}')">Delete this version</button>` : ""}</span>
      <br>You can add the piece again as a new version on the
      “+ add a version” tab, for example by uploading its audio file. The
      pipeline log (gear button, top right) has the details.</p>`,
    src: node("src", "node-src", IC_WAVE, "original", infoBtn(v.name, "original"),
              audioTag(v.source)),
    drums: node("drums", "node-drums", IC_DRUM, "drums stem", infoBtn(v.name, "drums"),
                audioTag(v.drums)),
    drumless: node("drumless", "drumless", IC_WAVE, "without drums",
                  infoBtn(v.name, "drumless"), audioTag(v.drumless),
                  v.drumless ? `<a class="download" href="${v.drumless}"
                    download="${PROJECT}-${v.name}-without-drums.${v.drumless.split(".").pop()}"
                    title="Save the track to play along away from this page">Download</a>` : ""),
  };
  if (v.notation) for (const name of VARIANTS) pieces[name] = soniRow(v, name);
  const scored = VARIANTS.map(n => v.variants.find(x => x.name === n))
    .filter(x => x && x.files["score.musicxml"]);
  let score = `<div class="tabs stabs" data-piece="score"><div class="scorehead">
           <span class="grouplbl">Score</span>`;
  if (scored.length)
    score += `<div class="tabbar seg">` + scored.map((x, j) =>
      `<button class="${j ? "" : "active"}" data-target="s--${v.name}--${x.name}">${x.name}</button>`
    ).join("") + `</div>`;
  if (scored.length)
    score += `<button class="comment-toggle" type="button"
      aria-pressed="false">Comment on symbols</button>`;
  score += (v.notation ? meterCtl(v) : "") + `</div>`;
  if (scored.length)
    score += scored.map((x, j) =>
      `<div class="tabpanel ${j ? "" : "active"}" id="s--${v.name}--${x.name}">
       <div class="score" data-url="${x.files["score.musicxml"]}">rendering…</div></div>`
    ).join("");
  else if (v.notation)
    score += `<div class="score placeholder">The score appears here when adtof
      finishes.${progBar("adtof")}</div>`;
  else
    score += `<div class="score placeholder"><label><input type="checkbox"
      onchange="makeNotation('${v.name}', this)"> Make the drum notation</label>:
      sheet music for this version, with a sonification per pipeline to check
      it by ear. It takes several minutes; this page shows its progress.</div>`;
  pieces.score = score + `</div>`;
  return pieces;
}

const rendered = {};  // version name -> piece key -> html last put on the page

function showLogs(versions) {
  document.getElementById("gearmenu").innerHTML =
    versions.filter(v => v.log).map(v =>
      `<a href="${v.log}">pipeline log — ${v.name}</a>`).join("") ||
    (locked ? `<button onclick="askPassword()">Show the pipeline logs (needs
      a password)</button>` : "No pipeline logs yet.");
}

async function build() {
  const index = await fetch("/api/index").then(r => r.json());
  const project = index.projects.find(p => p.name === PROJECT);
  locked = index.locked;
  const app = document.getElementById("app");
  const versions = project ? project.versions : [];
  const shown = versions.find(v => v.name === VERSION) || versions[0];
  let html = `<span class="grouplbl">Versions</span>
    <div class="tabs vtabs"><div class="tabbar">` +
    versions.map(v =>
      `<button class="${v === shown ? "active" : ""}" data-target="v--${v.name}">${v.name}</button>`
    ).join("") +
    `<button class="add ${shown ? "" : "active"}"
      data-target="v--__add">+ add a version</button>
      <label class="vol" title="volume of all players">volume
        <input type="range" min="0" max="1" step="0.01"
          value="${localStorage.volume ?? 1}" oninput="setVolume(this.value)"></label></div>`;
  for (const v of versions) {
    const p = rendered[v.name] = versionPieces(v);
    html += `<div class="tabpanel ${v === shown ? "active" : ""}" id="v--${v.name}">
      <section data-song="${v.name}">${p.err}
      <div class="gpu" hidden>${IC_CLOUD}<b>cloud GPU</b>${progBar("gpu")}</div>
      <div class="flow">${p.src}${p.drumless}${p.drums}` + VARIANTS.map(n => p[n] || "").join("") +
      `</div>${p.score}</section>
      <button class="delver" onclick="deleteVersion('${v.name}')">Delete this version</button></div>`;
  }
  html += `<div class="tabpanel ${shown ? "" : "active"}" id="v--__add"></div></div>`;
  app.innerHTML = html;
  for (const v of versions) app.querySelector(`section[data-song="${v.name}"]`).version = v;
  const addform = document.getElementById("addform");
  document.getElementById("v--__add").appendChild(addform);
  addform.hidden = false;
  showLogs(versions);
  setVolume(localStorage.volume ?? 1);
  renderScores(app);
  for (const v of versions) {
    if (v.source) new LocalRecording.Recording(app.querySelector(`section[data-song="${v.name}"]`), v, PROJECT);
    loadBars(v);
    showProgress(v.name, v.progress);
    progSigs[v.name] = v.progress.sig;
  }
  if (versions.some(v => v.progress.job === "running")) pollProgress();
  requestAnimationFrame(() =>
    showPanel(document.querySelector(".vtabs > .tabpanel.active")));
  document.dispatchEvent(new Event("rendered"));
}

// ---- live progress ------------------------------------------------------
// The server estimates each missing result's progress from the pipeline
// log (progress.py); the page polls it while a job runs and the page is
// visible, and swaps in each result the moment its file appears.
const progSigs = {};  // version name -> server's "something changed" token
let progPolling = false;

function minutes(s) {
  if (s < 50) return "under a minute";
  if (s < 5400) return `about ${Math.max(1, Math.round(s / 60))} min`;
  return `about ${Math.floor(s / 3600)} h ${Math.round(s % 3600 / 60)} min`;
}

function showProgress(vname, prog) {
  const panel = document.getElementById(`v--${vname}`);
  if (!panel) return;
  panel.querySelector(".gpu").hidden = !prog.tasks.gpu;
  // a re-run after a meter switch: the old scores stay up meanwhile
  const busy = panel.querySelector(".mbusy");  // none without notation
  if (busy) busy.hidden = prog.job !== "running" || !panel.querySelector(".score[data-url]");
  for (const el of panel.querySelectorAll(".prog")) {
    const t = prog.tasks[el.dataset.task] ||
      { state: "absent", pct: 0, eta: null, activity: "" };
    let act = t.activity, eta = "", head = `about ${t.pct} % done (an estimate)`;
    if (t.state === "running" && t.eta !== null) eta = `${minutes(t.eta)} left`;
    if (t.state === "queued") {
      head = "not started yet";
      if (t.eta !== null) eta = `ready in ${minutes(t.eta)}`;
    }
    if (t.state === "arriving") head = "100 % done";
    if (t.state === "failed")
      act = "Stopped by an error — the pipeline log (gear button) says why";
    if (t.state === "stopped")
      act = "Interrupted: the server restarted before this was finished";
    if (t.state === "absent") act = "Not made for this version";
    if (!["running", "queued", "arriving"].includes(t.state)) head = "";
    el.className = `prog ${t.state}`;
    el.querySelector("i").style.width = `${t.pct}%`;
    el.querySelector(".act").textContent = act;
    el.querySelector(".eta").textContent = eta;
    const tip = [head, act, eta].filter(Boolean).join("\\n");
    el.dataset.tip = tip;
    el.setAttribute("aria-valuenow", t.pct);
    el.setAttribute("aria-valuetext", tip.replaceAll("\\n", ". "));
  }
  // the phone player's wait card: every poll, not only when results change
  const section = panel.querySelector("section[data-song]");
  if (section?.practice) section.practice.wait({ ...section.version, progress: prog });
}

async function pollProgress() {
  if (progPolling) return;
  progPolling = true;
  while (document.visibilityState === "visible") {
    let running = true;
    try {
      const all = await fetch(`/api/progress?project=${encodeURIComponent(PROJECT)}`)
        .then(r => r.json());
      for (const [name, prog] of Object.entries(all)) {
        if (!(name in progSigs)) continue;  // added elsewhere; shown on reload
        if (prog.sig !== progSigs[name]) {
          progSigs[name] = prog.sig;
          await refreshVersion(name);
        }
        showProgress(name, prog);
      }
      running = Object.values(all).some(p => p.job === "running");
    } catch (e) { /* server briefly down: try again */ }
    if (!running) break;
    await new Promise(r => setTimeout(r, 2000));
  }
  progPolling = false;
}
document.addEventListener("visibilitychange", pollProgress);

// Re-render the pieces of one version whose content changed. A bar about
// to be replaced by its result first runs to the end.
async function refreshVersion(name) {
  const index = await fetch("/api/index").then(r => r.json());
  const versions = index.projects.find(p => p.name === PROJECT)?.versions || [];
  const v = versions.find(x => x.name === name);
  const panel = document.getElementById(`v--${name}`);
  if (!v || !panel) return;
  showLogs(versions);
  for (const [key, html] of Object.entries(versionPieces(v))) {
    const el = panel.querySelector(`[data-piece="${key}"]`);
    if (!el || rendered[name][key] === html) continue;
    const tpl = document.createElement("template");
    tpl.innerHTML = html.trim();
    const fresh = tpl.content.firstElementChild;
    if ([...el.querySelectorAll(MEDIA)].some(a => !a.paused)) {  // the player stays, its files change
      const files = fresh.querySelector(".docs");
      if (files) el.querySelector(".docs")?.replaceWith(files);
      continue;
    }
    const bars = el.querySelectorAll(".prog");
    if (bars.length && !fresh.querySelector(".prog")) {
      bars.forEach(b => b.classList.add("finishing"));
      await new Promise(r => setTimeout(r, 450));
    }
    const tab = el.querySelector(".tabbar button.active")?.dataset.target;
    el.replaceWith(fresh);
    rendered[name][key] = html;
    if (el.classList.contains("waiting") || bars.length) fresh.classList.add("arrived");
    if (key === "score") {
      fresh.querySelector(`[data-target="${tab}"]`)?.click();
      renderScores(fresh);
    }
  }
  const section = panel.querySelector("section[data-song]");
  section.version = v;
  if (v.source) {
    if (section.recording) section.recording.update(v);
    else new LocalRecording.Recording(section, v, PROJECT);
  }
  setVolume(localStorage.volume ?? 1);
  showProgress(name, v.progress);
  loadBars(v);
  if (panel.classList.contains("active")) showPanel(panel);
  document.dispatchEvent(new Event("rendered"));
}

// One shared volume for every player, remembered across page loads.
function setVolume(vol) {
  localStorage.volume = vol;
  document.querySelectorAll(MEDIA).forEach(a => a.volume = vol);
}

async function renderScores(root) {
  // Keep mode state out of the cached HTML used to detect changed results.
  root.querySelectorAll(".comment-toggle").forEach(btn =>
    btn.setAttribute("aria-pressed", String(commentMode)));
  const scores = [...root.querySelectorAll(".score[data-url]")], turn = ++drawn;
  if (!scores.length) return;
  for (const el of scores) el.turn = turn;
  try { await loadVerovio(); }
  catch {
    for (const el of scores)
      el.textContent = "The score could not be drawn. Reload the page to try again.";
    return;
  }
  const tk = new verovio.toolkit();
  // Phones: engrave for the actual width at a readable size (SCORE_SCALE,
  // adjustable), instead of shrinking a desktop-wide page.
  const box = root.querySelector(".stabs")?.clientWidth ||
              document.getElementById("app").clientWidth;
  tk.setOptions({ scale: NARROW ? SCORE_SCALE : 35, adjustPageHeight: true,
                  breaks: "smart", footer: "none",
                  pageWidth: NARROW ? Math.round((box - 18) * 100 / SCORE_SCALE) : 2100,
                  // one tall page: no page numbers or gaps inside the scroll
                  ...(NARROW && { pageHeight: 60000, pageMarginLeft: 20, pageMarginRight: 20,
                                  pageMarginTop: 20, pageMarginBottom: 20 }),
                  svgAdditionalAttribute: ["measure@n"] });
  for (const el of scores) {
    let xml = await fetch(el.dataset.url).then(r => r.text());
    if (el.turn !== turn) continue;  // drawn anew meanwhile, say in another size
    // Phones: the "Percussion"/"Perc" staff labels would eat a quarter of the width.
    if (NARROW) xml = xml.replace(/<part-name>[^<]*<\\/part-name>/g, "<part-name></part-name>")
      .replace(/<(part|instrument)-abbreviation>[^<]*<\\/\\1-abbreviation>/g, "");
    tk.loadData(xml);
    let svg = "";
    for (let p = 1; p <= tk.getPageCount(); p++) svg += tk.renderToSVG(p);
    el.innerHTML = svg;
    await loadFeedback(el);
  }
}

// ---- score feedback -------------------------------------------------------
// A symbol is addressed as "<bar>:<index of note/rest within the bar>",
// a whole bar as "bar:<bar>", or the transcription as "title".
// Entries live in the variant's feedback.json next to the other result files.
const FB_LABELS = ["extra note", "missing note(s)", "wrong rhythm",
                   "wrong drum", "wrong time signature"];
const fbMaps = {};  // panel id -> feedback map
let commentMode = false;  // shared by every score for this page visit

function fbContext(el) {
  const panel = el.closest('.tabpanel[id^="s--"]');
  const [, version, variant] = panel.id.split("--");
  return { panel, version, variant };
}

function symbolKey(sym) {
  if (sym.classList.contains("pgHead")) return "title";
  if (sym.classList.contains("measure")) return `bar:${sym.dataset.n}`;
  const measure = sym.closest("g.measure");
  const symbols = [...measure.querySelectorAll("g.note, g.rest")];
  return `${measure.dataset.n}:${symbols.indexOf(sym)}`;
}

function findSymbol(scoreEl, key) {
  if (key === "title") return scoreEl.querySelector("g.pgHead");
  if (key.startsWith("bar:"))
    return scoreEl.querySelector(`g.measure[data-n="${key.slice(4)}"]`);
  const [bar, idx] = key.split(":");
  const measure = scoreEl.querySelector(`g.measure[data-n="${bar}"]`);
  return measure && [...measure.querySelectorAll("g.note, g.rest")][+idx];
}

async function loadFeedback(scoreEl) {
  if (locked) return;
  const { panel, version, variant } = fbContext(scoreEl);
  delete fbMaps[panel.id];  // unknown until loaded, not "none": openFbMenu asks again
  try {
    const r = await fetch(`/files/${PROJECT}/${version}/${variant}/feedback.json`);
    if (!r.ok && r.status !== 404) return;
    fbMaps[panel.id] = r.ok ? await r.json() : {};
  } catch { return; }
  annotate(scoreEl);
}

function annotate(scoreEl) {
  const { panel } = fbContext(scoreEl);
  for (const g of scoreEl.querySelectorAll("g.fb")) {
    g.classList.remove("fb");
    g.querySelector(":scope > title")?.remove();
  }
  for (const [key, entry] of Object.entries(fbMaps[panel.id] || {})) {
    const sym = findSymbol(scoreEl, key);
    if (!sym) continue;
    sym.classList.add("fb");
    const tip = document.createElementNS("http://www.w3.org/2000/svg", "title");
    tip.textContent = [...entry.labels, entry.text].filter(Boolean).join("; ");
    sym.prepend(tip);
  }
}

async function openFbMenu(sym, x, y) {
  // first: a comment there already must show, or saving would replace it
  if (locked && !await askPassword()) return;
  const { panel, version, variant } = fbContext(sym);
  if (!fbMaps[panel.id]) await loadFeedback(sym.closest(".score"));
  if (!fbMaps[panel.id])
    return alert("The comments could not be loaded. Try again in a moment.");
  document.getElementById("fbmenu")?.remove();
  const key = symbolKey(sym);
  const existing = (fbMaps[panel.id] || {})[key] || { labels: [], text: "" };
  const menu = document.createElement("div");
  menu.id = "fbmenu";
  menu.innerHTML =
    `<b>${key === "title" ? "Feedback on this transcription" :
      key.startsWith("bar:") ? `Feedback on bar ${sym.dataset.n}` :
      "Feedback on this symbol"}</b>` +
    FB_LABELS.map(l => `<label><input type="checkbox" value="${l}"
      ${existing.labels.includes(l) ? "checked" : ""}> ${l}</label>`).join("") +
    `<textarea rows="2" placeholder="free text…"></textarea>
     <div class="row"><button data-act="save">Save</button>
     <button data-act="delete">Remove</button>
     <button data-act="cancel">Cancel</button></div>`;
  // Anyone who may write feedback may write "</textarea><img onerror=…>",
  // so the saved text goes in as a value, never as markup.
  menu.querySelector("textarea").value = existing.text;
  menu.style.left = `${x}px`;
  menu.style.top = `${y}px`;
  document.body.appendChild(menu);
  const r = menu.getBoundingClientRect();
  menu.style.left = `${scrollX + Math.max(8,
    Math.min(x - scrollX, innerWidth - r.width - 8))}px`;
  menu.style.top = `${scrollY + Math.max(8,
    Math.min(y - scrollY, innerHeight - r.height - 8))}px`;
  menu.addEventListener("click", async e => {
    const act = e.target.dataset?.act;
    if (!act) return;
    if (act !== "cancel") {
      const labels = act === "delete" ? [] :
        [...menu.querySelectorAll("input:checked")].map(i => i.value);
      const text = act === "delete" ? "" : menu.querySelector("textarea").value;
      const r = await postGated("/api/feedback",
        { project: PROJECT, version, variant, key, labels, text });
      if (r.ok) {
        fbMaps[panel.id] = await r.json();
        annotate(panel.querySelector(".score"));
      } else alert("saving feedback failed");
    }
    menu.remove();
  });
}

// While a version's audio plays, highlight the bar being heard in its scores.
const barTimes = {};   // version name -> [{t, bar}]
const lastAudio = {};  // version name -> the <audio> the user last played

async function loadBars(v) {
  if (!v.tracked) return;
  try {
    const grid = await fetch(v.beats).then(r => r.json());
    let bar = 0;
    barTimes[v.name] = grid.times.map((t, i) => {
      if (grid.positions[i] === 1) bar++;
      return { t, bar };
    });
    // Detected time signature: the most common beats-per-bar count,
    // shown as the numerator in the steady-meter option.
    const counts = {};
    let len = 0;
    for (const p of grid.positions) {
      if (p === 1 && len) { counts[len] = (counts[len] || 0) + 1; len = 0; }
      len++;
    }
    const num = Object.entries(counts).sort((a, b) => a[1] - b[1]).pop()?.[0];
    const sig = document.querySelector(`.meter[data-version="${v.name}"] .msig-num`);
    if (num && sig) sig.textContent = num;
  } catch (e) { /* beat grid being rewritten: next refresh */ }
}

document.addEventListener("timeupdate", e => {
  const section = e.target.closest("section[data-song]");
  if (!section || e.target.paused) return;
  const bars = barTimes[section.dataset.song];
  if (!bars) return;
  let bar = 0;
  for (const b of bars) { if (b.t <= e.target.currentTime + 0.05) bar = b.bar; else break; }
  for (const el of section.querySelectorAll("g.measure.now")) el.classList.remove("now");
  if (bar === 0) return;
  for (const score of section.querySelectorAll(".score")) {
    const m = score.querySelector(`g.measure[data-n="${bar}"]`);
    if (m) m.classList.add("now");
  }
}, true);
document.addEventListener("play", e => {
  const section = e.target.closest("section[data-song]");
  if (section) lastAudio[section.dataset.song] = e.target;
}, true);

// Seek a version's audio to a bar and play — the player currently playing,
// else the last one used, else the original.
function seekToBar(section, bar) {
  const hit = (barTimes[section.dataset.song] || []).find(b => b.bar === bar);
  const audios = [...section.querySelectorAll(MEDIA)];
  const audio = audios.find(a => !a.paused) ||
                (audios.includes(lastAudio[section.dataset.song]) ? lastAudio[section.dataset.song] : null) || audios[0];
  if (!hit || !audio) return;
  if (section.recording?.supported) {
    section.recording.run(async () => { await section.recording.ready(); await section.recording.seek(Math.max(0,hit.t-.1)); await section.recording.play(); });
    return;
  }
  const t = Math.max(0, hit.t - 0.1);
  if (audio.readyState) { audio.currentTime = t; audio.play(); }
  else {  // metadata not loaded yet: it must arrive before seeking works
    audio.addEventListener("loadedmetadata",
      () => { audio.currentTime = t; }, { once: true });
    audio.play();
  }
}

// One route for score gestures: touch/left-click follows the switch,
// while the secondary mouse button reverses it without changing modes.
function scoreGesture(e, commenting) {
  if (e.target.closest("#fbmenu")) return;
  document.getElementById("fbmenu")?.remove();
  const score = e.target.closest(".score");
  if (!score) return;
  const sym = e.target.closest("g.note, g.rest, g.pgHead");
  let measure = e.target.closest("g.measure[data-n]");
  if (!measure && !sym?.classList.contains("pgHead")) {
    measure = [...score.querySelectorAll("g.measure[data-n]")].find(m => {
      const r = m.getBoundingClientRect();
      return e.clientX >= r.left && e.clientX <= r.right &&
             e.clientY >= r.top && e.clientY <= r.bottom;
    });
  }
  if (commenting) {
    const target = sym || measure;
    if (target) openFbMenu(target, e.pageX + 6, e.pageY + 6);
  } else if (measure) {
    seekToBar(score.closest("section[data-song]"), +measure.dataset.n);
  }
}

document.addEventListener("click", e => {
  if (e.button !== 0) return;
  const toggle = e.target.closest(".comment-toggle");
  if (toggle) {
    commentMode = !commentMode;
    document.body.classList.toggle("comment-mode", commentMode);
    document.querySelectorAll(".comment-toggle").forEach(btn =>
      btn.setAttribute("aria-pressed", String(commentMode)));
    document.getElementById("fbmenu")?.remove();
    return;
  }
  scoreGesture(e, commentMode);
});

// Older browsers expose contextmenu as a MouseEvent; remember the pointer
// so a touch long-press can never become the mouse playback override.
let lastPointerType = "mouse";
document.addEventListener("pointerdown", e => { lastPointerType = e.pointerType; });
document.addEventListener("contextmenu", e => {
  if (!e.target.closest(".score")) return;
  e.preventDefault();
  if ((e.pointerType || lastPointerType) === "mouse")
    scoreGesture(e, !commentMode);
});

// The MuseScore plugin POSTs /api/seek {bar}; poll it and apply the state.
// The server owns the play/pause toggle (repeated bar = pause), so every
// open page acts the same way — a page must never decide from its own
// audio state, or two open pages hand playback back and forth.
// Poll only while the page is visible or its audio is still playing: a
// forgotten background tab polling once a second keeps the cloud container
// awake for as long as it stays open, and it never scales back to zero.
let seekSeq = null, seekBoot = null, seekPolling = false;
const seekPollWanted = () =>
  document.visibilityState === "visible" ||
  [...document.querySelectorAll(MEDIA)].some(a => !a.paused);

async function pollSeek() {
  if (seekPolling) return;
  seekPolling = true;
  seekSeq = null;  // adopt the current state silently, never replay a seek
  while (seekPollWanted()) {
    try {
      const s = await fetch("/api/seek").then(r => r.json());
      if (s.boot !== seekBoot) seekSeq = null;  // container restarted, reseq
      seekBoot = s.boot;
      if (seekSeq !== null && s.seq !== seekSeq) {
        if (!s.playing)
          { document.querySelectorAll(MEDIA).forEach(a => a.pause());
            document.querySelectorAll("section[data-song]").forEach(s => { s.practice?.pause(); s.recording?.deactivate(); }); }
        else {
          const section =
            document.querySelector('.tabpanel.active[id^="v--"] section[data-song]');
          if (section) seekToBar(section, s.bar);
        }
      }
      seekSeq = s.seq;
    } catch (e) { /* server briefly down */ }
    await new Promise(r => setTimeout(r, 1000));
  }
  seekPolling = false;
}
pollSeek();
document.addEventListener("visibilitychange", pollSeek);

document.addEventListener("click", e => {
  const btn = e.target.closest(".tabbar button");
  if (!btn || !btn.dataset.target) return;  // .mopt buttons have no target
  for (const b of btn.closest(".tabbar").querySelectorAll("button"))
    b.classList.toggle("active", b === btn);
  const tabs = btn.closest(".tabs");
  if (tabs.classList.contains("vtabs")) {
    document.querySelectorAll("section[data-song]").forEach(s => {
      if (s.dataset.song !== btn.dataset.target.slice(3) && s.recording) s.recording.deactivate();
    });
    const v = btn.dataset.target.slice(3);
    history.replaceState(null, "", `/p/${PROJECT}` + (v === "__add" ? "" : `/${v}`));
  }
  for (const p of tabs.querySelectorAll(":scope > .tabpanel"))
    p.classList.toggle("active", p.id === btn.dataset.target);
  showPanel(tabs.querySelector(":scope > .tabpanel.active"));
});

document.addEventListener("DOMContentLoaded", build);
</script>
</body></html>
"""


# a name slugify makes; the pages put names into HTML as they are, so no
# other name under the output root may reach them
NAME = re.compile(r"[a-z0-9-]+")
# What the public site serves from the output root: to everyone what its pages
# play, draw and offer for download, to password holders also the log and the
# comments. Not links, original uploads or work files.
PUBLIC_FILE = re.compile(
    r"[a-z0-9-]+/[a-z0-9-]+/(source\.[A-Za-z0-9]+|beats\.json|"
    r"stems/htdemucs/source/(no_)?drums\.(ogg|flac)|"
    r"stream/[a-z0-9]+/(no_)?drums\.\d+\.m4a|"
    r"(adtof|mdx23c|fused)/(score\.(mscz|musicxml)|audition\.mid|(events|onsets)\.json|"
    r"sonification\.(ogg|wav)))|_experiments/.+")
HOLDERS_FILE = re.compile(
    r"[a-z0-9-]+/[a-z0-9-]+/(pipeline\.log|(adtof|mdx23c|fused)/feedback\.json)")


def may_have(path: str, holder: bool) -> bool:
    """Whether a visitor, ``holder`` of a password or not, may have this file."""
    return bool(PUBLIC_FILE.fullmatch(path) or holder and HOLDERS_FILE.fullmatch(path))


def slugify(text: str) -> str:
    """A web name: "Tähti (live)" -> "tahti-live", at most 60 characters,
    "song" if nothing is left."""
    ascii_ = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", ascii_.lower()).strip("-")[:60].strip("-") or "song"


def _slugs(version_dir: Path) -> tuple[str, str]:
    """(song, version) of output/<song>/<version>."""
    return version_dir.parent.name, version_dir.name


def youtube_id(version_dir: Path) -> str | None:
    """Video id if the version was made from a YouTube link (source-url.txt)."""
    link = version_dir / "source-url.txt"
    if not link.exists():
        return None
    u = urlparse(link.read_text().strip())
    host = u.hostname or ""
    if host == "youtu.be":
        vid = u.path.strip("/")
    elif host == "youtube.com" or host.endswith(".youtube.com"):
        parts = u.path.strip("/").split("/")
        vid = parts[1] if len(parts) > 1 and parts[0] in ("shorts", "live", "embed") \
            else parse_qs(u.query).get("v", [""])[0]
    else:
        return None
    return vid if re.fullmatch(r"[\w-]{11}", vid) else None


def _last_error(log: Path) -> str:
    """What the log's last ERROR line says, "" if it has none lately."""
    tail = log.read_text(errors="replace")[-2000:] if log.exists() else ""
    return ([""] + re.findall(r"^ERROR: (.*)", tail, re.MULTILINE))[-1]


def scan_output(root: Path, locked: bool = False) -> dict:
    """Index of projects -> versions -> pipeline variants, from the file tree;
    ``locked``: for someone who may not open the HOLDERS_FILEs."""
    projects = []
    for project_dir in sorted(p for p in root.iterdir()
                              if p.is_dir() and NAME.fullmatch(p.name)):
        versions = []
        for vdir in sorted(p for p in project_dir.iterdir()
                           if p.is_dir() and NAME.fullmatch(p.name)):
            rel = f"/files/{project_dir.name}/{vdir.name}"
            rec = jobs.known(project_dir.name, vdir.name)
            sources = sorted(p for p in vdir.glob("source.*")
                             if re.fullmatch(r"source\.[A-Za-z0-9]+", p.name))
            drums = playback_stem(vdir, "drums")
            drumless = playback_stem(vdir, "no_drums")
            log = vdir / "pipeline.log"
            variants = []
            for variant_dir in sorted(p for p in vdir.iterdir()
                                      if p.is_dir() and NAME.fullmatch(p.name)):
                try:  # missing, or cut short by a crash: not a result yet
                    events = json.loads((variant_dir / "events.json").read_text())["events"]
                except (OSError, ValueError, KeyError):
                    continue
                suspect = [e for e in events
                           if e["confidence"] < 0.5 or abs(e["error_ms"]) > 30]
                variants.append({
                    "name": variant_dir.name,
                    "files": {f.name: f"{rel}/{variant_dir.name}/{f.name}"
                              for f in variant_dir.iterdir() if f.is_file()
                              and may_have(f.relative_to(root).as_posix(), not locked)},
                    "n_events": len(events),
                    "n_suspect": len(suspect),
                    "mscz_problems": problems.read_text()
                    if (problems := variant_dir / PROBLEMS).exists() else "",
                })
            # Would barline repair change the tracker's raw grid? If yes, the
            # page offers the "uneven bars are real" opt-out checkbox.
            raw_grid = vdir / "beats_raw.json"
            if not raw_grid.exists():
                raw_grid = vdir / "beats.json"
            irregular = False
            try:
                g = BeatGrid.load(raw_grid)
                fixed = regularize(g)
                irregular = (fixed.times.tolist() != g.times.tolist()
                             or fixed.positions.tolist() != g.positions.tolist())
            except (OSError, ValueError, KeyError):
                pass  # no grid yet
            stream = stream_progress(vdir, rec)
            versions.append({
                "name": vdir.name,
                "source": f"{rel}/{sources[0].name}" if sources else None,
                "sourceIdentity": f"{sources[0].name}:{sources[0].stat().st_size}:"
                f"{sources[0].stat().st_mtime_ns}" if sources else None,
                "youtube": youtube_id(vdir),
                "stream": stream | {"base": f"{rel}/stream/{stream['id']}"} if stream else None,
                "beats": f"{rel}/beats.json",
                "irregular": irregular,
                "raw_bars": rec["raw_bars"] if rec else (vdir / "keep-raw-bars").exists(),
                "drums": f"{rel}/{drums.relative_to(vdir)}" if drums else None,
                "drumless": f"{rel}/{drumless.relative_to(vdir)}"
                if drumless else None,
                "log": f"{rel}/pipeline.log" if log.exists() and not locked else None,
                "error": (rec["status"] if rec["state"] == "failed" else "") if rec
                else _last_error(log),
                # a failed cloud GPU job can start over once its rentals are settled
                "retry": bool(rec) and rec["state"] == "failed" and not jobs.unsettled(rec),
                "tracked": (vdir / "beats.json").exists(),
                "notation": wants_notation(vdir, rec),
                "progress": version_progress(vdir, vdir in RUNNING, rec),
                "variants": variants,
            })
        if versions:
            projects.append({"name": project_dir.name, "versions": versions})
    return {"projects": projects, "locked": locked}


# Latest play-from-bar request (from the MuseScore plugin); pages poll it.
# The server decides the toggle: repeating the same bar flips `playing`, a
# new bar always means play. Pages just apply the state — if each open page
# decided from its own local audio instead, two open pages with different
# states would hand playback back and forth on every "pause" press (observed
# 2026-09-20). On the public site each password holder has a state of their
# own (key: the entry's salt), so nobody moves another's player.
SEEKS: dict[str | None, dict] = {}
CLAIMING = threading.Lock()  # AppHandler._claim
BODY_LIMIT = 64 << 10  # bytes of a request other than an upload


def seek_state(who: str | None) -> dict:
    """``who``'s play-from-bar state. ``boot`` is new for every person and
    server start: the cloud container scales to zero, so a page can outlive
    the server it polls, and must not take another state for a new request."""
    return SEEKS.setdefault(who, {"boot": os.urandom(8).hex(), "seq": 0,
                                  "bar": 0, "playing": False})


class AppHandler(SimpleHTTPRequestHandler):
    bucket = ""  # POLICY's, from serve()
    extensions_map = SimpleHTTPRequestHandler.extensions_map | {".woff2": "font/woff2"}

    def __init__(self, *args, root: Path, **kwargs):
        self.root = root
        super().__init__(*args, directory=str(root), **kwargs)

    def end_headers(self):
        # Pipeline re-runs replace result files in place; force the browser to
        # revalidate (cheap 304s via Last-Modified) so a reload never renders
        # stale artifacts from the heuristic cache.
        try:  # do_GET's own test
            path = urlparse(self.path).path
        except (AttributeError, ValueError):  # answering a garbled request
            path = "/files/"
        self.send_header("Cache-Control", "max-age=31536000"
                         if KEPT_ASSET.fullmatch(path) and path in STATIC_ASSETS else "no-cache")
        self.send_header("X-Content-Type-Options", "nosniff")
        if gate.enabled():  # the public site: never without encryption again
            self.send_header("Strict-Transport-Security", "max-age=31536000")
        if path.startswith("/files/"):
            # A visitor's link or a rented GPU host can put any file here:
            # never let the browser run one as a page of this site.
            self.send_header("Content-Security-Policy", "sandbox; default-src 'none'")
            if getattr(self, "save_as", None):
                self.send_header("Content-Disposition", f'attachment; filename="{self.save_as}"')
        else:
            self.send_header("Content-Security-Policy", POLICY.format(bucket=self.bucket))
        super().end_headers()

    def translate_path(self, path: str) -> str:
        """/files/<project>/… is <root>/<project>/…"""
        return super().translate_path(path.removeprefix("/files"))

    def do_GET(self):
        path = urlparse(self.path).path
        if path in ("/", "/index.html"):
            html = MAIN_HTML.replace("__CREATE_FORM__", CREATE_FORM)
            html = html.replace("__FONTS__", FONTS)
            html = html.replace("__STYLE__", STYLE).replace("__HELP__", HELP_HTML).replace(
                "__PROJECT_FIELD__",
                '<label>Song name (optional; else from the link or file)</label>'
                '<input type="text" name="project">',
            ).replace("__FORM_TITLE__", "").replace(
                # PHONE_SONGS=mine: phones list only their own songs (docs/operations.md)
                "__EVERYONE__", "not-on-phones" if os.environ.get("PHONE_SONGS") == "mine" else "")
            self._send(html.encode(), "text/html; charset=utf-8")
        elif path.startswith("/p/"):
            html = PROJECT_HTML.replace("__CREATE_FORM__", CREATE_FORM)
            html = (html.replace("__FONTS__", FONTS)
                    .replace("__STYLE__", STYLE)
                    .replace("__HELP__", HELP_HTML)
                    .replace("__PROJECT_FIELD__", "")
                    .replace("__FORM_TITLE__", "Add another version of this song")
                    .replace("__DOWNLOADS__", json.dumps(DOWNLOADS))
                    .replace("__VARIANTS__", json.dumps(list(VARIANTS))))
            self._send(html.encode(), "text/html; charset=utf-8")
        elif path in STATIC_ASSETS:
            f = Path(__file__).parent / path[1:]
            self._send(f.read_bytes(), self.guess_type(str(f)))
        elif path == "/player-layouts":
            preview = Path(__file__).parent / "static" / "player-layouts.html"
            self._send(preview.read_bytes(), "text/html; charset=utf-8")
        elif path == "/experiments/audio-timing":
            page = Path(__file__).parent / "static" / "audio-timing.html"
            self._send(page.read_bytes(), "text/html; charset=utf-8")
        elif path == "/experiments/drum-slowdown":
            page = Path(__file__).parent / "static" / "drum-slowdown.html"
            self._send(page.read_bytes(), "text/html; charset=utf-8")
        elif path == "/guide/youtube-android":
            page = Path(__file__).parent / "static" / "ytdlnis-guide.html"
            self._send(page.read_bytes(), "text/html; charset=utf-8")
        elif path == "/style":
            guide = Path(__file__).parents[2] / "docs" / "style-guide.html"
            self._send(guide.read_bytes(), "text/html; charset=utf-8")
        elif path == "/api/index":
            self._send_json(200, scan_output(self.root, locked=not self._trusted()))
        elif path == "/api/progress":
            project = parse_qs(urlparse(self.path).query).get("project", [""])[0]
            pdir = self.root / project
            if not (NAME.fullmatch(project) and pdir.is_dir()):
                self.send_error(404)
                return
            self._send(json.dumps({
                v.name: version_progress(v, v in RUNNING, jobs.known(project, v.name))
                for v in sorted(pdir.iterdir()) if v.is_dir()}).encode(),
                "application/json")
        elif path == "/manifest.webmanifest":
            self._send(json.dumps(MANIFEST).encode(), "application/manifest+json")
        elif path == "/api/allowance":
            self._send(json.dumps(self._allowance()).encode(), "application/json")
        elif path == "/api/seek":
            entry = gate.enabled() and gate.holder(self._token())
            self._send_json(200, seek_state(entry[0] if entry else None))
        elif path.startswith("/files/"):
            self._send_file()
        else:
            self.send_error(404)

    def do_HEAD(self):
        self.send_error(405)  # the inherited one looks at any file under the root

    def _send_file(self) -> None:
        """Static file with byte-range support. Chromium sends `Range: bytes=0-`
        for media and treats the file as unseekable unless it gets a 206 back
        (seeks then snap to 0:00); stdlib SimpleHTTPRequestHandler only ever
        serves whole files, so handle ranges here. ``?download=<name>`` saves
        the file under that name instead of playing it (phones play audio
        links otherwise)."""
        rng = re.fullmatch(r"bytes=(\d+)-(\d*)", self.headers.get("Range", ""))
        file = Path(self.translate_path(self.path))
        path = file.relative_to(self.directory).as_posix()
        if not file.is_file() or not (  # a directory would be listed
                not gate.enabled() or may_have(path, self._trusted())):
            self.send_error(404)
            return
        name = parse_qs(urlparse(self.path).query).get("download", [""])[0]
        self.save_as = name if re.fullmatch(r"[a-z0-9-]+\.[a-z0-9]+", name) else None
        kind = parse_qs(urlparse(self.path).query).get("playback", [""])[0]
        if kind in {"wav", "m4a", "webm"}:
            try:
                audio = playback.open_audio(file, self.root, kind)
            except ValueError:
                self.send_error(404)
                return
            except Exception:  # noqa: BLE001 - bucket/decoder failures share a safe public error
                self.send_error(503, "Compatible audio could not be prepared. Please try again.")
                return
            with audio:
                size = os.fstat(audio.fileno()).st_size
                start = int(rng[1]) if rng else 0
                end = min(int(rng[2]), size - 1) if rng and rng[2] else size - 1
                if start > end:
                    self.send_error(416)
                    return
                self.send_response(206 if rng else 200)
                self.send_header("Content-Type", {"wav": "audio/wav", "m4a": "audio/mp4",
                                                  "webm": "audio/webm"}[kind])
                self.send_header("Accept-Ranges", "bytes")
                if rng:
                    self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
                self.send_header("Content-Length", str(end - start + 1))
                self.end_headers()
                audio.seek(start)
                remaining = end - start + 1
                while remaining:
                    chunk = audio.read(min(remaining, 1 << 16))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    remaining -= len(chunk)
            return
        if file.suffix in AUDIO_EXTS and not file.stat().st_size:
            # empty stand-in left by the cloud container's startup sync: the
            # audio stays in the bucket and the browser fetches it from there
            self.send_response(302)
            self.send_header("Location", gate.presigned(path, self.save_as))
            self.end_headers()
            return
        if not rng:
            super().do_GET()
            return
        size = file.stat().st_size
        start = int(rng[1])
        end = min(int(rng[2]) if rng[2] else size - 1, size - 1)
        if start >= size:
            self.send_error(416)
            return
        self.send_response(206)
        self.send_header("Content-Type", self.guess_type(str(file)))
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.send_header("Content-Length", str(end - start + 1))
        self.end_headers()
        with file.open("rb") as f:
            f.seek(start)
            remaining = end - start + 1
            while remaining > 0:
                chunk = f.read(min(remaining, 1 << 16))
                if not chunk:
                    break
                self.wfile.write(chunk)
                remaining -= len(chunk)

    def do_POST(self):
        path = urlparse(self.path).path
        if (length := self._length(BODY_LIMIT)) is None:
            return
        self.connection.settimeout(60)  # a stalled request must not hold its thread
        try:
            data = json.loads(self.rfile.read(length))
            if path == "/api/create":
                url = check_url(data["url"].strip())
                version_dir = self._claim(
                    data.get("project", "").strip() or title_of(url), data.get("version", ""))
                if version_dir is None:
                    return
                notation = bool(data.get("notation"))
                cloud = jobs.enabled()  # there every job goes through the coordinator
                if cloud and not self._save_job(version_dir, jobs.new(
                        *_slugs(version_dir), url=url, notation=notation)):
                    return
                (version_dir / "source-url.txt").write_text(url + "\n")
                for name in ("created", "source-url.txt"):
                    gate.keep(version_dir / name, self.root)
                if not cloud:
                    start_version_job(version_dir, url=url, notation=notation)
                self._send_json(200, {"project": version_dir.parent.name,
                                      "version": version_dir.name})
            elif path == "/api/unlock":
                if (salt := self._password_holder(data)) is not None:
                    self._send_json(200, {"ok": True}, headers={
                        "Set-Cookie": f"{gate.COOKIE}={gate.token_for(salt)}; "
                                      "Path=/; Max-Age=31536000; HttpOnly; "
                                      "Secure; SameSite=Lax"})
            elif path == "/api/feedback":
                if not self._may_edit():
                    return
                self._send_json(200, self._save_feedback(data))
            elif path == "/api/rawbars":
                if not self._may_edit():
                    return
                self._set_raw_bars(data)
                self._send_json(200, {"ok": True})
            elif path == "/api/delete":
                if not self._may_edit():
                    return
                self._delete_version(data)
                self._send_json(200, {"ok": True})
            elif path == "/api/retry":
                if not self._may_edit():
                    return
                self._retry(data)
                self._send_json(200, {"ok": True})
            elif path == "/api/notation":
                if not self._may_edit():
                    return
                self._make_notation(data)
                self._send_json(200, {"ok": True})
            elif path == "/api/seek":
                bar, who = int(data["bar"]), None
                if gate.enabled() and (who := self._password_holder(data)) is None:
                    return
                state = seek_state(who)
                state.update(seq=state["seq"] + 1, bar=bar,
                             playing=not state["playing"] if bar == state["bar"]
                             else True)
                self._send_json(200, state)
            else:
                self.send_error(404)
        except (ValueError, KeyError) as e:
            self._send_json(400, {"error": str(e)})

    def _password_holder(self, data: dict) -> str | None:
        """The salt of the entry that ``data["password"]`` opens; None after 403."""
        salt = gate.verify_password(str(data.get("password", "")))
        if salt is None:
            time.sleep(1)  # with ~72-bit passphrases this is plenty
            self._send_json(403, {"error": "wrong password"})
        return salt

    def _existing_dir(self, *parts: str) -> Path:
        """output/<project>/<version>[/<variant>], refusing anything else."""
        if not all(NAME.fullmatch(p) for p in parts):
            raise ValueError("bad path component")
        found = self.root.joinpath(*parts)
        if not found.is_dir():
            raise ValueError("no such version or pipeline")
        return found

    def _delete_version(self, data: dict) -> None:
        """Remove one version with all its results (and in the cloud its
        bucket copy, inputs and job record)."""
        version_dir = self._existing_dir(data["project"], data["version"])
        rec, _ = self._idle_record(version_dir)
        gate.forget(f"{data['project']}/{data['version']}/")
        if rec:
            gate.forget(f"sources/{rec['job']}/")
            jobs.remove(*_slugs(version_dir))
        shutil.rmtree(version_dir)

    def _idle_record(self, version_dir: Path) -> tuple[dict | None, str | None]:
        """The version's job record and etag, if any; ValueError while it
        still has work or a rental to settle (or a local job thread runs)."""
        rec, etag = jobs.load(*_slugs(version_dir)) if jobs.enabled() else (None, None)
        if version_dir in RUNNING or (rec and jobs.busy(rec)):
            raise ValueError("it is still being processed — try again when "
                             "it has finished")
        return rec, etag

    def _retry(self, data: dict) -> None:
        """Another round of up to five rentals for a failed cloud GPU job."""
        version_dir = self._existing_dir(data["project"], data["version"])
        rec, etag = jobs.load(*_slugs(version_dir)) if jobs.enabled() else (None, None)
        if not rec or rec["state"] != "failed" or jobs.unsettled(rec):
            raise ValueError("there is nothing to try again just now")
        self._regenerate(version_dir, rec, etag)

    def _make_notation(self, data: dict) -> None:
        """Notation for a version made without: in the cloud the coordinator
        rents for it (also while the drumless track is still being made),
        here a job thread starts. Nothing new if it was asked for already."""
        version_dir = self._existing_dir(data["project"], data["version"])
        if not jobs.enabled():
            if wants_notation(version_dir, None):
                return
            if version_dir in RUNNING:
                raise ValueError("the drumless track is still being made — "
                                 "tick this again once it is ready")
            (version_dir / NOTATION).touch()
            start_rerun_job(version_dir, notation=True)
            return
        rec, etag = jobs.load(*_slugs(version_dir))
        if not rec:
            raise ValueError("this version was made before the cloud site kept "
                             "track of its jobs, so it can't be made here")
        if rec["notation"]:
            return
        rec["notation"] = True
        if rec["state"] == "failed":  # a new round, as Try again starts
            if jobs.unsettled(rec):
                raise ValueError("the last cloud machine is still being shut down — "
                                 "tick this again in a minute")
            self._regenerate(version_dir, rec, etag)
            return
        if rec["state"] == "done":
            rec["state"] = "open"
        try:
            jobs.save(rec, etag)
        except jobs.Conflict as e:
            raise ValueError("it changed meanwhile — reload and try again") from e
        ingest._log(version_dir, marker("making the notation"))
        coordinator.wake()

    def _regenerate(self, version_dir: Path, rec: dict, etag: str) -> None:
        """Start a new generation: old done markers no longer count."""
        rec.update(generation=rec["generation"] + 1, state="open", done=[], status="")
        try:
            jobs.save(rec, etag)
        except jobs.Conflict as e:
            raise ValueError("it changed meanwhile — reload and try again") from e
        ingest._log(version_dir, marker(f"starting again (round {rec['generation']})"))
        coordinator.wake()

    def _save_job(self, version_dir: Path, rec: dict) -> bool:
        """Persist a new job record before accepting the job; else remove
        its directory, answer with the error and False."""
        try:
            jobs.save(rec, None)
        except jobs.Conflict:
            shutil.rmtree(version_dir)
            self._send_json(400, {"error": f"version '{rec['version']}' already exists"})
            return False
        except Exception as e:  # noqa: BLE001 - storage trouble: accept nothing
            shutil.rmtree(version_dir)
            self._send_json(503, {"error": f"could not save the job, try again ({e})"})
            return False
        coordinator.wake()
        return True

    def _set_raw_bars(self, data: dict) -> None:
        """Flip the keep-raw-bars flag for one version and regenerate results:
        on a rented GPU if it was made there, else here."""
        version_dir = self._existing_dir(data["project"], data["version"])
        rec, etag = self._idle_record(version_dir)
        if jobs.enabled() and not rec:
            raise ValueError("this version was made before the cloud site kept "
                             "track of its jobs, so it can't be recomputed here")
        if rec:
            rec["raw_bars"] = bool(data["raw"])
            self._regenerate(version_dir, rec, etag)
        flag = version_dir / "keep-raw-bars"
        if data["raw"]:
            flag.touch()
        else:
            flag.unlink(missing_ok=True)
        gate.keep(flag, self.root)
        if not rec:
            start_rerun_job(version_dir)

    def _save_feedback(self, data: dict) -> dict:
        """Set or delete one feedback entry; returns the variant's feedback map."""
        variant_dir = self._existing_dir(data["project"], data["version"],
                                         data["variant"])
        fb_file = variant_dir / "feedback.json"
        feedback = json.loads(fb_file.read_text()) if fb_file.exists() else {}
        key = str(data["key"])
        labels = [str(x) for x in data.get("labels", [])]
        text = str(data.get("text", "")).strip()
        if labels or text:
            feedback[key] = {"labels": labels, "text": text}
        else:
            feedback.pop(key, None)
        atomic.write_text(fb_file, json.dumps(feedback, indent=1))
        gate.keep(fb_file, self.root)
        return feedback

    def do_PUT(self):
        parsed = urlparse(self.path)
        if parsed.path != "/api/upload":
            self.send_error(404)
            return
        q = {k: v[0] for k, v in parse_qs(parsed.query).items()}
        remaining = self._length(ingest.SIZE_LIMIT if gate.enabled() else None)
        if remaining is None:
            return
        try:
            suffix = Path(q.get("filename", "")).suffix.lower()
            if suffix not in UPLOAD_EXTS:
                raise ValueError(f"unsupported file type: {suffix or 'none'}")
            version_dir = self._claim(q.get("project") or Path(q["filename"]).stem,
                                      q.get("version", ""))
        except (ValueError, KeyError) as e:
            self._send_json(400, {"error": str(e)})
            return
        if version_dir is None:
            return
        upload = version_dir / f"upload{suffix}"
        whole = False  # a part of a recording is no job
        self.connection.settimeout(300)  # a stalled upload must not hold its claim
        with contextlib.suppress(OSError):
            with open(upload, "wb") as f:
                while remaining > 0 and (chunk := self.rfile.read(min(1 << 20, remaining))):
                    f.write(chunk)
                    remaining -= len(chunk)
            whole = remaining == 0 and upload.stat().st_size > 0
        if not whole:
            shutil.rmtree(version_dir)
            self._send_json(400, {"error": "the upload was cut short, please try again"})
            return
        notation = q.get("notation") == "1"
        if jobs.enabled():
            # the original goes to the bucket before the job is accepted:
            # a restarted container prepares it from there
            rec = jobs.new(*_slugs(version_dir), notation=notation)
            rec["upload"] = f"sources/{rec['job']}/{upload.name}"
            try:
                gate.upload(upload, rec["upload"])
            except Exception as e:  # noqa: BLE001 - storage trouble: accept nothing
                shutil.rmtree(version_dir)
                self._send_json(503, {"error": f"could not store the upload, try again ({e})"})
                return
            if not self._save_job(version_dir, rec):
                gate.forget(f"sources/{rec['job']}/")
                return
        else:
            start_version_job(version_dir, upload=upload, notation=notation)
        gate.keep(version_dir / "created", self.root)
        self._send_json(200, {"project": version_dir.parent.name,
                              "version": version_dir.name})

    def _length(self, limit: int | None) -> int | None:
        """How long the request's body says it is; None after refusing it."""
        length = self.headers.get("Content-Length", "")
        if not re.fullmatch(r"[0-9]{1,18}", length):
            self._send_json(400, {"error": "the request does not tell its length"})
        elif limit and int(length) > limit:
            self._send_json(413, {"error": "too big"})
        else:
            return int(length)
        self.close_connection = True  # the body is left unread
        return None

    def _token(self) -> str | None:
        cookie = SimpleCookie(self.headers.get("Cookie", ""))
        return cookie[gate.COOKIE].value if gate.COOKIE in cookie else None

    def _trusted(self) -> bool:
        """Whether this is a password holder's browser; on the laptop everyone's."""
        return not gate.enabled() or gate.holder(self._token()) is not None

    def _may_edit(self) -> bool:
        """May this request change existing results? 403 (and False) if not.

        Feedback and the meter switch write into someone else's results (and
        a re-run costs compute), so where creation is throttled they need the
        unlock password — the anonymous creation budget does not cover them.
        """
        if self._trusted():
            return True
        self._send_json(403, {"error": "password needed"})
        return False

    def _allowance(self) -> dict:
        """What the front page says about new songs: kind "open" (no limits:
        the laptop), "anon" (the shared allowance), "invite" (a personal one)
        or "owner" (no limit); how many are left, of how many, and when the
        next one fits once none are."""
        if not gate.enabled():
            return {"kind": "open"}
        who, limit, stamps = gate.allowance(self.root, self._token())
        if limit is None:
            return {"kind": "owner"}
        _, renews = gate.creator(self.root, self._token())
        return {"kind": "anon" if who == "anon" else "invite", "daily": limit,
                "left": max(0, limit - len(stamps)), "renews": renews}

    def _gate(self) -> str | None:
        """Who creates (gate.creator) if they may; None after sending 429
        with when they may again."""
        if not gate.enabled():
            return "anon"
        who, renews = gate.creator(self.root, self._token())
        if renews is None:
            return who
        self._send_json(429, {"throttled": who == "anon", "renews": renews,
                              "error": "the allowance of new songs is used up"})
        self.close_connection = True  # a PUT body may be left unread
        return None

    def _claim(self, project: str, version: str) -> Path | None:
        """A new version's directory, already marked as its creator's, or None
        after sending 429. One request at a time, so that of several at the
        same moment only as many pass as the allowance has room for. Whoever
        fails to create the version removes the directory, and the claim with
        it; ``gate.keep`` the marker only once the version is accepted."""
        with CLAIMING:
            if (who := self._gate()) is None:
                return None
            version_dir = self._new_version_dir(project, version)
            version_dir.mkdir(parents=True)
            gate.write_marker(version_dir, who)
        return version_dir

    def _new_version_dir(self, project: str, version: str) -> Path:
        """output/<song>/<version>; without a version name, the song's next number."""
        song = self.root / slugify(project)
        version_dir = song / (slugify(version) if version.strip() else next(
            str(n) for n in itertools.count(1) if not (song / str(n)).exists()))
        if version_dir.exists():
            raise ValueError(f"version '{version_dir.name}' already exists")
        return version_dir

    def _send(self, body: bytes, ctype: str) -> None:
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_json(self, status: int, payload: dict,
                   headers: dict[str, str] | None = None) -> None:
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        for name, value in (headers or {}).items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)


def serve(root: Path, host: str = "0.0.0.0", port: int = 8765) -> None:
    if gate.enabled() and not os.environ.get("TOKEN_SECRET"):
        raise SystemExit("CREATE_PASSWORDS is set but TOKEN_SECRET is not")
    root.mkdir(parents=True, exist_ok=True)
    # in the cloud container (its key) sync_bucket.py leaves the audio in the bucket
    if os.environ.get("S3_ACCESS_KEY") or jobs.enabled():
        s3, bucket = gate.results_bucket()
        AppHandler.bucket = f" {s3.meta.endpoint_url}/{bucket}/"
    if jobs.enabled():
        coordinator.start(root)
    handler = partial(AppHandler, root=root)
    httpd = ThreadingHTTPServer((host, port), handler)
    print(f"web app: http://{host}:{port}/ (projects in {root})", flush=True)
    httpd.serve_forever()
