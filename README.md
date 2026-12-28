# drum-transcribe

> This is a prototype developed using AI coding agents and not intended for production use.

Turns a music recording into the same song without drums, to play along
with on your own kit, and, when you ask for it, into drum sheet music,
automatically. Every intermediate result is saved so mistakes can be
found, heard, and fixed.

## What it does, step by step

Step 1 always runs, and its two tracks are ready first. Steps 2–6 make the
notation and run only when you ask for it.

1. **Isolate the drums.** A neural network ([Demucs][demucs]) separates the drum kit
   from the rest of the music, producing a "drums stem" — the same recording
   with only the drums audible. It also saves the rest of the band as a
   **without-drums track** for playing along on your own kit.
2. **Find the beat.** Another model ([beat_this][beat-this]) marks every beat and every
   bar line (downbeat) in time, like a conductor tapping along. The model
   sometimes stumbles for a stretch — doubling the tempo or hearing a bar
   line on every beat — so if it produced bars of unequal length, the bar
   lines are straightened automatically to the piece's usual bar length.
   (A meter switch above the score turns this off for pieces that genuinely
   change meter.)
3. **Detect the hits.** Each drum hit is located and named: kick, snare,
   tom, hi-hat, cymbal. Two alternative methods are available — see
   [*Pipeline variants*][pipeline-variants] below.
4. **Estimate loudness.** Each hit's strength becomes a MIDI velocity, so
   quiet "ghost notes" survive into the notation.
5. **Snap to the grid.** Hits are placed on the beat grid (16ths, 32nds, or
   triplets, chosen per beat). How far each hit had to move is recorded —
   large moves are a warning sign.
6. **Write the score.** The result is saved as MusicXML and, when
   [MuseScore][musescore] is available, as a ready MuseScore file
   (`score.mscz`).

## Pipeline variants

Results of different methods are kept side by side, never mixed:

- **adtof** — a neural network ([ADTOF][adtof]) trained on real drum recordings reads the
  drums stem directly. Most accurate hit detection, but hears only 5
  categories (ride and crash cymbals are one "cymbal").
- **mdx23c** — the drums stem is first split further into six per-drum
  recordings (kick / snare / toms / hi-hat / ride / crash) by the MDX23C
  DrumSep model (run with [audio-separator][audio-separator]); hits are then
  detected in each one separately. Distinguishes ride from crash, but
  hears too many hits (leakage between the six recordings).
- **fused** — the best of both: adtof decides *when and what* was hit,
  and the six per-drum recordings are used only to tell ride from crash
  and to judge how hard each hit was.

## What is the sonification?

`sonification.ogg` is the original recording (at half volume) with a short
synthetic **blip added at every hit the computer transcribed**: a low thump
for kick, a noisy mid snap for snare, high ticks for hi-hat and cymbals.
Listening to it is the fastest way to check the transcription: a missing
blip = missed hit, a blip with no drum under it = false detection, the wrong
blip sound = wrong drum. No musical training needed.

## The web app

```bash
uv run drum-transcribe serve
```

Open `http://<the machine's address>:8765/` from any of your machines.

Project pages use a compact tree on narrow screens and a sideways diagram when
there is room for four columns. The original design comparisons remain at
`/player-layouts` on that server.

The same site also runs in the cloud at <https://plokkaus.vempai.men/>, so
it works even when the laptop is off. There you can listen and review
everything, and also add new pieces or versions — as an upload, a YouTube
link or a direct audio link (Google Drive links only work on the laptop,
and so do links to your own machines at home — the cloud site fetches only
links that anyone on the internet could open). YouTube turns away the
cloud site's requests, so YouTube links work only on the laptop. For the
cloud site, [the YouTube guide](https://plokkaus.vempai.men/guide/youtube-android)
shows how to save a song's sound on an Android phone and upload it. On the cloud site the drums stem
and the track without drums are made first, with the song's beats and
bar lines for the phone player, and become playable as soon as they are
ready, aiming at about two minutes after submitting; the
site's settings choose where they are made (a separation service in the
cloud, or a rented graphics card). The drum notation is made only on
request, on a rented cloud graphics card, which takes about 5–20 minutes
more. Files uploaded to the cloud site can be at most 100 MB.

The site shows and plays only the sound of what you send. A phone's recording
also tells where, when and on which phone it was made, and a music file
carries titles and a cover picture; all that is left out of the song that
appears on the site. The name of the song on the page still comes from the
file's name, unless you type another. Songs added before the end of 2026 were
not cleaned like this. The cloud site also keeps the file you uploaded, as it
was, in its own storage, where visitors can't open it, until you delete the
song.

You don't need to keep the page open while it processes. The cloud site
sleeps when nobody uses it: it keeps working for about a quarter of an
hour after the last visit, and if the work isn't finished by then, it
carries on by itself the next time anyone opens the site. The first visit
after a quiet period shows a "Starting up…" page for up to a minute, which
switches to the real page by itself. If a rented machine breaks down,
another one takes over where it stopped, up to five machines; after that
the page says processing failed and offers a **Try again** button.
Every rented machine ends itself when its time is up, and the rental
service also deletes it on a timer the site sets, even while the site
sleeps. One rare gap remains: if the site crashes in the second between
renting a machine and setting that timer, a machine that never starts
working keeps billing for its disk (about a cent an hour) until someone
next opens the site.

Because the cloud site is open to the whole internet, anyone may listen and
read there, but new songs are limited:

- **Visitors without a password** together get 3 new songs a day. The
  front page says how many are left today. When they are used, it says
  when the next one can be added, and asks for a password.
- **Invited people** each get their own password from Antti, with their
  own number of new songs per 24 hours (for example 5). The front page
  then says how many of theirs are left. Antti's own password has no
  limit.

*Changing* anything — writing feedback, switching the meter, **Try
again**, deleting a version — needs a password too, and so does seeing the
comments others wrote and the technical log. After typing it once, that
browser is remembered and never asks again. The laptop site never
asks. To invite someone, Antti makes them a password on the laptop
(`uv run drum-transcribe hash-password --daily 5`) and adds it to the
cloud site ([operations.md](docs/operations.md), "Passwords"). The same
command prints an **invite link**, the site's address with the password
after `#invite=`. Opening it once unlocks that phone or computer, with
nothing to type, and the password disappears from the address bar. The
link is as secret as the password: send it the same private way.

If a piece can't be processed, its page says why and what to do. For
example, if YouTube refuses a video, upload the song's audio file as a
new version instead, on the "+ add a version" tab.

**Main page**: one field and one button. Paste a public link (a direct
link to a music file, or on the laptop a YouTube or Google Drive share
link) and press **Make drumless track**. Or press **Pick a song file**: choosing the file starts it
at once. **Paste** fills in a link you copied (a phone
may ask first). The song is named after the video's title or the file's
name, and adding the same song again makes its next version (1, 2, 3…).
On a computer you may still type a song or version name yourself; phones
don't show those fields. Below the button, a note says how many new songs
are left today. Submitting opens the song's page and starts making the
drums stem and the track without drums in the background; the page shows
the progress live. Tick **Also write drum notation** to get the sheet
music too. It takes much longer: minutes on the cloud site, up to about
ten times the song's length on the laptop. You can also ask for it later:
a version made without notation has a **Make the drum notation** box
where its score would be, and ticking it starts the notation (on the
cloud site this needs the password, like other changes). Without
notation, a version shows only the original, the drums stem and the
track without drums, with no empty players or progress bars for notation
it isn't making. Below the form is the list of everyone's songs.

**Your songs:** each phone or computer browser remembers the songs opened on it, and for each
one where you stopped, the loop, the speed and the drum volume. Once there
are any, the front page lists them first, newest first: ready ones with
their settings, songs still being made with how long is left, and failed
ones with why. A song's **▶** opens it and carries on where you stopped
with the same settings. On an iPhone, and in a browser tab, that takes one
more tap on the player's lit ▶; a site added to an Android home screen
plays at once. The cloud site's settings may hide everyone's songs on
phones ([operations.md](docs/operations.md), "The song list on phones").
The memory belongs to that browser and site address, with separate settings
for each version of a song. Another browser or site address, a private session
or clearing the site's data can give you an empty list. An invite unlocks
song creation; it does not restore this memory on another device. On November
8, an iPhone 15 Home Screen app failed to retain Antti's songs and settings;
the cause is still unverified. Sharing memory between Safari and the installed
app is not promised. Keep using the same entry point when checking whether
settings return.

**Project page**: one piece, with every uploaded/linked version of it (say,
the backing track and the album recording) in its own tab. Each tab has its
own address, so a link or bookmark opens that version directly. Another
version for comparison is added with the "+ add a version" tab; once
submitted, the new version's tab opens. Per version:

- players for the **original**, the **drums stem**, and each pipeline's
  **sonification**, laid out as a diagram whose arrows show what is made
  from what; one **volume** slider (top right) sets the volume of all of
  them. Choose a track in the diagram to see its controls, help and downloads
  below it. With local recording available, choosing a track sets the backing
  for the recording panel
  below the diagram plays (see [Record your own drums](#record-your-own-drums-in-the-browser)).
  The original uses the downloaded audio, including for YouTube links.
  If an older browser cannot read a track's audio format, the recording
  panel automatically tries a WAV copy. Its first load may take longer;
  the song and your saved drum recording stay unchanged.
  Where local recording is unavailable, choosing a track plays it and reveals
  its player below the diagram. A song from YouTube plays its downloaded
  sound too; **Show YouTube's player** in the recording panel switches to
  YouTube's own player, and only then does the page connect to YouTube.
  A progress bar appears until
  the audio is ready;
- a **without drums** player above the score, with a **Download** link.
  The track is stereo Opus (the same compact format as the sonifications,
  about 7&times; smaller than lossless FLAC); versions made before October
  2026 offer the older lossless FLAC instead. It has the same timing as
  the original, so you can click a bar in the score to start there after
  choosing this player. Separation can leave some drums audible. Older
  versions get this track when their pipeline runs again;
- while any player plays, the **bar being heard is highlighted in teal** in
  the scores;
- **tap or click anywhere in a bar**, including a note or rest, and the
  recording plays from that bar when the comment switch is off;
- a **meter switch** above the score, showing the detected time signature:
  by default the bar lines are straightened automatically; choose the
  changing-meter option only if the piece really changes meter, and the
  scores are recomputed with the bar lines exactly as detected;
- **downloadable files** below the diagram for the selected track. Click
  to download or drag into your file manager: MusicXML (opens directly in
  MuseScore), MIDI, the raw detection data (JSON), and a ready MuseScore
  file. A red "!" on the MuseScore icon means MuseScore found bars that
  don't add up (e.g. after a badly detected beat) and saved the file
  anyway; hover over the icon to see which bars may look wrong;
- the pipelines' **scores rendered on the page**, chosen with the selector
  above the score;
- a **progress bar** in place of anything not ready yet, saying what is
  being done and roughly how long is left; a hatched, empty bar is waiting
  its turn. Point at a bar to see the estimated percentage — an estimate
  from how long each step usually takes, not an exact measurement. When
  a rented cloud graphics card does the work, an extra bar at the top
  shows the machine starting up (usually 2–10 minutes), or what it waits
  for, such as
  "trying another machine (attempt 2 of 5)". Results swap in by
  themselves as they finish, without reloading. The **pipeline log** is behind the gear
  button (top right);
- **feedback on the notation**: turn on **Comment on symbols** above the
  score, then tap a note or rest to comment on it, or empty staff space to
  comment on the whole bar. This can flag extra or missing notes, wrong
  rhythm, drum or time signature, or take free text. Commenting touches
  never start playback. With a mouse, right-click reverses the action:
  comment when the switch is off, play from the bar when it is on. Saved
  symbol comments tint the symbol orange; bar comments tint its barlines.
  Hover to read a comment, or use the commenting action again to edit or
  remove it. Commenting on the score title takes general feedback.
  The switch applies across score and version tabs during the page visit;
  reloading starts in playback mode. Everything is saved in the variant's
  `feedback.json`;
- a **Delete this version** button at the bottom, which removes the version
  and all its results for good (it asks first, and waits until processing
  has finished);
- a **"?" help button** on every page opens illustrated instructions.

Typing a song name searches after a one-second pause; **Make drumless track**
can still search immediately. Results scroll inside their own panel, so you
can browse up to 30 matches without a very long page. Links and files still
wait for your explicit action. Choosing a result starts processing.

**On a phone** a song opens as a **practice player** for the track
without drums:

- **The bar ruler** at the top shows the song's bar numbers. Tap or drag
  it to move; the playhead lands on a bar line. Below it: the bar and
  beat you are at, and the time. Drag all the way left to reach 0:00,
  including any opening before the first detected bar.
- **Drums** brings the drums back in: from off (left end) to the original
  mix (middle), and on to the drums alone (right end), the rest of the
  music fading out.
- **Speed** slows the song down or speeds it up in 5 % steps, from 50 %
  to 125 %, without changing its pitch.
- **Loop** repeats the 4 bars around the playhead (tap it while the part
  plays). The loop shows as a teal band on the ruler; drag its edges to
  make it longer or shorter, always in whole bars.
- **Click** plays a metronome that follows the song's own beat, also
  where the band speeds up or slows down. All clicks sound the same by
  default. Turn **Accent** on for a higher click on beat one of each bar,
  including during the count-in; the song remembers your choice.
  **Count-in** plays one bar of
  clicks before the music starts, and before every pass of the loop.
- At the bottom: **−1 bar**, the big **▶** and **⟲ again** (back to the
  loop's start, or to where you last pressed play).

The player asks the browser to keep the screen on while playing; staying
awake past auto-lock still needs a real-phone check. Lock-screen play and
pause worked in Antti's Android test. Space plays and pauses, and the arrow
keys move a bar; a Bluetooth pedal that sends those keys has not yet been
tried. Bars, loop, click and count-in need the song's beats, found while the drums are
taken out. Songs added before November 2026 without notation have none;
there the ruler shows minutes and **−1 bar** moves 5 seconds.

While the drums are being taken out, the cloud site's Scaleway and Modal
services can make the first part playable before the whole song is ready.
The card says how far the drumless track has been made. Press **▶** to
practise the available part; if you jump ahead of it, you hear the original
until the drumless track catches up. The player names what you are hearing.
If you have played past the ready part, **Play ready part** jumps back to it;
the Drums slider is enabled only while the separated audio is actually playing.
On phones and computers, the practice
player appears from the start and stays after processing; desktop recording
tools remain below it. Slow-down, the drums slider, bars and loop work on
the available part. A browser without the required AAC streaming support
keeps playing the original until the finished tracks arrive.

Fetching fills the first tenth of the progress bar in grey; extraction
fills the rest in brass. The page chimes and its tab says "Ready" when
the finished tracks arrive. If you are playing the early track, it keeps
playing continuously and changes to the finished file at the next pause.
Downloads and later visits use the finished tracks as before. The
[slower-drums listening experiment][slowdown-listen] stays available
separately, with its sounds and ratings unchanged.

**On the home screen:** in the phone's browser menu, **Add to Home
screen** (on an iPhone: Share → **Add to Home Screen**) puts a teal drum
icon named **Drumless** there, which opens the front page like an app. On
Android, added with Chrome (not Firefox), the site then also appears in
other apps' **Share** menus under that name: a shared link waits in the
field for one tap on **Make drumless track**. A YouTube video's link is
refused on the cloud site; use the YouTube guide's way instead.

**⋯** at the top right holds everything else: **Download drumless track**
and **Download drums only** (they save on the phone instead of playing),
**Make notation** or **Show notation**, **Record yourself**, **All
files** (every download, and **Delete this version**), the technical log
and the help. When the song has notation, a **Score** tab joins the
player at the bottom: the notation big enough to read, with − and + to
change its size. Tap a bar to play from there; the speech-bubble button
switches to commenting. A small player above the tabs shows the song's
position there. The version is chosen from the list at the top, shown
only when the song has more than one.

## Record your own drums in the browser

Each version can have one drum track of your own, recorded in the browser.
Recording works on the laptop at [localhost:8765](http://localhost:8765/) and
on the cloud site at <https://plokkaus.vempai.men/>. Each of those keeps its
own recordings. On a phone the recording panel opens from ⋯ → **Record
yourself**, with touch controls, but recording on a phone has not been
tried yet.

Use desktop Chromium or Firefox, a device microphone and wired headphones.
Recording needs localhost or a trusted HTTPS address. Ordinary HTTP from
another machine keeps the original players available but cannot record.

The recording panel sits under the diagram. It works like the arrange window
of a recording program (a DAW): a bar with the buttons on top, a ruler with
bar numbers, and one lane for the backing and one for your drums.

- **Top bar**: ⏮ goes back to the start, ▶ plays and pauses, ● records. The
  counter shows the bar and beat (`17.3` is bar 17, beat 3) and the time.
  ↶ undoes the last recorded passage. **Whole song** shows the entire song;
  **Follow 16 bars** zooms in around the playhead. On a touch screen, pinch
  the lanes with two fingers instead: spread them to zoom in on that spot,
  pinch them together to see more, all the way back to the whole song.
  While zoomed in, the view moves along with the playhead. On a phone the
  top bar fits on one line, and ↶ Undo is in the ⋯ menu. The status line says what
  you hear, or what ▶ will do next. The ⋯ button opens Export, Import,
  Latency correction and Clear.
- **Bars ruler**: click it, or either lane, to jump to that point. On a
  touch screen, tap or drag sideways; swiping up or down scrolls the page.
- **Backing** lane: what you play along to. Choose it in the lane or with
  **Use as backing** in the diagram: the original, the track without drums,
  the drums stem, or a sonification. You can switch while it plays. The
  slider sets its level in decibels (0 dB leaves it unchanged, −6 dB is about
  half as loud); the bar at the right edge is its level meter.
- **Your drums** lane: your recording. Each recorded passage is a block
  labelled with its bars. ● arms recording, **M** mutes your track, **S**
  (solo) plays your track alone. The first slider is your track's level;
  **mic** is how strongly the microphone is recorded. The meter at the right
  shows the microphone while recording is armed. **CLIP** lights red when the
  microphone overloads: lower the mic slider and click CLIP to reset it.

Keyboard shortcuts: Space plays and pauses, R records, M mutes, S solos,
Home goes back to the start, Ctrl+Z undoes the last passage.

**Recording.** Press ● and then ▶ (or R, then Space). Playback starts two
bars before the playhead so you can find the groove; recording starts exactly
at the playhead. Where those two bars would reach back before the song
starts, metronome clicks fill the gap, so recording from the very beginning
gives you a two-bar count-in. Pressing ● while the song plays starts
recording at once (punching in); pressing it again stops recording and the
song keeps playing (punching out). Pause keeps recording armed for the next
▶. Jumping anywhere else stops recording, and your track plays back again.
The song's end stops both. You hear the backing, not the microphone.

Recording replaces only the passage the playhead crosses, silence included:
recording bars 17 to 20 leaves everything before and after in place. ↶
restores the last replaced passage during this visit.

**Export WAV** (in the ⋯ menu) always saves the whole song. It uses your
latest recording with the mix you last listened to: the backing you chose and
both levels, or your track alone if you last listened with Solo. The menu
shows that mix. Changing sliders while paused, or listening with your track
muted, does not change it. Before you have listened to your track with a
backing, the file has your track alone. The volume slider at the top right
only changes how loud you hear things, never the file.

**Import audio** loads an ordinary mono or stereo audio file as your track,
starting at 0:00 and keeping leading silence and gaps. Short files get
silence at the end; files longer than the song are refused without changing
your track. An imported finished mix keeps its backing inside your track, so
use Solo to hear it by itself. Imported audio gets no latency correction.

Your track and remembered mix stay in this browser when storage permits.
Nothing is uploaded or added to transcription results. Another browser profile,
address or port has separate recordings. Export a copy before relying on
browser storage. Only one tab can edit a version; close that tab and reload
another to transfer editing. **Clear your track** asks first, then removes
this version's audio, Undo and remembered mix, including pending writes. Other
versions and pipeline results stay intact.

**Latency correction** (in the ⋯ menu) makes up for the delay between hearing
the backing and the microphone picking up your hits: it moves your takes that
many milliseconds earlier on the song timeline. Changing it moves all your
takes at once, even while they play, so you can set it by ear: play back a
take with the backing and adjust the number until your hits sit with the
music. This works with earphones too. Its **60 ms default is an unmeasured
starting guess**. The setting is shared by all songs in this browser, because
it depends on your headphones and microphone, not on the song. If you change
headphones or microphone, your older takes move along with the new value.
Imported audio never moves. The temporary microphone buffer
holds at most 171 ms and discards samples outside the requested passage.
Software timing passed the checks in Chromium and Firefox. On the cloud site,
loading and playing the backing was checked in Chromium; recording there has
not been tried yet. Physical microphone and headphone latency and mobile
behavior still need measurement. [The implementation notes](docs/local-recording-handoff.md#implementation-results)
record the timing and memory evidence.

## Playing the recording from inside MuseScore

While editing a score in MuseScore, you can hear the original recording from
any spot: click a note in some bar and press the plugin's keyboard shortcut —
the recording plays from that bar in the browser tab where you have the
piece's project page open. The same shortcut also pauses: press it again
with the same bar selected, or select another bar to jump there while it
plays. (The browser needs one manual press of play after each page reload
before it lets the plugin start playback.)

One-time setup:

1. Copy `musescore/PlayFromBar.qml` into MuseScore's plugin folder (on this
   laptop `~/Asiakirjat/MuseScore4/Plugins/`) and restart MuseScore. Do this
   again when the file changes: the copy made before December 2026 no longer
   works with the public site.
2. Enable it in MuseScore under Home → Plugins → "Play/pause from bar", and
   give it a shortcut via its ⚙ settings.
3. Open any score, click an empty spot in it so that nothing is selected, and
   run the plugin (MuseScore doesn't run it on the Home page). A small
   window opens. For the public site, paste your whole invite link there
   (`https://…/#invite=…`); for the web app on this laptop, type
   `http://localhost:8765`. Press Save.
4. For the public site, open the same invite link once in the browser that
   plays the music. The plugin moves only the pages in browsers where you
   have done this, and nobody else's.

The window also appears by itself if the plugin can't reach the server. (The
plugin keeps the address, password included, as readable text in
`drum-transcribe.ini` next to it.)

## Running a transcription from the command line

```bash
uv sync                                          # once, installs everything
uv run drum-transcribe run song.mp3              # adtof variant (default)
uv run drum-transcribe run song.mp3 --variant mdx23c
uv run drum-transcribe run song.mp3 --variant fused
```

(The commands use [uv][uv], a free tool that downloads everything the
project needs the first time it runs.)

Results land in `output/<project>/<version>/<variant>/`; the source
recording, beat grid, drums stem and without-drums track are shared per
version. Everything runs on a normal CPU; a 3-minute song takes a few minutes
with adtof, while
mdx23c is much slower (roughly 10× the song length).

For the slow mdx23c processing there is a shortcut: the same pipeline can
run on a rented cloud graphics card, which turns half an hour of waiting
into a few minutes and costs a few cents per song. That happens on the
cloud site: start the transcription there, and the results appear in the
same places and look exactly the same. To get them onto the laptop as
well, they are copied down from the cloud storage. That, like setting up
the GPU machinery, is a developer task: see [`docs/gpu-workers.md`][gpu-workers].

## Honest limitations

The release targets are **Linux, macOS, Windows and Android** (Antti's
decision, 8 November 2026). iPhone support is lower priority. On an iPhone
15, testing found stuttering or missing drums at 85%, incorrect drum speed
or alignment afterward, a small loop gap, silent-switch muting and playback
stopping when locked. The Home Screen app also failed to retain songs and
practice settings. These iPhone defects remain unresolved; the earlier
player descriptions are not confirmation that those behaviors work there.

The practice player uses compatible audio copies on Apple browsers and holds
the accompaniment while a stalled drum track catches up. On Antti's iPad,
the mixer and track alignment worked after a reload, but the click remained
late. Slow initial audio preparation and recurring gaps after seeking remain
under investigation. Those iPad results do not establish an iPhone fix.
Detected bar lines can be wrong: reaching 0:00 does not correct the beat grid.

Even the best available models mishear some things: toms are the weakest
category, hi-hat vs. ride gets confused, and flams, chokes, and open/closed
hi-hat are not detected at all. Every score needs a human check — that is
what the review website and the sonification are for. Details and the full
tool survey: [`docs/adt-landscape.md`][adt-landscape].

The [ADTOF][adtof] model weights are licensed for non-commercial use.

The [0.4× drum-slowdown experiment][slowdown-experiment] compares ways to
slow a passage while keeping drum hits clear. [Listen to 19 slowed versions][slowdown-listen]
of a 20-second Cantaloupe Island passage, with the original mix and isolated
drums for reference, plus measured timings and estimated computing costs.
Each sound has a Scaleway price estimate and rating buttons; use **Copy ratings**
to send your listening judgments back in the research conversation.

Developer/agent documentation starts at [`AGENTS.md`][agents]; deeper topics
live under [`docs/`][docs].

## Recommended agent skills

Working on this repository with a coding agent goes better with these skill
collections. They are not part of the repository; clone them into
`.agents/vendor/`, link the skills from `.agents/skills/` and `.claude/skills/`,
and keep them out of Git:

- [mattpocock/skills][mattpocock-skills]: the skills in its
  `.claude-plugin/plugin.json`.

[adtof]: https://github.com/xavriley/ADTOF-pytorch
[adt-landscape]: docs/adt-landscape.md
[agents]: AGENTS.md
[audio-separator]: https://github.com/nomadkaraoke/python-audio-separator
[beat-this]: https://github.com/CPJKU/beat_this
[demucs]: https://github.com/adefossez/demucs
[docs]: docs/
[gpu-workers]: docs/gpu-workers.md
[mattpocock-skills]: https://github.com/mattpocock/skills
[musescore]: https://musescore.org/
[pipeline-variants]: #pipeline-variants
[slowdown-experiment]: docs/drum-slowdown-experiment.md
[uv]: https://docs.astral.sh/uv/

[slowdown-listen]: https://plokkaus.vempai.men/experiments/drum-slowdown
