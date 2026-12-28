# Web app internals (serve.py + ingest.py)

Stdlib-only `ThreadingHTTPServer`; HTML/JS lives in template strings inside
`serve.py`. Server state stays in the `output/` tree — every page render rescans
the filesystem (plus, for live progress, `ingest.RUNNING`: the version
dirs whose job thread is alive in this process). Responses
carry `Cache-Control: no-cache` (re-runs replace files in place;
without it browsers heuristically cache and render stale scores), except the
fonts and the score engraver, which browsers keep for a year under names
that change with their content.
`/files/**` supports byte ranges (Chromium won't seek audio otherwise).

## What protects the site and its visitors

- **Only the files the pages need are given out** (`PUBLIC_FILE`,
  `HOLDERS_FILE`). On the public site everyone gets the recording
  (`source.*`), the two tracks the page plays, the beat grid, and from each
  pipeline its sonification and the files offered for download. A new kind
  of download needs a place in `PUBLIC_FILE` too.
  The pipeline log and the comments on scores are for password holders.
  Without the password a page shows no comments. It asks for the password
  before opening one, and opens none while the saved comments can't be
  loaded, so an unseen comment isn't replaced. After unlocking, the
  comments, their download and the logs appear without a reload. Links,
  original uploads, allowance markers and work files are never given out. On
  the laptop every file is. Folders are never listed.
- **A file can't become a page of the site.** `/files/**` answers carry
  `Content-Security-Policy: sandbox; default-src 'none'`. A visitor's link
  or a rented GPU host can put any file under the output root; a `.html` or
  `.svg` there would otherwise open as a page of this site, its script
  acting with the viewer's unlock cookie (delete versions, start paid GPU
  jobs). The sandbox has one visible cost: Chrome won't play an audio file
  opened directly in its own tab. The app never does that: its players
  embed the audio, and its file links are downloads.
- **Pages load only what they are meant to** (`POLICY`): the site's own
  files, its audio in the bucket, and YouTube's player when asked for.
  Other sites can't show these pages inside theirs. The pages are built of
  scripts written straight into them, so the policy has to allow those: it
  doesn't stop a script that gets into a page through a name or a comment.
  Escaping what visitors write (`checks/hostile-names.py`) does that. The
  "Starting up…" page has a stricter policy of its own
  (`deploy/cloudflare/worker.js`).
- **Nothing comes from other sites unasked.** The fonts (Alegreya and Alegreya
  Sans, SIL Open Font License) and [Verovio](https://www.verovio.org/),
  which draws the scores (version 6.5.0, LGPL), are in
  `src/drum_transcribe/static/`. A new version of either gets a new file
  name. Only a page with a score fetches Verovio (8 MB); if that fails, the
  score says so and the players still work.
- **Always encrypted.** The public site tells browsers to use only HTTPS
  with it for a year after each visit. Once it has said so, the site can't
  go back to plain HTTP.
- **Sizes are bounded.** A request may hold 64 KB, and on the public site a
  recording, uploaded or from a link, 100 MB (`BODY_LIMIT`,
  `ingest.SIZE_LIMIT`). An upload that is too big is refused before it
  counts as one of the day's songs. A link is only opened once the song has
  been accepted, so one that leads to a too big recording counts, like any
  other link that fails. Otherwise a stranger could make the site download
  without end.

`checks/files-sandbox.py` and `checks/visitors.py` test the file rules, and
`checks/page-policy.py` the rest: it opens every page at computer and phone
size and fails on anything the policy refuses or any other site that is asked.

Browser-local drum recordings use IndexedDB and never enter server storage.
Their transport, capture and export code is in explicitly served JavaScript
modules under `src/drum_transcribe/static/`. See the local recording section
below and [implementation results](local-recording-handoff.md#implementation-results).

## Routes

| route | what |
|---|---|
| `GET /` | main page: Your songs (this browser's), the create form, everyone's songs |
| `GET /player-layouts` | three interactive compact-node proposals, with existing recordings and a portrait preview |
| `GET /guide/youtube-android` | phone guide in English and Finnish (a button switches the text and the screenshots; Finnish ones in `static/ytdlnis-guide/fi/`): saving a YouTube song's sound with the YTDLnis app, then giving the file to Drumless (`static/ytdlnis-guide.html`, screenshots in `static/ytdlnis-guide/`) |
| `GET /p/<project>[/<version>]` | project page: version tabs, players, scores, feedback; opens `<version>`'s tab (else the first), and switching tabs rewrites the address (`history.replaceState`) |
| `GET /manifest.webmanifest` | the home-screen manifest (`MANIFEST`): name, the two icons, and a GET `share_target` to `/` with `title`, `text`, `url`; the front page puts the shared link (often inside `text`) in the field and waits for one tap, so a link from another site can't start a song |
| `GET /api/index` | JSON of projects → versions → variants (from `scan_output`); `locked` tells a page that this browser has no password yet, and then no logs or comments are listed |
| `POST /api/create` | `{project?, version?, url, notation?}` → names (below) → slugify, start a background job (in the cloud always a cloud job: save the job record first, 503 if that fails); answers the slugs `{project, version}` so the form can open the new tab |
| `PUT /api/upload?project?&version?&filename&notation=1?` | raw file body (no multipart) → job; a body shorter than its Content-Length is refused (400); in the cloud the original is stored in the bucket before the job is accepted; same answer |
| `POST /api/unlock` | `{password}` → scrypt check → bypass cookie (see Throttling) |
| `GET /api/allowance` | what the form's note says: `{kind}` `open` (no throttle: the laptop) or `owner`, else `{kind: anon\|invite, daily, left, renews}` |
| `POST /api/feedback` | set/delete one feedback entry, returns variant's map (gated) |
| `POST /api/rawbars` | `{project, version, raw}` → flip `keep-raw-bars` flag, re-run here, or for a cloud GPU version start a new generation on a GPU; refused while the version has work or an unsettled rental, and for cloud versions made before job records (gated) |
| `POST /api/delete` | `{project, version}` → remove the version dir, and in the cloud its bucket objects, inputs and job record (`gate.forget`, else the next cold start re-syncs them); refused while it has work or an unsettled rental (gated) |
| `POST /api/retry` | `{project, version}` → a failed cloud job starts over (new generation: three more separation calls, five more rentals) once its rentals are settled (gated) |
| `POST /api/notation` | `{project, version}` → notation for a version made without it: in the cloud sets the record's `notation` (reopening a finished job, starting a new round for a failed one once its rentals are settled; the coordinator rents for it, also while the drumless track is still being made); on the laptop writes the `notation` flag and starts the variants, refused while a job runs. Nothing new if notation was already asked for (gated) |
| `POST /api/seek` | `{bar}` from the MuseScore plugin → bump seq; same bar twice flips `playing`. On the public site it also needs a `password`, and moves only the pages where that password was given |
| `GET /api/seek` | this visitor's current `{seq, bar, playing}`; pages poll it every 1 s |
| `GET /api/progress?project=` | per version: `progress.version_progress` (see Live progress); polled every 2 s while a job runs |
| `GET /static/<asset>` | explicit image and recording-module allowlist, with their content types |
| `GET /files/**` | a file from the output root, if the visitor may have it (404 otherwise), sandboxed (see above); `?download=<name>` (`[a-z0-9-]+.ext`) saves it under that name instead of playing it, also through the cloud's bucket redirect |

**Your songs.** The practice player (phones and computers) keeps each version's place
and settings in `localStorage["practice:<song>/<version>"]` as `{s:
{speed, drums, loop, click, accent, countIn}, t, at}`, written when the version
is shown on opening or selected in the version picker, on every change and
every 2 s while playing. On `pagehide` only the active version is written,
so hidden versions cannot become newer than the version just visited.
Pausing an unopened version does not add it to the library. The front page lists the entries whose version still exists in
`/api/index`, newest `at` first, above the form, with a status chip from
the index (`error`, `drumless`, the progress `eta`), and refreshes every
10 s while any song is being made. A row's ▶ opens `/p/<song>/<version>#play`:
the player restores `s` and `t`, then plays at once if a new
`AudioContext` starts `running` (Chrome allows that for a site on the
home screen), else lights its ▶ for a tap. `PHONE_SONGS=mine` (env)
gives the "Everyone's songs" section the `not-on-phones` class.

The manifest's `start_url` is `/`, resolved on the current site address;
the installed entry has no separate restore code. Browser-local memory is
not an account or server-side song history. Safari-tab/Home Screen storage
sharing and Antti's November 8 iPhone loss remain unverified; see the
[storage limits in operations][practice-storage].

[practice-storage]: operations.md#practice-memory

**Names.** The form's song and version names are optional, and phones
don't show them. A missing song name comes from the link (`ingest.title_of`:
a YouTube video's title from YouTube's oEmbed answer, with bracketed asides
such as "(Official Video)" dropped; else the file name in the link; else its
server's name) or from the uploaded file's name. A missing version name is
the song's next free number, so the same song added again becomes its next
version. `slugify` makes every name ASCII (`Tähti` → `tahti`), at most 60
characters, and "song" if nothing is left.

`scan_output` reports `drumless`, the URL of
`stems/htdemucs/*/no_drums.ogg` (Opus; older results have only
`no_drums.flac`, used instead — `progress.playback_stem`), alongside
`source` and `drums`. A separate "without drums" card beside the drums stem
in the flow diagram plays this track and offers a download named
`<project>-<version>-without-drums.<ext>`.
It uses the same shared volume, score following and play-from-bar controls
as the other audio.
Its progress follows the Demucs step; its file also changes the progress
signature so it appears during a running job without reloading the page.

`scan_output` also derives per-version: `error` (why it failed, "" if it
didn't: a cloud job record's `status`, else the last `ERROR:` line in the
log's tail), `tracked` (beats.json exists), `notation`
(`progress.wants_notation`: the record's `notation`; on the laptop the
`notation` flag file, or any variant's results for versions made before
notation was optional), `progress` (same as `/api/progress`), and
`irregular`/`raw_bars` — whether `regularize()`
would change the raw beat grid (then the meter switch above the score is
enabled) and whether the `keep-raw-bars` flag file is set. Switching the
meter option POSTs `/api/rawbars`, which starts `start_rerun_job`: re-runs
the pipeline for each variant that has `onsets.json`; cached stages make
this take seconds, but note it renumbers bars, which orphans feedback keys.

## Older browsers: recording-panel audio

The recording panel tries the published audio first. A Web Audio decoder
rejection (`EncodingError` or `NotSupportedError`) retries the same URL with
`?playback=wav`. This applies to initialization, source reload, backing
selection and remembered-mix export. Uploaded local recordings still decode
locally. Source fingerprints always come from the original bytes, preserving
saved recordings when the browser needs a compatible copy.

[The compatibility helper] converts only published source, Demucs stem and
sonification paths to PCM WAV. Cloud stand-ins are read through the bucket
SDK; originals and bucket objects remain unchanged. The route retains the
file sandbox headers. It serves whole files for `decodeAudioData`, not a
streaming media player. The phone/practice player's native audio elements
are outside this fallback's scope.

Conversions use a forced input format and file/pipe protocols only, one
conversion at a time, a 90-second timeout and a 256 MiB input/output ceiling.
The web process keeps up to 512 MiB of temporary copies, invalidated by source
size or modification time; a container restart discards them. Failed
preparation returns 503 and the panel offers a retry.

[The compatibility check] exercises real playback with Ogg decoding disabled,
native playback, source identity, cloud stand-ins, cache invalidation and
rejection of unrelated files, symlinks and disguised playlists. This
simulation does not establish compatibility with every historical Safari.

[The compatibility helper]: ../src/drum_transcribe/playback.py
[The compatibility check]: ../checks/compatible-playback.py

## Throttling (gate.py)

Creation (`/api/create`, `/api/upload`) is throttled, and editing existing
results (`/api/feedback`, `/api/rawbars`, `/api/delete`) need the unlock cookie outright,
only where the `CREATE_PASSWORDS` env var is set — in practice the cloud
container; the laptop server stays unlimited. Design notes (all forced by
the serverless platform: scale-to-zero kills memory, instances don't share
it):

- **Allowances, no per-IP state** (`gate.creator`): anonymous visitors
  together get `THROTTLE_MAX` (3) new versions per `THROTTLE_HOURS` (24).
  A password entry with an allowance (`salt:hex:N`) gets its own N per
  window; one without (`salt:hex`, the owner's) has no limit. Creations
  are counted from `created` marker files in the version dirs, holding
  `<unix time> <who>`: `anon`, or the first 12 hex digits of the SHA-256
  of the entry's salt (the salt itself stays out of the bucket). Markers written before personal allowances say
  `auth` and count for nobody. The timestamp is in the file *content* —
  mtimes lie after every bucket re-sync. The marker is written with the
  version dir, before any slow work and one request at a time
  (`AppHandler._claim`), so requests at the same moment can't share the last
  place; a creation that fails, or an upload that stalls for five minutes,
  removes the dir and gives its place back. Markers are best-effort uploaded
  to the bucket once the version is accepted, so cold starts still see them,
  and so are
  `source-url.txt`, `feedback.json` and the `keep-raw-bars` flag (removing
  the flag deletes its copy). `gate.keep` mirrors them through one queue,
  so the newest save lands last.
- **Used up**: 429 `{throttled, renews, error}`. `renews` is the Unix time
  the oldest counted marker leaves the window, so one more creation fits;
  the browser shows it in the visitor's own time. `throttled` is true for
  anonymous visitors, false for a password holder. Either way the form
  then asks `/api/allowance` again and its note says when the next song
  fits; for anonymous visitors it also shows a password field.
- **The note**: the front page asks `/api/allowance` on load and says how
  many shared songs are left today, or how many of the visitor's own.
- **Invite links**: `/#invite=<password>` (`hash-password` prints it). The
  front page takes the password from after the `#`, which browsers never
  send to the server, removes it from the address (`history.replaceState`)
  and posts it to `/api/unlock` once; also when the link only changes the
  `#` part of an open page (`hashchange`). The note says whether it
  worked.
- **Unlock**: `/api/unlock` checks scrypt entries (comma-separated in
  `CREATE_PASSWORDS`, one per person — `drum-transcribe hash-password
  [--daily N]` makes them) and answers with a `create_token` cookie
  (HttpOnly/Secure/SameSite=Lax, 1 year).
- **Edits need the cookie, not the budget** (`_may_edit`): feedback text
  lands in someone else's results and a meter switch costs a re-run, so
  anonymous visitors get 403 — the anonymous creation budget buys creation
  only. The page answers a 403 by prompting for the password and retrying
  (`postGated`), so a password holder can unlock from the score too, not
  just from the create form. Personal allowances limit creation only.
- **Token**: stateless — `HMAC(TOKEN_SECRET, salt of the matched entry)`.
  Deleting a person's entry revokes their tokens; rotating `TOKEN_SECRET`
  revokes all. Adding or changing an entry's `:N` keeps its cookies
  working, because the salt stays the same. Brute force is answered with passphrase entropy (~72 bits)
  plus a 1 s delay on failure, not with lockout counters (which would be a
  DoS button and need durable state anyway).

## Fetching a new version (ingest.py)

Daemon thread per new version: fetch (by the link's host name:
yt-dlp for YouTube, gdown for Drive share links, urllib otherwise) → `source.<ext>` → `python -m drum_transcribe.cli run --stems-only`
(the drums and drumless tracks) → if the version's `notation` flag file
is there (the form's "Also make the drum notation"), `run` per variant
(adtof first for fast feedback), everything appended to
`<version>/pipeline.log`. Failures land in the log as `ERROR: …`, and the
version page shows the reason (`scan_output`'s `error`) with what the
visitor can do: add the piece again as a new version, say as an upload. A link-created
version also keeps its link in `source-url.txt` (uploaded to the bucket in
the cloud, like `created`); `scan_output` reports a YouTube video id from it
as `youtube`.

A link's download is never saved under a name the link or Drive gives it
(`x.html` would be served back as a page): gdown and urllib save it as
`fetched.bin`. yt-dlp names it after YouTube's format (`.webm`, `.m4a`), so it
gets only links whose host is YouTube's — "youtube.com" anywhere else in a link
once sent attacker pages to yt-dlp's generic fallback, which saved a page's
`<audio src="x.svg">` as `fetched.svg`. Then ffmpeg takes out the first audio
track, of uploads too: MP3, AAC, Opus, Vorbis and FLAC are copied as they are
into `source.mp3`, `.m4a`, `.ogg` or `.flac` (re-encoding the lossy ones as
FLAC made them 5–10× bigger, and the page loads the whole original before it
plays). Copied out of a video, the same encoded sound can start or end about a
hundredth of a second differently. Plain `.wav` and `.aiff` recordings (PCM)
become `source.wav` and ALAC `source.flac`, with every channel and sample as it
was (ffmpeg writes FLAC with at most 24 bits, so a 32-bit ALAC file would lose
its last eight). Anything else becomes a stereo `source.flac`. A file without
sound is refused. ffmpeg writes `part.<ext>`, which gets the name
`source.<ext>` when it is whole, because the page plays `source.*` as soon as
it is there. A retry makes the same file byte for byte (`+bitexact`): a take
recorded over it checks that. The download or upload is deleted from the
version's directory whether this worked or not.

**Only the sound is published** (`_as_source`): tags, chapters and pictures
don't reach `source.<ext>`, and ffmpeg logs only errors, since its usual
report prints a phone video's place and time into `pipeline.log`. ffmpeg and
ffprobe may open only the file they are given (`FILE_ONLY`), not addresses
that a playlist passed off as a recording names. Two things this doesn't
cover: recordings made before 2026-12-27 are as they were, and in the cloud
the uploaded original stays, unpublished, in the results bucket as
`sources/<job>/upload.<ext>` until its version is deleted (a restarted
container makes `source.<ext>` from it).

**YouTube only on the laptop.** YouTube answered the cloud site's own
yt-dlp with "Sign in to confirm you're not a bot" (2026-10-14). Until
2026-12-21 the cloud site fetched YouTube's sound and searched YouTube
through Dallapé, Antti's YouTube audio app; YouTube then refused Dallapé's
cloud container too, and Antti retired that route rather than keep
working around YouTube. Now `check_url` refuses a YouTube link wherever
yt-dlp is not installed (the cloud image), as it does Drive links without
gdown, with advice to save the sound on the phone and upload it: the
form's link to `/guide/youtube-android` shows how. The laptop fetches
with yt-dlp as before. The field has no search: words that are not a
link are refused as "only http:// and https:// links can be fetched".

**Complete downloads only** (`_save`, for plain links): a body
shorter than its Content-Length is refused — http.client ends such a body
quietly — and so is a chunked body whose framing breaks off
(`IncompleteRead`).

`ingest.check_url` decides which links the fetchers may open at all —
everything fetched is served back from `/files/…`, so a link is a read
primitive:

- **Scheme**, everywhere: `http`/`https` only. urllib, yt-dlp and gdown all
  open `file://` (and `ftp://`) happily, and `file:///proc/self/environ`
  would hand a visitor every secret env var at once.
- **Address**, only where the throttle is on (the cloud container): the host
  name is resolved and every address it answers with must be globally
  routable — no `localhost`, `10.x`, `169.254.169.254`, or neighbour in the
  datacentre network. The download then connects to an address checked in the
  same way at that moment (`_PublicHTTP`), so what the name answers later
  makes no difference. The laptop skips this half; fetching from the home LAN
  or the tailnet is normal there.
- **Characters**: a link with a line break or other unprintable character is
  refused, as it could pass for a line of `pipeline.log`.
- **Redirects**: the urlopen opener re-checks every hop (`_CheckedRedirect`),
  because a public link may bounce inwards. urllib's own redirect handler
  refuses `file://` hops before ours even runs.
- **Drive without gdown** (the cloud image): refused with "Google Drive
  links work only on the laptop site: download the file from Drive and
  upload it here", before anything is created.

`POST /api/create` calls it before creating anything, so a bad link is a 400
with no project directory and no throttle marker spent. yt-dlp and gdown
follow hops on their own; they only get links to YouTube's and Drive's own
servers.

The new-version form's "Also make the drum notation" checkbox is off by
default, on the laptop and in the cloud. In the cloud web app
(`jobs.enabled()`: the job-record key and the Vast key are set) every new
version is a cloud job, never a thread (until 2026-11-04 an unticked "process on
a rented cloud GPU" box started a local job there that couldn't run):

- The request saves a record in the `drum-transcribe-jobs` bucket
  (`jobs.py`, conditional writes, with `notation` as ticked) and wakes
  the coordinator; an upload's original goes to
  `sources/<job>/upload.<ext>` first.
- The coordinator (`coordinator.py`, one thread, at startup and once a
  minute) fetches the recording (`ingest.prepare`: the same fetchers,
  each within 15 min) and publishes it as `sources/<job>/source.<ext>`.
  The drums and drumless tracks come from where `SEPARATOR` says
  ([gpu-workers.md](gpu-workers.md) §6): a separation service, called
  once the recording is published, or a rented Vast instance, rented
  beside the fetch, whose worker uploads them first. They are copied into
  `output/` as soon as both are in the bucket. With notation, a Vast
  instance makes the variants (after a service's tracks), and each is
  copied once its `done` marker names the record's generation. A failed
  separation call is retried up to three times, a failed rental up to
  five per generation; then the page says why and offers "Try again".
- Its stage lines go to the local `pipeline.log`, which the coordinator
  also saves as `<song>/<version>.log` in the job bucket and restores
  after a cold start. The worker's own log arrives as
  `workers/<claim>.log` beside the results.

Only the cloud web app rents. To process a song on a cloud GPU, submit
it through the cloud form and pull the results with `rclone sync`
([gpu-workers.md](gpu-workers.md) §3).

A version without notation shows no notation pieces at all: no
sonification rows (desktop), no pipeline choices or arrows in the track
picker (`track-layout.js` hides a choice whose piece is absent), no
notation Files groups (phones), and no meter switch. Its score
area holds a **Make the drum notation** checkbox instead; ticking it
POSTs `/api/notation` and reloads the page, which then shows the
notation's progress bars.

## Front-end notes

- Visual tokens and component rules: [style-guide.md](style-guide.md);
  the living specimen is served at `/style`. Teal = "sound happens here"
  (now-playing bar, active tab, primary button); brass = in progress /
  saved feedback; red = suspect hits and errors.

- Scores rendered client-side by Verovio (CDN, WASM). Race trap: resolve a
  ready-promise from `verovio.module.calledRun` OR `onRuntimeInitialized`.
- `svgAdditionalAttribute: ["measure@n"]` tags each SVG measure with its
  bar number → used by both playback-follow and feedback addressing.
- Playback follow: `timeupdate` (capture phase) on any `<audio>` inside a
  `section[data-song]`; bar times computed from `beats.json` (bar counter
  increments on `positions[i]==1`). Highlight only — auto-scroll was removed
  on user request.
- Score interaction: playback is the default. Touch/left-click anywhere in
  a bar, including notes/rests, seeks the version's audio to that bar and
  plays. The `Comment on symbols` button toggles `commentMode`, reflected
  by `aria-pressed` and the body's `comment-mode` class. It applies across
  every version/variant for this page visit and survives live score refresh;
  reloading resets to playback. In comment mode, touch/left-click opens
  feedback for the symbol or, on empty staff space, the whole bar, without
  seeking or starting audio. Right-click reverses the action without
  changing the mode. A `contextmenu` handler suppresses the native menu
  inside scores and checks the pointer type, falling back to the last
  `pointerdown` for older browsers, so touch long-press never invokes the
  mouse override. `scoreGesture` handles both routes and keeps feedback
  menu controls out of score actions. Measures use the clicked element's
  ancestor first, then `getBoundingClientRect` hit-testing for empty SVG
  space (hidden tabs have no layout, so rects can't be precomputed).
  Playback on the score title does nothing, since it has no bar. Player choice
  (in `seekToBar`): currently playing > last played (`play` events, capture)
  > first in section. `preload="none"` means seek must wait for
  `loadedmetadata`.
- MuseScore play-from-bar: the page polls `GET /api/seek` every 1 s and on a
  new `seq` applies the server's state: `playing` false → pause all audio,
  true → `seekToBar` on the active version tab. The **server** owns the
  play/pause toggle (POSTing the same bar twice flips `playing`); pages must
  never decide from their own audio state — when two pages are open with
  different states, local decisions make them hand playback back and forth
  on every pause press (bug found 2026-09-20). Browsers block script
  playback until the user has clicked play once per page load. Stale pages
  keep the old JS until reloaded.
  See [musescore-plugin.md](musescore-plugin.md).
- Tabs are generic: any `.tabbar button[data-target]` toggles the
  `.tabpanel#id` children of its closest `.tabs`; the tabbar itself may be
  nested deeper (the score selector lives inside `.scorehead`). The version
  tabbar ends with a "+ add a version" tab whose panel adopts the
  server-rendered `#addform` node. Meter-switch buttons (`.mopt`) share the
  tabbar styling but have no `data-target`, so the tab handler skips them.
- `static/track-layout.css` uses a four-row compact tree below 44rem of available
  container width and a four-column sideways diagram above it. This applies to
  the desktop selector, including resizing without reloading.
  `track-layout.js` draws the same six derivation arrows from the nodes' current
  positions, with a unique SVG marker per version and an accessible description.
  The original splits into without drums and drums stem; the drums stem feeds
  ADTOF and MDX23C; both feed Fused.
  On desktop the script adds a `.track-picker` and keeps the existing `.flow`
  as a hidden media store on recording-capable pages. Desktop nodes have
  separate info buttons that open help without selecting or playing a track.
  The Backing heading shows the selected track's info button and download icons
  in the same row. Info includes the sonification explanation and hit counts;
  downloads keep their file icons, tooltips and drag-to-folder behavior.
  Playback uses the shared recording transport. All media remain in the DOM, so the
  shared transport, score seeking and live piece replacement continue to work.
  A mutation observer reflects backing download progress and pipeline status;
  a resize observer redraws arrows. Clicking a track selects the backing without
  starting playback. A separate triangle within its right edge selects and plays
  it, or pauses it if already playing. Native players follow the same selection
  rule where recording is unavailable.
  An unavailable track opens its progress details without starting any job.
  Download tiles are at least 44px, retain their tooltips and drag-out
  `DownloadURL`, and use the existing MuseScore, MusicXML, MIDI and JSON icons.
  Players stretch to the details width;
  Chromium's per-player volume controls are hidden in favour of one shared
  `.vol` slider (remembered in `localStorage`). Players are `preload="none"`
  until their version tab is shown (`showPanel` flips them to `metadata`),
  so durations appear without fetching ~0.4 MB per file for hidden tabs. Every title has
  an `i` popover (`INFO`/`infoBtn`) explaining the artifact. Anything not
  ready has a progress bar (`progBar`) where its player will be; pipeline
  logs are in the `#gear-btn` popover.
- `[hidden]` is forced to `display: none !important`: any rule giving an
  element a `display` (e.g. `form.create label { display: block }`) beats
  the bare attribute, which kept the create form's password field on show
  for everyone until 2026-09-28.
- A song from a YouTube link plays its downloaded sound, like any other.
  YouTube's own player appears only in the recorder, on request (see
  Browser-local drum recording).
- Live refresh: the panel is built from `versionPieces(v)`, each piece's
  root carrying `data-piece`. `pollProgress` fetches `/api/progress`
  every 2 s while a job runs and the page is visible; `showProgress`
  updates the bars in place (width, caption, `data-tip` tooltip, aria).
  When a version's `sig` (job state + result-file mtimes) changes,
  `refreshVersion` re-fetches `/api/index` and swaps in only the pieces
  whose HTML changed — never one with a playing `<audio>` — after
  running their bars to 100 %. A new score keeps the selected score tab.

## Phones (max-width 40rem)

Pages carry a viewport meta (without it phones laid them out 980 px wide
and shrank everything). `renderScores` engraves for the score's real width
at `SCORE_SCALE` (default 45, `localStorage.scoreScale`), as one tall page
(`pageHeight` 60000, narrow margins: no page numbers or gaps in the
scroll), with the "Percussion"/"Perc" staff labels stripped from the XML.

The phone layout is `static/mobile.css` + `mobile.js` + `practice.js`,
loaded by a head script only on narrow screens (`html.mobile`). Their
URLs carry `?v=`; bump it with any change to them, since the cloud CDN
keeps an old copy for hours (as for the recording script below). It
decorates the desktop DOM rather than replacing it: the page's own players
stay in the hidden, inert `.flow`, and `build`/`refreshVersion` put each
version's index entry on its section (`section.version`). Live refresh
replaces `[data-piece]` elements, so the decoration is idempotent and
re-runs on the `rendered` event that `build` and `refreshVersion`
dispatch. (Until 2026-11-04 phones had "drum pads", one per processing
stage; task 27 replaced them with the player, following
[the phone ease-of-use study](phone-ease-of-use-study.md).)

- **Header:** ← to the front page, the song's name, and ⋯, a bottom sheet
  with the downloads (`?download=`, see Routes), Make/Show notation,
  Record yourself, All files (the Files view), the pipeline log and the
  help. The version `<select>` shows only for more than one version.
  Delete this version is in the Files view, and a failed version also has
  it beside its error message.
- **Tabs** (`html[data-mtab]`): Practice always; Score when the version
  has notation; Files and Record only while open, reached through ⋯. With
  one tab there is no tab bar (`html.one-tab`). The mini player (Score and
  Files) shows the practice player's track.
- **The practice player** (`practice.js`, one `Practice` per version,
  before the recording panel): two `<audio crossorigin=anonymous>`
  elements, the drumless track (the original until it exists; a new file
  keeps the position and keeps playing) and the drums. Each goes through
  `createMediaElementSource` → a `GainNode` → the destination, because
  iPhones ignore `HTMLMediaElement.volume`. Where available, the player sets
  `navigator.audioSession.type = "playback"` to request a media playback
  session. Antti's iPhone 15 test on 2026-11-08 still found silent-switch
  muting and lock/unlock failure; setting this property is not evidence of
  either working. The cloud's audio comes from the bucket (a redirect), so its CORS rule is
  what lets Web Audio hear it; without it the player is silent. Speed is
  both elements' `playbackRate` with `preservesPitch`. The beat grid is
  `recording-grid.js`'s `BeatGrid` over `beats.json`.
- **Timing:** a 25 ms timer anchors the audio clock to the music
  (`anchor` = audio time of 0:00, re-read from the drumless element's
  `currentTime` when it strays by over 30 ms) and schedules the clicks
  0.2 s ahead on the audio clock: every beat with Click, the bar before
  the start with Count-in. Clicks are uniform by default; Accent raises
  beat one's pitch for both Click and Count-in. The choice is remembered
  per version, with missing `accent` in older settings treated as false.
  The two-tone ready chime is independent of Accent.
  A count-in runs from the downbeat of the bar
  before the start's bar: the music seeks 0.3 s earlier still (so its
  clock runs before the first click is due) and both gains stay at 0
  until the start; before 0:00 the music is paused, the audio clock
  alone counts, and the music starts when it reaches 0:00. A loop is
  `[from, to)` bars; reaching `to`, or the song's end inside the loop,
  restarts at `from` (with the count-in, if on). Without a loop the end
  pauses and moves back to 0:00. Bar and beat reach the page as numbers
  only: `beats.json` may come from a rented host. The drums
  element is put back on the drumless element's time if they drift over
  100 ms (not within 1.5 s of a seek; WebKit reports stale times while
  starting).
- **The rest:** a screen wake-lock request while playing (requested again
  when the page is shown again), Media Session play/pause, and Space/←/→
  (captured before the recording panel's own keys, except on the Record tab). A tap on a
  score bar calls `seekToBar`, which the phone layout replaces with the
  player's `playBar`. Android lock-screen controls passed Antti's 2026-11-06
  test; staying awake past auto-lock and a physical pedal remain unverified.
  Without a beat grid the loop, click and count-in are off and ±bar means ±5 s.
- **The wait:** while `drumless` is missing and there is no error, a card
  over the player shows the step (`progress.tasks.src` or `.drums`: its
  percentage and `eta`) out of Song fetched → Taking out the drums →
  Ready to play. When `drumless` arrives during the visit, the title gets
  "Ready · " and, if the audio is already running, two chime notes play.

The Record view is the recording panel itself, with a compact transport
(Undo moves into its ⋯ menu, the view switch is hidden; pinch zoom
replaces it, see below). Opening it pauses the practice player.

## Live progress (progress.py)

Every stage line in `pipeline.log` is `== what == <UTC time>`
(`ingest.marker`; `stage` in vast-worker.sh). Only the tasks a version
makes are listed: without notation just `src` and `drums` (with
`drumless`). For a cloud version the record replaces the job thread: its state gives running/failed/none,
its `done` list which variants are ready, its `status` the cloud GPU
bar's text while waiting (checking a previous rental, the daily limit,
no affordable offer), and the current worker's log is read after the
web app's own. `version_progress` takes
the current job's part of the log (after the last `all pipelines
finished`/`ERROR:`), maps each marker to a task (`src`, `gpu`, `drums`,
`adtof`, `mdx23c`, `fused`) and step via `STEPS`: the web app's own
lines (a separation service's call included) to `src`, `gpu` or
`drums`, the `run --stems-only` run (`running pipeline: stems`) to
`drums`, each variant's run to that variant. It estimates:

- **Expected step time** = fixed + per-song-second, CPU or GPU column,
  measured 2026-09-22 on atom (60 s clip: Demucs 0.34×, MDX23C 6.5×
  song length, the rest seconds) and for the GPU from one timestamped
  run on an RTX 3090 (2026-09-25, 4.6 min song; see gpu-workers.md §4).
  On the GPU "writing outputs" includes the per-variant bucket upload,
  the slowest step there. The
  image-pull step is `45 s + 6 × 8 GB / host download speed`, the speed
  coming from the offer line the coordinator logs when renting
  (`host downloads at N Mbit/s`; Vast reports no pull progress at all:
  its `status_msg` stays empty and `disk_usage` is -1 while loading).
  The recording's own bar keeps its clock while the rental runs beside
  it.
- **Real progress** overrides the guess where a step prints it: yt-dlp's
  `45.3% of`, tqdm's `45%|` (Demucs on CPU; the GPU worker disables tqdm).
- Past its expected time a step creeps (asymptotically, never to 100 %)
  and says "taking longer than usual"; times left are then unknown.
- Task states: `queued` (hatched, still bar), `running`, `arriving`
  (done on the GPU, files not copied yet, at most a minute or two),
  `failed`, `stopped` (log unfinished but no job thread: the laptop
  server restarted; cloud GPU jobs carry on instead). A task with its
  file present gets no bar, also during a meter re-run (old results stay
  playable; the meter shows "recomputing…").

## Feedback

Stored per variant in `feedback.json`:
`{"<bar>:<symbol-index>": {"labels": [...], "text": "..."}, "bar:<bar>": {...}, "title": {...}}`
where symbol-index counts `g.note, g.rest` in document order within the
measure — stable across reloads for identical score files, NOT stable if a
pipeline re-run changes the notation. Empty labels+text deletes the entry.
Existing symbol and title keys remain compatible. Whole-bar comments use
`bar:<bar>` and attach to `g.measure`; they tint its barlines and bar number
orange without recoloring its notes. Saved symbol comments tint the symbol
orange. Both get an SVG `<title>` tooltip. Hovering symbols in comment mode
also turns them orange. The commenting action on `g.pgHead` opens
whole-transcription feedback. The menu stays within the viewport, including
on narrow touchscreens. Stored text is attacker-controlled input:
put it in the DOM via `textContent`/`.value` only — it was once interpolated
into the edit menu's `innerHTML`, where `</textarea><img onerror=…>` ran as
script for whoever clicked the note.

Desktop pages center the project title between the back link and toolbar, and
put Versions beside its buttons. In the sideways diagram the hint sits beneath
Original, alongside the lower nodes' status text. Recording/playback and mic
faders share slider and dB columns; the mic fader uses recording red. The Undo
icon is a bent left arrow; Delete this version uses red text and border.

## Browser-local drum recording

Routine saved/restored notifications are omitted; storage failures remain visible.

On the laptop use `http://localhost:8765`. Plain HTTP at `http://atom:8765`
allows backing playback but disables browser microphone/recording support.

For a YouTube original, the Backing lane has the button "Show YouTube's
player". Until it is pressed the page plays the downloaded sound and asks
YouTube for nothing. After it, YouTube's timeline and controls take the
waveform's place, from the same point in the song, while
listening to the backing alone. With an audible saved local track, local Solo,
or Record armed, the lane shows the waveform and uses decoded audio instead. Muting
the local track or setting its gain to silence brings the video back. Playback
position is transferred when switching. While a newly selected backing loads,
the previous video or waveform is hidden and its replacement shows loading
status. Failed or cancelled loads restore the current backing display. Video time drives the shared counter
while YouTube plays, so buffering does not advance the recording timeline.
An embed error falls back to downloaded audio with a status message. The
`backing-video` element wraps YouTube's IFrame API behind the parts of
`<audio>` that the recorder uses, and is owned by `Recording`.

`local-recording.js` adds one `Recording` per version once its source is ready,
including when live progress supplies that source. On secure pages with
AudioWorklet support, `practice-audio` replaces the native players with a
"Use as backing" button; it keeps the media-element interface
(`paused`, `currentTime`, `play()`, `volume`, events) that score highlighting,
click-a-bar and MuseScore polling use. The one transport lives in the arrange
view below the track grid: a toolbar (transport, bar.beat counter, Undo,
whole-song/follow-16-bars view, status line, ⋯ menu with export, import,
latency and Clear), a bar ruler, a Backing lane and a Your drums lane, all
canvases whose static layer is cached per view and redrawn with the playhead
every 50 ms tick. The counter uses tabular digits in fixed-width slots, so
ticking never shifts the toolbar. A mouse seeks on press and drag. Touch
seeks on a tap or a sideways drag (the lanes are `touch-action: pan-y`, so
vertical swipes scroll the page), and two fingers pinch the time axis:
`view` holds the zoomed `[t0, t1]` (null = the Whole song/Follow setting),
anchored under the fingers' midpoint. `shownRange` pages the view to the
playhead while playing or after a seek, never while the fingers pan. Takes are runs of
segments sharing a `take` id (older data: the chunk id without its frame
suffix). Saved takes are drawn from IndexedDB (`preview`) before the first
user gesture creates the AudioContext. Space, R, M, S, Home and Ctrl/Cmd+Z act
on the visible version unless focus is in a text field, select or dialog.
Insecure pages keep the original players.

Choosing a backing immediately highlights its button and updates the Backing
menu. The button's ring fills from 0 to 100% with the same download percentage
as the waveform lane and status line. It spins while the download size is
unknown or the audio is being prepared. The current audio keeps playing
until the new backing is ready. Another choice cancels the pending download;
Pause also cancels it and stops playback immediately. A failed load restores
the previous choice and offers a retry by choosing the same node again.
Only the requested choice is displayed early: the playback clock and remembered
export mix keep using the backing actually heard. Original's initial decoded
audio is reused, and choosing the already loaded backing does not download it
again or split an ongoing take. Decoded backings are not accumulated in memory.
The recording entry script has a version query in `PROJECT_HTML`; bump it when
changing that script. The cloud CDN caches its unversioned URL for four hours
despite the server's revalidation header, so a deployment alone can leave the
old player in use.

Version changes stop/disarm recording and release the decoded backing. Refreshes
rebind changed controls without replacing the track or active audio graph.
Changed progress signatures invalidate the decoded backing for the next Play,
while preserving the currently heard buffer. Undo-only chunks stay in memory
during this visit and are not retained in IndexedDB.

One 48 kHz AudioContext schedules the selected backing and nearby local chunks.
It bounds derived tails to the source length and supplies silence for short
backings. Local chunks are scheduled two seconds ahead, rather than creating
sources for a whole song at once. A WaveShaper clips the sum to [-1,1] before
the listening-only master gain. Solo silences backing during Play back; Mute
and Record still play backing. Record never plays the local track or microphone.

`recording-grid.js` turns beats.json into bars and beats, extended four bars
before the first beat at the opening tempo. Play with Record armed sets `from`
two bars before the record point (`leadStart`); `anchor` puts that song time
0.05 s ahead, capture starts exactly at the record point, and `current()` runs
from `from`, negative during a count-in. Oscillator clicks, accented on
downbeats, are scheduled for beats before 0:00 on the listening path only; a
lead-in reaching before 0:00 starts on the nearest downbeat. Pausing during
the lead-in cancels the passage and keeps the record point. Without beats.json
there is no lead-in. Seeking, song end, errors, interruptions and version
changes disarm Record to Play back; only M mutes.

`recording-worklet.js` batches 4096 captured samples with absolute audio frame
positions. An 8192-frame pre-roll buffer covers slightly late start commands.
It emits zero output, performs no storage/waveform/encoding work, and marks
missing or non-finite input invalid. Each `CapturePassage` freezes its offset and
song-clock anchor, and every chunk keeps that offset as `captureOffset`. Stop
fixes the requested song interval before draining its bounded capture tail.
Placement clips corrected samples to that interval. Incomplete capture
preserves the prior audio. The offset is one browser-wide setting
(`localStorage.latency`, ms). Changing it runs `LocalTrack.realign`, which
shifts every chunk by the difference, live during playback; moving back is
lossless, so chunks may reach past the song ends. Restore and `ready()`
re-apply the setting, so stored chunks may lag it. Imported audio has no
`captureOffset` and never moves. No quantization is applied.

`recording-core.js` stores a sparse interval map referencing immutable chunks.
Replacing a passage splits surrounding references without copying the song.
Silence replaces old audio too. Undo retains the last map during this visit.
Import creates chunks at time zero with no capture correction and preserves
remembered audition settings. It validates all samples and duration before
replacing the track. Imports currently accept mono or stereo audio.

`recording-store.js` stores chunks and min/max peaks separately from a track's
interval map, source fingerprint and audition settings. One IndexedDB transaction
publishes each edit and removes unused chunks. Web Locks holds a single writer
per project/version until writes settle or the page closes. A second tab listens
and downloads, but cannot edit. SHA-256 of the fetched source bytes detects
changed sources, independent of bucket-sync timestamps. `sourceIdentity` in the
server index is a size/mtime refresh signal; it is not the saved fingerprint.
A changed source preserves the old track and length, blocks overwriting, and
allows Play back with Solo for recovery before Clear.

Clear invalidates queued operations and writes, aborts pending capture/export,
releases microphone buffers and download URLs, deletes this key's storage after
in-flight transactions, and resets samples, waveform, Undo and audition. It
needs no backing fetch and does not recreate empty metadata on page exit.
Storage failures leave audio in memory with a persistent status message; a read
failure blocks persistence until Clear, preserving any unread saved data.

`recording-export.js` requests 32768-frame batches, uses `recording-wav.js` to
mix/clip/encode 16-bit PCM in a worker, and returns a full-song WAV Blob. It uses
the last qualifying heard backing/gains/solo state with the latest track. Muted
listening, Record and paused control changes do not update that state. Export
has no master-volume input. The encoding still retains the resulting PCM file
in memory, and decoding/import can temporarily hold both input and chunk data.
Ten-minute desktop measurements are in the handoff; recording on a real phone is untested.

Standalone checks are under `checks/`. Run `node checks/recording-core.mjs`,
`node checks/recording-grid.mjs` and `node checks/recording-worklet.mjs` for
sample placement, bar/lead-in arithmetic and processor boundaries.
The browser snippets run against the test fixture on port 8766 after initializing
its audio with a real click. `recording-firefox.py` drives them in a fresh headless
Firefox profile with a fake device microphone. On this laptop:

```bash
uv run --no-project --with selenium python checks/recording-firefox.py
```

PinchTab's regular click does not supply user activation in this setup; mouse
down/up does. Bring its dedicated tab to the foreground before testing
MuseScore polling, which intentionally stops on hidden, paused pages. The snippets include three-minute offline timing, exact middle
replacement, WAV round trips, gain/clipping comparison, storage failures,
interruption safety, no recording write requests, and source-change protection.
They establish software behavior, not physical-device latency.


## Early drumless playback

The first part of a new song can be practised while the separator makes
the rest. This is available with the Scaleway and Modal services on browsers
that support AAC in Media Source Extensions. The original plays at positions
that have not been made or are not held in memory; the drumless track
returns once both separated tracks are buffered and in step. A normal
full-track player remains the fallback on other browsers.

[The service encoder] runs Demucs with no random shifts and finalizes the
overlap before publishing it. It clips at 0.99, writes full WAVs for the
normal Opus downloads and runs one 128 kbit/s AAC encoder per track. Each
piece continues the same fragmented MP4 file. Concatenating the pieces must
produce one decodable recording, without reinitializing the decoder at joins.
The beat grid is uploaded before the first piece. The separation request
is authenticated before reading its bounded 512 KiB body.

The coordinator grants a fresh twelve-hex-digit ID per separation attempt.
Only that attempt's fixed audio names are collected. The progress manifest
is collected after the local audio placeholders exist; the client retries a
briefly missing pair without appending one track twice. [Progress validation]
rejects path-like IDs, unexpected MIME types, stale attempts, invalid
numbers and more than 512 published pieces. The browser receives a generated
same-origin base path rather than addresses supplied by the manifest.

The stream's bucket files are named as follows (ID and index are generated):

```text
SONG/VERSION/stream.json
SONG/VERSION/stream/ATTEMPT_ID/drums.0000.m4a
SONG/VERSION/stream/ATTEMPT_ID/no_drums.0000.m4a
```

The manifest reports the ID, count, made time, total duration, fixed AAC
MIME type and completion flag. The files retain the existing sandbox and
nosniff headers. The temporary listening experiment continues to use its
trusted application route and its separate `_experiments/` data; this
feature does not add a way to execute uploaded HTML.

[The early player] keeps at most about two minutes ahead and removes old
buffered media behind the playhead. The original is its clock; AAC music
and drums follow it, with Web Audio gains choosing the available pair or
the original. It keeps pitch while slowing down. A final-file arrival
chimes as before. Active early playback continues until a safe pause;
stopped or failed early players move directly to the finished tracks.
Desktop pages show the practice player first, including while the original
is being fetched, before any chunks exist, and after a finished-song reload.
The same player switches from original audio to partial and finished tracks.
The recording tools remain below it. Your songs and final download URLs
keep their existing formats.

[The browser regression check] generates real AAC pieces and records the
actual player output at phone and desktop sizes. It starts with the original
alone, publishes the first chunks during playback without reloading, then
checks a finished-song reload and remembered settings. It checks 440 Hz at 85%,
continuous joins, drums-only playback, a jump into unavailable audio,
return to the separated tracks and final-file handover. [The service check]
runs real Demucs against local HTTP upload URLs in the service image; it
checks publication order, early availability, concatenated AAC decoding
and final Opus files. These checks submit no cloud songs.

[The service encoder]: ../deploy/progressive.py?f
[Progress validation]: ../src/drum_transcribe/streaming.py?f
[The early player]: ../src/drum_transcribe/static/progressive.js?f
[The browser regression check]: ../checks/progressive-playback.py?f
[The service check]: ../checks/progressive-service.py?f

### When playback has passed the ready part

The original may already be ahead when the first chunks arrive. In that
case the player continues the original, names that mode, and disables the
Drums slider until separated audio is actually available at its position.
**Play ready part** explicitly seeks to the first interval buffered in both
tracks. It clears a loop outside that available interval. Unsupported or
failed early playback is labelled rather than implying the mix is active.
The browser regression covers late chunks while the original is already at
18 seconds, verifies original output, then presses the ready action and
measures separated audio before testing the mix and final handover.
