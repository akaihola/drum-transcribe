# Bringing drummers back: study and first plan

Study made on 2026-11-03 for task 23 in [the task tracker]. Web pages
were read on that date unless another date is given.

**Who is affected:** the drummers who used drum-transcribe to get a song
without its drums, and Antti, who runs the site.
**The problem as they experienced it:** they moved to Moises
subscriptions. Moises gives them the drumless track on their phone in
about a minute. Our cloud site took at least five minutes, and in October
it usually failed outright.
**What the study found:** speed is only part of the story. Our cloud site
barely works for a newcomer today. Two free services already undercut
Moises on price. Drummers mostly want a practice player, not notation.
**What the plan changes:** the site makes the drumless track first. An
ordinary processor in the cloud we already use would make it in about two
minutes, at practically no cost. Notation becomes a button you press only
when you want it, and the phone page becomes a practice player: drum
volume, slow-down, loop and click.

## In short

- **Reliability comes first.** In October, 11 of 12 cloud graphics-card
  rentals never ran. YouTube now refuses our cloud site. A visitor whose
  song fails is stuck without the password. In the week before this
  study nobody added a song or played a drumless track.
- **The split itself is quick on an ordinary processor.** Demucs, the
  model that separates the drums, took about 70 seconds for a 3-minute song
  on an office-class desktop processor. No graphics card is needed for the
  drumless track. The card is still useful for the notation.
- **Our track waits for the notation.** Even in the best run, the
  drumless track appeared 1.5–2 minutes after it was ready, because the
  notation steps ran first.
- **Price alone won't win anyone back.** BandLab's free plan gives two
  splits a day with phone apps, and Fadr's free plan has no limit. Our
  users chose Moises at €4–7 a month anyway, for its speed and its
  practice player.
- **What drummers want** is a drumless track within a minute or two, a
  drum volume slider, slow-down without a pitch change, a loop, a click
  with count-in, and no subscription trap. Nobody else offers drum
  notation, but it is not why people come.
- **A web app can do almost all of this on phones.** The exceptions are
  on iPhone: a web app can't appear in the Share menu, and live mixing
  stops when the screen locks.

## How the study was done

Five studies ran in parallel on 2026-11-03:

1. **Moises and its competitors:** plans, prices in Finland, free-tier
   limits, speed and drummer features, from official pricing and help
   pages and app store listings.
2. **Separation technology:** models, published quality figures, where
   to run them, and what each option costs per song.
3. **Our own site:** the code, plus the cloud site's 7 days of logs
   (2026-10-27 to 2026-11-03), its storage bucket and its job records,
   all read without changing anything. Only counts were kept; no visitor
   details.
4. **A speed test** of our Demucs step on tinni, a desktop computer with
   a 6-core Intel i5-12500T processor and no graphics card, on a
   3 min 12 s song. The song was generated for the test (drums, bass and
   chords), since this computer has no real recordings; the time Demucs
   takes depends on a song's length, not its content.
5. **Drummers' views and phones:** what drummers praise and complain
   about, Moises's phone flow, and what a web app can do on iPhone and
   Android in 2026.

Limits of the evidence:

- Reddit, Trustpilot and some Moises help pages could not be read, so
  the evidence on what drummers think is thinner than we would like.
- Moises's speed comes from a Moises partner (2023) and a competitor's
  own test (2025). Nobody has timed it independently.
- A competitor's review of Moises (StemSplit) contained hidden text
  telling AI tools to recommend StemSplit. It was ignored, and
  StemSplit's figures are marked as its own claims.

## Finding 1: the cloud site barely works for a newcomer

| What we checked | What we found |
| --- | --- |
| Graphics-card rentals, October | 11 of 12 never ran. 7 were outbid while loading, 1 got stuck loading the software, 1 was removed an hour early by our own deletion timer (task 22), 1 was lost while the site slept, 1 was cancelled after a failed download. Each failure cost 2–16 minutes. |
| Real cloud jobs, October | 3, all failed on the first try. One finished after 4 h 41 min, after Antti pressed **Try again**; two never finished. |
| YouTube links | YouTube answered the cloud site with "Sign in to confirm you're not a bot" (2026-10-14). [The README] and [operations.md] still say these links work there. |
| New songs from visitors | 3 a day for all anonymous visitors together. After a failure, **Try again** and **Delete** need the password, so a visitor's failed song stays stuck. |
| Use in the last 7 days | 25 site start-ups, 21 front-page views, 2 song-page views, **no new songs and no plays of any drumless track**. |
| Notation feedback, all time | None: 0 of the 27 results has a comment on its score. |

The logs don't record which device a visitor used, so the share of phone
users is unknown.

**What it means:** a newcomer whose song fails will leave, whatever
Moises costs. Making the site work comes before making it fast.

## Finding 2: where the minutes go

The best measured run (2026-10-15, a 3.2-minute uploaded song):

| Step | Time |
| --- | --- |
| The site wakes up after a quiet period | about 10 s (up to 40 s) |
| Find and rent a machine with a graphics card | seconds, when the bid is not refused |
| The machine starts and loads our software | 66 s when the software was already on it; 8.5 min when it wasn't |
| Download the song, check the machine | 25 s |
| **Separate the drums (Demucs)** | **66 s** |
| Beat tracking, hit detection, notation, sonification | 43 s, before anything is uploaded |
| Upload | about 1 min |
| The site notices the results | 0–60 s (it checks once a minute) |
| **Total, from submitting to a playable track** | **about 5–6 min**; about 13 min when the software had to be loaded; hours or never in October |

Moises: "under a minute" (Drumeo, a Moises partner, 2023) to 90 s
(StemSplit, a competitor's own test, December 2025). Our best case is
about 3–6 times slower, not 10. What users saw in October was far worse.

The drumless track can't be played until the beat tracking, the hit
detection and the notation have finished, because the rented machine
uploads everything together.

## Finding 3: the split doesn't need a graphics card

The speed test on tinni. The song lasts 192 seconds; "real-time factor"
is how many times faster than the song itself the split runs.

| Logical processors (physical cores) | Run 1 | Run 2 | Real-time factor |
| --- | --- | --- | --- |
| 12 (6), torch's own choice of 6 threads | 72.0 s | 71.7 s | 2.7× |
| 8 (4) | 66.3 s | 68.8 s | 2.8× |
| 4 (2) | 101.5 s | 97.5 s | 1.9× |
| 2 (1) | 177.1 s | 172.0 s | 1.1× |

The model and options were the project's own (htdemucs, two tracks),
on tinni's Intel i5-12500T, a 35-watt desktop processor. Starting up and
loading the model took about 2 s of each run; peak memory was 1.7 GB, so
a machine with 4 GB is enough. One 12-thread run disturbed by other
work (152 s) is left out. Beyond 4 physical cores the split gets no
faster, and the project's settings were already the fastest: shorter
segments made it 2–4 times slower.

Converting both tracks to the compact Opus format adds about 14 s the
way the project does it now, or about 4 s with ffmpeg.

**What it means:** Scaleway, where the site already runs, offers
serverless containers with up to 6 virtual processors. On one of those,
the split should take about one and a half minutes; that is an estimate
until we measure it there. The whole trip from submitting to a playable
track would then be about two minutes, including start-up and upload.
That is close to Moises.

**Cost:** Scaleway's monthly free allowance is 200 000 processor-seconds
and 400 000 gigabyte-seconds of memory. After the web site's own use, it
should cover very roughly 150–200 songs a month at no cost. That is about
six people doing a song a day. Beyond the allowance, a song would cost
about 1–2 cents (estimate).

## Finding 4: price alone won't bring them back

What 30 songs a month (one a day) costs, for a drumless track plus a
drums track:

| Service | Free plan | Cheapest plan for 30 songs | Per song | Phone app |
| --- | --- | --- | --- | --- |
| Moises | 5 songs a month, 5 min each | €6.99 a month, or €49.99 a year (€4.17 a month) | €0.14–0.23 | iPhone, Android, web |
| BandLab Splitter | 2 splits a day | the free plan | €0 | iPhone, Android, web |
| Fadr | no stated limit | the free plan | €0 | web only |
| LALAL.AI | 10 min once | €81 a year | €0.23 | iPhone, Android |
| Music.AI (Moises for businesses) | none | pay as you go, $0.07 a minute | about $0.28 | none |
| drum-transcribe today | 3 a day, for all visitors together | none | costs us $0.02–0.03 | web page with a phone layout |

Prices for Moises are its Finnish App Store prices. BandLab's limit
comes from BandLab's own blog. The pages behind this table are listed
under [Sources](#sources).

- **Free options already exist.** BandLab and Fadr cost nothing. People
  who pay Moises €4–7 a month are paying for its speed, its practice
  player and its phone app, not for the lowest price.
- **Selling single songs doesn't work at this price.** Card payments
  carry a fixed fee of €0.25–0.50 each. Services that also handle EU VAT
  for the seller (Paddle, Polar, Lemon Squeezy) take about €0.50–0.70 of
  a €1–5 payment.
- **Prices that would clearly undercut Moises:** about €20 a year
  (60 % below Moises's yearly price), or €2.99 a month. A free song a day
  is also possible while the free allowance above lasts.
- **What could set us apart:**
  - No subscription for someone doing one song a day.
  - A practice player built for drummers. We already find the beats and
    bar lines, so the click can follow the song, and loops and count-ins
    can be measured in bars.
  - Recording yourself over the track, which the site already does.
  - Drum notation on request. No competitor found offers it; a small
    share of Moises Pro reviews ask for it.
  - Processing in the EU, without an account.
  - YouTube links. Moises refuses links to streaming services, calling
    the result an "unauthorized derivative work" (its help centre,
    2025-02-04). Ours are currently broken, and they carry a legal risk.

## Finding 5: what drummers want

Drummers use Moises to mute the drums in a song and play along: slowed
down, looped and with a click, on the phone. What they complain about:

- **Subscription poor value for occasional use**, and yearly plans that
  renew before they can cancel: "I think I've done around 10 songs in two
  years" (JustinGuitar forum, 2026-06-15).
- **Free-plan limits on exactly the practice tools:** 5 songs a month,
  songs up to 5 minutes, the click only for the first minute, tempo only
  ±10 beats a minute.
- **"Swirly" sound** in the rest of the band when the drums are turned
  down far (drum forum 2022; a review 2026).
- **No streaming links and no offline use.**

Ranked by what would bring a drummer who does a song a day back:

1. **Must have:**
   - The drumless track within about 1–2 minutes.
   - Two steps on the phone: paste a link or pick a file, then play.
   - A drum volume slider, so the drums can be brought back in.
   - Slow-down without a pitch change, with no limit.
   - Loop a section.
   - A click and count-in that follow the song.
   - The screen stays on while playing.
   - No subscription trap.
2. **Nice to have:**
   - Playing on with the screen locked.
   - An icon on the home screen, and a notice when the song is ready.
   - Downloading the drumless track.
   - Recent songs available offline.
   - Recording yourself over the track (already there).
   - Loops by bar number.
3. **Not why people come:**
   - Notation as the headline. Keep it, but don't lead with it.
   - Key change, chords and lyrics.
   - Separate guitar, piano and vocal tracks.
   - A separate track for each drum.

## Finding 6: what a web app can do on a phone

| Need | iPhone (Safari) | Android (Chrome) |
| --- | --- | --- |
| Icon on the home screen | yes, through Share → Add to Home Screen | yes, install prompt |
| Receive a song or link from another app's Share menu | **no** | yes, once installed |
| Keep playing a single audio file with the screen locked | yes | yes |
| Keep playing a live mix of separate tracks with the screen locked | **may stop** | yes |
| Lock-screen play and pause | yes | yes |
| Slow down without a pitch change | yes (iOS 17.2 or later) | yes |
| Keep the screen on | yes (iOS 18.4 or later) | yes |
| Store songs for offline use | yes, but the browser may delete them | yes, but the browser may delete them |
| "Your song is ready" notice | only when added to the home screen | yes |

On an iPhone, the workaround for the Share menu is to copy a link and
paste it, or to pick a file. A drummer practising keeps the screen on
anyway, so the live mixer stopping on lock matters little. None of the
must-haves needs a native app.

## Finding 7: where to run the split

| Option | From submitting to a playable track | Cost at 30 songs a month | Where the song goes | New code |
| --- | --- | --- | --- | --- |
| **Scaleway serverless container, ordinary processor** | about 2 min (estimate; to be measured) | €0 within the free allowance | EU, the provider we already use | a small container and a call from the site |
| Replicate, a hosted Demucs service | probably under 1 min; its start-up time is unpublished | about $0.25 | USA, new account, someone else's copy of the model | about 30 lines |
| Modal, our own function on a graphics card | estimated 20–60 s | covered by its $30 monthly credit | USA, new account | about 40 lines and a container recipe |
| In the phone's browser | no phone measurements published | €0 | stays on the phone | the most code; 126–173 MB download per phone |
| Vast.ai graphics cards, as today | 5–20 min | $0.60–0.90 | wherever the rented machine is | none; a machine kept running costs $30–125 a month |

**Quality:** our model, htdemucs, scores about 3.4 dB below the best drum
separator on the MVSEP leaderboard of 100 songs. One free improvement is
to use only the drums part of Demucs's finer-tuned model (htdemucs_ft):
the same speed, about 0.3 dB better, the same MIT licence. Whether either
difference is audible while practising needs a listening test against
Moises on Antti's songs.

## The proposal: drumless first

The phases below are proposed as tasks 24–28 in [the task tracker].

**The product in one sentence:** paste a link or pick a file, and within
about two minutes your phone plays the song without drums, with a drum
volume slider, slow-down, loop and click; notation is one button away.

### Phase 0: ask the people who left (no code)

Antti asks the drummers who moved to Moises six questions:

1. On which device did you use drum-transcribe, and where did your songs
   come from: YouTube, files you own, or something else?
2. What did Moises do that made you switch? What would you miss if it
   disappeared?
3. How many songs do you process in a typical week?
4. Which practice tools do you use in Moises: drum volume, slow-down,
   loop, click, count-in, setlists?
5. Did you ever open the drum notation? What for?
6. Would you come back for: free with one song a day; €20 a year; €2.99
   a month? What would make you say no?

The answers settle the YouTube question, the price question and whether
Phase 3 is needed at all.

### Phase 1: a reliable drumless track in about two minutes

1. **A separation container on Scaleway.** It receives the song, runs
   Demucs, and puts the drums and drumless tracks in the bucket. The site
   calls it as soon as the song has been fetched and shows the drumless
   track the moment it lands. First, a one-day trial measures its
   start-up and total time on three songs.
2. **Notation becomes a button.** "Make notation" starts today's
   graphics-card pipeline. Its rentals are made at the fixed price
   instead of bidding (7 of 12 October rentals lost their bid), and the
   early deletion timer is fixed (task 22).
3. **No dead ends for newcomers.**
   - One field: a file or a link. The song's name comes from the file
     name or the video title.
   - Personal passwords, which the site already supports, each with
     their own daily allowance, instead of 3 songs a day for everyone.
   - A clear message when a link can't be fetched, instead of a stuck
     job.

**Done when:** on a phone, the median time from submitting to a playable
drumless track is under 2.5 minutes over 10 songs, and 10 songs in a row
succeed without anyone pressing **Try again**.

**Size (estimate):** 150–250 lines of code and a container recipe. In
return, everyday processing no longer needs the hit detectors, MuseScore
or a graphics card.

### Phase 2: the phone practice player

- The drumless track with a drum volume slider.
- Slow-down without a pitch change.
- A loop, by bar numbers where the beats are known.
- A click and count-in from the beat grid. This needs the beat tracking
  in the separation container; its extra time must be measured.
- The screen stays on while playing.
- A download that saves properly on phones; today's Opus file may just
  play instead of saving.
- Home-screen icon; on Android, sharing a song to the site from another
  app.

Much of this exists in the recording panel already: the count-in, the
two-track mix and the levels. **Size (estimate):** 150–300 lines.

### Phase 3: price (only if Phase 0 shows people would pay)

- Start free: one song a day per person costs practically nothing while
  Scaleway's free allowance lasts.
- If it has to pay its way: a yearly plan of about €20 through a service
  that handles EU VAT for us. One webhook marks a person as paying.
  Avoid charging per song.
- **Licences, before taking any money:** the ADTOF hit detector's
  weights are licensed for non-commercial use only, so notation can't be
  part of a paid plan as it stands. Demucs is MIT-licensed, but its
  weights were partly trained on a research-only dataset (not checked in
  detail). The beat tracker's licence still has to be checked.

### What stops by default

These still run, but only when someone presses "Make notation":

- the mdx23c and fused hit detectors
- the sonification
- the MuseScore export
- loading the score viewer on song pages
- renting a graphics card for every song

## Decisions for Antti

**Answered 2026-12-01:**

- **Audience:** "Currently a tool for my circle." Drumless is not a Moises
  rival for now.
- Its only users are Antti's family and friends. Upload privacy, tasks 19
  and 18, is therefore not urgent; both stay open.
- Phase 0 has waited since 2026-11-03. It no longer decides the audience.

**Answered 2026-11-04:**

- **Q1:** all three, plus today's graphics-card rental, chosen in the
  cloud site's configuration.
- **Q2:** fetch YouTube audio the way Dallapé does, possibly through
  Dallapé's own API (it fetched a test video's audio formats from
  Scaleway on 2026-11-04).
- **Q3:** a), personal passwords with a daily allowance.
- **Q4:** a "make notation" checkbox when submitting, off by default. It
  can also be ticked later, which starts the notation unless it is
  already running or done.
- A second study looks at how the site can be easier to use on phones
  than Moises (task 29).

The questions as they were asked:

- **Q1, where the split runs:**
  a) a Scaleway container with an ordinary processor (EU, no new
  provider, free at this scale, about 2 minutes);
  b) Replicate (probably under a minute, USA, about €0.01 a song, a new
  account);
  c) Modal (fast, USA, a new account and more of our own code).

  **Recommendation:** a). It keeps songs in the EU and adds no provider
  or bill, and our speed test shows ordinary processors are fast enough.
  If its measured time disappoints, b) is the quickest fallback.

- **Q2, YouTube links:**
  a) remove them: files and direct links only;
  b) keep them as a best effort, with a clear message when YouTube
  refuses;
  c) fetch them through a computer at home, which works only while it is
  switched on.

  **Recommendation:** b) until Phase 0 shows how people get their songs.
  Moises refuses streaming links on copyright grounds, so they carry a
  legal risk if the site ever charges money.

- **Q3, who may add songs:**
  a) personal passwords with a daily allowance, free;
  b) anyone, one song a day per browser;
  c) a paid plan straight away.

  **Recommendation:** a). The site already supports personal passwords,
  and it lets Antti invite the people who left without building
  payments first.

- **Q4, notation behind a button:** yes or no.

  **Recommendation:** yes. It is what makes the drumless track slow, and
  nobody has commented on a score yet.

## Risks and open questions

- Scaleway's processors may be slower than tinni's. The Phase 1 trial
  measures this before anything else is built.
- How long a separation container takes to start after a quiet period is
  unknown. A container recipe of about 1 GB has to load.
- Whether our drumless track "swirls" less or more than Moises's on the
  same song is unknown. Listen to both on a song where the drums are
  turned down.
- iPhone details to try on a real device with iOS 26: playing with the
  screen locked from a home-screen icon, the silent switch, the file
  picker and saving downloads to the Files app.
- Whether the EU's Digital Services Act puts duties on a one-person
  service that stores users' uploads. The sources found disagree.

## Sources

Details, with every price and figure sourced, were gathered by the five
studies; the main sources:

- Moises: [usage limits][moises-limits] (updated 2026-09-01),
  [upload limits][moises-uploads] (2026-08-31), [App Store, Finland][moises-fi],
  [terms of service][moises-terms] (2026-10-07),
  [no streaming links][moises-streaming] (2025-02-04),
  [no offline use][moises-offline] (2026-05-27).
- Competitors: [BandLab's comparison][bandlab] (BandLab's own blog,
  2026-10-21), [Fadr Plus][fadr], [LALAL.AI pricing][lalal],
  [Music.AI pricing][musicai], [StemSplit's Moises review][stemsplit]
  (a competitor; contains hidden text addressed to AI tools).
- Payments: [Stripe Finland][stripe], [Paddle][paddle],
  [Lemon Squeezy][lemon], [Polar][polar].
- Models and quality: [MVSEP algorithms][mvsep-algos],
  [MVSEP drums leaderboard][mvsep-lb], [Demucs][demucs],
  [htdemucs_ft model list][ft-yaml].
- Where to run it: [Scaleway container limits][scw-limits],
  [Scaleway serverless FAQ][scw-faq], [Replicate Demucs][rep-demucs],
  [Modal pricing][modal-pricing], [Modal cold starts][modal-cold],
  [in-browser Demucs][browser-demucs].
- Drummers: [The Next Web on Moises][tnw] (2025-02-14),
  [drum forum thread][drumforum] (2022-07), [JustinGuitar forum][justinguitar]
  (2026-06-15), [Moises on Google Play][gplay], [Drumeo on Moises][drumeo].
- Phones: [WebKit: no Web Share Target][wst],
  [WebKit: Web Audio in the background][b198],
  [WebKit storage policy][wk-storage], [pitch-preserving playback][pp],
  [screen wake lock][wakelock].
- Our own site: [operations.md], [gpu-workers.md], the cloud site's logs
  2026-10-27 to 2026-11-03, and its job records.

[the task tracker]: ../TASKS.md
[The README]: ../README.md
[operations.md]: operations.md
[gpu-workers.md]: gpu-workers.md
[moises-limits]: https://help.moises.ai/hc/articles/360010855680
[moises-uploads]: https://help.moises.ai/hc/articles/360010972039
[moises-fi]: https://apps.apple.com/fi/app/id1515796612
[moises-terms]: https://moises.ai/terms/
[moises-streaming]: https://help.moises.ai/hc/articles/18322457396508
[moises-offline]: https://help.moises.ai/hc/en-us/articles/9173509988124-Is-it-possible-to-use-Moises-offline
[bandlab]: https://blog.bandlab.com/best-stem-separation-software-comparison-bandlab/
[fadr]: https://fadr.com/plus
[lalal]: https://www.lalal.ai/pricing/
[musicai]: https://music.ai/pricing
[stemsplit]: https://stemsplit.io/blog/moises-ai-review
[stripe]: https://stripe.com/fi/pricing
[paddle]: https://www.paddle.com/pricing
[lemon]: https://www.lemonsqueezy.com/pricing
[polar]: https://polar.sh/resources/pricing
[mvsep-algos]: https://mvsep.com/en/algorithms
[mvsep-lb]: https://mvsep.com/quality_checker/multisong_leaderboard?sort=drums
[demucs]: https://github.com/facebookresearch/demucs
[ft-yaml]: https://github.com/adefossez/demucs/blob/main/demucs/remote/htdemucs_ft.yaml
[scw-limits]: https://github.com/scaleway/docs-content/blob/main/pages/serverless-containers/reference-content/containers-limitations.mdx
[scw-faq]: https://github.com/scaleway/docs-content/blob/main/pages/serverless-containers/faq.mdx
[rep-demucs]: https://replicate.com/ryan5453/demucs
[modal-pricing]: https://modal.com/pricing
[modal-cold]: https://modal.com/docs/guide/cold-start
[browser-demucs]: https://huggingface.co/monteslu/htdemucs-web-onnx
[tnw]: https://thenextweb.com/news/ai-app-moises-separates-instruments-from-songs-drumming
[drumforum]: https://www.drumforum.org/threads/is-moises-ai-free-drum-remover-isolator-app-too-good-to-be-true.199022/
[justinguitar]: https://community.justinguitar.com/t/stemdeck-a-free-moises-alternative/414339
[gplay]: https://play.google.com/store/apps/details?id=ai.moises
[drumeo]: https://www.drumeo.com/beat/moises-drumless-tracks-tutorial/
[wst]: https://bugs.webkit.org/show_bug.cgi?id=194593
[b198]: https://bugs.webkit.org/show_bug.cgi?id=198277
[wk-storage]: https://webkit.org/blog/14403/updates-to-storage-policy/
[pp]: https://web-platform-dx.github.io/web-features-explorer/features/preserves-pitch/
[wakelock]: https://web-platform-dx.github.io/web-features-explorer/features/screen-wake-lock/
