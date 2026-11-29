## Retained obligation, 2026-11-29

Antti measures ten phone songs during the next authorized phone trial. The required median is below 150 seconds; the recorded song took 258 seconds. Reply in the original task thread, or main implementation thread b5067e78-d6a8-4846-9410-9e603e7c75d1.

# Make the drumless track in about two minutes, notation on request

Phase 1, items 1 and 2, of [the drumless-first plan](../drumless-first-study.md#phase-1-a-reliable-drumless-track-in-about-two-minutes).

## Antti's decisions (2026-11-04)

- **Q1:** the separation (drums + drumless track) can run on any of four
  backends, chosen in the cloud site's configuration:
  1. `vast`: today's rented graphics card (Vast.ai);
  2. `scaleway`: a Scaleway serverless container with an ordinary processor;
  3. `modal`: our own function on a Modal graphics card;
  4. `replicate`: Replicate's hosted Demucs.
- **Q4:** a "make notation" checkbox on the submit form, off by default.
  It can also be ticked later on the version's page, which starts the
  notation unless it is already running or done. Notation keeps using
  the graphics-card pipeline (Vast.ai) on the cloud site and the CPU on
  the laptop.

## Requirements

- The drumless and drums tracks become playable as soon as the
  separation finishes, without waiting for any notation step.
- With the `vast` backend, the worker uploads the stems before starting
  any notation stage.
- Rentals for notation use the fixed price instead of bidding (7 of 12
  October rentals lost their bid). Task [22] (the early deletion timer)
  stays separate.
- Deployment is Antti's, on atom; the work ends with merged code, the
  mocked checks passing, and complete deployment steps.

## Done when

On a phone, the median time from submitting to a playable drumless track
is under 2.5 minutes over 10 songs with the `scaleway` backend, 10 songs
in a row succeed without **Try again**, and README.md, architecture.md,
gpu-workers.md, webapp.md and operations.md describe the new flow.

## Deployed (2026-11-06)

Deployed on 2026-11-06 to https://plokkaus.vempai.men/ from atom (commit
93fa03b, the drumless tracks made by the `scaleway` separator service,
GPU image `2026-11-04b` for notation). A read-only phone-size check in
Chromium the same day passed 10 of 10: the one-field front page, the
phone files served, an existing song opening as the player with its
drumless track sounding through Web Audio, and ⋯ → Download drumless
track saving the file.

## The first song on Scaleway (2026-11-06)

The first song with SEPARATOR=scaleway, a 4:40 YouTube video: the tracks
were ready 258 s after submitting (Antti guessed about 3 minutes). The
service started within 2 s and worked about 232 s on 7 processors, about
1.2 times faster than the song plays (its pipeline log and the
separator's Cockpit log).
