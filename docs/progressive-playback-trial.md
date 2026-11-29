# Playing the drumless track while it is made: trial

Trial made on 2026-11-06 for task 33 in [the task tracker], "Play the
drumless track while it is still being made" (task 33 (retired task 33)). Antti decided
the same day: a one-day trial first (do pieces of a track join without
gaps on iPhone and Android?), then build it. All measurements ran on
agent@tinni on 2026-11-06, in the Linux builds of the browser engines,
with generated test songs; nothing on the cloud site was changed.

**Who is affected:** a drummer who adds a song on the phone and waits for
the drumless track.
**The problem as they experience it:** the drumless track arrives about
four minutes after submitting a 4:40 song (258 s for Antti's first song
on 2026-11-06). Until then the player plays the original recording, with
the drums.
**What the trial found:** the separation service can hand out the
drumless and drums tracks in pieces of about 6 s as soon as each is made,
with the same sound and no extra time. In Chromium (the engine of Chrome
on Android) the pieces play back to back with no gap, at 85 % speed with
the pitch kept and the drums in step. Switching to the original past the
made part and back is silent too. WebKit's Linux build (the engine of
Safari) also joins the pieces without gaps, but ignored the slow-down for
them. Only a real iPhone can say whether Apple's own build does the same.
**What would change:** the drumless track would start about half a
minute after submitting instead of about four minutes, with bars, loop
and click from the start. Where it isn't made yet, the player plays the
original.

## In short

- **Joining pieces works with Media Source Extensions** in both engines:
  no silence at any join, in WebM/Opus, MP4/Opus and MP4/AAC. Short
  files played back to back don't work: 10–15 ms of silence at every join
  in Chromium, about 1 s of music lost at every join in WebKit.
- **Slow-down and drums:** in Chromium the pieces kept the pitch at 85 %
  (440.0–440.3 Hz for a 440 Hz tone), and the drums stayed about as close
  to the drumless track as with whole files (−23…+43 ms against −16…+23
  ms). WebKit's Linux build played Media Source pieces routed through Web
  Audio at 100 % whatever the speed setting; whole files slowed down
  correctly.
- **Switching** between the drumless track and the original at the end
  of the made part, after a jump past it, and back when it has caught up:
  no silence in Chromium. Switching back skipped about 50 ms of music in
  two of the three runs.
- **The service:** Demucs can upload a piece every 5.85 s of music. On 7
  of tinni's processors the first piece of a 4:40 song was up 11 s after
  the start, including the beat grid; the whole song took 126 s, 11 s
  less than the present way. On Scaleway that is roughly 19 s and 214 s.
- **The beat grid** can come first: beat_this on the recording took 7 s
  on tinni (about 12 s on Scaleway), so bars, loop and click arrive
  before the first piece.

**Recommendation:** build it with Media Source Extensions and AAC pieces
in MP4, after a 15-minute check on Antti's iPhone with the trial page:
that check is the one result that can still change the design. About 3
days of agent work.

## Words used here

- **Drumless track, drums track, original:** the recording without its
  drums, the drums alone, and the recording as it was added.
- **Piece:** a stretch of a track, here 5.85 s of music, that the service
  uploads as soon as Demucs has finished it. 5.85 s is Demucs' segment
  (7.8 s) less the quarter it overlaps the next one.
- **Made part:** the music from 0:00 to the end of the last piece in.
- **Join:** where one piece ends and the next begins.
- **Media Source Extensions (MSE):** a way for a web page to feed one
  audio player piece by piece, so the browser plays a single track that
  grows. On iPhones it is called **ManagedMediaSource**: on by default
  since iOS 17.1 ([WebKit bug 261813]), and the browser may drop parts
  it holds to save memory.
- **Containers and codecs:** Opus and AAC are ways of compressing sound;
  Ogg, WebM and MP4 are file formats that carry it. The site's finished
  tracks are Opus in Ogg, which MSE doesn't take in either engine.
- **Chromium, WebKit:** the engines of Chrome (on Android too) and Safari
  (every browser on an iPhone). Playwright runs their Linux builds; the
  WebKit one plays sound through GStreamer instead of Apple's media
  software, so its sound handling can differ from an iPhone's.

## How the trial was done

The player part copies the earlier [slow-down trial]: generated tracks,
each `<audio>` element into its own Web Audio volume control (as the
practice player does, since iPhones ignore an element's own volume),
and what reaches the speakers recorded inside the page and analysed.

- **The test tracks** (90 s): the drumless track a steady 440 Hz tone,
  the drums 2 kHz blips, the original a 330 Hz tone. Every 2 s of the
  song the tones dip to half loudness for 30 ms while the drums blip.
  So any silence heard is a gap, a dip arriving early or late shows music
  skipped or repeated, the blips against the dips show how far apart the
  two tracks play, and 440 or 330 Hz tells which track is heard.
- **The pieces** came from [the trial's service script][service.py]: one
  ffmpeg per track kept running for the whole song, fed 5.85 s at a time,
  each piece being the bytes it had written since the last. The short
  files were encoded one by one, as separate Ogg files.
- **Arrival:** the page fetched each piece when the service would have
  finished it, 1.2 times faster than the music plays (Scaleway's speed on
  2026-11-06), and started playing at 0:00 once the first piece was in.
  Each run recorded 40 s at 85 % speed: five or six joins.
- **The service part:** a 4:40 generated song (Demucs' time depends on
  the length, not the music), with the separation service's packages and
  settings, pinned to 7 logical processors (3 cores with their twins and
  one more) as a stand-in for Scaleway's 7. Nothing else ran meanwhile.

A first round with fully silent dips was set aside: the slow-down
smears a silence, which made one join near a dip look like a gap.
Half-loud dips fixed that.

## Finding 1: pieces join without gaps

Playing at 85 % from 0:00 while the pieces arrive. "Drums" is how far
the drums track's blips sat from the drumless track's dips, from the
earliest to the latest. The finished files, as the player has them now,
are the yardstick.

| What was played | Chromium (Chrome, Android) | WebKit, Linux build (Safari) |
| --- | --- | --- |
| Whole files, as now | no gaps; 440.7 Hz; drums −16…+23 ms | no gaps; 439.9 Hz; drums −13…+4 ms |
| MSE, WebM/Opus pieces | no gaps; 440.3 Hz; drums −21…+16 ms | no gaps, but at 100 % speed |
| MSE, MP4/Opus pieces | no gaps; 440.0 Hz; drums −23…+15 ms | no gaps, but at 100 % speed |
| MSE, MP4/AAC pieces | no gaps; 440.2 Hz; drums −15…+43 ms | no gaps, but at 100 % speed |
| Short Ogg files back to back | 10–15 ms of silence at all 5 joins | about 1 s of music lost at all 6 joins |
| MSE at 125 %, faster than the pieces came | silent stalls at every join: 58–90 ms, twice 0.9 s | (played at 100 %) |

- **The joins don't exist for the browser.** Each format's pieces are
  slices of one continuous file, so the browser's decoder never restarts.
  With MSE the dips stayed as evenly spaced as with whole files (within
  −25…+37 ms; the slow-down itself causes that much).
- **Short files back to back fail** in both engines: the next file can't
  be started exactly on time. Starting it 20 ms early made no difference,
  probably because each file is a few milliseconds longer than its sound
  (5.857 s for 5.85 s), so the early start never came before the end.
- **Running out of made part is silent.** At 125 % the player overtook
  the pieces arriving at 1.2 times the music's speed, and MSE stopped
  and waited at each join. The player must switch to the original there
  instead (Finding 2).
- **WebKit ignored the speed for MSE through Web Audio.** Its Linux
  build played every MSE track through Web Audio at 100 %, whatever the
  setting; without Web Audio its clock did run at 85 %. Whole files
  through Web Audio slowed down with the pitch kept. Whether Apple's
  build has this flaw is the main thing the iPhone must show.
- **Formats offered:** both engines accept all three MSE formats and
  refuse Ogg. WebKit's Linux build has ManagedMediaSource; Chromium
  doesn't, and uses ordinary MSE.

## Finding 2: switching to the original and back

The candidate design: the original plays all along, silent while the
drumless track is heard, and is the clock the other tracks follow (it
never runs out). Played at 85 %, with pieces arriving twice as fast as
the music plays and stopping after 0:46.8, in Chromium (the three
formats behaved alike except where noted):

| Moment | What was heard |
| --- | --- |
| A jump to 0:30, past the made part (0:11.7) | the original at once, no silence |
| The made part 2 s past the playhead (song 0:43) | the drumless track again, no silence; about 50 ms of music skipped (WebM, MP4/Opus) |
| The playhead at the end of the made part (0:45.8) | the original, no silence, nothing skipped or repeated beyond 30 ms |

At two of the switches both tracks sounded together for 20 ms.

In WebKit the jump also went to the original at once. The way back
failed for WebM and MP4/Opus, because the drumless track ran at 100 %
against the original's 85 % (Finding 1) and never got in step.

## Finding 3: Demucs can hand out pieces

Demucs works through a song in overlapping 7.8 s segments and blends
each into the result; once a segment is done, everything before the next
one's start is final. [The trial's script][service.py] runs Demucs' own
loop and passes on each final stretch at once. On the first 40 s of the
test song its drumless track was the same as Demucs' own, to the last
digit. Two settings differ from the command the service runs now:
Demucs' single random time shift is left out (one random shift doesn't
improve the sound), and loudness above full scale is clipped piece by
piece instead of turning the whole track down.

The 4:40 song on 7 logical processors (times from the start):

| Step | In pieces | The service's present way |
| --- | --- | --- |
| Beat grid (beat_this) | 6.9 s, first | after the tracks, about 7 s more |
| Model and song loaded | 7.8 s | |
| First piece up (5.85 s of music) | 11.0 s | |
| Each further piece | about 2.45 s (2.4 times the music's speed) | |
| Both tracks made and encoded | 125.7 s | 124.8 s Demucs, then 5.4 s encoding |
| Everything | 125.7 s | about 137 s |

- **No extra time:** the encoding runs beside Demucs, and no temporary
  sound files are written, so the whole job is about 11 s shorter.
- **On Scaleway:** its 232 s for Antti's song on 2026-11-06 against
  tinni's 137 s makes it about 1.7 times slower. Then the beat grid is up
  about 12 s after the service starts and the first piece after about
  19 s, and later pieces come about 1.4 times faster than the music plays.
  With the song handed over 9 s after submitting, the drumless track
  could play about 32 s after submitting. At up to 125 % speed the player
  then stays behind the made part to the end; if Scaleway is slower some
  day, the player switches to the original rather than stopping.
- **Encoding and uploading:** each track keeps one ffmpeg running. A
  piece is the bytes it has written since the last piece, uploaded beside
  Demucs' next segment: 48 pieces per track for the 4:40 song, 145–175 kB
  each as Opus at the present 220 kbit/s. The same ffmpeg can write the
  finished Ogg track at the same time, so the end result stays as now.
- **Pieces as MP4/AAC at 128 kbit/s:** Chromium holds at most about
  12 MB of one MSE track. At 256 kbit/s it refused the pieces after 6:40
  of music; at 128 kbit/s about 13 minutes fit. AAC in MP4 is also the
  format iPhones' own streaming uses, the surest for ManagedMediaSource.

## Finding 4: the beat grid can come first

beat_this already listens to the original recording, not to the
separated tracks, so it can run before Demucs: 6.9 s on tinni for the
4:40 song, model loading included, so about 12 s on Scaleway. The service
uploads `beats_raw.json` at once. Today the coordinator only copies it
together with the tracks; it would copy it as soon as it appears, looking
every 10 s while a separation runs. Bars, loop, click and count-in would
then work from about 25–35 s after submitting, before or with the first
drumless piece. Running beat_this after the first piece instead would
stall the made part by those 12 s just after the drummer starts.

## What only a real iPhone can confirm

The trial page has a phone mode for this (steps in the details at the
end): one tap plays each MSE format for 25 s, out loud, at 85 %, and
sends what the page heard to the trial server for the same analysis.

- **Speed through Web Audio:** whether a ManagedMediaSource track keeps
  the pitch at 85 % on the iPhone. WebKit's Linux build played it at
  100 % (Finding 1). If Apple's build does the same, the pieces could
  still play at 100 % until the finished tracks arrive.
- **Formats:** which of MP4/AAC, MP4/Opus and WebM/Opus the iPhone's
  ManagedMediaSource accepts and plays (its own answer, not GStreamer's).
  User reports say Opus plays in MP4 since iOS 17 and in WebM since iOS
  17.4 ([caniuse issue 6805]), but not whether inside ManagedMediaSource.
- **Starting at all:** a WebKit bug report needed AirPlay turned off
  for the element before ManagedMediaSource played, on a Mac
  ([WebKit bug 261813]); the page turns it off, but an iPhone may want
  more.
- **No gaps at joins and the drums in step,** on Apple's media software.
- **Three tracks at once:** the original, the drumless and the drums
  playing together. The earlier trial left even two for the iPhone.
- **Dropped pieces:** when ManagedMediaSource drops what it holds to save
  memory, and how much a phone keeps. Android phones may also hold less
  than desktop Chromium's 12 MB.

## Recommended design for task 33

Media Source Extensions for the growing drumless and drums tracks, the
original as the clock and the fallback, the beat grid first.

**The separation service** (`deploy/separator.py`):

1. beat_this on the recording first; upload `beats_raw.json` at once.
2. Demucs through the trial's loop. After each segment, the new stretch
   goes to one ffmpeg per track, which writes MP4/AAC pieces at 128
   kbit/s and the finished Opus/Ogg track at once.
3. A thread uploads each new piece through that piece's link while
   Demucs goes on; the finished tracks go up at the end, as now.

**The coordinator and the web app:**

4. At the start of a separation the coordinator also makes one upload
   link per piece and track. Their number follows from the recording's
   length (the web app has ffprobe); a 10-minute song needs 206 links,
   about 80 kB, so the service's 64 KiB request limit goes up.
5. While a separation runs it looks every 10 s, and copies the beat grid
   (straightened into `beats.json`) as soon as it is up.
6. While our service makes the tracks, the page's status says where the
   pieces are, and the web app forwards a request for a piece to the
   bucket, as it does for the finished tracks ("not found" until the
   piece is up). Only these exact names, uploaded as `audio/mp4`, so
   `/files/` still can't serve a page.

**The practice player** (`practice.js`):

7. While the pieces come: the drumless and drums tracks are MSE players
   (ManagedMediaSource where it exists), fed in order; the page asks for
   the next piece every 2 s and keeps them in memory. The original plays
   alongside in a third element.
8. The original is the clock; the drumless and drums follow it, as the
   drums follow now. The drumless track is heard wherever the browser
   holds it at least 0.3 s past the playhead, and the original elsewhere
   (past the made part, after a jump ahead, or where the browser dropped
   pieces). The drumless track comes back once it is at least 2 s ahead
   and in step.
9. When the finished tracks are up, the player moves to them at the next
   jump, loop pass or pause, as it does now when the drumless track
   arrives. Later visits use them only.
10. The wait card says how far it has got: "Drumless track made to 1:10
    of 4:40".

**Done when:**

- On the cloud site, a 4–5-minute song added on Antti's iPhone and on an
  Android phone plays without drums within about 40 s of submitting,
  with bars, loop and click, while the rest is still being made.
- Playing through the made part has no audible gap, keeps the pitch at
  85 %, and the drums slider works. If the iPhone can't slow down the
  pieces, they play at 100 % there until the finished tracks are in, and
  the page says so.
- A jump past the made part plays the original from there; the drumless
  track takes over again once it has caught up.
- The finished tracks, downloads and Your songs work as now.
- `checks/phone-flow.py` plays test tracks in pieces and checks the
  joins and the switches; [webapp.md], [gpu-workers.md] §6 and the
  [README] say what the drummer sees.

**Rough estimate:** about 3 days of agent work: the service half a day,
the coordinator and web app half a day, the player one day, checks and
documents one day. Before that, the 15-minute iPhone check; after it,
Antti deploys the new separator image and web app.

<details>
<summary>Running the trial again, and the iPhone check</summary>

The scripts are in [the trial folder][trial]: [service.py], `player.html`,
`measure.py` and `webkit-env.sh`. On agent@tinni, in that folder (the
library path is for numpy and torch on NixOS):

```bash
export LD_LIBRARY_PATH=$NIX_LD_LIBRARY_PATH
py() {  # Python with the separation service's packages
  uv run --no-project --index https://download.pytorch.org/whl/cpu --index-strategy unsafe-best-match \
    --with torch==2.14.0+cpu --with torchaudio==2.11.1+cpu --with demucs==4.1.0 \
    --with beat-this==1.1.0 --with soundfile==0.14.0 python "$@"
}
P="$(grep -E '^playwright[=<>~!]' "$UV_CONSTRAINT")"
# the service part: the 4:40 test song, then Demucs in pieces on 7 processors
ffmpeg -f lavfi -i "aevalsrc=0.15*sin(2*PI*110*t)+0.1*sin(2*PI*277*t)+0.1*sin(2*PI*330*t)+0.1*sin(2*PI*(440+110*lt(mod(t\,8)\,4))*t)+0.5*sin(2*PI*55*t)*exp(-25*mod(t\,0.5))+0.3*(random(0)-0.5)*exp(-30*mod(t+0.5\,1))+0.1*(random(1)-0.5)*exp(-80*mod(t\,0.25)):s=44100:d=280" -ac 2 song.flac
py service.py check song.flac                   # the same sound as Demucs' own loop?
OMP_NUM_THREADS=7 taskset -c 0-6 py service.py demucs song.flac pieces   # the time to each piece
# the browser part
uv run --no-project --with numpy python service.py tones TONES   # the test tracks
uv run --no-project --with numpy --with "$P" python measure.py TONES chromium
. ./webkit-env.sh   # WebKit: outside the sandbox (the nix daemon, /var/tmp)
uv run --no-project --with numpy --with "$P" python measure.py TONES webkit
uv run --no-project --with numpy --with "$P" python measure.py TONES again webkit   # analyse again
```

**The iPhone check** (about 15 minutes, needs an agent and Antti):

1. An agent on agent@tinni, in this folder, makes the test tracks as
   above and starts the trial server on a port Antti's phone can reach
   (tinni's firewall may need it opened), with the settings above:
   `uv run --no-project --with numpy --with "$P" python measure.py TONES serve 8790`.
2. Antti opens `http://tinni:8790/player.html?phone` in Safari on the
   iPhone, with the ring switch on (sound) and the volume low, taps
   **start**, and keeps the screen on for about two minutes. He hears
   three runs of a steady tone with a short blip every 2.35 s; any click,
   gap or change of pitch is worth a note. The page ends with "all done:
   thank you".
3. The server prints one line per format: gaps, pitch and drums apart,
   as in Finding 1, and saves the recordings as `TONES/phone-N.npy`. The
   agent adds them to this document; the same on an Android phone in
   Chrome.

</details>

## Sources

- Our own measurements on agent@tinni, 2026-11-06, with [the trial
  folder][trial]; Antti's first song on Scaleway from task 33 (retired task 33).
- [The slow-down trial][slow-down trial] (2026-11-04), the
  [drumless-first study] (CPU speeds), [gpu-workers.md] §6 and
  [operations.md] (the separation service).
- [WebKit bug 261813]: ManagedMediaSource on iPhone, on by default since
  iOS 17.1 (2023-09 to 2023-10).
- [caniuse issue 6805]: user reports of Opus in MP4 and WebM on iOS
  (2023-08 to 2024).

[the task tracker]: ../TASKS.md?f
[slow-down trial]: phone-ease-of-use-study.md?f#trial-slow-down-with-the-drums-mixed-back-in
[drumless-first study]: drumless-first-study.md?f#finding-3-the-split-doesnt-need-a-graphics-card
[gpu-workers.md]: gpu-workers.md?f#6-separation-services-separator
[operations.md]: operations.md?f#separation-service-the-drums-and-drumless-tracks
[webapp.md]: webapp.md?f
[README]: ../README.md?f
[trial]: ../trials/progressive-playback/?f
[service.py]: ../trials/progressive-playback/service.py?f
[WebKit bug 261813]: https://bugs.webkit.org/show_bug.cgi?id=261813
[caniuse issue 6805]: https://github.com/fyrd/caniuse/issues/6805

Retired task sources (33): `git show 54f03f25ff3df697b0def70385e7a5419a5bfdce:TASKS.md`.
