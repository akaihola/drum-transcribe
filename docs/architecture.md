# Pipeline architecture and design decisions

Goal: **note-exact forensic transcription** — preserve what was played, no
musical simplification; every intermediate inspectable and re-runnable.
Since 2026-11 the drumless track comes first: stage 1 runs on its own
(`run --stems-only`) and its tracks are playable at once; stages 2–5, the
notation, run only when the user asks for it ([drumless-first-study.md](drumless-first-study.md)).

## Stages

1. **Demucs htdemucs** two-stem split → drums stem and without-drums
   accompaniment, shared per version. `--other-method add` sums the model's
   non-drum stems into `stems/htdemucs/source/no_drums.flac`. Both tracks
   are saved as stereo, 24-bit FLAC at the model's 44.1 kHz sample rate,
   plus a stereo Opus copy of each (`drums.ogg`, `no_drums.ogg`, 48 kHz)
   that the web app plays and offers for download; a GPU host uploads only
   the Opus copies (about 7× smaller). A `done` file written after all four
   marks the stage finished, since Demucs writes its FLACs in place. Every
   job runs this stage first, by itself, and the drums and drumless tracks
   are published before any notation stage; a variant run then finds them
   cached. In the cloud the stage can instead run on a separation service
   (`deploy/separator.py` on Scaleway or Modal, or Replicate's hosted
   htdemucs; `SEPARATOR`, [gpu-workers.md](gpu-workers.md)) with the same
   options, which makes only the two Opus copies. Within a variant run the
   stage is needed only when the hits (`onsets.json`) must be found: a
   rerun with cached hits never needs the stems. Since 2026-11-04 stage 2,
   the beat grid, comes with stage 1 (also on our separation service, not
   on Replicate): the phone's practice player needs it for bars, loops,
   click and count-in. It adds 4.5–12.5 s for a 192 s song on tinni's
   processor (4 to 1 threads).
2. **beat_this** → `beats_raw.json` (tracker output) + `beats.json` (the
   effective grid everything else uses): beat times + position-in-bar. Bar
   numbers = cumulative downbeat count; beats before the first downbeat form
   pickup bar 0. `BeatGrid.meter` = the downbeat spacing covering the most beats
   (a sparse intro of 1-beat "bars" must not outvote the real 4-beat bars).
   By default `beats.regularize()` repairs tracker slips — bursts of doubled
   tempo and spurious downbeats (seen in taustanauha 2:04–2:30) — by walking
   the dominant pulse through the raw beats and re-laying barlines every
   `meter` beats on the majority phase. It assumes steady tempo + constant
   meter; a `keep-raw-bars` flag file in the version dir (set from the web
   UI) keeps the raw grid for pieces whose uneven bars are real.
3. Hit detection, two variants kept side by side, never merged:
   - **adtof**: ADTOF-pytorch 5 classes (kick/snare/tom/hihat/cymbal) at
     100 fps with per-class thresholds; velocities estimated afterwards from
     band-limited drums-stem energy (bands in `transcribe.BANDS`) so ghost
     notes survive. Conservative, the baseline.
   - **mdx23c**: MDX23C DrumSep splits the drums stem into 6 per-drum stems
     (~10× real time on CPU); librosa onset detection per stem on the
     normalized envelope (delta 0.05). Distinguishes ride/crash but
     over-detects; cymbal-family hits only count for the loudest of
     hihat/ride/crash at that frame (stems bleed).
   - **fused**: ADTOF onsets + MDX23C stems (drum2midi's recipe). The
     merged "cymbal" class becomes ride or crash by whichever stem is
     louder at the hit; velocities come from the matching stem's onset
     envelope instead of frequency bands of the mixed drums stem.
4. **Quantize** (`quantize.py`): each beat independently picks the
   subdivision (2/4/3/6/8 slots) minimizing total onset error, so straight
   and triplet feels coexist. `Event` keeps bar, beat offset as an exact
   `Fraction`, velocity, model confidence, quantization error in ms, and the
   grid time in seconds (for audition/sonification).
5. **Render**: MusicXML via music21 (constraints in
   [notation-musescore.md](notation-musescore.md)), GM drum MIDI, and the
   sonification (original at half volume + synthetic blip per hit —
   the primary by-ear QA tool).
   Audio is stored compressed: stems as lossless FLAC (they feed the
   detectors, so no lossy artefacts), the listen-only copies as Opus.
   Cached results (`beats_raw.json`, `onsets.json`, `events.json`) are
   written to a temp file and renamed into place (`atomic.py`), and one
   that doesn't parse counts as missing, so a crash can't leave a
   truncated file that later passes for a finished stage.

## Why this shape

- Chosen from the 2026 survey in [adt-landscape.md](adt-landscape.md):
  drum2midi's recipe but as our own thin glue (drum2midi itself is a pile of
  research scripts; DrumLab too immature). ADTOF weights are CC BY-NC.
- CPU-only on purpose: 16-core laptop handles single songs; the user has
  offered rented GPUs if batch work ever needs it.
- Every stage writes JSON so a human (or later model) can audit any hit:
  confidence < 0.5 or |error_ms| > 30 is flagged "suspect" in the UI.
- Ground truth observed: click-tracked sources quantize with ~0 error;
  the live Broadway recording still stayed within 35 ms on all but 5 hits.
