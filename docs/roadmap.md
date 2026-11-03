# Status and next steps

Current task status is tracked in [TASKS.md](../TASKS.md). The notes below
provide project history, known limitations and background for that work.

## Where things stand (2026-09-20)

One project transcribed: **dancing-through-life** ("Dancing Through Life" from Wicked)
with two versions — `taustanauha` (3:12 vocals-removed backing track for a Finnish
production, click-tracked, Google Drive) and `obc` (7:38 Original Broadway Cast
recording, YouTube). Both × both variants:

| version     | adtof hits | mdx23c hits | fused hits | notes                                       |
| ----------- | ---------- | ----------- | ---------- | ------------------------------------------- |
| taustanauha | 834        | 1682        | 834        | 1 adtof hit > 35 ms of grid                 |
| obc         | 1363       | 2640        | 1363       | 3 adtof hits > 35 ms; live pit, still tight |

The **fused** variant (added 2026-09-20, drum2midi's recipe) keeps adtof's onsets and
uses the MDX23C stems only for ride/crash disambiguation and per-drum velocities; on
taustanauha it split adtof's 40 "cymbal" hits into 27 ride + 13 crash.

The web app (projects, uploads/URLs, background jobs, progress, tabs, sonifications,
score feedback, help) is feature-complete for review work. Play-from-bar inside
MuseScore shipped 2026-09-20 ([musescore-plugin.md](musescore-plugin.md)); awaiting
first real use. Its in-MuseScore settings window (server address; opens when run with
nothing selected or when the server doesn't answer) shipped later the same day, tested
end-to-end in the headless GUI.

**Barline repair shipped 2026-09-20**: beat_this doubled the tempo / sprayed downbeats
in taustanauha 2:04–2:30, chopping the score into half-second bars (72–91).
`beats.regularize()` now repairs this by default (see [architecture.md](architecture.md)
stage 2); a checkbox on the project page keeps raw barlines for genuinely irregular
pieces. Both versions were regenerated — bar numbers shifted (taustanauha 113 → 98
bars).

## Known issues

- **Meter switch on cloud versions made before 2026-10-03**: they have no
  job record, so the cloud site refuses to recompute them (it has no ML
  libraries). Versions made since then regenerate on a rented GPU.
- **mdx23c over-detects** (~2× adtof): stem bleed + a generic librosa onset detector.
  Untuned; the cymbal-dominance rule is the only filter so far.
- **.mscz is forced** (with a warning) when the beat grid is broken (see
  [notation-musescore.md](notation-musescore.md)).
- ADT model limits (inherent): no open/closed hi-hat, flams, chokes; toms weakest class;
  adtof can't tell ride from crash.
- Feedback keys break if a score is regenerated with different notation.
- Port 8765 may need opening in the laptop's firewall (see
  [operations.md](operations.md)).

## Agreed / floated next steps

- **Drumless first** (study 2026-11-03, plan not yet agreed): users left for
  Moises; the plan makes the drumless track in about two minutes on an
  ordinary processor and moves notation behind a button. See
  [drumless-first-study.md](drumless-first-study.md).
- **"Starting up…" page for the cloud copy** (live since 2026-09-25): a Cloudflare
  Worker in front of plokkaus.vempai.men shows a loading page while the sleeping
  container wakes up. See [loading-page-plan.md](loading-page-plan.md).
- **Feedback-driven correction** (needs refinement before starting): use collected
  `feedback.json` to auto-correct scores and/or tune pipeline parameters. Two possible
  directions, scope still undecided:
  - regenerate MusicXML with the human fixes applied (per-note correction);
  - use the corrections as ground truth to tune detector thresholds per song (systematic
    improvement). Open questions: how feedback annotations map back to specific hits
    (feedback keys currently break on regeneration — see Known issues), and which
    direction gives the most value for the least complexity.
- Make the port 8765 firewall opening permanent (the user does this).
- Possible GPU rental for batch/faster MDX23C (pre-approved by user).
- **GPU processing resilience** (built 2026-10-03): jobs survive a closed
  page, crashed or stalled hosts and container restarts, resume on a new
  host, and never run twice. Design, decisions and what is verified:
  [gpu-resilience-handoff.md](gpu-resilience-handoff.md). This includes
  the **bucket test at start-up** (the worker times its download of the
  recording and gives up a slow host before any GPU work) and the
  **GPU host record** (each rental's machine, host, address, outcome,
  pull time and bucket speed live in its job record; the offer search
  skips machines, and for slow bucket links whole addresses, that failed
  in the past week).
- PDF export (Verovio can render server-side) if printed parts are wanted.
- Scanners find the hostname for the issued certificate, and each probe woke the
  container. A Cloudflare WAF rule now blocks the obvious probe paths (`/.env*`,
  `/.git/*`, PHP, WordPress); see [operations.md](operations.md) → Scanner block.
