# Comparing drum slowdown at 0.4×

Antti can compare 19 slowed versions of the same isolated drum passage,
with the original mix and unstretched drums as references. The experiment
shows which artifacts belong to separation and which appear during slowdown.
It also estimates the time and computing cost for a four-minute recording.

**Status, 2026-11-08:** all 21 stereo WAV/AAC pairs passed technical checks
on atom. The coordinator is publishing and checking [the listening page];
[the experiment task] stays In Progress until live verification finishes.
No sound-quality winner is claimed; the automatic onset maps are imperfect.

## Material and controls

- Source: [Herbie Hancock, Cantaloupe Island, live in 1991].
- Excerpt: 11:35–11:55, 20 seconds; the slowed outputs last 50 seconds.
- Demucs 4.1.0, model `htdemucs`, shifts 0, CPU: separate 11:30–12:00,
  then discard five seconds at either edge to reduce extraction artifacts.
- Every method receives the same 44.1 kHz stereo drums. Common input and
  preview gains were both 1.0; no individual loudness normalization.
- Downloads are float32 WAV; listening previews are AAC at 256 kbit/s.
  SoundTouch's intermediate input uses PCM16, which adds quantization.

## What was rendered

Nine whole-track methods: Rubber Band R2 (`-c 6`, percussion setting),
Rubber Band R3, SoundTouch, open-source Bungee, SoX WSOLA, FFmpeg atempo,
librosa's basic phase vocoder, PyTSMod WSOLA and libtsm's harmonic/percussive
hybrid. WSOLA joins overlapping waveform segments to change tempo.
The hybrid treats harmonic and percussive components differently.

Ten slice methods: aubio and librosa each supply an onset map to five
renderers: original-speed slices with silence, repeated tails with
crossfades, and tail-only stretching through Rubber Band R3, SoundTouch
or Bungee. These are actual engines, not renamed approximations.

The detector found 129 candidate attacks with aubio and 156 with librosa.
Both maps are backtracked at most 50 ms to preceding spectral-flux minima;
if no nearby minimum exists, the original candidate is retained.
the manifest retains raw and refined positions. They have not been manually
verified as the true attacks. The final synthetic check retained all three test hits with both detectors.
Earlier unbounded backtracking incorrectly dropped aubio’s first candidate;
the regression check now covers early as well as late markers. Automatic
detection on real music remains imperfect.

Each refined marker moves to its time divided by 0.4, without beat-grid
quantization. The slice preserves 5 ms before the marker and 30 ms after it,
limited by the next boundary. The tail fills the remaining output interval;
its multiplier is generally greater than 2.5. Five-millisecond blends at
slice boundaries and attack-to-tail joins stay outside the protected samples.
Tail ends fade over 3 ms; repeated tails use up to 10 ms crossfades.
Intervals shorter than the protected attack use silence-filled gaps.

CLI engines receive zero-padded inputs of at least 4096 frames when tails
are very short. The added output is trimmed; native lengths, padding and
trimming are recorded. Empty or substantially shortened engine output fails
the method. This padding can affect short-tail sound and is part of the
prototype, not a guarantee of natural cymbal decays.

Overlapping cymbals, false markers and missed quiet hits still challenge
slicing. PyTSMod and libtsm process left and right independently; listen for
changes in stereo placement. Every preview and WAV stayed below full scale;
the largest decoded AAC peak was 0.477.

## Methods versus applications

[The source review] distinguishes algorithms from applications. Shuriken
combines aubio and Rubber Band; Vitracker uses Rubber Band R3; subsample
uses librosa and Rubber Band and also offers timing quantization. These
applications were audited but not run. Do not install the unrelated PyPI
package named `subsample`.

Logic Slicing/Rhythmic, Decent Sampler's beats mode and Renoise's built-in
Percussion/Texture modes were not rendered. No headless export workflow was
verified. The custom slice policies explore related ideas but are not
outputs from, or proof of equivalence to, those products.

Kagi's claim that neural time stretching does not exist is incorrect:
[neural noise resynthesis] and [TSM-Net] are published examples. No usable
checkpoint was verified for this excerpt. This limits coverage, rather
than establishing that neural approaches cannot help.

## Measured time and estimated cost

Atom's AMD Ryzen 7 7840U CPU separated the 30-second context clip in
**12.29 seconds**, including model loading and WAV writing. Linear scaling
gives **98.29 seconds for four minutes**. Source downloading took 11.03
seconds and is excluded: the downloader fetched the whole YouTube recording.

Each method and detector ran twice. The table reports first/repeat wall
time, including internal file operations and WAV writing. Four-minute
slowdown estimates include repeated detector time and AAC encoding × 12,
plus positive first-pass excess once. Extraction is added separately.
The first pass is not a controlled cold-start measurement: imports, JIT
compilation and operating-system caches vary. No installation/build time
is charged to an individual song.

| Method | 20 s first / repeat | Estimated 4 min slowdown |
| --- | --- | --- |
| Rubber Band R2 · percussion setting | 0.654 / 0.648 s | 17.2 s |
| Rubber Band R3 | 2.414 / 2.431 s | 38.6 s |
| Bungee · open-source engine | 0.408 / 0.418 s | 14.2 s |
| SoundTouch | 0.126 / 0.132 s | 12.1 s |
| SoX WSOLA | 1.332 / 1.339 s | 26.0 s |
| FFmpeg atempo | 0.259 / 0.270 s | 12.9 s |
| librosa phase vocoder | 1.769 / 0.671 s | 18.3 s |
| PyTSMod WSOLA · independent L/R | 0.846 / 0.845 s | 20.1 s |
| Harmonic/percussive hybrid · independent L/R | 3.890 / 3.886 s | 56.2 s |
| aubio silence | 0.066 / 0.053 s | 16.0 s |
| aubio tail loop | 0.051 / 0.053 s | 11.9 s |
| aubio tail stretch rubberband r3 | 4.057 / 4.072 s | 60.5 s |
| aubio tail stretch soundtouch | 0.686 / 0.685 s | 30.6 s |
| aubio tail stretch bungee | 0.992 / 0.990 s | 22.9 s |
| librosa silence | 0.068 / 0.053 s | 17.7 s |
| librosa tail loop | 0.054 / 0.056 s | 12.3 s |
| librosa tail stretch rubberband r3 | 4.442 / 4.429 s | 65.2 s |
| librosa tail stretch soundtouch | 0.757 / 0.760 s | 35.0 s |
| librosa tail stretch bungee | 1.115 / 1.114 s | 25.0 s |

Extraction plus slowdown and preview encoding is approximately **110–164
seconds** on atom by these assumptions. A four-minute song was not run;
fixed startup and workload differences make linear estimates uncertain.

The page also computes these explicitly labelled scenarios:

- **Owned local CPU:** no rental charge. Electricity illustration uses
  50 W at €0.20/kWh, neither measured.
- **Scaleway CPU:** approximately 200 seconds for four-minute extraction,
  extrapolated from [the historical November 6 result], plus the selected
  atom slowdown estimate. At 6 vCPU/12 GB the rate is €0.000084/second.
- **Modal T4/L4/A10:** the visitor chooses an assumed extraction duration
  of 30, 60 or 180 seconds. Add atom's CPU slowdown estimate and 60 billed
  idle seconds, with one physical CPU core and 4 GiB RAM. These are cost
  scenarios, not measured GPU runtimes or a speed ranking.
- **Vast RTX 3090:** [September 25 measurements] found 20 seconds of
  separation for 4.6 minutes and 8.5 minutes of startup. The illustration
  scales processing to four minutes, adds slowdown and startup, and applies
  a hypothetical $0.18/hour to the whole duration. This is a conservative
  budget example, not a current offer or an invoice: image-pull time is not
  GPU-billed, while storage can accrue.

Prices checked 2026-11-08: [Scaleway] €0.00001/vCPU-second plus
€0.000002/GB-second, before tax and monthly allowances. [Modal] GPU rates
per second are T4 $0.000164, L4 $0.000222, A10 $0.000306; CPU adds
$0.0000131/physical-core-second and RAM $0.00000222/GiB-second.
GPU acceleration applies to extraction; these stretchers run on CPU.
Cloud slowdown runtimes, downloads, storage and transfer were not measured.
No GPU was rented for this experiment.

## Reproduction on atom

The model cache and Python environment remain in atom's main checkout.
Development and deployment code use its separate deployment checkout.
[The renderer] and [the atom helper] produced the files in
[akaihola@atom:~/prg/drum-transcribe/output/gzokyqx3jiw/slowdown-20261108/].

```bash
cd ~/prg/drum-transcribe-deploy
nix-shell -p cmake gcc git rubberband soundtouch aubio sox ffmpeg-full \
  --run 'bash trials/drum-slowdown/atom-run.sh'
```

Use `atom-run.sh render validate` to reuse the extraction. Actual versions:
Rubber Band 4.0.0, SoundTouch 2.4.1, aubio 0.4.9, SoX 14.4.2, FFmpeg 9.0.2,
librosa 0.11.0, PyTSMod 0.3.8, libtsm 1.1.2, Python 3.11.15.
Bungee built successfully at commit
`61f52bf34be577d189d388772ddfa3696dee77d8`; its CLI reports version 0.0.0,
so the source commit and binary SHA-256 identify it. [Its build] requires
CMake ≥3.30 and C++20. [Its command line] accepts float32 WAV, not PCM24.
The manifest records package versions, binary/source hashes, per-method
failures, durations, gains and engine frame counts.

[The publication helper] uploads 44 checked files: manifest, validation,
21 previews and 21 WAVs. Source video and extraction context stay on atom.
The bucket prefix begins `_experiments/`, which the regular song index
ignores. The page is trusted application code at `/experiments/drum-slowdown`;
audio and JSON still use sandboxed `/files/` responses. No bucket HTML is
executed. Publication builds and pushes the web image and requests a
redeploy; readiness and browser verification are separate coordinator steps.

## Checks and evidence

On atom, 2026-11-08:

- All 21 WAV/AAC pairs: finite stereo samples, exact 20/50-second WAV
  lengths, preview durations within 0.1 seconds, no WAV or decoded-AAC
  clipping. Every protected slice window equals its source samples exactly.
- [The lightweight check]: off-grid stereo timing, empty-engine rejection,
  continuous protected-attack joins, and detector-through-render checks.
  Supplied 15 ms late and 5 ms early markers yielded less than 8 ms slowed timing error
  after refinement. This synthetic result does not certify real onsets.
- Existing file-sandbox and hostile-name checks passed, including Chromium
  refusing injected markup in the app's song index and project page.
- T3 Chromium loaded actual audio from atom. Two rapid choices while
  playing at original 5 seconds continued at about 12.6 seconds slowed;
  switching back returned to about 5.04 seconds. Playback remained active.
- The phone-width estimate dropdown initially overflowed; wrapping its
  label and constraining its width restored a 390 px document at 390 px.
  This is desktop Chromium at phone dimensions, not an iPhone test.

Live URL, public media delivery and final screenshots are being checked by
the coordinator before the task is marked complete. Technical checks are
not an auditory ranking. Antti's listening comparison is the intended
quality assessment; this report does not claim a human audition.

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

[the listening page]: https://plokkaus.vempai.men/experiments/drum-slowdown
[The publication helper]: ../trials/drum-slowdown/publish.sh
