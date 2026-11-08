# Comparing drum slowdown at 0.4×

Antti wants to hear drum attacks clearly when practising a fast passage
slowly. This experiment compares methods on the same isolated drum audio
and will show their running time and estimated computing cost.

**Status, 2026-11-08:** the renderer and listening-page code are prepared;
the requested recording has not been processed and the page is not live.
Antti must finish the prepared SSH login to atom and reply `connected` in
[the coordinator thread]. The coordinator then owns processing, checking
the results, publication and the acceptance request. [The experiment task]
stays In Progress.

## Material and controls

- Source: [Herbie Hancock, Cantaloupe Island, live in 1991].
- Listening excerpt: 11:35–11:55, 20 seconds; at 0.4× it lasts 50 seconds.
- Extraction: Demucs `htdemucs`, no random shifts, on 11:30–12:00;
  discard five seconds at each edge afterward. This limits edge artifacts.
- Every slowdown receives the same 44.1 kHz stereo drum WAV. The original
  mix and unchanged drums are listening references.
- Keep one common gain across previews, with no individual loudness
  normalization. WAV downloads retain floating-point samples; AAC previews
  are encoded at 256 kbit/s. Listen for missing/doubled hits, softened
  attacks, clicks, repeated cymbal decays and changes in stereo placement.

## Methods and coverage

[The renderer] attempts 21 outputs: two references, nine whole-track
methods and ten slice methods. Failed methods are recorded explicitly.

| Family | Implementations |
| --- | --- |
| Whole-track stretching | Rubber Band R2 with percussion setting `-c 6`, Rubber Band R3, SoundTouch, Bungee, SoX, FFmpeg atempo, librosa phase vocoder, PyTSMod WSOLA, libtsm harmonic/percussive hybrid |
| Candidate onset maps | aubio spectral flux and librosa; neither is manually verified yet |
| Original-speed slices | Silence or looped tails, for each onset map |
| Unchanged attacks, stretched tails | Rubber Band R3, SoundTouch and Bungee, for each onset map |

A slice starts 5 ms before its candidate attack; 30 ms after the attack
also stays unchanged. A shorter interval preserves only the available
samples. Slice attacks move to their original times divided by 0.4, without
snapping the performance onto a beat grid. The remaining tail is stretched
to fill the actual remaining output interval, not merely multiplied by 2.5.
Repeated tails use up to 10 ms crossfades; slice ends use a 3 ms fade beyond
the preserved attack. Very short slices fall back to silence-filled gaps.

These are prototype policies, not a promise of natural sound. Cymbal tails
overlap other hits, and a missed onset can put an attack in a stretched
tail. The PyTSMod and libtsm reference methods process channels separately;
their stereo image needs particular attention.

[The source review] records the distinctions between algorithms and apps.
Shuriken, Vitracker and subsample reuse relevant libraries; their actual
applications have not been run. Logic, Decent Sampler and Renoise also
remain untested application workflows. A custom slice render must not be
labelled as output from any of these apps.

Kagi's blanket claim that neural time stretching does not exist is wrong:
[neural noise resynthesis] and [TSM-Net] are published examples. No usable
checkpoint was verified for this excerpt. That limits this experiment's
coverage; it does not establish that neural approaches cannot help.

## Timing and computing cost

The manifest records actual machine identity, package/CLI versions,
source and Bungee binary hashes, onset maps, gains, failures and durations.
Each slowdown is timed once, including its internal file operations and
final WAV write, excluding AAC preview encoding. A Python method's first
use may include import or compilation startup. These are single-run
observations, not repeatable precision benchmarks.

Four-minute slowdown estimates multiply the measured 20-second runtime
by 12. Extraction estimates multiply the 30-second context run by eight.
Fixed startup costs make these approximations imperfect. Source downloading
is timed separately and depends on the entire YouTube video's length.

The page must keep these categories separate:

- Atom: new measurements once the run is performed.
- Scaleway CPU: approximately 200 seconds for four-minute extraction,
  extrapolated from [the historical November 6 result]. This is a different
  workload/configuration, not a measurement of this experiment.
- Modal GPUs: billed-time scenarios, not measured speed comparisons.
- Vast RTX 3090: dated [September 25 measurements], with startup, storage
  and transfer kept separate from processing.

Prices checked on 2026-11-08: [Scaleway] charges €0.00001/vCPU-second and
€0.000002/GB-second, before tax and monthly allowance. At 6 vCPU/12 GB,
200 seconds costs €0.0168. [Modal] charges T4/L4/A10 at
$0.000164/$0.000222/$0.000306 per second, plus CPU at $0.0000131 per
physical-core-second and RAM at $0.00000222/GiB-second. One core/4 GiB
for 60 billed seconds totals $0.01116/$0.01464/$0.01968 respectively.
Include loading and idle retention in billed duration. The GPU accelerates
extraction; the selected stretch implementations run on CPU.

## Run on atom

These commands are prepared, not yet executed on atom. The coordinator
first transfers the committed revision into the existing deployment
checkout, following [the deployment skill]. Atom's main checkout supplies
the model cache, Python environment and secrets. No rental is created.

```bash
cd ~/prg/drum-transcribe-deploy
nix-shell -p cmake gcc git rubberband soundtouch aubio sox ffmpeg-full \
  --run 'bash trials/drum-slowdown/atom-run.sh'
```

[The atom helper] builds pinned open-source Bungee, then uses temporary
Python dependency overlays for librosa 0.11.0, PyTSMod 0.3.8 and libtsm
1.1.2. It writes the experiment to
[akaihola@atom:~/prg/drum-transcribe/output/gzokyqx3jiw/slowdown-20261108/].
It does not upload or deploy anything. Atom's Nix package versions and
build compatibility still need checking. The local Nix evaluation on tinni
resolved Rubber Band 4.0.0, SoundTouch 2.4.1, aubio 0.4.9, SoX
14.4.2-unstable-2021-05-09 and FFmpeg 9.0.2; these are not atom measurements.

Bungee is pinned to `61f52bf34be577d189d388772ddfa3696dee77d8`.
[Its build] requires CMake 3.30 and C++20; [its command line] supports
`--speed=0.4` and float32 WAV input. PCM24 input is unsupported. R2's
crispness option does not apply to R3. Avoid installing the unrelated
PyPI project named `subsample`.

## Checks and publication still required

Verified on tinni with synthetic audio, 2026-11-08:

- [The lightweight check] confirms exact stereo attack samples at scaled,
  deliberately uneven offsets for silence and loop policies; output length
  is exactly 2.5×. No-onset and short-final-slice cases stay finite.
- T3's browser loaded the page and synthetic AAC audio. Switching from
  original time 5 seconds to the slow timeline reached 12.5 seconds and
  switching back returned to 5 seconds. Width 390 px had no horizontal
  overflow. This was desktop Chromium at phone dimensions, not an iPhone.
- Python compilation, Ruff and JavaScript syntax checks passed. The edit
  hook reported three pre-existing optional-string type errors elsewhere
  in the server; none concerns the new fixed route.
- PinchTab's service answered health checks, but navigation twice returned
  `Error 503: instance not ready after 10s (may be restarting)`.
  T3's collaborative browser supplied the interface check instead.

Remaining coordinator work after login:

1. Run the experiment, resolve actual dependency failures and ensure all
   required DSP engines produce usable files. Inspect onset placement and
   preserve both automatic and any corrected maps.
2. Check 20/50-second durations, finite audio, peaks, audible attacks,
   stereo behaviour and estimated runtime/cost labels. Do not equate a
   successful file write with good sound.
3. Run the existing file-sandbox and hostile-name checks on atom. The new
   page is trusted application code at `/experiments/drum-slowdown`;
   uploaded results continue to use sandboxed `/files/` responses.
4. Upload only the experiment's manifest, AAC/WAV previews and necessary
   measurement files to its matching results-bucket prefix. Build and
   deploy the web image from the reviewed checkout. Verify the public
   route, audio redirects, seeking and phone-width layout.
5. Record evidence, final estimates and method coverage; request Antti's
   acceptance in the coordinator thread. This document does not grant
   acceptance or claim publication.

[the coordinator thread]: t3-thread://v1/f92bcff5-0a79-4401-80af-ac7a2ad7eada
[the experiment task]: tasks/35-compare-drum-extraction-and-transient-preserving-slowdown-at-0-4x.md
[Herbie Hancock, Cantaloupe Island, live in 1991]: https://youtu.be/GZOkyQx3jIw?t=695
[The renderer]: ../trials/drum-slowdown/run.py
[The source review]: ../trials/drum-slowdown/research.json
[neural noise resynthesis]: https://arxiv.org/abs/2211.16992
[TSM-Net]: https://tsmnet-mmasia23.github.io/
[the historical November 6 result]: progressive-playback-trial.md#finding-3-demucs-can-hand-out-pieces
[September 25 measurements]: gpu-workers.md
[Scaleway]: https://www.scaleway.com/en/pricing/serverless/
[Modal]: https://modal.com/pricing
[the deployment skill]: ../.agents/skills/drum-transcribe-deployment/SKILL.md
[The atom helper]: ../trials/drum-slowdown/atom-run.sh
[akaihola@atom:~/prg/drum-transcribe/output/gzokyqx3jiw/slowdown-20261108/]: http://atom/prg/drum-transcribe/output/gzokyqx3jiw/slowdown-20261108/?f
[Its build]: https://github.com/bungee-audio-stretch/bungee/blob/61f52bf34be577d189d388772ddfa3696dee77d8/CMakeLists.txt
[its command line]: https://github.com/bungee-audio-stretch/bungee/blob/61f52bf34be577d189d388772ddfa3696dee77d8/bungee/CommandLine.h
[The lightweight check]: ../trials/drum-slowdown/check.py
