Antti confirms that the click is still similarly late on the iPad with Bluetooth and with the built-in speakers, including after two rewinds. The deployed clock correction has not fixed the physical-device click delay. The working AAC mixer and stem alignment remain established by his earlier report; his latest message does not establish whether recurring playback gaps are resolved.

## Owner and next action

Antti acts next: open [the timing diagnostic] in Safari on the iPad, press **Run timing check**, keep the page visible for about 20 seconds, then press **Copy result** and paste it into [this playback thread]. The page rewinds automatically and measures generated AAC pulses against the production player's click; no microphone is used. Copy even an incomplete result, because its browser/clock data can still help. If preparation fails before Run becomes available, report the visible message. Codex will use the returned offset and clock samples to correct the remaining click delay. This is a device measurement, and the task stays In Progress. The earlier Bluetooth comparison is complete.

The thread stays open for Antti's result. Snoozing only hides it until the chosen reminder or manual return; no automatic iPad check runs while waiting. Returning the measurement lets Codex continue in this thread.

Codex also owns the preserved opening-grid discrepancy: establish the quarter-note pulse through the tempo transitions before proposing a shared-grid correction. The first AAC preparation can still take about a minute; Codex's next startup action is to assess preparing compatible tracks when stems are published. Neither follow-up has a separate background run queued. The tester's old-Mac check remains deferred until he is available.

## Timing diagnostic released — 2026-11-08

The diagnostic is merged and live from `e84096fcad94da127a533efa00577d8e7de41b54`, image digest `sha256:21596d70eebe91577dfbe09e031cb56dc38897c2cd4c1e037fc4bece218cf743`. It adds a fixed trusted page, JavaScript and a 14,496-byte generated AAC fixture. The production player code and song data are unchanged by this diagnostic release. Rollback on atom is `webapp:before-audio-diagnostic-20261108`; no Git push was performed. Released source/check/deploy/configuration files matched tested candidate `ed96ef5f857a656def63a6280aa416fa827fccdc` byte for byte.

Codex ran the diagnostic and file-sandbox checks on atom. The diagnostic captured seven media pulses and seven click pulses in each phase. The ordinary Chromium click measured 0 ms before and after rewind. Deliberately scheduling the oscillator 250 ms late measured median 244.104 ms before and 234.646 ms after rewind, within the check's 35 ms tolerance. This demonstrates detection of a real audio-graph delay, rather than an assertion about mocked clock properties. The clipboard-denied fallback selected the complete result, Your songs remained unchanged, and 390/1280-pixel layouts had no horizontal overflow. The fixture generator is retained for reproduction on atom.

On the public site, Chromium captured all seven pulses in each channel in both phases, with median click-minus-beat offsets −1.020 and −3.061 ms, no media errors and no hidden-page interruption. The diagnostic HTML, JavaScript, AAC fixture and imported production-player hashes matched the merged files. [Public diagnostic data] and [public diagnostic screenshot] retain that evidence. This verifies the diagnostic in Chromium; its Safari startup and measurements require Antti's run. The copy result includes browser identity, clock samples and signed offsets, and uploads nothing automatically. It measures rendered audio before the physical output device. The deployment skill documents the new path, user steps, test results and limitations.

## Physical clock-correction result — 2026-11-08

Antti reports that the click is similarly late with Bluetooth headphones/speaker and with the iPad's built-in speakers, also after rewinding twice. Changing output devices did not resolve it. The controlled 180 ms simulation therefore did not establish the real Safari media-to-audio-clock mapping. The exact delay, browser version and native clock behavior still need measurement; no fixed millisecond correction is justified yet.

## Clock and recovery release — 2026-11-08

Release `0ce3baace99e5a8a37a7c91746724a606010e829` is merged and deployed from atom. Image digest: `sha256:0192ad60e1eed8697b00474dc80d84f30562e80459301efbd0d5fb7f4fec0dd1`. Rollback image on atom: `webapp:before-clock-recovery-20261108`. No Git push was performed. The released source, checks, deployment files and project configuration are byte-identical to tested candidate `99f82ca4c5ea8f980faf9c6202b2aca2768d110b`. Four browser-fetched public script hashes matched the merged files, and the page uses `20261108-clocks` entry points. The release preserves incremental search, Play ready part, optional click accents and the old-Mac PCM fallback.

Codex ran practice-timing, phone-flow, progressive-playback, compatible-playback and files-sandbox on atom; all passed. The former player paused four times in six seconds under staggered 250 ms position reports. The correction produced no recovery pauses before or after a rewind, with no silent 10 ms windows in the generated continuous track (minimum RMS 0.349). A persistent real mismatch still realigned the stems. Separate-channel recordings of generated drum pulses and click oscillators measured at most 5 ms between their onsets with a simulated 180 ms output delay. The visible beat labels followed the output clock in both Chromium-render and simulated iPad-audible clock cases. These simulations establish behavior under the modeled conditions, not physical Safari accuracy. The Apple clock mapping is inferred from Antti's observations and still requires the listening check above.

In the public Chromium check, Wasting Love produced 44 half-second samples across 22 seconds, including a rewind from around 30 s to 5 s. The first sample captured a startup hold; the other 43 contained both tracks with neither paused. No media errors occurred, and the maximum reported position difference was 0.008 s. There was no repeated recovery after the rewind. Existing-browser-cache AAC probes loaded both tracks with duration 346.933 s; this is not a cold-preparation timing measurement. [Clock check output] and [public clock-release samples] preserve the evidence. The deployment skill now records the clock distinction, regression results and physical-device limits.

## Physical AAC result — 2026-11-08

Antti subsequently confirmed that the iPad used Bluetooth headphones or a speaker. The exact device was not specified. This identifies the listening setup; it does not establish the cause of the click delay or recurring gaps. The output-hardware question is answered.

Antti reports a minute of silence on first play, then recurring brief gaps every 1–2 seconds. A reload restores continuous playback, working mixer extremes, and aligned stems. Rewinding reintroduces the gaps until another reload. On iPad the beat number is aligned but the click is far behind. On Linux Chromium the click is aligned but the beat number is early. This replaces the earlier need for initial AAC device verification; repeat device testing follows the next concrete correction.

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

This is a focused follow-up to the phone practice player (retired task 27); the broader phone checks remain there.

[Wasting Love]: https://plokkaus.vempai.men/p/wasting-love/1
[The tester's Mac check]: 36-play-processed-tracks-on-older-macos-browsers.md

[Public measurement JSON]: ../../.claude/tester-compat/ipad-public-check.json
[the 0:00 screenshot]: http://tinni/.t3/userdata/browser-artifacts/browser-screenshot-plokkaus-vempai-men-mw847k7h-dff64593.png?f

[this playback thread]: t3-thread://v1/ffeccd45-f903-42c3-a586-6d34fb10ac15
[the SSH check handoff]: ../../.claude/deploy-atom/21-ipad-aac-checks-handoff.sh
[AAC measurement JSON]: ../../.claude/tester-compat/ipad-aac-public-check.json

[Deployed AAC measurement JSON]: ../../.claude/tester-compat/ipad-aac-release-proof.json

[Clock check output]: ../../.claude/tester-compat/ipad-clocks-check-evidence.txt
[public clock-release samples]: ../../.claude/tester-compat/ipad-clocks-public-proof.json

[the timing diagnostic]: https://plokkaus.vempai.men/experiments/audio-timing
[Public diagnostic data]: ../../.claude/tester-compat/ipad-diagnostic-public-proof.json
[public diagnostic screenshot]: http://tinni/.t3/userdata/browser-artifacts/browser-screenshot-plokkaus-vempai-men-mw8bjbk2-b11c9c61.png?f

Retired task sources (27): `git show 54f03f25ff3df697b0def70385e7a5419a5bfdce:TASKS.md`.
