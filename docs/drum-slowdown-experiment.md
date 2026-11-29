# Comparing drum slowdown at 0.4×

Antti can compare 19 slowed versions of the same isolated drum passage,
with the original mix and unstretched drums as references. The experiment
shows which artifacts belong to separation and which appear during slowdown.
It also estimates the time and computing cost for a four-minute recording.

**Status, 2026-11-08:** [the listening page] is live with all 21 files.
Atom audio checks and public browser checks passed. The work is complete;
the experiment task (retired task 35) awaits Antti’s acceptance in [the coordinator thread].
No sound-quality winner is claimed; automatic onset maps are imperfect.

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
the largest decoded AAC peak was 0.462.

## Rate sounds and send the results

Each item in **Choose a sound** now shows its estimated Scaleway cost for a
four-minute input and **No / Maybe / Good / Excellent** buttons. Tap a
selected rating again to clear it. Rating a sound does not interrupt playback.

Ratings are saved in the current browser, tied to each audio file's hash.
They are not automatically sent or shared across devices. Use **Copy ratings**
under the player or at the end of the sound list, then paste into
[the coordinator thread]. The summary names every rated method and its ID.
**Download ratings** provides a JSON backup with audio hashes and price
assumptions; attach that file in the same conversation if preferred. If
clipboard access is unavailable, the page selects the report text for manual
copying. If browser storage fails, it tells you to export before closing.

Row prices use the same Scaleway scenario as the environment table:
6 vCPU / 12 GB at €0.000084/second, checked again against [Scaleway] on
2026-11-08. The original mix includes encoding only; the isolated drum
reference adds 200 seconds of estimated extraction; slowed methods add
extraction to their measured-and-extrapolated processing and encoding time.
Downloads, cold starts, tax, allowances, storage and transfer are excluded.

Verified on the live page on 2026-11-08: all 21 rows show prices and four
rating choices; clipboard copying and reload persistence work. Atom preview
checks also exercised filtering, clearing, storage/clipboard failures and a
completed JSON download. A 375 px Chromium viewport had no horizontal
overflow. [The ratings screenshot] and [ratings checks] retain the evidence;
test scores were cleared and are not listening judgments. Web update
`292fb44` changes the page only; the original audio remains unchanged.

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
| Rubber Band R2 · percussion setting | 0.639 / 0.648 s | 17.1 s |
| Rubber Band R3 | 2.413 / 2.413 s | 38.5 s |
| Bungee · open-source engine | 0.407 / 0.407 s | 14.1 s |
| SoundTouch | 0.132 / 0.134 s | 11.8 s |
| SoX WSOLA | 1.336 / 1.336 s | 26.0 s |
| FFmpeg atempo | 0.260 / 0.265 s | 12.8 s |
| librosa phase vocoder | 1.752 / 0.690 s | 18.6 s |
| PyTSMod WSOLA · independent L/R | 0.848 / 0.846 s | 20.3 s |
| Harmonic/percussive hybrid · independent L/R | 3.887 / 3.860 s | 56.0 s |
| aubio silence | 0.066 / 0.053 s | 16.0 s |
| aubio tail loop | 0.051 / 0.055 s | 11.9 s |
| aubio tail stretch rubberband r3 | 4.020 / 4.066 s | 60.4 s |
| aubio tail stretch soundtouch | 0.683 / 0.667 s | 30.6 s |
| aubio tail stretch bungee | 0.991 / 0.982 s | 22.8 s |
| librosa silence | 0.082 / 0.074 s | 17.8 s |
| librosa tail loop | 0.081 / 0.081 s | 12.4 s |
| librosa tail stretch rubberband r3 | 4.527 / 4.629 s | 67.6 s |
| librosa tail stretch soundtouch | 0.848 / 0.796 s | 35.8 s |
| librosa tail stretch bungee | 1.084 / 1.094 s | 24.5 s |

Extraction plus slowdown and preview encoding is approximately **110–166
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

Public verification, 2026-11-08: all 21 AAC files loaded with exact 20/50 s
browser durations. The deployed HTML matches the release checkout's SHA-256;
the drums preview matches its recorded audio hash. A WAV range request
returned HTTP 206. Rapid switching preserved playback at 12.61 s, switching
back reached 5.04 s, and Restart during loading played from 0.11 s. The live
390 px page had no horizontal overflow. Experiment files do not appear in
the regular song index.

Web release: `f92d38f`; rendered audio: `d11c186`; image digest:
`sha256:1bc1093ce2187084c696b83706cbcd55844b36bd56470050ca557eba02875ea2`.
The [saved measurements], [audio checks] and [browser checks] retain the
results. [The live-page screenshot] shows the 50-second player and methods.

Technical checks are not an auditory ranking. Antti's listening comparison
is the intended quality assessment; this report does not claim a human
audition. To accept the completed experiment, open the page, play the
references and selected slowed methods, check switching and the estimates,
and reply `/accept` in the coordinator thread. Otherwise report the method
and audio timestamp there. Acceptance records the experiment's completion;
it does not select an algorithm for product integration.

[the coordinator thread]: t3-thread://v1/f92bcff5-0a79-4401-80af-ac7a2ad7eada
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

[saved measurements]: ../trials/drum-slowdown/results/2026-11-08-manifest.json
[audio checks]: ../trials/drum-slowdown/results/2026-11-08-validation.json
[browser checks]: ../trials/drum-slowdown/results/2026-11-08-browser.json
[The live-page screenshot]: ../trials/drum-slowdown/results/2026-11-08-player.png

[The ratings screenshot]: ../trials/drum-slowdown/results/2026-11-08-ratings.png
[ratings checks]: ../trials/drum-slowdown/results/2026-11-08-ratings-checks.json

Retired task sources (35): `git show 54f03f25ff3df697b0def70385e7a5419a5bfdce:TASKS.md`.
