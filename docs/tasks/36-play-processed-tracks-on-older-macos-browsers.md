The tester could not load the processed tracks in the old recording interface. The cloud now retries audio that his browser cannot decode as a compatible WAV copy. Original files and saved browser recordings keep their identity. The fix is deployed; playback on the tester’s actual Mac still needs confirmation.

## Current owner and next action

The tester is busy, as Antti reported on 2026-11-08; no immediate Mac check is requested. Antti owns resuming that check when the tester is available: return the tester's song URL, whether Original / Without drums / Drums stem play after reload, and the macOS version from Apple menu → About This Mac in the reporting thread. Codex continues on that reply. No timer or later check is scheduled; the task remains In Progress and unaccepted.

Antti has confirmed that he is testing Wasting Love on his iPad at 100%, including Safari and Chrome. The observed Safari 18.7.7 traffic must not be attributed to the tester; it may be Antti's iPad. The tester's browser and actual macOS version remain unknown. The iPad playback regression is handled by [the iPad follow-up].

## Implementation and verification — 2026-11-08

Commit `9c9b26d97398c3cda7f8aa552ed810c0d6b453a7` is merged on tinni’s main and deployed from an isolated atom worktree. The web image digest is `sha256:04714c5e8f5b1cefbf9b95af969bd9f54ffa9a90fb2240e29a74f501c0561efb`. The preceding image is retained as `webapp:before-macos-20261108`. No Git push was performed.

The old recording panel first decodes Original even when the visitor selects a stem. A rejected Ogg original therefore blocked every choice. The panel now retries decoder rejections as PCM WAV at the same sandboxed file route. The server converts only published audio paths, caches bounded temporary copies, reads cloud audio through the bucket SDK, and leaves originals untouched. Local-file imports remain local. The newer practice player’s native audio elements are outside this fix.

Codex ran [the focused compatibility check] on atom against the final merged commit: real audio from Original, Without drums and Drums stem with Ogg decoding deliberately rejected, native Ogg playback, original-byte fingerprints, cloud stand-ins, cache invalidation and unsafe input rejection passed. Existing recording loading/cancellation/retry checks, file sandbox, hostile-name and phone-flow checks also passed.

Public verification used [the Sting example] with Ogg decoding disabled in an isolated Chromium tab. Both processed tracks played from cloud-generated WAVs. Original decoded to 280.7935 seconds and played through Web Audio when the YouTube preview was bypassed for the measurement. Measured peaks were 0.00710 for Without drums, 0.00342 for Drums stem and 0.28275 for Original (different song positions). This is a simulation of a missing decoder, not a test on an old Mac. The deployed page references `local-recording.js?v=20261108-compatible-audio`.

## Browser identification from logs

The application’s 3,087 web requests from 16:25–16:55 UTC contained no User-Agent headers. Cloudflare historical analytics was denied with the Worker token; the older DNS token failed authentication. A temporary live Worker tail worked and prints no IPs, cookies or full query strings.

At 17:07:03.996 UTC (19:07 Finnish time), a visitor opened `/p/wasting-love` with `Version/18.7.7 Safari/605.1.15`. Earlier requests used `Version/18.7.7 Mobile/15E148 Safari/604.1`. Both reported `Mac OS X 10_15_7`. This identifies the browser claims, not the person; Antti has not confirmed that visitor was the tester. [WebKit deliberately limits the reported macOS version], so the actual OS version cannot be determined from this string. The [deployment skill] now includes a tested helper for live browser identification.

[the iPad follow-up]: 37-keep-ipad-practice-tracks-in-sync-and-restore-the-opening.md
[the Sting example]: https://plokkaus.vempai.men/p/sting-shape-of-my-heart/1
[the focused compatibility check]: ../../checks/compatible-playback.py
[deployment skill]: ../../.agents/skills/drum-transcribe-deployment/SKILL.md
[WebKit deliberately limits the reported macOS version]: https://bugs.webkit.org/show_bug.cgi?id=216593
