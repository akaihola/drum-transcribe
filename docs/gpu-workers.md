# GPU workers: processing songs on rented cloud GPUs

The pipeline runs fine on a laptop CPU, but the mdx23c variant takes ~10×
the song length there. A rented cloud GPU does a whole song in a few
minutes for well under €0.01. This doc covers the pieces that make that
work and how to run one, and (§6) the separation services that can make
the drums and drumless tracks instead. Skim the Overview; read a numbered
section only when working on that piece.

## Overview

```
laptop                          GHCR                    rented GPU host (Vast.ai)
deploy/Dockerfile.gpu  --push-> ghcr.io/akaihola/  --pull-->  container, onstart:
                                drum-transcribe-gpu        deploy/vast-worker.sh:
                                                             fetch song → run variants
cloud web app (Scaleway)                                          │
coordinator.py: rents, guards, ──rent/delete (Vast API)──>        │
syncs results into the page     <──results per variant── Scaleway bucket
                                                  drum-transcribe-results
laptop  <--rclone sync--  bucket
output/<song>/<version>/
```

Only the cloud web app rents (since 2026-10-03): every song submitted
through its form is a cloud job, and the laptop pulls finished results
with `rclone sync`. Since 2026-11-04 a rental is made only for work a
GPU has: the drums and drumless tracks when `SEPARATOR` is `vast` (the
default), and the notation when someone asks for it (§6). Local `output/` stays
canonical (git-committed, served by the laptop's review web app). The
bucket is transport; GPU hosts never see the repo, git, or any
credentials, only links to their own song's files (§3). How the web app
keeps a job going through closed pages, crashed hosts and container
restarts:
[gpu-resilience-handoff.md](gpu-resilience-handoff.md).

## 1. The image

`deploy/Dockerfile.gpu` → `ghcr.io/akaihola/drum-transcribe-gpu`
(public, so Vast hosts pull anonymously with no rate limits; ~8 GB
compressed; tags: `2026-11-04b` and `latest`, the same image since
2026-11-06, the stems-first worker whose drumless-only run also tracks
the beats; `2026-10-06`, the one before; `2026-11-04`, the same without
the beats, was never built). Since 2026-09-25 `latest` also contains MuseScore for the
.mscz export (see [notation-musescore.md](notation-musescore.md)).

Design decisions, each of which broke something before it was made:

- **Base `vastai/pytorch:2.11.0-cu128-...-py311` (pinned dated tag).**
  Vast's own base images are pre-cached on many hosts → cache-hit hosts
  only pull our ~4 GB of layers. Must be a **torch 2.11** tag: torchaudio
  is frozen upstream at 2.11 and its native library refuses to load
  against newer torch (the `-auto` tags run torch 2.14).
- **Python env is `/venv/main`**, not system python — that's where the
  base keeps torch. Everything installs and runs via
  `/venv/main/bin/...`.
- **The libraries are exactly `uv.lock`'s**, at its versions and
  checksums. The build turns the lock file into two lists: the PyPI
  packages, each checked, and ADTOF, which comes from GitHub at the
  lock's commit. Left out are torch, torchvision, torchaudio and
  setuptools: the base image has its own builds of these for the graphics
  card. The build then loads every library once, and stops if torch isn't
  2.11 with CUDA.
- **All models are baked in** (`/app/.cache`, `/app/.models`; ~600 MB:
  htdemucs, beat_this, MDX23C; ADTOF ships inside its package). They come
  from fixed addresses, and the build stops if one differs from
  `deploy/models.sha256`: a model file can make the software run any
  program, so a swapped file would be as bad as swapped code. Nothing is
  downloaded at start-up. Workers must run with **CWD `/app`** —
  `.models/` resolves relative to CWD.
- **It runs as root**, unlike the two cloud containers, because Vast's
  start command needs it. The rented machine works on one song, gets only
  that song's links, and is deleted afterwards.

Rebuild + push (layers ordered deps → models → code: the deps layer
needs only `pyproject.toml` and `uv.lock`, so code-only changes rebuild and
re-push only megabytes, because GHCR keeps the unchanged multi-GB
layers):

```bash
# only the files the image needs; the models are fetched by the build
rm -rf .build-ctx-gpu && mkdir -p .build-ctx-gpu/deploy
cp -a pyproject.toml uv.lock src .build-ctx-gpu/
cp deploy/Dockerfile.gpu deploy/vast-worker.sh deploy/models.sha256 .build-ctx-gpu/deploy/
TAG=YYYY-MM-DD  # a new one each time; then name it in coordinator.IMAGE
podman build -f .build-ctx-gpu/deploy/Dockerfile.gpu \
  -t ghcr.io/akaihola/drum-transcribe-gpu:$TAG \
  -t ghcr.io/akaihola/drum-transcribe-gpu:latest .build-ctx-gpu
podman push ghcr.io/akaihola/drum-transcribe-gpu:$TAG
podman push ghcr.io/akaihola/drum-transcribe-gpu:latest
```

Only the worker script is copied into the image from `deploy/`. Keep the
staged context limited to the files above: Cloudflare's local Wrangler cache
can contain your network's location. Before using the rebuilt image, check
that this prints nothing:

```bash
podman run --rm --entrypoint find ghcr.io/akaihola/drum-transcribe-gpu:$TAG /app -name '.wrangler*'
```

Pushing needs `podman login ghcr.io -u akaihola` with a *classic* GitHub
token that has `write:packages` (the login is lost on reboot; the `gh`
CLI's fine-grained token is refused: "does not match expected scopes").

The web app rents the dated tag named in `coordinator.IMAGE`, so a new
image goes live with the web app version that expects it, and the worker
(baked into the image) always matches its coordinator.

The recipe changed on 2026-12-28 (exact libraries, checked models). It was
tested on tinni with a small stand-in for the base image: all three
variants and the drums-only run worked on the processor with the network
off. The real base image, the graphics card and MuseScore weren't part of
that test, so after the next build try the image on one rented machine
before `coordinator.IMAGE` names it.

To check the laptop's own copies of the models against the same list, run
`sha256sum -c deploy/models.sha256` in the repository. A file the laptop
hasn't downloaded yet shows as missing, which is harmless; "FAILED" on a
file that is there means it isn't the one we tested.

Build and push the GPU image on atom. Check the upload speed before
pushing the multi-GB layers.

## 2. The worker

`deploy/vast-worker.sh`, baked into the image and started by the
instance's onstart command (`bash /app/deploy/vast-worker.sh`); no ssh.
The web app passes everything in the instance's env: `SONG`, `VERSION`,
`VARIANTS`, `GENERATION`, `RAW_BARS`, `CLAIM` (the rental's id),
`DEADLINE` (unix time) and `LINKS`, the link to the rental's list of
bucket links (§3); the host gets no bucket key. In order:

1. checks that torch sees the GPU (a host whose driver can't run the
   image's CUDA would otherwise compute on the CPU at GPU prices);
2. waits for `source.<ext>` to appear behind one of its links (the web
   app may still be fetching it), then downloads it, giving up if it
   runs below 200 kB/s for 20 s. That is the bucket speed test: a host
   whose route to Scaleway crawls (2–12 kB/s on 2026-10-01) gives up
   before any GPU work;
3. restores `beats_raw.json` and any `<variant>/onsets.json` from an
   earlier host, sets or clears `keep-raw-bars`;
4. if it has links for the drums and drumless tracks (only a version
   without them gets any), makes them (`drum-transcribe run --stems-only`,
   which also tracks the beats) and uploads their Opus copies and the beat
   grids before any notation stage. With
   `VARIANTS` empty (notation not asked for) the worker stops here;
5. per variant, unless `<variant>/done` already holds this generation:
   runs the pipeline, uploads every file on its list that is new or
   changed (the beat grids, the Opus copies of the Demucs stems and the
   variant's files; nothing else has a link), then writes
   `<variant>/done` with the generation;
6. on success, failure or the deadline (everything runs under
   `timeout`), deletes its own instance through Vast's API with the
   per-instance `CONTAINER_API_KEY`, up to three tries.

Its log goes to `<SONG>/<VERSION>/workers/<CLAIM>.log` every 60 s; the
page's progress bars read it. Every transfer (curl) has connect and idle
timeouts plus a total `--max-time`. Vast reruns onstart if it resumes
a stopped instance; every step above is repeatable and the deadline is
absolute.

## 3. Storage and credentials

- Bucket: `drum-transcribe-results`, Scaleway fr-par,
  endpoint `https://s3.fr-par.scw.cloud` (~€0.01/GB/month). Inputs go
  under `sources/<job>/` (the uploaded original, the published
  `source.<ext>`); results under `<song>/<version>/`.
- The web app and the laptop use a **dedicated scoped key** (IAM
  application `drum-transcribe-worker`, expires 2027-09-28), stored in
  the gitignored `.secrets.worker-s3.json` at the repo root. Since
  2026-10-03 its policy grants objects only
  (`ObjectStorageObjectsRead/Write/Delete` on project dallape), so it
  can't change the bucket's CORS, versioning or lifecycle rules. That
  also denies HeadBucket, so rclone needs `--s3-no-check-bucket`.
- **Rented hosts get no key** (since 2026-10-06). Before renting, the
  coordinator publishes the rental's link list
  `sources/<job>/<claim>.links`: one presigned link per object the
  worker may fetch or upload, all expiring 10 min after the rental's
  deadline (`coordinator._Job.links`). GET: the recording under
  each audio ending (it may not be there yet), the beat grid and hits an
  earlier host left. PUT: the two Opus tracks (`coordinator.STEMS`) while
  the version has none, the notation's files under the names the app
  expects (`coordinator.SHARED`, `RESULTS` per variant, done markers
  included) if notation was asked for, and the rental's own log. So a host can't read other songs,
  write any other name, touch another version's done markers or the
  anonymous-limit `created` markers, or delete anything. The list
  (≈45 links of ~340 characters) is too long for the instance's env,
  which holds only the link to it.
- Job records live in a second bucket, `drum-transcribe-jobs`, whose
  bucket policy admits only the web app's own key (IAM application
  `drum-transcribe-webapp`, objects only, expires 2027-09-28, gitignored
  `.secrets.jobs-s3.json`) and the owner's user id. The worker key is
  refused there (checked 2026-10-03), so a host can't touch job state.
- Pull finished results into the canonical tree, then commit them:
  `rclone sync s3:drum-transcribe-results output/ --exclude 'sources/**'`
  (configure rclone with the worker key, or use `, scw object` / any S3
  client).
- **The results stay untrusted.** A host still writes its own
  version's files, so their contents are its word, and a name in the
  bucket may come from anywhere — including names like
  `../../.bashrc` that try to escape the results folder and overwrite
  files on the laptop or in the cloud app. rclone blocks that by
  itself; the places that copy the bucket with boto3
  (`deploy/sync_bucket.py`, `coordinator.py` collecting results) check
  each name and skip anything landing outside the version folder. The
  pages list only names the app makes itself (`serve.NAME`,
  `checks/hostile-names.py`). Done markers count only when they name the
  generation in the trusted job record, and instance ids are taken only
  from Vast's own listing.

## 4. Renting a GPU (Vast.ai)

The cloud web app's coordinator (`src/drum_transcribe/coordinator.py`)
rents through Vast's REST API (`vast.py`; the `vastai` CLI exits 0 even
on HTTP errors, so its exit code proves nothing). Every rental is at the
fixed (on-demand) price, within the limit in §5. Each rental is labelled
`drum-transcribe/<job>/<claim>`; only that namespace is the coordinator's
to clean up, so manual rentals with other labels are left alone.

Rules, each paid for by a real failure:

- **Filter offers by `verified=true cuda_max_good>=12.9`** (the base
  image's CUDA), and still have the worker check `torch.cuda.is_available()`
  — one "verified reliable" host had a driver that couldn't run the
  image's CUDA (error 804) and torch silently fell back to CPU. The filter
  must match the base image's CUDA (12.9), not torch's build (cu128): a
  driver that stops at 12.8 makes the container try NVIDIA's
  forward-compatibility layer, which GeForce cards like the 3090 lack →
  error 804. Filtering on 12.8 let such a host (driver 570.86) through
  on 2026-09-28.
- **Pick randomly among the 5 cheapest offers** — cheapest-first kept
  re-renting the same host that never finished pulling the image. Hosts
  that failed in the past week are left out of the search itself:
  `machine_id notin [...]` for broken boxes and stuck pulls,
  `public_ipaddr notin [...]` for slow routes to the bucket (one site can
  hold several machines).
- **Rent at the fixed (on-demand) price, with `cancel_unavail`** (since
  2026-11-04). Bids were outbid between image load and container start:
  1.15× the floor often, and 7 of 12 October rentals even at 1.25×.
  A fixed-price rental can't be outbid; `cancel_unavail` makes Vast refuse
  (HTTP 410) an offer that can't start at once, instead of parking it as
  `stopped` while it bills storage.
- **Give up on an instance that won't run**: Vast says it is
  stopped/exited/unknown/offline or its status message reports an
  error, or it hasn't started running 15 min after renting (stuck
  pulling the image). A healthy rental (2026-09-25) spent its whole
  8.5 min pull as `loading`.
- **A scheduled DELETE guards every rental**: right after creating it,
  the coordinator asks Vast's own servers to delete it from its deadline
  on (`POST /api/v0/commands/schedule_job/`, hourly for a day).
  That covers a stuck image pull, a dead worker and a sleeping web app
  alike. Vast ran such hourly jobs a few seconds past a full hour, up to an
  hour before their start (2026-10-15: a guard starting at 17:00:01
  deleted a healthy rental at 16:00:12). So we ask for a start an hour and
  a second after the deletion we want: for a deadline of 16:19 the guard
  starts at 18:00:01 and should delete just past 17:00, so within about an
  hour of the deadline. Vast documents no rule, and this is not yet
  confirmed on a real rental:
  `checks/guard-rental.py` does that (gpu-resilience-handoff.md, "Guard
  timing"). Don't touch `min_of_the_hour`: a job whose minute was changed
  afterwards never ran. The guard is removed only once Vast no longer
  lists the instance.
- **Read Vast's answers by the rule in research B §2**: no answer or an
  HTTP error is "unknown", never "gone"; an instance is gone only when
  the listing no longer has it (twice in a row if it was never seen);
  a create without a clear answer is never repeated. Its label, then
  the account's audit log, tell whether it happened.

Manual rentals still work for debugging; label them anything not
starting with `drum-transcribe/`.

Manual steps, when debugging:

```bash
# find offers: 1×3090, reliable, fast downlink (fast image pull)
uv run vastai search offers \
  'gpu_name=RTX_3090 num_gpus=1 reliability>0.98 inet_down>500 rentable=true verified=true cuda_max_good>=12.9' \
  --type=bid -o 'dph_total'

# a link list for one song version, valid ATTEMPT + 10 min; prints LINKS
# (the recording goes to sources/<job>/source.<ext>, any job id)
uv run --with boto3 python -c 'import time, types; from pathlib import Path
from drum_transcribe import coordinator as c
rec = {"job": "<job>", "song": "<song>", "version": "<version>", "variants": ["adtof"]}
j = c._Job(types.SimpleNamespace(root=Path("output")), rec, None)
print(j.links({"claim": "manual", "deadline": time.time() + c.ATTEMPT}))'

# launch one song by hand (worker env: see deploy/vast-worker.sh header;
# DEADLINE = unix time)
uv run vastai create instance <OFFER_ID> \
  --image ghcr.io/akaihola/drum-transcribe-gpu:latest --disk 40 \
  --label manual-test --cancel-unavail \
  --onstart-cmd 'bash /app/deploy/vast-worker.sh' \
  --env '-e SONG=... -e VERSION=... -e VARIANTS=adtof -e GENERATION=1 -e RAW_BARS=0
         -e CLAIM=manual -e DEADLINE=... -e LINKS=...' \
  --bid_price 0.15

uv run vastai show instances            # watch status
uv run vastai logs <INSTANCE_ID>        # onstart output; the worker's own log
                                        # is workers/<CLAIM>.log in the bucket
uv run vastai show scheduled-jobs       # the web app's deletion guards
uv run vastai destroy instance <ID>     # ALWAYS destroy when done —
                                        # stopped instances still bill storage
```

Lessons from the first test run (2026-09-20, $0.04 total):

- `--onstart <file>` upload silently did NOT deliver the script (only
  Vast's stub arrived), which is why the worker script is baked into the
  image and launched with `--onstart-cmd`.
- `--env` values reach the container correctly, presigned URLs included.
  But if you ever copy env into a shell file manually, quote the values —
  presigned URLs contain `&`.
- Fallback when onstart misbehaves: `vastai attach ssh <ID> "$(cat
  ~/.ssh/id_ed25519.pub)"`, then ssh in (`vastai ssh-url <ID>`), env is in
  `/proc/1/environ`, run `bash /app/deploy/vast-worker.sh` by hand.
- GPU timings: both variants of a 4-min song ≈ 5 min total; mdx23c alone
  ≈ 1 min (vs ~40 min on the laptop CPU).

Timed run (2026-09-25, 4.6 min song, all 3 variants, RTX 3090 at
$0.152/h, 20 min wall clock, **$0.033**):

| step | time |
|---|---|
| image pull (host at 861 Mbit/s) | 8.5 min |
| GPU check + fetching the recording | 20 s |
| adtof: Demucs 20 s, beats 25 s, ADTOF 36 s | 1.4 min |
| mdx23c: MDX23C split 36 s, onsets 12 s | 0.9 min |
| fused: ADTOF 13 s, refining 7 s | 0.4 min |
| uploads to the bucket (after each variant) | 4 + 2 + 2 min |
| syncing results to the laptop | 40 s |

The GPU work itself is under 3 min; the per-variant uploads (~110 MB
in total, mostly WAVs) took 8 min at this host's upload speed, and
the image pull another 8.5. The progress bars' GPU estimates
(`progress.py`) come from this run. Since 2026-10-03 the stems go up as
Opus, about a quarter of those bytes.

A paused or lost host is safe: the worker's caches and per-variant uploads
let the next host carry on where the last one stopped.

## 5. Costs (2026-09 figures, limits from 2026-10-03)

| item | cost |
|---|---|
| RTX 3090 | fixed price, taken up to $0.18/h with the disk (until 2026-11-04 bids at 1.25× the $0.09–0.15/h floor) |
| one song, all 3 variants | **$0.02–0.03 all-in** (measured, see below) |
| GHCR public image | €0 (storage and bandwidth free) |
| bucket storage | ~€0.01/GB/month; a song's results ≈ 50 MB |
| cold start | ~1–3 min on a cache-hit host, up to ~10 min otherwise |

Measured billing (`vastai show invoices`, 2026-09-20/21 test campaign).
A Vast invoice line has three parts: **GPU** (billed only while the
container runs), **storage** (billed for the instance's whole lifetime —
including while pulling the image, stopped, or outbid; the 40 GB disk
runs $0.007–0.05/h depending on host), and **upload/download**
(~$0.001/job at our volumes). The two successful production-path runs:

| run | GPU time | GPU | storage | net | total |
|---|---|---|---|---|---|
| 10-min song, 3 variants + image pull | 0.16 h @ $0.167 | $0.027 | $0.002 | $0.001 | **$0.030** |
| 3-min song, 3 variants + image pull | 0.10 h @ $0.135 | $0.014 | $0.005 | — | **$0.019** |

Failure economics, from the same campaign (13 instances, ~$0.25 total —
the hardening rules in §4 exist to keep these rare):

- A host stuck pulling the image, or outbid before start, bills
  **storage only** ($0.003–0.03) — annoying, not scary.
- A host with a broken CUDA driver is the worst case: it *processes*, on
  CPU, slowly, billing GPU rate for garbage throughput ($0.02 for one
  half-finished job). The post-ssh `torch.cuda.is_available()` check now
  catches this in seconds (~$0.001).
- (The idle watchdog of that time is gone; deadlines and the deletion
  guard below replace it.)

Limits the web app enforces (`coordinator.py`, decided 2026-10-03):

- offers up to **$0.18/h** with the disk (plus our own ~0.2 GB of
  transfers on hosts that bill bandwidth); while none is cheaper, the
  job waits;
- **5 rentals per generation** of a version, **30 per UTC day** in all;
- a rental must be running 15 min after it was rented, and its worker
  stops and deletes the instance 30 min after it was rented.

What one rental can cost at $0.18/h: a normal song 2–4 ¢; a host that
never finishes loading the image < 1 ¢ (disk only); a host that hangs
while running ~7 ¢ (its worker deletes it at the deadline). In the rare
worst case the worker can't delete it while the site sleeps, and it runs
until Vast's scheduled DELETE, about an hour past the deadline: ~28 ¢,
and ~18 ¢ more for each hour that DELETE is late or fails.
A day of nothing but such failures could reach 30 × 28 ¢ ≈ $8 in
theory; realistic failure days stay around a dollar. Measured on
2026-10-03: 2.2 ¢ for a 4.6-min song on one host, 3.3 ¢ for a song whose
first two hosts were killed on purpose.

Alternatives considered and rejected on price or fit for the notation:
Scaleway serverless CPU (adtof-only viable at ~€0.03/song, mdx23c
~2 h/€0.60; the separation alone fits it, §6), managed L4 at
€0.79/h (fine for batches, ~9× spot price), hosted APIs (Music.AI,
Klangio: $0.40–3.60/song, black boxes — no intermediates for the review
loop).

## 6. Separation services (`SEPARATOR`)

The drums and drumless tracks are what most people wait for
([drumless-first-study.md](drumless-first-study.md)), and they need no
rented GPU. The cloud web app's env var `SEPARATOR` chooses who makes
them (decided 2026-11-04, task 25):

| `SEPARATOR` | Where the tracks are made |
|---|---|
| `vast` (default) | the rented GPU, first thing (§2 step 4), on its own rental if no notation was asked for |
| `scaleway` | `deploy/separator.py` as a Scaleway serverless container, ordinary processors |
| `modal` | the same service as a Modal web endpoint on a T4 GPU (`deploy/modal_separator.py`) |
| `replicate` | Replicate's hosted htdemucs (`ryan5453/demucs` v1.0.0, version id in `REPLICATE_VERSION`) |

The progressive-playback release adds optional paired AAC pieces on
Scaleway and Modal. It finds and uploads the beat grid first, then publishes
one continuous encoding of each track in pieces while Demucs works. The
original remains the player's clock and fallback. Vast and Replicate keep
their existing whole-track behavior. The final Opus tracks still arrive in
the same place and are used for downloads and later visits.

The optional `stream` request member contains a random attempt ID, a
manifest upload link and an array of upload links for each track. The
manifest is uploaded only after both pieces exist. The web coordinator
collects progress every ten seconds while separation is running and accepts
pieces only from the latest attempt. Upload grants and request size are
bounded; a recording whose duration was underestimated still gets complete
tracks even after its piece grants run out. See [early playback protocol].

Our service has one contract on both platforms: `POST` with
`Authorization: Bearer $SEPARATOR_TOKEN` and the JSON
`{"source": …, "drums": …, "no_drums": …, "beats": …}`, four presigned
links (fetch the recording; upload `stems/htdemucs/source/drums.ogg`,
`no_drums.ogg` and `beats_raw.json`; `beats` is optional). It runs Demucs
with the project's options (htdemucs, two stems, `--other-method add`).
Then beat_this (`final0`, no DBN, as `beats.track_beats`) finds the beats
and barlines in the recording and the service uploads them in the
project's `beats_raw.json` shape (4.2 s for a 192 s song on tinni's
processor, 2026-11-04), before the tracks: the coordinator takes a job as
finished once the tracks are in and doesn't look again. A failure there
only leaves the song without a grid. Last it encodes both tracks as Opus
with ffmpeg (48 kHz, 220 kbit/s, like the project's own copies) and
uploads them. It answers `{"seconds": N}` once all is up; a failure answers 500 with what went wrong. It holds no
bucket key. It sits behind the platform's own access check, so a stranger
can't even start an instance: a private Scaleway container (`X-Auth-Token`,
an IAM key) or Modal's proxy auth (`Modal-Key`, `Modal-Secret`); the web
app sends those from `SEPARATOR_HEADERS`. Itself it refuses to start
without a token, checks the token before reading a request's body, takes
at most 512 KiB of it, gives a client 60 s to send it, runs one separation
at a time and answers health checks (GET) meanwhile. Its image has torch, Demucs,
beat_this and ffmpeg only, not the notation software. Modal ends an HTTP request at 150 s with a redirect that the
client follows (Python's urllib follows four, so 12.5 min in all); a T4
needs seconds for a song. For `replicate` the web app itself calls the
API with `REPLICATE_API_TOKEN`, downloads the FLAC tracks, makes them
Opus with ffmpeg (the web image has it) and uploads them through the same
links (`src/drum_transcribe/split.py`). Its token goes only to Replicate's
own hosts (`api.replicate.com`, `replicate.delivery`), never past a
redirect to another host. The model's `isolate_stem` answers `drums` and
`no_drums` (the sum of the other stems, as `--other-method add`; checked
in its `unblend/api.py`); any other shape fails the job at once. It makes
no beat grid, so with `replicate` a version without notation has no bars,
loop, click or count-in on the phone.

The coordinator copies the beat grids with the tracks, before any
notation; a rented host's link list puts the grids before the tracks, so
its worker uploads them first too. A service sends only `beats_raw.json`; the web app then writes
`beats.json` from it (barlines straightened unless the version keeps raw
bars) and mirrors that to the bucket.

How the coordinator runs it (`coordinator._Job.split`):

- Once the recording is published, one call at a time in a thread of
  its own, so the once-a-minute loop never waits on it; the thread wakes
  the loop when it ends.
- At most `SPLIT_TRIES` (3) calls per generation, each counted in the
  job record (`splits`, with its start time) before it starts, so a
  container restart can't retry forever; then the job fails with
  "could not make the drumless track on <backend>: <the last error>",
  shown on the page, and **Try again** starts a new round. A refusal
  (HTTP 4xx but 408/429) or a Replicate answer without the two tracks
  fails the job at once: another paid call couldn't help. These messages
  name the backend only; links in them are masked, since the page and its
  log are public.
- A call that said the tracks are up is not repeated while the bucket
  listing doesn't show them yet; only if they still aren't there after
  `SPLIT_WAIT` (10 min) does the next try start.
- The tracks count as done once both objects are in the bucket (each
  upload is whole or absent) and newer than the job, so tracks of a
  deleted version of the same name are not adopted; a call cut short by a
  restart that still uploads them counts too. The coordinator then copies them into the page
  at once, whoever made them, and records when (`stems`). With `vast`, it
  looks every 10 s instead of every minute while a rental may upload them.
- Notation, when asked for, starts after a service's tracks are in: one
  rental for the three variants, whose worker gets no links for the
  tracks, so it can't replace them. Rentals for the tracks alone (with
  `vast`) and for the notation count apart: each gets its five tries.
- For measuring the 2.5-minute goal: the record's `created` (submitted),
  `splits[].started` and `stems` (tracks in); the version's log has
  "drums and drumless track ready" with "N s after submitting", and the
  service's own time ("scaleway made the tracks in N s").

Measured on tinni (2026-11-04, the generated 192 s test song, real
Demucs, the service on localhost with a stand-in bucket): 70.1 s per
request on 12 logical processors, of which Demucs and the encoding took
about 68 s and the two uploads 2 s; 86.6 s pinned to 6 logical processors
(3 cores with their hyperthreads, a stand-in for Scaleway's 6 vCPUs).
Scaleway's own speed,
start-up and the full trip from a phone are still to be measured there
(task 25's "Done when").

[early playback protocol]: webapp.md?f#early-drumless-playback
