Antti's physical iPad test still fails on Wasting Love at 100%: the mixer has no effect, drums have a constant audible delay, short gaps recur every 1–2 seconds, and the click is out of time. Linux Chromium passes all four observations. The deployed WebM workaround is therefore insufficient; earlier Chromium media-clock measurements did not establish correct iPad output.

## Owner and next action

Antti acts next: in agent@tinni's tmux session `0`, window `ipad-aac`, press Enter on the prepared command and enter atom's SSH password there. The previous authenticated connection expired. The command transfers the committed candidate to atom and runs compatible-playback, phone-flow, progressive-playback and files-sandbox, then sends output and exit status automatically to [this playback thread]. Codex then inspects failures, fixes them, merges and deploys the authorized correction, and verifies public assets and playback. No deployment or Git push is part of the prepared command. No new physical-iPad test is requested before the corrected release.

The command is prepared in [the SSH check handoff]. The T3 helper's authenticated dry run confirmed this exact thread; execution and delivery of these new checks have not happened yet. Keep the task In Progress. The tester's old-Mac check remains deferred until he is available.

The earlier opening/beat-grid discrepancy remains Codex-owned. Preserve the raw and effective grids while establishing the quarter-note pulse; the latest report that Linux click timing is good makes an iPad audio-output problem the immediate priority. No separate background check is scheduled.

## Physical iPad result — 2026-11-08

Antti reports that the drums slider is always equivalent to the middle position, drums are slightly late without drift, playback occasionally gaps every 1–2 seconds, and click is not together with music. The same four aspects work in Linux Chromium. WebKit issue 276813 reports exactly the WebM/Opus GainNode bypass and says MP4/AAC responds correctly. This supports changing the codec path; it does not yet prove the cause of every timing symptom.

## AAC correction prepared — 2026-11-08

Commit `4f98311` on `fix/ipad-practice` changes Apple playback to AAC regardless of WebM decoding support and bumps the asset tag to `20261108-aac-mixer`. It is committed but not merged or deployed. The phone-flow regression now checks the actual mixed signal at drums-slider positions 0, 1 and 2 at 100%, in addition to the existing stall recovery, 85% pitch and opening checks. Local JavaScript syntax, Python syntax, Ruff and whitespace checks passed; the four atom checks await SSH authentication. The deployment skill records WebKit's WebM gain bypass and withdraws the earlier WebM recommendation.

Codex also measured the existing public AAC endpoints by manually selecting them in an isolated Chromium tab. On this load, metadata arrived after 30.521 s for drums and 59.751 s for accompaniment; both reported 346.933 s. Server cache emptiness was not established. Output peaks after the two gain controls were `[0.528, 0]` without drums, `[0.342, 0.344]` in the middle, and `[0, 0.122]` for drums only. Sixty half-second samples then recorded no recovery or paused state and a maximum reported-position difference of 2.667 ms. [AAC measurement JSON] retains these observations. They establish working gain control in Chromium through AAC, not audible synchronization or freedom from gaps on an iPad. The up-to-one-minute first preparation remains a startup delay to assess during the release check.

## Playback correction — 2026-11-08

Commits `c480622` and `77972c8` are merged on tinni's main. Apple browsers that advertise WebM/Opus receive a lossless rewrap through `?playback=webm`; older decoders receive AAC through `?playback=m4a`. The existing bounded conversion cache and sandboxed file paths are reused. Byte ranges support native seeking. Original audio and recording fingerprints remain unchanged.

A stalled drum player used to chase a moving accompaniment with repeated seeks. Both tracks now pause, align while stationary, and resume together. Moving the drum-volume slider no longer redundantly resets playback speed. Returning to the old recording panel stops the practice controller and its recovery timer. The far-left ruler position and stepping back from bar 1 reach file time 0:00 even when the detected first downbeat is later.

Codex ran compatible-playback, phone-flow, progressive-playback and files-sandbox on atom against the final source; all passed. They check exact decoded samples after WebM rewrapping, AAC/WAV compatibility, ranges and caching, actual sound at 85%, an injected drum stall, opening navigation, slow network seeks, old/new transport switching, count-in/loop behavior and original → streaming → finished-track transitions. The atom release checkout matched all 72 tested source/check/deploy files byte for byte. Linux WebKit failed twice before playback with TargetClosedError and GLib null-pointer diagnostics. T3 has no iOS simulator host. These checks do not establish successful physical-iPad playback.

The first AAC-only release exposed a cold-load failure on Wasting Love: music reported a format error while drums loaded; later range requests returned valid AAC for both. Its exact first HTTP status was not captured. The cloud web container has 500 millicores. A 30-second global conversion-lock wait could expire behind a 90-second encoder. The final change rewraps Opus without re-encoding when supported and raises the lock wait to 95 seconds.

## Public release evidence — 2026-11-08

Final release `77972c8a3aab3fb563c7579a3b216a580d446bb5` is deployed from atom. Image digest: `sha256:a0fd9d7f5eb46d1d8ae9d5663d9d1113f01a09e3ae16a8a0c0c26cb7dc1d98d3`. Rollback remains `webapp:before-ipad-20261108`. No Git push was performed. All four public player-module SHA-256 values matched the release files; the page uses `20261108-webm` asset tags.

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
