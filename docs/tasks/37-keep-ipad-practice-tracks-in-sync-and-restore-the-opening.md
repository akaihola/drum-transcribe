Antti's iPad could not adjust the drums mix in Wasting Love and had delayed drums, recurring short gaps and a click out of time, while Linux Chromium worked. The AAC correction is now merged and live: Apple browsers avoid WebM, whose Safari playback can bypass the mixer controls. Atom regression checks and public Chromium measurements passed. Correct sound on the physical iPad remains unverified; the earlier WebM release failed that test.

## Owner and next action

Antti acts next in [this playback thread]: reload [Wasting Love] on the iPad, select 100%, and allow up to about a minute for the first AAC preparation. Check Drums fully left (accompaniment only), middle (both), and fully right (drums only). Return to the middle, enable Click, and listen for a minute. Report whether the mixer works, drums are aligned, gaps recur, and the click follows the music. This is device verification, not acceptance. There is no automatic physical-device test. Keep the task In Progress; the thread can be snoozed until Antti can test. The tester's old-Mac check remains deferred until he is available.

Codex continues from that report: investigate any remaining AAC timing defects and establish the opening's quarter-note pulse before changing the shared beat grid. Raw and effective grids remain preserved. Codex also owns assessing preparation of AAC when stems are published to reduce the measured one-minute first-load delay; no background run is queued for this. The current device check takes priority over that startup optimization.

## AAC release — 2026-11-08

Release `656ebe9dc1d7962b27f95922e22e911251de9472` is merged and deployed from atom. Image digest: `sha256:7b755d4f34f676159191eeea181d0ae1be6b8115bdd6bfb6f6725f237cd45b35`. Rollback image remains on atom as `webapp:before-aac-mixer-20261108`. No Git push was performed. Four public player-script SHA-256 values matched the release and the page uses `20261108-aac-mixer` asset tags.

Codex ran compatible-playback, phone-flow, progressive-playback and files-sandbox on atom; all passed. The added regression measures the mixed signal at 100% with drums at 0, 1 and 2. Existing checks cover audible 85% pitch preservation, injected stalls, opening navigation, count-in, loops, slow-network seeks, original/streaming/finished transitions, old-player PCM fallback, and restricted file serving. The release's source, checks, deployment files and project configuration matched tested candidate `4f98311b2e7c4afda84d717656169ea986251ef1` exactly. The original handoff stopped before testing because atom shortened its commit to eight characters while the script expected seven; the corrected full-ID guard and all checks exited successfully.

The public release was checked in Chromium exercising Apple desktop identity and source selection, not on an iPad. Wasting Love selected AAC for both stems and loaded without a media error. Metadata arrived after 29.819 s for drums and 61.795 s for accompaniment; both durations were 346.933 s. Two-byte range probes returned 206/audio-mp4 and correct ranges. Mixer output peaks were `[0.839, 0]` for accompaniment only, `[0.884, 0.900]` in the middle, and `[0, 0.195]` for drums only. [Deployed AAC measurement JSON] contains all 60 subsequent half-second samples. No recovery or pause was observed. These output and media-clock checks do not establish iPad speaker synchronization or click timing. The deployment skill records the verified workaround, load delay and limits.

## Physical iPad result — 2026-11-08

Antti reports that the drums slider is always equivalent to the middle position, drums are slightly late without drift, playback occasionally gaps every 1–2 seconds, and click is not together with music. The same four aspects work in Linux Chromium. WebKit issue 276813 reports exactly the WebM/Opus GainNode bypass and says MP4/AAC responds correctly. This supports changing the codec path; it does not yet prove the cause of every timing symptom.

## Earlier AAC candidate — 2026-11-08

Commit `4f98311` on `fix/ipad-practice` changes Apple playback to AAC regardless of WebM decoding support and bumps the asset tag to `20261108-aac-mixer`. At this point it was committed but not yet merged or deployed; the release above supersedes this preparation record. The phone-flow regression now checks the actual mixed signal at drums-slider positions 0, 1 and 2 at 100%, in addition to the existing stall recovery, 85% pitch and opening checks. Local JavaScript syntax, Python syntax, Ruff and whitespace checks passed; the four atom checks then awaited SSH authentication, completed in the release above. The deployment skill records WebKit's WebM gain bypass and withdraws the earlier WebM recommendation.

Codex also measured the existing public AAC endpoints by manually selecting them in an isolated Chromium tab. On this load, metadata arrived after 30.521 s for drums and 59.751 s for accompaniment; both reported 346.933 s. Server cache emptiness was not established. Output peaks after the two gain controls were `[0.528, 0]` without drums, `[0.342, 0.344]` in the middle, and `[0, 0.122]` for drums only. Sixty half-second samples then recorded no recovery or paused state and a maximum reported-position difference of 2.667 ms. [AAC measurement JSON] retains these observations. They establish working gain control in Chromium through AAC, not audible synchronization or freedom from gaps on an iPad. The up-to-one-minute first preparation remains a startup delay to assess during the release check.

## Earlier WebM attempt — 2026-11-08

Commits `c480622` and `77972c8` were merged on tinni's main. That earlier release made Apple browsers that advertise WebM/Opus receive a lossless rewrap through `?playback=webm`; older decoders receive AAC through `?playback=m4a`. The existing bounded conversion cache and sandboxed file paths are reused. Byte ranges support native seeking. Original audio and recording fingerprints remain unchanged.

A stalled drum player used to chase a moving accompaniment with repeated seeks. Both tracks now pause, align while stationary, and resume together. Moving the drum-volume slider no longer redundantly resets playback speed. Returning to the old recording panel stops the practice controller and its recovery timer. The far-left ruler position and stepping back from bar 1 reach file time 0:00 even when the detected first downbeat is later.

Codex ran compatible-playback, phone-flow, progressive-playback and files-sandbox on atom against the final source; all passed. They check exact decoded samples after WebM rewrapping, AAC/WAV compatibility, ranges and caching, actual sound at 85%, an injected drum stall, opening navigation, slow network seeks, old/new transport switching, count-in/loop behavior and original → streaming → finished-track transitions. The atom release checkout matched all 72 tested source/check/deploy files byte for byte. Linux WebKit failed twice before playback with TargetClosedError and GLib null-pointer diagnostics. T3 has no iOS simulator host. These checks do not establish successful physical-iPad playback.

The first AAC-only release exposed a cold-load failure on Wasting Love: music reported a format error while drums loaded; later range requests returned valid AAC for both. Its exact first HTTP status was not captured. The cloud web container has 500 millicores. A 30-second global conversion-lock wait could expire behind a 90-second encoder. The final change rewraps Opus without re-encoding when supported and raises the lock wait to 95 seconds.

## Earlier WebM evidence — 2026-11-08

Earlier release `77972c8a3aab3fb563c7579a3b216a580d446bb5` was deployed from atom and has now been replaced by the AAC release above. Image digest: `sha256:a0fd9d7f5eb46d1d8ae9d5663d9d1113f01a09e3ae16a8a0c0c26cb7dc1d98d3`. Rollback remains `webapp:before-ipad-20261108`. No Git push was performed. All four public player-module SHA-256 values matched the release files; the page uses `20261108-webm` asset tags.

An isolated public Chromium tab exercised iPad desktop identity and source selection. Both Wasting Love stems loaded as WebM, reported 346.941 s and returned HTTP 206/audio-webm for two-byte probes. Over 60 half-second measurements from song time 120.129 to 149.628 s, the maximum difference between reported media positions was 0.000036 s, neither track reported an error, and no recovery was needed. Every measured audio window contained a signal from both tracks (minimum peaks 0.0743 accompaniment, 0.00483 drums). These are media-clock and audio-signal measurements, not a perceptual proof of alignment on Apple hardware. A real pointer click at the ruler's left edge set both tracks to exactly 0.000 s and displayed 0:00 / 5:46.

[Public measurement JSON] and [the 0:00 screenshot] retain the evidence. The screenshot comes from the isolated compatibility-path check, not an iPad. The deployment skill now records tested format/range behavior, cold AAC limitations, transport ownership and the beat-grid discrepancy.

## Beat grid remains incorrect

The raw beat grid starts at `0.36:1, 1.24:2, 2.08:3, 2.94:4`; automatic bar repair changes those positions to `4,1,2,3`. Antti identifies the opening as bar 1 and the music at 1.24 s as its third beat. Raw intervals are roughly 0.82 s in the opening, 0.46 s during 30–90 s, and 0.84 s afterward. Therefore merely shifting the displayed bar number or restoring raw positions would not resolve the beat-count inconsistency. Both raw and effective grids have been preserved; no cloud beat data was overwritten. Codex's next correction must establish the quarter-note pulse through these transitions and retain the original evidence.

This is a focused follow-up to [the phone practice player]; the broader phone checks remain there.

[Wasting Love]: https://plokkaus.vempai.men/p/wasting-love/1
[The tester's Mac check]: 36-play-processed-tracks-on-older-macos-browsers.md
[the phone practice player]: 27-phone-practice-player.md

[Public measurement JSON]: ../../.claude/tester-compat/ipad-public-check.json
[the 0:00 screenshot]: http://tinni/.t3/userdata/browser-artifacts/browser-screenshot-plokkaus-vempai-men-mw847k7h-dff64593.png?f

[this playback thread]: t3-thread://v1/ffeccd45-f903-42c3-a586-6d34fb10ac15
[the SSH check handoff]: ../../.claude/deploy-atom/21-ipad-aac-checks-handoff.sh
[AAC measurement JSON]: ../../.claude/tester-compat/ipad-aac-public-check.json

[Deployed AAC measurement JSON]: ../../.claude/tester-compat/ipad-aac-release-proof.json
