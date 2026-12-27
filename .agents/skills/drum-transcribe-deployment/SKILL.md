---
name: drum-transcribe-deployment
description: Deploy or troubleshoot the drum-transcribe cloud app from atom.
---

# Drum-transcribe deployment

Read [cloud operations](../../../docs/operations.md?f) and [GPU workers](../../../docs/gpu-workers.md?f) before deploying. Work on atom under the current SSH instructions: a tmux pane on agent@tinni running `ssh -tt akaihola@atom`, where Antti presses Enter and types the password.

## Read-only phone inspection

Verified 2026-11-10 with T3 preview on the public Sting song: set the
viewport to 390 px **before navigation or reload**. Resizing a page that
loaded at desktop width leaves its desktop layout: the head script loads
the phone modules only at initial navigation. Width emulation does not
emulate Android or Safari. Use an incognito profile, leave playback paused,
and never select a search result or submit a song during read-only checks.
The phone player had no horizontal overflow; public `mobile.js`,
`mobile.css`, `practice.js` (`20261108-clocks`) and `progressive.js`
(`20261108-ready-part`) SHA-256 values matched main `97611dc`.
This establishes deployed asset identity and layout, not physical playback.

Task 27's acceptance belongs in
[the phone follow-up](t3-thread://v1/mcp:93c14ca4-1d80-47b4-94df-72cd0bc6b608).
Android's 2026-11-06 practice/control results and Chrome installation/share
confirmation remain valid; a physical pedal and staying awake past auto-lock
are unverified. The 2026-11-08 iPhone 15 silent-switch, lock/unlock, slowed
drums and Home Screen failures are not verified fixed. Tasks 36/37 retain
the old-Mac/iPad timing, Wasting Love grid and cold AAC investigation in
[their existing thread](t3-thread://v1/ffeccd45-f903-42c3-a586-6d34fb10ac15).
Do not duplicate its pending iPad timing diagnostic for task 27.

## Remembered library and installed entry

Verified 2026-11-10 against the live site in isolated Chromium/Linux:
opening Sting version 1 created `practice:sting-shape-of-my-heart/1`.
Selecting version 2 through `.vtabs > .tabbar [data-target="v--2"]`
changed the active panel and URL, but version 2 had `seen=false` and no
saved record. Returning to `/` still listed only version 1. Playback was
left paused; no cloud song or unlock was created. A browser Back traversal
reloaded the front page and refreshed the list; a stale cache-restored page
was not reproduced in that check.

The manifest's relative `start_url: "/"` opens the current site's front
page. Both desktop and phone practice players use the same per-version
localStorage key; there is no installed-app-specific restore or server-side
library. [WebKit's storage policy](https://webkit.org/blog/14403/updates-to-storage-policy/),
checked on this date, documents possible eviction and failed writes, and
equal Home Screen/browser quotas. Equal quotas do not establish shared data.
Antti's November 8 iPhone 15 loss remains unexplained. Test within the same
entry point without clearing data; do not promise Safari/app memory sharing.

`checks/phone-flow.py library_versions` runs the task 30 regression alone on
generated local audio, at 390px and 1280px. It checks selecting versions,
excluding unopened versions, newest-first ordering after navigation and
independent restoration of position, loop, speed and drums. Run on atom.
On 2026-11-10, atom's baseline returned versions 2 and 3 after selecting
version 1: version 1 was missing and unopened version 2 had been added.
Candidate `682f449` passed the full phone-flow check, including the new
390px/1280px library checks, progressive playback, compatible playback,
files sandbox and hostile names. This verifies generated-audio browser
behavior, not physical-iPhone persistence. The automatic reporter's receipt
confirmed delivery to task 30 with SSH/capture/wrapper exits all zero.

Released 2026-11-10 from `a124c9c` (application/check files identical to
tested `682f449`), web image digest
`sha256:dd2ad390c3f9a8a73b89cdda8702e08e6284b3fc53001f6059a9455ca94927df`.
The first release attempt stopped before building because urllib received
403 from `/api/index`; actual Chromium page fetch returned 200. Use page
fetch for public index, scripts and byte-range probes as well as the static
route checks below. The reason for the HTTP-client difference is unverified.
The resumed release reused Antti's authorized SSH control connection.

Post-release Chromium on atom matched six public script hashes and checked
Sting versions 1/2 at 390px and 1280px. Each restored its own position
(5.5/10.5 s), speed (95/85%), loop (bars 1–4/5–8) and drums (2/0.5), with
the last selected version first. Playback stayed paused. Screenshots and
JSON are in [the atom evidence directory](http://atom/prg/drum-transcribe/.cache/task30-20261110/?f).
The slowdown and timing pages and 21-sound manifest were byte-identical
before/after; all 21 audio range probes returned 206 and both browser sizes
rendered 84 rating buttons. The rating key/code stayed unchanged; checks
used isolated contexts and wrote no rating. No song or unlock was submitted.
This remains Linux Chromium evidence, not physical-iPhone proof.

## Practice click accent

Verified 2026-11-08 in Chromium against the local app: the practice player's
`[data-act="accent"]` button controls the higher pitch on beat one, for both
Click and Count-in. It defaults off, including when older saved settings have
no `accent` field, and persists per song/version. Observing the scheduled Web
Audio oscillators gave 1320 Hz on every beat when off and 1760/1320/1320/1320
for an accented four-beat count-in. The ready chime still uses 1760/1320 Hz.
The button is disabled without a beat grid. Checked layouts at 320, 390 and
1280 CSS pixels; this is not a physical-phone listening test. To release a
practice/CSS change, update the query versions in `serve.py`, `mobile.js`
and `progressive-desktop.js` together so both layouts load the new assets.

Released the same day from `5c89d41a`, after all 27 phone-flow checks passed
on atom. Public Wasting Love playback confirmed uniform/optional accented
clicks and the saved off setting after reload. Browser-fetched hashes of the
four changed static assets matched the merged source; Python urllib's
request to the same public static route returned 403. Use browser fetch for
that check. Noninteractive atom checks also required
`LD_LIBRARY_PATH=/run/current-system/sw/share/nix-ld/lib` for NumPy.

For the temporary drum-slowdown comparison, read [the experiment record](../../../docs/drum-slowdown-experiment.md?f). Verified 2026-11-08 by source inspection: its fixed application route is `/experiments/drum-slowdown`; results belong under the existing sandboxed `/files/` route, never an exception that executes bucket HTML. The record contains measured atom timings, dated cloud pricing, Bungee build/input constraints and tested atom commands. Use the experiment's `publish.sh` only after `render validate` succeeds; it uploads 44 audio/JSON artifacts, builds the trusted page and requests a web redeploy. Verify readiness and public playback separately. The `_experiments/` bucket prefix avoids adding a source-less research entry to the regular song list (its name filter accepts only `[a-z0-9-]+`).

## Unlimited access invitations

Verified 2026-11-08: `hash-password` without `--daily` creates an unlimited
invitation. Antti's new code is saved with mode 0600 in the gitignored
`.secrets.invite-antti-unlimited.txt` in atom's main project checkout; keep
the code out of Git. The original unlimited entry has only its hash saved
in `.secrets.throttle.env`, so that file cannot recover its password.
Append a new entry while preserving existing entries and `TOKEN_SECRET`.
Follow the thirteen-secret update in [cloud operations](../../../docs/operations.md#cloud-test-deployment-scaleway-serverless-containers),
waiting for an existing deployment to become ready before updating.
The public `/#invite=…` browser flow returned `{"kind":"owner"}` from
`/api/allowance` and displayed **Unlocked: no daily limit.** The existing
test invitation still returned `kind: invite, daily: 5`; no songs were
submitted. A Python urllib unlock request from atom returned HTTP 403;
the browser flow succeeded. The reason for that HTTP difference is unverified.

## Progressive audio replay and original fallback

Verified 2026-11-08: the Drums control used a nonempty drums URL as its
availability test. A MediaSource blob URL exists even while the original is
audible beyond the buffered section, so the control can appear usable without
affecting sound. Starting the original before slow first chunks arrive can
leave playback ahead. Task 33 was reopened after Antti reported this symptom;
his browser/device must not be inferred from it. The correction names the current
mode, disables that inaudible mix and offers Play ready part, seeking to the
first interval buffered in both tracks. A loop outside that interval is cleared.
Browser checks must include late first chunks with the original already beyond
that interval.

A read-only replay in an isolated Chromium tab used the existing Creedence
stream `3ccfa877da40`, count 2, made 11.7 s and done=false in local page state;
no server metadata or song was changed. Wait for the original's readyState>=3
and partial.next===2 before pressing Play. The retained pair buffered to
11.029 s. At song positions 4.408/5.416921 s, drumless/drums-only Web Audio
peaks were 0.041335/0.038008; gains were original=0, drums=0/music=1 then
original=0, drums=1/music=0. These are stored-chunk replay measurements, not
a new processing run or a test on Antti's browser. A rushed replay before
source readiness produced no playback; do not count that as codec evidence.

Released 2026-11-08 from main `5c246da09d22713b413c00a4813cd457bc1c6461`,
ready 20:25:52Z, web digest
`sha256:f23cc54d3c6d4aabc8e6786652041cea5781a219a186740a72332257ac653bdb`.
Rebasing changed documentation only; application, deployment, configuration and
checks matched atom-tested `74d660d717548057da91f0c9c726821ff304087c`.
The regression passed at 390/1280 px with the original at 18 s before 10 s of
chunks arrived, then original/drumless/drums-only audio measurements, joins,
85% pitch, fallback and finished reload. Phone-flow, newcomers, file sandbox,
hostile names and compatible playback also passed. All five versioned practice
assets matched public hashes. The separator was unchanged.

Public Creedence replay with only two stored chunks buffered to 11.029333 s:
at 40.640452 s the mix was disabled and gains original/drums/music were 1/0/0.
Play ready part returned to separated audio. At 5.208376/5.930731 s, drumless
and drums-only peaks were 0.019941/0.123748, gains 0/0/1 then 0/1/0, without
media errors. A fresh 390px page loaded the phone module and offered the same
action. This changes local browser state only; it is not a new processing run
or evidence of Antti's browser. One earlier desktop replay returned
`MEDIA_ELEMENT_ERROR: Format error` for the original; `audio.load()` recovered
and the fresh phone page did not reproduce it. Its cause is unverified.
The experiment retained 21 sounds, 84 rating buttons and a 206/1024-byte range.

On 2026-11-09 Antti identified the earlier failure as Linux Chromium on atom,
on [Juice Leskinen – Musta aurinko nousee](https://plokkaus.vempai.men/p/juice-leskinen-musta-aurinko-nousee),
version 1, rather than Creedence. This clarifies his original report, not a new
failure after the ready-part release. Its public log starts extraction at
19:46:19Z and separation at 19:46:22Z on November 8. The first paired objects
were uploaded at 19:47:00/01Z; finished files at 19:50:10Z. First audible
availability and Antti's earlier playhead are unknown; being ahead is an
inference, not a reconstruction of his session.

A read-only Chromium 154/Linux replay of Juice stream `0145ff2ebcda` worked:
two pieces buffer 0–11.029333 s; at 40 s the slider is disabled with the
original notice, and Play ready part returns to separated sound. Six pieces
buffer 0–34.090666 s. At 20.621043 s with drums=0, post-gain peaks for
original/drums/music were 0/0/0.641015; at 21.258526 s with drums=2 they were
0/0.420451/0, with no media errors. The first five seconds are very quiet;
measure the later available section for a meaningful audible-output check.
This uses existing stored audio and modifies only the isolated tab's state;
no song or separation was created. [Juice replay evidence](../../../.claude/verify-live/2026-11-09-juice-playback/?f)
contains its screenshot and measurements. Antti still owns the new-song test
in his atom browser; browser version was not supplied.

## Incremental YouTube search

Released and verified 2026-11-08 with the same web image: typing text waits
one second, then searches. Links/files still wait for explicit submission;
choosing a result creates the song. `.search-status` holds the status outside
the `.hits` scroll region. Aborted or superseded replies cannot replace the
current query. Thirty Herbie Hancock matches appeared after a measured
1000 ms pause. The region was 266px high at 390×664 and 320px at 1280×800;
scrolling it from 0 to 500px retained the page's 210px position. Selecting a
live result was deliberately not tested because it starts a separation.
The mocked atom browser check covers that explicit selection and stale replies.

Dallape main `7222b71f6cdbad153fdbff9a855babd70cc0afca` raises its bounded
flat request from six to thirty. Its 77 backend tests and Node checks passed.
Image `sha256:6d7d513ca5b9c26f9cd6e633d500aaf01aa2fb7948dc82539b0402119044ecbf`
was ready at 20:25:08Z, before the web release. The previous image, baked
lockfile and frontend configuration are retained on atom for rollback.

Playwright 1.64 calls route handlers with both Route and Request when their
signature accepts them. `lambda route, created=created` therefore replaced the
captured list with a Request. The check now accepts `_request` before its
captured default; the rerun passed. Keep callback capture independent of the
API's positional arguments.

## Browser identity and old-macOS playback

Verified 2026-11-08: the Scaleway application logs for 16:25–16:55 UTC
contained 3,087 web requests but no User-Agent headers. Python's default
request logger records path/status and a loopback proxy address; it cannot
identify a visitor's browser. Do not infer Safari/macOS versions from those
logs. Cloudflare GraphQL exposes `userAgent` in
`ZoneHttpRequestsAdaptiveGroupsDimensions`, but the existing Worker token
was denied `zone.analytics.read`; the older DNS token failed authentication.

The Worker token can create a **live** tail for `plokkaus-front`. Run from
the project checkout on tinni, where the ignored Worker credentials live:

```bash
node .agents/skills/drum-transcribe-deployment/scripts/tail-browser-agents.mjs .secrets.cloudflare-worker.env 180
```

The [helper](scripts/tail-browser-agents.mjs) deletes its temporary tail when
finished and prints only time, method, path, a WAV-fallback flag and User-Agent. Keep cookies,
query strings, IPs, signed WebSocket URLs and full request headers out of
output. The WebSocket must negotiate `trace-v1`; Node receives binary
messages as Blobs, so decode them with `.text()`. Both details were verified
with requests from the T3 Chromium browser. The helper bounds API requests
to 15 seconds and exits after deleting the tail: native WebSocket close
handshakes otherwise kept the local Node process alive after successful
deletion. A two-second run verified cleanup and process exit. `/api/*` bypasses this Worker;
a visitor just leaving a page open may produce no tail events. Ask for a
page reload or a track download during the observation window. This cannot
recover past requests or prove which person made an unidentified request.
On this date the tail observed Safari `Version/18.7.7` opening Wasting Love;
the visitor's identity was unconfirmed. `Mac OS X 10_15_7` does not establish
the actual OS: [WebKit freezes the reported version](https://bugs.webkit.org/show_bug.cgi?id=216593),
and mobile Safari can also present a Macintosh identity.

The recording panel's `decodeAudioData` failure can happen during its
mandatory Original initialization before a selected stem is downloaded.
The cloud currently publishes Ogg/Opus originals as well as processed
stems. [WebKit's release note](https://webkit.org/blog/16574/webkit-features-in-safari-18-4/#media)
places Ogg support at Safari 18.4 on macOS 15.4 and the corresponding mobile
OS releases. Do not treat a simulated decoder failure as a real old-Mac test.
[The focused regression](../../../checks/compatible-playback.py) disables
Ogg decoding and checks audible PCM fallback, switching, original-byte
fingerprints, cloud stand-ins and file-sandbox restrictions. Release
`9c9b26d` passed this check plus recording loading regressions, file sandbox,
hostile names and phone flow on atom. The deployed image digest is
`sha256:04714c5e8f5b1cefbf9b95af969bd9f54ffa9a90fb2240e29a74f501c0561efb`.
Public Chromium with Ogg decoding disabled played both Sting stems through
the WAV fallback; the original PCM played when the YouTube preview was
bypassed for the measurement. The old recording panel's visible buttons
are `.track-play[aria-label="Play Without drums"]` etc.; its underlying
`practice-audio button` elements are hidden by the compact track layout.

## iPad practice playback and beat grids

The opt-in [audio timing diagnostic](https://plokkaus.vempai.men/experiments/audio-timing)
was deployed on 2026-11-08. Press **Run timing check**, keep the page visible
for about 20 seconds, then **Copy result** and paste it into the playback
thread. It runs the production Practice transport with a small generated
AAC fixture, measures media pulses and click oscillators in separate audio
graph channels, and automatically rewinds once. It requests no microphone,
uploads no result and does not add a song to Your songs. The copied JSON
includes browser identity, clock samples, pulse counts and signed click-minus-
beat offsets; positive values mean late. A complete phase needs seven media
pulses and seven clicks. An incomplete result still contains diagnostic data.
This measures the browser's rendered graph, not physical speaker latency.

Verified on atom in Chromium: the normal click measured 0 ms before/after
rewind; an injected 250 ms oscillator delay measured median 244.104/234.646 ms.
The copy-permission failure selects the result for manual copying; layouts at
390 and 1280 pixels fit without horizontal overflow. The fixed route and
allowlisted static files passed the existing file-sandbox check. Fixture
regeneration is [make-timing-fixture.py](../../../checks/make-timing-fixture.py);
run it on atom. It fetches the full 14,496-byte fixture into a Blob URL before
enabling Run; this avoids requiring network range support for the diagnostic.
The iPad startup and measurement path remain untested until Antti returns a
result. Do not label the diagnostic deployment a click correction.

Verified 2026-11-08 after Antti's AAC device test: mixer extremes and
stem alignment now work on his iPad. After release `0ce3baa`, Antti confirmed
that the click remains similarly late with Bluetooth and built-in speakers,
including after two rewinds. The output-clock correction has not fixed the
physical-device delay. That report does not establish whether gaps are fixed.
In Chromium with independently staggered 250 ms media-position snapshots,
the former recovery code paused four times in six seconds. Requiring a
same-direction mismatch to persist for 600 ms removed those pauses before
and after a rewind, while a real mismatch still recovered. Seek both held
stems to one target once, then wait for both seeks before resuming.

[The timing check](../../../checks/practice-timing.py) records generated drum
pulses and click oscillators in separate channels. With a simulated 180 ms
output delay, click/drum onsets differed by at most 5 ms and visible beat
labels followed the output clock. These are controlled clock simulations,
not Safari hardware measurements. The Apple media-to-output mapping is an
inference from Antti's report; the later physical result above shows that
this correction is insufficient. Measure real media/click samples before
choosing another offset. Use
`getOutputTimestamp()` to map rendered samples to output-device time, with
`outputLatency` as a fallback; [the Web Audio specification](https://webaudio.github.io/web-audio-api/#dom-audiocontext-getoutputtimestamp)
distinguishes that output timestamp from `AudioContext.currentTime`.
When mocking native media getters, make descriptors configurable before
restoring them: otherwise the final alignment assertion still reads the
mock's quantized positions.

Released on 2026-11-08 as `0ce3baa`, image digest
`sha256:0192ad60e1eed8697b00474dc80d84f30562e80459301efbd0d5fb7f4fec0dd1`.
The timing, phone-flow, progressive-playback, compatible-playback and file
sandbox checks passed on atom; release code matched tested `99f82ca` byte
for byte. Public `20261108-clocks` script hashes matched. A 22-second
Chromium recording sampled one startup hold, then both tracks audible in
43 half-second samples, including after a rewind; there were no media
errors and reported positions differed by at most 8 ms. AAC probes used an
existing browser cache, so their fast metadata arrivals do not establish
improved cold conversion time. The first conversion delay remains; the
player now labels preparation/buffering. Antti's later device result above
supersedes the pending click check; recurring-gap status remains unreported.

Verified 2026-11-08: Antti reported Wasting Love stuttering and drifting at
100% in Safari and Chrome on his iPad, while Linux Chromium worked. Do not
attribute the earlier Safari 18.7.7 requests to the tester. The iPad's desktop
identity can be Macintosh; source selection must cover MacIntel plus touch
as well as Apple vendor / iOS platform identifiers.

The first iPad candidate requested `?playback=m4a` on Apple browsers. In
public Wasting Love playback, music initially reported a media format error
while drums loaded; later range requests returned valid MP4 for both.
The exact first HTTP failure was not captured. The web container has 500
millicores, and the conversion lock allowed only 30 s while an encoding
could take up to 90 s. The cache lock now waits 95 s. The subsequent WebM
workaround was rejected by Antti's physical iPad test: the mixer had no effect,
drums had a fixed audible delay, playback sometimes gapped every 1–2 s, and
the click was out of time; Linux Chromium worked. Verified against the primary
[WebKit 276813 report](https://bugs.webkit.org/show_bug.cgi?id=276813) on
2026-11-08: WebM/Opus can ignore MediaElementAudioSourceNode → GainNode volume,
while MP4/AAC responds. `canPlayType` only establishes decoding support; it
does not establish Web Audio routing. Use AAC for the Apple native mixer,
and test its cold preparation separately. The report explains the mixer
symptom; the other timing symptoms still need physical-device verification.
Compatible routes support byte ranges (including Safari's `bytes=0-1` probe). Native media seeks need 206, Content-Range and Accept-Ranges. The
focused checks on atom verified these headers, caching and unchanged source
bytes. The player holds both finished stems during recovery, aligns while
paused and resumes together; chasing a moving accompaniment by repeated
drum seeks can starve playback. Old/new transports must pause each other's
controller, not just their audio elements, or the recovery timer restarts
the player the visitor meant to stop.

Candidate `c480622` passed compatible-playback, phone-flow (including AAC,
a simulated drum stall, pitch at 85%, pickup navigation and slow network),
progressive-playback and files-sandbox on atom. The released source matched
the tested candidate byte for byte. Linux WebKit failed twice with
`TargetClosedError` and GLib null-pointer diagnostics before playback;
neither this nor Chromium is evidence of successful playback on iPad.
There is no iOS simulator host in this T3 environment.

Earlier release `77972c8` passed the same four atom checks, including exact
sample equality after WebM rewrapping. Image digest:
`sha256:a0fd9d7f5eb46d1d8ae9d5663d9d1113f01a09e3ae16a8a0c0c26cb7dc1d98d3`.
Public `20261108-webm` player hashes matched. Chromium exercising iPad
source selection loaded both Wasting Love WebM tracks (346.941 s); both
answered a two-byte probe with 206/audio-webm. Sixty measurements across
30 s at 100% found audio in both tracks, no errors or recovery, and at most
0.036 ms between reported media positions. A pointer click at the left edge
put both tracks at 0.000 s. This is not physical-iPad or perceptual alignment
verification. Avoid describing time between tool calls as measured load
latency: readyState was checked after loading, not timestamped on its event.

The replacement AAC release `656ebe9` passed compatible-playback, phone-flow,
progressive-playback and files-sandbox on atom on 2026-11-08. Its source,
checks, deployment files and project configuration were identical to tested
candidate `4f98311b2e7c4afda84d717656169ea986251ef1`; rebasing added tracker/docs
only. Four public script hashes matched the `20261108-aac-mixer` release.
After redeployment, native Wasting Love AAC metadata arrived after 29.819 s
for drums and 61.795 s for accompaniment, both 346.933 s, without a format
error. This was Chromium exercising Apple source selection; actual iPad
alignment and gaps still require Antti's test. Allow about a minute for the
first conversion on the 500-millicore web container; this is startup delay,
not evidence of playback stuttering. The earlier 30-second lock wait was
shorter than the observed paired preparation; retain the 95-second wait.

Wasting Love's public raw grid starts `0.36:1, 1.24:2, 2.08:3, 2.94:4`;
the repaired grid relabels those same times `4,1,2,3`. Raw beat intervals
also change from about 0.82 s in the opening to 0.46 s during 30–90 s,
then back to roughly 0.84 s. Fixing the ruler's far-left position to 0:00
does not correct that musical grid. Preserve raw/effective evidence and
verify a proposed whole-song beat correction before replacing shared data.

Browser checks on tinni, 2026-11-08: PinchTab health succeeded but navigation twice returned `Error 503: instance not ready after 10s (may be restarting)`. T3 preview worked. Use `preview_open({})` for a blank tab; an explicit `about:blank` was rejected. For audio-position assertions, wait for the `seeked` event before switching the source: setting `currentTime` starts an asynchronous seek. A completed seek preserved 5 s → 12.5 s → 5 s on the comparison's synthetic fixture.

Prepared on 2026-11-08 for the next atom checks: the task-local SSH
handoff starts a bundle-only HTTP server, streams SSH output through `tee`,
retains both exit statuses, stops the server and sends bounded output to this
thread using the [T3 helper](http://tinni/.codex/skills/t3-start-thread/SKILL.md?f).
The SSH command is inside a visible, unsubmitted Bash block; Antti presses
Enter and enters the password in the pane. The reporter uses a private
receipt and prints a short success/failure line. Offline simulation verified
SSH exit 7, capture exit 0, report content and server cleanup; the helper's
authenticated dry run verified this exact thread and preserved its settings.
Two live runs on 2026-11-08 returned automatically to this thread with
`delivered: true`: an SSH connection closure (255), then a browser check
failure (SSH 1, capture 0). The latter checked out `106b778` on atom and
failed the final-track audio assertion; the real service check had not run.
The pane and receipt agreed on exit status, and no password appeared in the
captured output. Interrupted delivery remains untested. Do not claim a
delivered result until its receipt says `delivered: true`. No login polling
watcher is needed. On 2026-11-08, pasting immediately into a fresh Bash pane
with a trailing newline submitted the whole block before bracketed-paste
mode was ready and reached the SSH password prompt. That attempt was stopped
before authentication. Prepare a paste copy with its final newline removed,
wait for the Bash prompt, then paste without Enter. The corrected paste left
the closing `)` in the input buffer and no child SSH process; Antti submits
it. Release guards must compare full commit IDs: atom returned eight
characters for `rev-parse --short HEAD` where tinni returned seven, so an
otherwise correct checkout failed the 2026-11-08 AAC handoff before its tests. Do not rely on `tmux paste-buffer -p` alone to prevent execution.

Desktop acceptance defect, verified 2026-11-08: `b095ff9` only creates a
desktop practice player after `version.stream` exists; opening before that
shows only the recording interface, whose transport does not switch to
partial audio. A finished-song reload also skips creating practice controls.
The original regression began with chunks already available and missed both
starting states. Task 33 was reopened after Antti's screenshot. The correction
is live from 16:51:44Z: desktop practice is the section's first child, from
fetching through a finished reload; the recording tools remain below it.
Test fetching (no source), original-only playback, first chunks arriving
without a reload, and a finished-song reload before requesting acceptance.

The same live Creedence song exposed partial metadata while full tracks were
absent (117 s and later 169.65 s made); a fresh desktop tab displayed the added
practice controls. Immutable first-piece objects returned 206 and
`Last-Modified` 15:45:01Z (drums), 15:45:02Z (music). Its public log reports
source handoff at 15:44:21Z, separation at 15:44:24Z, final tracks at 15:47:27Z,
192 s after submission: first paired audio was uploaded about 47 s after
submission. Collection and browser display add delay; the exact first audible
time and Antti's cache state were not measured. Do not use final audio playback
after completion as proof that this original tab streamed while processing.

Verified on 2026-11-08 during the progressive-playback release:

- Candidate `b095ff9` passed the generated-audio check on atom at 390 px and 1280 px: 85 % pitch, paired-track joins without silent 10 ms windows, drums-only mixing, original fallback, return to separated audio and paused handover to finished files with position retained. Later tests exposed an actual intermittent file-loading-order bug, described below; waiting for metadata alone is insufficient. The desktop player initially went inside collapsed `.backing-details` because the recording UI moves `.flow`; keep practice directly under the section, before its first child. Both modules remain in `serve.STATIC_ASSETS`.
- All 28 coordinator checks passed. The four regressions `newcomers`, `phone-flow`, `hostile-names` and `files-sandbox` passed. The existing separator image with the new source mounted passed a real 20-second music excerpt: first paired audio at 5.62 s, finished Opus at 12.14 s, beat grid before the first piece, and concatenated AAC decoded with the expected duration. These are atom timings, not cloud performance measurements.
- The separator image `sha256:a9cf676fd3b15d57a63f3d424c6c5560ce6e74500053be70bd580c251faa9993` became ready at 15:29:02Z; the web image `sha256:b288ea33f1d4adff97b2b8c5014bb0c854359d316367467497a9f7be724caab6` followed at 15:29:39Z. Separator container ID: `13a1ffe4-e158-4c1d-9e38-39b9441e389a`. Private separator GET health returns 200 with an empty body, not JSON. Send the platform headers from `SEPARATOR_HEADERS`; keep values out of logs.
- Public practice/progressive/desktop module hashes matched `b095ff9`. The finished Sting example played 2.01 s through a running Web Audio context with peak 0.0657 and no media error. Download redirect retained `response-content-disposition`. Search returned six choices without selecting one; the experiment retained 21 sounds, 84 rating buttons and a 206/1024-byte audio range response. No new cloud song was submitted, so cloud first-piece timing and target-device behavior still need Antti's acceptance run. iPhone defects remain unresolved and outside the release gate by Antti's decision.
- The submitted SSH block's task-local `ControlMaster=auto`, `ControlPersist=30m` and private `ControlPath` allowed subsequent authorized checks and releases with `ssh -S PATH -o BatchMode=yes` without another password. Connection reuse expires; inspect its state before relying on it. A temporary bundle server run in a foreground command-tool session served the follow-up bundle; stop that server after fetching. A preceding background launch was unreachable at the next command; its cause was not established.

Verified on 2026-11-08 during the desktop correction:

- The expanded atom test exposed an actual paused handover race: music loaded at 22.369521 s but drums at 0 s, both fully loaded. `Practice.track()` had read the main element's temporary zero while its new source loaded. Both tracks now use the saved position while paused; seeks update that position, and stale source callbacks are ignored. The regression deliberately delays finished music by 400 ms so drums load first. It passed fetching → original → partial → finished → reload at 390 px and 1280 px, including actual pitch/mix/join/fallback audio. Phone-flow and newcomer checks also passed.
- The web image built from `3352a0b31457d9daf52b9e4fbf782786d95a53ff` is `sha256:8c5b492028e704a7bece8df2d332a83e1baf2f74c43bedea5109889356a43121`, ready 16:51:44Z. Concurrent tracker-only main commit `6dd34ef` required a rebase; merged `2ff6441dd6cfd90f9072a7e7845d839439fa6c3d` has identical application, deployment and check files, verified with `git diff --exit-code`. The separator was not rebuilt. Observe command exit status before starting the dependent release step.
- Use full commit IDs in deployment gates: on atom, `git rev-parse --short HEAD` expanded from seven to eight characters when more objects were fetched, so a seven-character equality check refused a correct checkout. Bundle checksum verification still succeeded.
- Tagged `20261108-start` practice/desktop module hashes matched merged source. On the actual Creedence song, public desktop practice appeared first, had a beat grid, played 2.02 s through Web Audio with peak 0.1721 and no media error, and retained 85 %, drums=1 and 70.162667 s after reloading. The experiment retained 21 sounds, 84 ratings and a 206/1024-byte range response. No new song was submitted by the agent. Antti still owns real-device acceptance; iPhone and the separately tracked older-macOS failure were not verified fixed.

Verified on 2026-11-08 during the search release:

- Dallapé's cloud site was [retired on 2026-12-23](http://tinni/prg/dallape/docs/development.md?f#retired-cloud-deployment), so this bullet and the next are history. Antti authorized this release to give test users access quickly. Atom's existing authenticated registry login (reported user `scaleway`) built and pushed the `dallape/app:latest` image successfully without renewing credentials. Keep the preceding image, its baked-in `uv.lock` and frontend configuration for rollback.
- Dallapé `/api/search?q=Herbie+Hancock+Cantaloupe+Island` returned six results in 1.83 s after release; Drumless's phone form showed the six results through its own `/api/search`. Typing words and pressing **Make drumless track** searches only. Selecting a result starts separation; stop before selection during read-only live checks. The result container is `.hits`.
- After that release, `/experiments/drum-slowdown` retained 21 sounds, 84 rating buttons, Copy/Download ratings and its audio URL. A range request for the selected audio returned 206 with 1024 bytes. Preserve the trusted route and the `_experiments/` objects in every later release.
- A `bash` script read from a here-document failed at a later `uv run` line after the phone test passed (the shell reported `un: command not found`); the cause is unverified. Writing the visible script to a remote file and invoking `bash SCRIPT </dev/null` successfully ran the remaining checks. Use file-backed noninteractive scripts for these tests so child processes cannot consume subsequent script input.

Verified on 2026-11-08:

- The comparison's ratings are browser-local under `plokkaus:drum-slowdown:gzokyqx3jiw:20261108`; each entry includes its audio SHA-256 so changed audio does not inherit old ratings. To receive feedback, ask Antti to use **Copy ratings** and paste the summary, or **Download ratings** and attach its JSON. There is no rating submission endpoint. Atom HTTP preview exercised the manual-copy fallback; its JSON download appeared in `preview_status.downloads` on the next call, not immediately after the click. Read the returned path to check the exported contents. Browser checks confirmed reload/filter persistence, clearing a rating and continued playback while rating. Public HTTPS clipboard copying also succeeded. After `preview_navigate`, wait for the asynchronously loaded method rows before checking restored ratings; navigation completion alone is too early. Test in an incognito tab to avoid altering Antti's ratings.
- The live slowdown route serves trusted HTML; `_experiments/gzokyqx3jiw/slowdown-20261108/` holds 44 objects. After web redeployment, all 21 AAC URLs loaded through `/files/` redirects, browser fetch verified the drums hash, and a WAV byte-range request returned 206. The research directory was absent from `/api/index`. Keep the page source in the application; never relax the `/files/` sandbox to run uploaded HTML.
- Atom → tinni SSH fetch failed with `sign_and_send_pubkey: signing failed ... agent refused operation`. Transfer a Git bundle through a temporary read-only HTTP server on tinni when authenticated atom access already exists. Serve only a directory containing nonsecret release bundles; compare SHA-256 and stop the server afterward.
- `FETCH_HEAD` belongs to each worktree. Fetch the bundle with `git -C ~/prg/drum-transcribe-deploy fetch BUNDLE main` before `git -C ~/prg/drum-transcribe-deploy checkout --detach FETCH_HEAD`; fetching in the main checkout does not update the deployment worktree's `FETCH_HEAD`.
- Atom's Playwright constraint was `playwright~=1.64.0`; its existing Nix browser path worked. Read `$UV_CONSTRAINT` for future runs instead of retaining that pin. Both repository security checks passed using the deployment source on `PYTHONPATH` and the main checkout's Python environment.
- For rapid audio source changes, retain the original source position and playback intent until the latest load finishes. Reading the intermediate player's `currentTime` or `paused` loses both. Verified on the actual excerpt through two immediate changes: original 5 s → slowed ~12.6 s, still playing → original ~5.04 s.

Verified on 2026-11-07: the saved pane in `.claude/deploy-atom/pane-id.txt`
can disappear when its tmux window closes. Check `tmux list-panes -a`
before using it. Restore the login window with `tmux new-window -P -F
'#{pane_id}' -t 0: -n drum-deploy-atom -c /home/agent/prg/drum-transcribe
bash`, save its returned pane ID, and type the SSH command with
`tmux send-keys -t PANE_ID -l 'ssh -tt akaihola@atom'` without sending
Enter. The trailing colon in `-t 0:` selects session 0; `-t 0` targets
window 0 and fails if that window exists. For a new T3 handoff, follow the
[current SSH output rule](http://tinni/.config/coding-agents/environment.md?f#push-workflow):
show the thread host/repository, title and actual HTTP thread link immediately
before the SSH command, and arrange automatic output/exit-status delivery.
Give pane instructions directly; a chat completion message is unnecessary
when the result reporter resumes the thread.

Verified on 2026-11-07 during the web release:

- A browser that fetched the next script version before deployment kept
  the old player after the container became ready. The response advertised
  `Cache-Control: max-age=14400`. Re-fetching that exact URL with
  `fetch(url, {cache: "reload"})` returned the deployed bytes; navigating
  again loaded the new module. Compare the served scripts' SHA-256 with
  the release checkout and inspect the rendered player. Avoid fetching
  the next version tag before the container is ready.
- In the phone player's More menu, close the dialog with its **Close**
  button before interacting with the player. The dialog covers the More
  button. T3 preview accepts `role=button[name="Close"]`; its role-selector
  syntax rejects the additional `[exact=true]` attribute.

Verified on 2026-11-06, atom's Scaleway CLI 2.60.0:

- `container container update` takes `secret-environment-variables.KEY=value` (its help says `secret-environment-variables.{key}`); the `.0.key`/`.0.value` form is rejected before any change. The keyed form set all thirteen secrets on the live web container. Check the names, never the values, with `-o json | jq '.secret_environment_variables | keys'` (an object of name → hash).
- A secret update redeploys the container by itself, picking up the web image already pushed under its tag. A `redeploy` sent right after it is refused with "transient state error … updating"; wait for `ready` instead.
- `container create` wants `memory-limit-bytes` with a unit (`12GB`); a byte count is refused.
- atom's `main` had diverged from tinni's (atom-only commits since 95037a2), so deployments build from a detached worktree, `~/prg/drum-transcribe-deploy` (until 2026-11-06 `…-deploy-93fa03b`), moved to tinni's main with `git -C ~/prg/drum-transcribe-deploy fetch agent@tinni:prg/drum-transcribe main` and `git -C ~/prg/drum-transcribe-deploy checkout --detach FETCH_HEAD` (atom reaches tinni over SSH). The secret files stay in `~/prg/drum-transcribe`.
- A web-only change needs the web image built from that worktree, pushed as `webapp:test`, then `container redeploy`; wait for `ready`. Bump the phone scripts' `?v=` tag (serve.py, mobile.js) with every change to them: Cloudflare keeps old copies.
- `git log` in the pane opens a pager; export `PAGER=cat GIT_PAGER=cat` in pasted scripts.
- `podman login ghcr.io -u akaihola` needs a classic GitHub token with `write:packages`; a wrong token gives "403 Forbidden".
