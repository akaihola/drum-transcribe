# Easier than Moises on a phone: study and design

Study made on 2026-11-04 for task 29 in [the task tracker]. It follows
[the drumless-first study], whose answers from 2026-11-04 are taken as
given: the drumless track comes first (about two minutes), notation is a
checkbox that is off by default, invited people get personal passwords
with a daily allowance, and YouTube links are fetched through Dallapé.
Web pages were read on 2026-11-04 unless another date is given.

**Who is affected:** drummers who want to play along to a song on their
phone, and Antti, who invites them.
**The problem as they experience it:** Moises gets a drumless track onto
the phone in two or three minutes, but only after installing an app,
signing up and answering two permission questions. Our site needs no
account, but on a phone it asks for two names it could work out itself,
hides the form below a list of other people's songs, and opens a song
on a diagram of six processing steps named after tools. It has no
slow-down, loop or drum volume where a drummer looks for them.
**What the study found:** we can't beat Moises on raw speed, but we can
on taps. A newcomer needs about 17 taps in Moises and 3–7 in the
proposed flow, depending on the phone and where the song comes from. A
drummer coming back to a song needs 2 taps instead of 3, with their
loop, speed and drum volume as they left them. Our beat grid lets loops
snap to whole bars and puts a count-in before every pass; reviewers of
Moises and Transcribe+ find setting loops on a phone fiddly.
**What would change:** the front page becomes one field and one button.
A song opens as a practice player: big Play at the bottom, a drum volume
slider, speed, a loop that snaps to bars, click and count-in. The
technical parts (the six-pad diagram, the tool names, the log) leave the
phone screens. The proposed screens are drawn in
[the phone flow mockup].

## In short

- **Moises's first run is long.** In an undated walkthrough video, a new
  user spends about 35 seconds on a feature tour, then a sign-up screen, then
  two permission questions, before adding a song. Uploading and
  processing take about another minute. Paywalls appear on locked
  options along the way.
- **Moises's player is good, and drummers say so.** A drum slider, speed
  change, a click that follows the song, count-in, and loops by detected
  song sections. The weak spots that users report: setting loops on a
  phone (one reviewer does it on the desktop instead), a count-in that
  skips its first click, and separations stuck on "Getting your stems
  ready…".
- **Our phone pages work but are built for checking notation.** The
  song page has 6 pads, 4 of which belong to the notation. The drumless
  track isn't the default. Speed, loop, drum volume and wake lock don't
  exist, and the only count-in is in the Record tab.
- **The best practice apps share a few habits.** Loops that snap to beats
  or bar lines, a count-in before each loop pass, speed steps that keep
  the pitch, settings remembered per song, and keyboard shortcuts that
  foot pedals can press. All of these work in a web page.
- **The design target:** a newcomer has the drumless track playing in
  3–7 taps and about 2.5 minutes, with no sign-up. A returning drummer
  needs 2 taps. The one place we stay behind is waking the cloud site
  after a quiet period (10–40 seconds).

## How the study was done

1. **Moises on a phone:** its App Store and Google Play listings and their
   recent reviews, a screen-by-screen walkthrough catalogue
   (ScreensDesign), two reviews, Drumeo's tutorial, and Moises's own
   product pages and announcements.
2. **Other practice apps:** Soundslice, Transcribe+, Anytune, Amazing Slow
   Downer, Songsterr, Melodics, BandLab and Drumeo, from their store
   listings, help pages and announcements.
3. **Our own phone pages:** the cloud site at <https://plokkaus.vempai.men/>,
   opened on 2026-11-04 in Chromium imitating an iPhone 13 (a screen 390
   by 664 points, touch input). Only pages and tabs were opened: no form
   was submitted and nothing was changed. A script also measured every
   control on screen against the 44-point minimum for touch targets and
   counted technical words. The code was searched for wake lock,
   slow-down, lock-screen and home-screen support.
4. **What a web app can do:** browser makers' documentation on share
   targets, installing and Safari 18.4, added to Finding 6 of
   [the drumless-first study].
5. **Testing with users:** Nielsen's five-user rule and the single
   ease question.

Limits of the evidence:

- **No phone was used.** The tap counts for Moises are our estimates from
  the walkthrough's chapter list and the listings, not counted on a
  device. Our own pages were seen in an emulator, not on a real iPhone.
- **Moises's help centre refused automated reading** (HTTP 403), as in the
  previous study. Some of its contents were seen only as search-result
  summaries and are marked so.
- **The walkthrough video is undated** and may be cut, so its timings are
  an upper bound for the screens and a lower bound for processing.
- **A few app pages couldn't be read** by the research tool: Songsterr's,
  Anytune's and Amazing Slow Downer's store listings, and AirTurn's pedal
  manuals (PDF files). What only search-result summaries said is marked
  unverified, or left out.

## Finding 1: Moises on a phone, step by step

**First launch, from the ScreensDesign walkthrough** ([chapters][sd-flow],
[commentary][sd-show]; undated; iPhone screenshots from the App Store):

| Step | In the video | Taps (our estimate) |
| --- | --- | --- |
| Splash screen | 0:00–0:01 | 1 (open the app) |
| Feature tour, 5 onboarding steps | 0:01–0:35 | about 4 |
| **Sign-up**, needed "before the user can interact with any song" | 0:35–0:54 | about 2 (Sign in with Apple, confirm) |
| Tracking permission, then notifications permission | 0:54–1:02 | 2 |
| A demo song to explore (optional) | 1:02–1:45 | 0 if skipped |
| Add a song: the big "+" button, a source (cloud services, a public link, iTunes, the phone's own files), the file, then the kind of split (2 or 4 tracks) | 1:45–1:57, "several steps" | about 5 |
| Processing | until 2:37 | 0 |
| Open the song, mute the drums, play | after 2:37 | 3 |
| **Total for a newcomer** | **about 2 min without the demo**, plus the app install (137 MB) | **about 17** |

The source and split choices come from a [2022 review][liveaspects]; the
App Store listing names Google Drive, Dropbox, iCloud, public links,
iTunes and "audio files from other apps like WhatsApp" as sources
([App Store][moises-ios]). The split takes "less than a minute"
([Drumeo, a Moises partner, 2023][drumeo]), 90 seconds (a competitor's
test, December 2025, in [the drumless-first study]) or "a few minutes"
([2022 review][liveaspects]). The video's 52-second upload chapter
probably skips some of the wait. A realistic newcomer total is 2–3
minutes, not counting the install.

**A returning user** opens the app on their library, double-taps a song
to open its mixer ([Drumeo][drumeo]) and presses play: about 3 taps and a
few seconds. Whether Moises keeps each song's mixer, speed and loop isn't
stated anywhere we could read (unverified).

**The player.** Per-instrument volume sliders, with a tooltip "Tap & hold
to solo"; song settings in a bottom sheet so the player stays clean
([ScreensDesign][sd-show]). A speed changer ("1-click slow down or speed
up") with the BPM shown; a smart metronome whose click follows the song;
a count-in of up to 16 beats; loops by detected song sections, aligned to
the downbeat ([App Store][moises-ios], [web player, 2022][moises-web],
[Sections, 2023][moises-sections]). Setlists exist and are in the free
plan ([App Store][moises-ios]). It can't be used offline
([help centre, 2026][moises-offline]).

**What is paid.** The free plan covers vocals, drums and bass separation,
the metronome, pitch, BPM and setlists, but Premium has "fully
unlocked practicing tools, like Chord Detection and Metronome"
([App Store][moises-ios]). Free limits
found earlier: 5 songs a month of up to 5 minutes, the click only for the
first minute, and tempo only ±10 BPM ([the drumless-first study],
[2022 review][liveaspects]). Locked options carry a lock icon that opens
an upgrade offer when tapped ([ScreensDesign][sd-show]). Premium costs
$5.99 a month or $39.99 a year in the US store ([App Store][moises-ios]);
Finnish prices are in the earlier study.

**What users find confusing or slow** (store reviews, each a single
person):

- Loops are easier on a big screen: "I often do on the desktop version of
  the app (easier to navigate with a bigger screen)" ([App Store][moises-ios],
  2023).
- The count-in "doesn't play the first click of the count in" most of the
  time ([Google Play][moises-play], 2026-08-29).
- Processing hangs: "It either sits indefinitely on 'Getting your stems
  ready...' with no progress or gives the useless error 'Something went
  wrong.'" ([Google Play][moises-play], 2026-08-10, a paying user).
- Credits on the free plan are unclear: "Got charged credits for it
  anyway... it's unclear if credits are replenishable"
  ([Google Play][moises-play], 2026-09-02).
- A sign-up before trying anything adds friction, and a demo song first
  "could demonstrate the app's 'magic' more effectively"
  ([ScreensDesign][sd-show]).

Moises refuses links to streaming services ([help centre, 2025][moises-streaming]),
although one testimonial on its own product page still describes pasting
YouTube links ([Moises app page][moises-app]).

## Finding 2: what the best practice apps do

Habits that matter to a drummer holding sticks:

- **Loops snap to the music.** Soundslice: "Drag across notes to loop
  playback. We'll snap to the nearest note, rest or barline"
  ([Soundslice for drums][ss-drums]). Transcribe+: "Snap to Beat is on by
  default" ([App Store][tplus]). Moises aligns its section loops to the
  downbeat ([Sections][moises-sections]). Where loops don't snap, users
  complain: in Transcribe+ "It's a little hard to see where to start and
  in the loops on an iPhone", and markers "jump a little every time you
  release" ([App Store reviews, 2022–2024][tplus]).
- **No gap when a loop repeats.** Soundslice made MP3 loops seamless and
  addressed it to drummers: "rejoice, percussionists… no more
  split-second gaps between loop iterations"
  ([Soundslice, 2021][ss-loop]).
- **A count-in before every loop pass.** Transcribe+ lets you "set
  parameters for a metronome count-in before each loop"
  ([App Store][tplus]).
- **Speed in steps, pitch kept.** Transcribe+ goes from 0.25× to 2×
  "without affecting pitch" and changes speed by swiping
  ([App Store][tplus]). Soundslice keeps playing while the speed changes
  ([Soundslice, 2021][ss-loop]).
- **Speed trainers.** Transcribe+'s Smart Loops "automatically increase
  speed… with each loop" ([App Store][tplus]). Soundslice's speed
  training has four settings: start speed, final speed, step, and how
  many passes at each speed ([Soundslice, 2022][ss-speed]). Melodics
  "will automatically ramp up the speed by 5 BPM if you do well on the
  loop" ([Melodics help][melodics]).
- **Everything remembered per song.** Transcribe+ saves "flags, loops,
  chord charts, and settings for each track" ([App Store][tplus]).
  Anytune keeps "tempo, pitch, marks, loops" per song, and a double tap
  on its speed slider jumps between normal and the last speed
  ([Anytune guide][anytune]).
- **Foot pedals through keyboard shortcuts.** Transcribe+ has "keyboard
  shortcuts compatible with foot pedals" ([App Store][tplus]).
  Bluetooth page-turner pedals such as AirTurn's send arrow keys (search
  summary of their manuals; unverified), which a web page receives like
  any keyboard.
- **A clean player with settings tucked away.** Moises keeps song
  settings in a bottom sheet ([ScreensDesign][sd-show]); the style guide
  already asks for "few, large controls" (from Moises, in
  [design-inspiration.md]).
- **Big targets.** At least 44 by 44 CSS pixels
  ([WCAG 2.2, updated 2026-09-06][wcag-target]), better 48, with about
  8 pixels between targets ([web.dev, 2020][webdev-tap]).

Of these apps, only Soundslice runs in the browser, and adding your own
recordings to it needs a paid plan ([Soundslice, 2021][ss-loop]).
Transcribe+ splits songs on the phone itself, but only as an Apple app
([App Store][tplus]).

## Finding 3: our phone pages today

Screenshots taken 2026-11-04 on the cloud site in an iPhone-sized
emulator. They were kept outside the repository.

**What already works well:**

- The song page has app-like tabs along the bottom and a mini player
  with a large ▶ button, about 52 points across.
- On Listen, Score and Files, only the mini player's position slider
  and title (32 points tall) are below the 44-point minimum. Record has
  eight smaller controls, such as its record, M and S buttons (38 points
  tall).
- Tapping another pad plays the same moment through that track, so
  comparing by ear takes one tap.
- Text fields use 17-pixel text, so Safari doesn't zoom in when you
  type.

**The front page:**

| What a drummer sees | Why it is in the way |
| --- | --- |
| "Give a recording; get drum sheet music… tens of minutes for everything" | Promises notation, not a drumless track; the wait it names is the old one |
| The list of all projects before the form, by their short web names ("the-police-nothing-achieving — hd2", "uu — ffy") | The page is 1362 points tall on a 664-point screen; the form starts below the list. The names are 19 points tall, well under the 44-point minimum, and show strangers' songs |
| The form asks for "Name of the piece" and "Name of this version (e.g. "backing track", "album recording")" | Two names to type with thumbs, both of which could come from the file name or video title |
| "Public link" and "… or upload a sound/video file" as separate fields, with the browser's own "Choose File / No file chosen" | Two ways in, shown as two fields |
| "Process on a rented cloud GPU (faster, costs a few cents)", ticked | A cost decision a visitor can't judge; after Antti's answer to Q1 of the drumless-first study, the site's configuration chooses where songs are processed |
| "Start transcription" | Names the slow thing the drummer didn't ask for |
| The GitHub logo next to the help button | A developer link at the top of a musician's page |

**The song page:**

| What a drummer sees | Why it is in the way |
| --- | --- |
| It opens with "original" selected, and the mini player plays the original | The drumless track is the reason they came |
| "Choose a backing track. Tap its triangle to play." over 6 pads joined by arrows: original, without drums, drums stem, adtof, mdx23c, fused | 4 of the 6 pads are for checking notation and are named after tools; captions are cut off ("the band, no d…", "834 hits · 154 …") |
| "Version: taustanauha" at the top of every tab | A choice that matters only to someone comparing recordings |
| ⚙ in the header | Opens the technical log |
| No speed, loop, click or drum volume on Listen | The practice tools aren't there; the only count-in is in Record |
| Record: its own ▶ above, the mini player's ▶ below; "−1.4" as the position; dB sliders; the mini player covers the lower controls | Two play buttons on one screen. "−1.4" means "bar −1, beat 4", which the page doesn't explain. Record has never been tried on a phone |
| Score: tabs "adtof · mdx23c · fused", a meter switch drawn as time signatures, a score titled "source [adtof]" | Fine for checking notation, but it is the second tab of every song |
| Files: "Without drums" first, then MuseScore, MusicXML, MIDI and data files per tool ("JSON" appears 12 times) | The one download a drummer wants is followed by a page of formats |

**Missing from the code** (searched on 2026-11-04 in `serve.py` and
`static/`): keeping the screen awake, slow-down, the lock-screen title
and buttons, and a web app manifest. Without the manifest, the
home-screen icon has no proper name or picture, and Android can't offer
the site in its Share menu.

## Finding 4: what a web page can do, and three new catches

[The drumless-first study](drumless-first-study.md#finding-6-what-a-web-app-can-do-on-a-phone)
covers the basics. New details:

- **Android's Share menu** lists a web app only after it has been
  installed ("Add to Home screen"). A link arrives through a simple
  address; Android usually puts it in the `text` field, not `url`. A
  shared *file* needs a service worker, a background script in the
  browser that receives it ([Chrome, 2019][wst];
  [web.dev, updated 2026-11-02][receive-files]). Chrome has installed
  sites from its menu without a service worker since version 108 on
  phones. Its automatic install prompt still needs one
  ([Chrome, 2023][install]).
- **iPhone, iOS 18.4 and later** (March 2025): keeping the screen awake
  also works from a home-screen icon, and home-screen web apps can get
  notifications ([WebKit][safari184]).
- **Catch 1, older iPhones can't play our tracks.** Safari added Opus
  audio in Ogg files, the format of our drumless tracks, only in iOS
  18.4 ([WebKit][safari184]). An iPhone on an older system would
  probably fail to play them (not tried on a device).
- **Catch 2, slow-down and the drum slider pull against each other.**
  Moving the drum volume means playing two tracks together (drumless and
  drums only). The recording panel already mixes tracks, but it plays
  them in a way that would change the pitch if slowed down. Keeping the pitch
  needs either the browser's ordinary players, kept in step by our code,
  or a time-stretching library. A trial on 2026-11-04 chose the ordinary
  players (see the trial below); what remains for a real iPhone is listed
  there.
- **Catch 3, the site sleeps.** After a quiet period, the first visit
  waits for the cloud site to start: about 10 s, up to 40 s
  ([the drumless-first study]), 23 s in a measured cold start
  ([operations.md]). On 2026-11-04 the first request of this study took
  9.4 s. A drummer feels this whenever nobody has used the site for
  about a quarter of an hour ([README]); a Moises user doesn't.

## Trial: slow-down with the drums mixed back in

Run on 2026-11-04 for task task 27, before the player was built, as far as
it can go without an iPhone: on tinni, in Playwright's WebKit (the engine
of Safari, in its Linux build, which plays through GStreamer instead of
Apple's media stack) and Chromium (the engine of Chrome on Android).
Firefox's audio engine stayed suspended without a sound device and
couldn't be measured.

**How:** two generated tracks, a steady 440 Hz tone as the "drumless"
track with a short gap every 2 s, and 2 kHz blips at the same moments as
the "drums". Both played through ordinary `<audio>` elements, each into
its own Web Audio volume control (iPhones ignore an audio element's own
volume), and what reached the speakers was recorded inside the page and
analysed: the tone's pitch, the blips' level, and how far the blips sat
from the gaps.

| What was measured | WebKit | Chromium |
| --- | --- | --- |
| Pitch at 85 % speed, pitch-keeping on | 440.0 Hz (kept) | 440.0–440.6 Hz (kept) |
| Pitch at 85 %, pitch-keeping off (a control) | 440.0 Hz (setting ignored) | 374.4 Hz (dropped, as expected) |
| Drum volume through Web Audio, off → full | 0.02 → 0.50 | 0.01 → 0.50 |
| The two tracks apart, over 40 s at 85 % | within ±15 ms | within ±20 ms |
| A loop jumping back 4 s | about 55 ms of silence at 100 %; one pass 150 ms apart, then back together | no gap |
| Opus in Ogg, wake lock, lock-screen controls | supported | supported |

**Outcome:** the player uses the browser's ordinary players kept in step,
not a time-stretching library: pitch stays, the drum slider works, and the
tracks stay together. With a count-in, a loop's jump falls inside the
silent count-in bar, so WebKit's small gap at the jump is heard only with
the count-in off. The same measurements now run against the real player
in `checks/phone-flow.py` (Chromium).

**Still to try on a real iPhone** (iOS 26), because Apple's media stack
differs from WebKit's Linux build:

- the pitch at 85 % through Web Audio, and whether two tracks play at once
  and stay together;
- that the sound plays with the ring switch set to silent (the page asks
  for the "playback" audio session, which Safari 16.4 and later support);
- whether playback goes on when the screen locks, and what the lock screen
  shows (the player keeps the screen on while it plays);
- the gap when a loop jumps back with the count-in off;
- Opus in Ogg needs iOS 18.4 or later (Catch 1);
- on the cloud site, whether iOS also fetches the tracks with a plain
  request. The bucket lets the page's Web Audio hear its tracks (its CORS
  rule) but refuses the "preflight" question a browser may send first.
  On 2026-11-04 WebKit and Chromium, playing a track of the live site
  through Web Audio, sent no preflight and heard the sound; if an iPhone
  plays nothing, that rule needs `Range` among its allowed headers.

## Taps and seconds: Moises, us today, the target

| From "I want to practise this song" to the drumless track playing | Moises (estimate) | drum-transcribe today | Target |
| --- | --- | --- | --- |
| Newcomer, a song file, iPhone | about 17 taps; 2–3 min, plus installing the app | about 8 taps and 2 typed names; 5–6 min at best, often failing in October | **4–5 taps, about 2.5 min** |
| Newcomer, a YouTube link, iPhone | refused | about 9 taps (2 in YouTube) and 2 names; YouTube refused us from 2026-10-14 | **6–7 taps (2 of them in YouTube), about 2.5 min** |
| Newcomer, Android, from another app's Share menu | not confirmed | not possible | **3–4 taps, about 2.5 min** (after installing the site) |
| Coming back to a song | about 3 taps, a few seconds | 3–5 taps, plus 10–40 s if the site slept; nothing remembered | **2 taps**, the same loop, speed and drum volume; still 10–40 s if the site slept |

The minutes are close to Moises's. Most of the win is in taps and in what
is not asked: no install, no account, no permission questions, no
choices.

## The proposed phone flow

The six screens are drawn side by side in [the phone flow mockup].

### 1. First visit

- The page opens with one sentence ("Play along without the drums") and
  one field: **Paste a YouTube or music link**, with a **Paste** button.
  Under it, **Pick a song file**, then one teal button,
  **Make drumless track**.
- **Also write drum notation** is a checkbox, off, with "slower; you can
  ask for it later" (Antti's answer to Q4 of the drumless-first
  study).
- No account, no names, no options. A small note says how many shared
  free songs are left today, and that an invite link from Antti makes
  the phone "yours".
- Below: **Your songs**, the songs added or opened on this phone,
  newest first. It is empty at first.

### 2. Adding a song

- **iPhone, a link:** in YouTube, Share → Copy link; on our page,
  **Paste**, then **Make drumless track**. Safari probably asks once more
  before a page may read the clipboard, a second small "Paste" bubble
  (to check on a device).
- **iPhone, a file:** **Pick a song file** opens the phone's file picker;
  choosing a file starts the work at once, with no second button.
- **Android, after Add to Home screen:** Share → drum-transcribe in
  YouTube or any app that shares a link. The page opens with the link
  filled in and starts by itself. Sharing a *file* from Files or
  WhatsApp needs the service worker and comes later, if wanted.
- The song's name comes from the video title or the file name. A second
  upload of the same song becomes another version. Versions are hidden
  on phones unless a song has more than one.

### 3. The wait (about two minutes)

- One progress bar, three plain steps (**Song fetched → Taking out the
  drums → Ready to play**) and an honest time ("about 1 min left").
- **Hear the original while you wait.** It can play at once, since the
  original is already fetched. When the drumless track lands, playback
  switches to it at the same moment.
- When ready, the page chimes and its tab title says "Ready". A real
  notification needs push messages and comes later, only if the wait
  turns out longer than two minutes.
- If the link can't be fetched, the card says why and what to try (task
  26), and the song shows as failed in Your songs.

### 4. The practice player

The song page on a phone *is* the player. Top to bottom:

- The song's title, ← to Your songs, and ⋯ for **Download drumless
  track**, **Download drums only**, **Make notation** or **Show
  notation**, **Record yourself**, and the technical log.
- A **bar ruler** with bar numbers over the waveform; tap or drag to
  move. The loop shows as a teal band.
- **Bar 18 · beat 3** and the time.
- **Drums:** a slider from off (the default) to full.
- **Speed:** − 85 % + in 5 % steps, pitch kept.
- Three large toggles: **Loop** (tap it while the part plays: it loops
  the 4 bars around the playhead, snapped to bar lines; drag the band's
  edges to change it), **Click** (follows the song's beat grid) and
  **Count-in** (one bar before playing and before each loop pass).
- At the bottom, under the thumb: a 96-point **▶/❚❚**, **−1 bar** and
  **⟲ back to loop start**.
- The screen stays on while playing. The lock screen shows the song's
  title with play and pause. Space plays and pauses, and the arrow keys
  move a bar, so a Bluetooth pedal works.
- Every control is at least 48 points, with 8 points between them.

### 5. Coming back

- The home-screen icon opens Your songs. Each row has its own **▶**,
  which opens the player and plays from where the drummer stopped, with
  the same loop, speed and drum volume. These are kept in the phone's
  browser.
- Songs still processing show "1 min left"; failed ones say why.

### 6. Getting a personal password

- The password question appears only when the shared free songs are used
  up, in plain words ("Today's free songs are used up. They come back
  tomorrow.").
- **An invite link instead of a passphrase.** Antti sends a link with the
  password after a `#` mark. Opening it once unlocks the phone for a
  year and removes the password from the address. The part after `#`
  is never sent as part of an address, so it stays out of the server's
  logs. Typing the password stays as the
  fallback.
- Once unlocked, the page says "Invited by Antti · 4 of 5 songs left
  today".

## What to hide or remove on phones

- **Front page:** the notation intro, the list of everyone's songs (see
  P1), the two name fields, the separate link and file fields, the GPU
  checkbox and the GitHub logo.
- **Song page:** the six-pad diagram and its arrows, the adtof, mdx23c
  and fused pads, the hit counts, the "drums stem" pad (it becomes the
  drum slider), the ⚙ log button (into ⋯), and the version picker when
  there is one version.
- **Tabs:** Listen becomes the player. Score appears only when notation
  exists. Files and Record move into ⋯. Record hasn't been tried on a
  phone yet ([README]).
- **Words:** "piece" and "project" become "song". "Version", "stem",
  "sonification", "pipeline", "variant", "backing track" and the tool
  names appear only inside the notation part. "Start transcription"
  becomes "Make drumless track".

Nothing here is deleted from the desktop pages or from the server; the
phone layout already decorates the desktop page rather than replacing it
([webapp.md]).

## Changes ranked by value for effort

Sizes are rough estimates of new or changed lines; removals are cheap.

| Rank | Change | What it buys | Size | Task |
| --- | --- | --- | --- | --- |
| 1 | One field and one button at the top of the front page; names from the title or file name; picking a file starts it | 3–4 fewer taps and no typing for every newcomer | 60–100 lines | [26] ("the one-field form waits for task 29") |
| 2 | Song page opens on the drumless track as a player; hide the pads, arrows, tool names, ⚙ and a single-version picker on phones | The first screen makes sense to a drummer | 40–80 lines, mostly removal in the phone layout | task 27 |
| 3 | Drum slider, big ▶, speed with pitch kept, screen stays on | Moises's core, without a subscription | about 150 lines, after a one-day iPhone trial (Catch 2) | task 27 |
| 4 | Remember per song (position, loop, speed, drums) and **Your songs** on this phone | Coming back takes 2 taps | 40–60 lines | new |
| 5 | Loop that snaps to bars, −1 bar, back to loop start | Easier than Moises's loops on a phone | 60–80 lines | task 27 |
| 6 | Click and count-in from the beat grid, count-in before each loop pass | What drummers ask for; reuses the recording panel's click | 50–80 lines | task 27 |
| 7 | The wait: one bar, three steps, the original playing, chime and "Ready" title | Two minutes feel like practice | 40–60 lines | [25] |
| 8 | Invite link that unlocks with one tap; "4 of 5 left today" | Invited drummers never type a passphrase | 20–30 lines | [26] |
| 9 | Home-screen icon and Android link sharing (a manifest, two icons) | Android adds a song in 3 taps | about 30 lines and 2 images | task 27 |
| 10 | Lock-screen title and buttons; Space and arrow keys for pedals | Small comforts with sticks in hand | 15–25 lines | task 27 |

**Only if the hallway test or the drummers' answers ask for it:**

- Android sharing of files (service worker): about 60 lines.
- A "song is ready" notification (push messages, keys on the server):
  100 lines or more.
- Recent songs that open at once while the site wakes, and play offline
  (service worker and stored audio, which the browser may delete):
  80–120 lines. It is the only fix for Catch 3 that costs nothing per
  month.
- A speed trainer (+5 % per loop pass): 20–30 lines.
- Setlists, a demo song, chords: not now. With no sign-up there is no
  need for a demo.

Items 1–3 and 5–10 fit inside tasks [25], [26] and task 27. Item 4 needs a
new task or an addition to task 27.

## Hallway test with five drummers

Five people find most of the problems a design has: "the first study
with five participants has found 85% of the usability problems"
([Nielsen, 2000][nielsen5]). Fix them, then test again with five more.

**Who:** five drummers, two of them on iPhones, ideally two who used
Moises. Each uses their own phone. One session takes 20–30 minutes at
the kit.

**Setup:** the observer has the task list, a stopwatch and a tally
sheet. Recording the phone's screen helps: on Android, turn on "Show
taps" in the developer options first; iPhone screen recordings don't
show taps, so the observer counts them. Prepare a public link to a song
the drummer knows and an invite link for them.

**Tasks** (read aloud one at a time; sticks in hand from task 3 on):

1. "Here is a link to a song. Get it playing on your phone without the
   drums." Starts at their home screen.
2. "Bring the drums back in quietly."
3. "Slow it down until you could play the fill at bar 33."
4. "Make it repeat the part you just heard."
5. "Turn on a click and a count-in."
6. "Stop. Lock your phone. Now get back to that same practice." This
   measures coming back.
7. "Antti sent you this invite link. Use it." Then: "Add a song from a
   file on your phone."

**Measure for each task:**

- **Success:** done alone, done with one hint, or not done.
- **Time** from the instruction to the right sound.
- **Taps**, and every wrong tap.
- **Words they stop at.** Note any word they ask about or misread.
- **Ease**, asked right after the task: "Overall, how difficult or easy
  was the task to complete?" from 1 to 7. This is the single ease
  question; the average across many studies is about 5.5
  ([MeasuringU][seq]).

For those who know Moises, do task 1 in Moises too, alternating which
app goes first, and ask which they would use tomorrow.

**Pass:** at least 4 of 5 finish task 1 alone within 3 minutes and in at
most 7 taps; task 6 takes at most 3 taps; no task averages below 5 on
the ease scale.

**Cost:** a coffee per drummer and an afternoon. Results go in a short
note in `docs/`, with what changed because of them.

## Decisions for Antti

**Answered 2026-11-04:**

- **P1:** b) by default: a phone shows its own songs first and everyone's
  below. A setting in a configuration file switches to a): only the
  phone's own songs.
- **P2:** yes, invite links may carry the password.
- **P3:** a), Record moves into the ⋯ menu until it has been tried on a
  real phone.

The questions as they were asked:

- **P1, the song list on the front page:**
  a) phones show only the songs added or opened on that phone, and
  everyone's list stays on computers;
  b) phones show this phone's songs first and everyone's below;
  c) as now, everyone's songs for everyone.

  **Recommendation:** a). Invited drummers' songs are their own, the
  short web names mean nothing to others, and the list pushes the form
  off the first screen.

- **P2, invite links:** may Antti's invitations carry the password in
  the link (after `#`, so it never appears in addresses the server logs;
  the page hands it to the unlock step once), as well as a typed
  password? Yes or no.

  **Recommendation:** yes. A passphrase strong enough for the site is
  long to type with thumbs. The link is exactly as secret as the
  password and should be sent the same way.

- **P3, Record on phones:** a) move it into the ⋯ menu until it has been
  tried on a real phone; b) keep it as a tab.

  **Recommendation:** a). It has never been tried on a phone, and its
  second ▶ button competes with the player's.

## Risks and open questions

- **Slow-down with the drum slider on iPhone** (Catch 2): tried in WebKit
  and Chromium on 2026-11-04, and task 27 is built on it; the real-iPhone
  checks are listed under the trial.
- **Older iPhones and Opus** (Catch 1): if the drummers' phones run
  iOS older than 18.4, the tracks also need a format they can play, such
  as AAC. Check their iOS versions in the hallway test.
- **Waking the site** (Catch 3) stays 10–40 s for a returning drummer.
  Keeping a container always running would remove it, at a monthly cost
  not checked here.
- **The iPhone file picker:** whether "Pick a song file" opens Files
  directly or first offers Photos depends on which file types the page
  accepts. Check on a device.
- **Moises figures** are estimates from a video and listings. One
  timed Moises run on a real phone, done during the hallway test, would
  replace them.

## Sources

- Moises: [App Store listing][moises-ios] (version 2.152.0, reviews
  2023–2024), [Google Play listing][moises-play] (updated 2026-11-03,
  reviews August–September 2026), [ScreensDesign walkthrough chapters][sd-flow]
  and [commentary][sd-show] (undated, © 2026), [Live Aspects review][liveaspects]
  (2022-02-12), [Drumeo tutorial][drumeo] (2023-09-18, a Moises partner),
  [web player announcement][moises-web] (2022-12-12),
  [Sections announcement][moises-sections] (2023-09-11),
  [Moises app page][moises-app], [Moises for drummers][moises-drummers],
  [no streaming links][moises-streaming] (2025-02-04),
  [no offline use][moises-offline] (2026-05-27).
- Practice apps: [Soundslice for drums][ss-drums],
  [Soundslice slowdown and looping][ss-loop] (2021),
  [Soundslice speed training][ss-speed] (2022),
  [Transcribe+ on the App Store][tplus] (reviews 2019–2024),
  [Anytune user guide][anytune], [Melodics help][melodics].
- Web platform: [Web Share Target][wst] (2019-11-08),
  [receiving shared files][receive-files] (updated 2026-11-02),
  [Chrome installability][install] (2023-12-05),
  [Safari 18.4][safari184] (2025-03-31).
- Design and testing: [WCAG 2.2 target size][wcag-target] (updated
  2026-09-06), [web.dev tap targets][webdev-tap] (2020-03-31),
  [Nielsen: test with 5 users][nielsen5] (2000-03-18),
  [MeasuringU: single ease question][seq] (2012, average updated 2019).
- Our own site: the cloud site's pages on 2026-11-04, [webapp.md],
  [operations.md], [README], [the drumless-first study].

[the task tracker]: ../TASKS.md
[the drumless-first study]: drumless-first-study.md
[the phone flow mockup]: phone-flow-mockup.html
[design-inspiration.md]: design-inspiration.md
[webapp.md]: webapp.md
[operations.md]: operations.md
[README]: ../README.md
[25]: tasks/25-make-the-drumless-track-in-about-two-minutes.md
[26]: tasks/26-remove-newcomers-dead-ends.md
[moises-ios]: https://apps.apple.com/us/app/id1515796612?l=en-us
[moises-play]: https://play.google.com/store/apps/details?id=ai.moises&hl=en
[sd-flow]: https://screensdesign.com/apps/moises-the-musicians-app/?vs=165070
[sd-show]: https://screensdesign.com/showcase/moises-the-musicians-app
[liveaspects]: https://liveaspects.com/moises-app-review/
[drumeo]: https://www.drumeo.com/beat/moises-drumless-tracks-tutorial/
[moises-web]: https://moises.ai/blog/moises-news/new-moises-web-player
[moises-sections]: https://moises.ai/blog/moises-news/new-song-sections-feature/
[moises-app]: https://moises.ai/products/moises-app
[moises-drummers]: https://moises.ai/made-for/drummers
[moises-streaming]: https://help.moises.ai/hc/articles/18322457396508
[moises-offline]: https://help.moises.ai/hc/en-us/articles/9173509988124-Is-it-possible-to-use-Moises-offline
[ss-drums]: https://www.soundslice.com/practice-drums/
[ss-loop]: https://www.soundslice.com/blog/199/introducing-enhanced-slowdown-and-perfect-looping/
[ss-speed]: https://www.soundslice.com/blog/215/introducing-speed-training
[tplus]: https://apps.apple.com/us/app/speed-changer-transcribe/id1048119179
[anytune]: https://de.anytune.us/user-guide/basics
[melodics]: https://support.melodics.com/en/articles/6777061-get-started-with-melodics
[wst]: https://developer.chrome.com/docs/capabilities/web-apis/web-share-target
[receive-files]: https://web.dev/articles/files/receive-shared-files
[install]: https://developer.chrome.com/blog/update-install-criteria
[safari184]: https://webkit.org/blog/16574/webkit-features-in-safari-18-4/
[wcag-target]: https://www.w3.org/WAI/WCAG22/Understanding/target-size-enhanced.html
[webdev-tap]: https://web.dev/articles/accessible-tap-targets
[nielsen5]: https://www.nngroup.com/articles/why-you-only-need-to-test-with-5-users/
[seq]: https://measuringu.com/seq10/

Retired task sources (27): `git show 54f03f25ff3df697b0def70385e7a5419a5bfdce:TASKS.md`.
