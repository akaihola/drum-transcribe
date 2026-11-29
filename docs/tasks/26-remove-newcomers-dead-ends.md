## Retained obligation, 2026-11-29

Final review marks this users-repository change needs-antti for user-visible behavior or security. Reply in the original task thread, or main implementation thread b5067e78-d6a8-4846-9410-9e603e7c75d1.

# Remove newcomers' dead ends on the cloud site

Phase 1, item 3, of [the drumless-first plan](../drumless-first-study.md#phase-1-a-reliable-drumless-track-in-about-two-minutes).

## Antti's decisions (2026-11-04)

- **Q3:** personal passwords, each with its own daily allowance of new
  songs. Anonymous visitors keep today's small shared allowance.
- **Q2:** fetch YouTube audio the way ~/prg/dallape does, possibly
  through Dallapé's API (https://dallape.vempai.men, `/api/formats` and
  `/api/audio`; it answered from Scaleway on 2026-11-04). YouTube refused
  our own cloud fetch on 2026-10-14 ("Sign in to confirm you're not a
  bot"); README.md and operations.md still say such links work.

## Requirements

- A link that can't be fetched ends with a message the visitor can act
  on, instead of a stuck job.
- The one-field form waits for task [29]'s phone study.

## Done when

An invited person can add songs up to their own daily allowance, a
YouTube link works on the cloud site, and every failure ends in a message
the visitor can act on without the site owner.

## Deployed (2026-11-06)

Deployed on 2026-11-06 to https://plokkaus.vempai.men/ from atom (commit
93fa03b, the drumless tracks made by the `scaleway` separator service,
GPU image `2026-11-04b` for notation). A read-only phone-size check in
Chromium the same day passed 10 of 10: the one-field front page, the
phone files served, an existing song opening as the player with its
drumless track sounding through Web Audio, and ⋯ → Download drumless
track saving the file.
