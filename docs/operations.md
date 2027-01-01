# Running on atom (NixOS laptop)

## The server

Runs as a systemd user service (survives agent sessions):

```bash
systemctl --user status|restart drum-transcribe
```

Unit: `~/.config/systemd/user/drum-transcribe.service`, runs
`uv run drum-transcribe serve output --port 8765` in the repo.

On NixOS, the service also needs
`LD_LIBRARY_PATH=/run/current-system/sw/share/nix-ld/lib` to load NumPy's
native libraries. The `nix-libraries.conf` drop-in in the unit's `.service.d/`
directory sets this with `Environment="LD_LIBRARY_PATH=/run/current-system/sw/share/nix-ld/lib"`
under `[Service]`. Without it, the server exits before opening its port with
`libstdc++.so.6: cannot open shared object file`. This missing setting was
already causing a restart loop when investigated on 2026-10-03.

**A restart can silently do nothing:** a `drum-transcribe serve` started by
hand keeps port 8765, so the unit crash-loops on `Address already in use`
while the old process goes on answering — and `systemctl --user is-active`
still prints `active` during the auto-restart window, so it looks fine. When
a change has to be live, check who owns the port: `ss -tlnp | grep 8765`
should name the unit's PID (`systemctl --user show -p MainPID
drum-transcribe`). Otherwise kill the stray process and restart. Found on
2026-09-21, when a security fix looked deployed but an orphan from the
previous evening was still serving the code it fixed.

**Claude Code sandbox note:** each Bash command gets its own network
namespace, so a server started inside the sandbox is unreachable from
anywhere else — start/restart it with sandbox disabled (or via systemctl).
Same reason `curl 127.0.0.1:8765` from a sandboxed command can't reach an
unsandboxed server.

## Network access

- The laptop's firewall, VPN setup, and LAN addresses are deliberately not
  documented here. When the server must be reachable from another machine
  (port 8765), ask the user — only they can open firewall ports or share
  the current address.

## Caches and heavy downloads (all gitignored)

- `.cache/torch` (Demucs + beat_this checkpoints), `.cache/hf`, `.cache/uv`.
  Sandbox blocks `~/.cache/torch` — the pipeline is always run with
  `TORCH_HOME`/`HF_HOME`/`XDG_CACHE_HOME` pointing into the repo
  (`ingest._env()` does this for web-started jobs).
- `.models/` — MDX23C checkpoint (417 MB), shared across projects.

## Misc

- `uv sync` inside the sandbox: `CC=$(readlink -f $(which gcc))` — the
  default `cc` is an sccache wrapper that can't start its server there.
- MuseScore conversion: see [notation-musescore.md](notation-musescore.md);
  never use `, mscore` (ambiguous package). The CLI command comes from
  `MUSESCORE_CMD` (default `musescore`); until MuseScore is installed
  properly it is set to `, musescore` in the systemd drop-in
  `~/.config/systemd/user/drum-transcribe.service.d/musescore.conf`
  (export the same var for manual pipeline runs).
- GPU: none locally; user has rental accounts and has pre-approved renting
  one when a workload genuinely needs it (batch/mdx23c-heavy work).
- Timings on this 16-core CPU: Demucs ≈ 0.4× song length, ADTOF seconds,
  MDX23C ≈ 10× song length.

## Practice memory

Drummers returning to the same browser and site address get their saved
song versions and practice settings. These small records live in the
browser, not with the audio on the server. The address includes scheme,
host and port: the public custom domain, Scaleway's direct address and a
local server do not use the same records. An invite grants creation access;
it does not sync or recover practice settings. Private sessions and clearing
site data can lose this memory. Do not clear storage to diagnose missing songs.

The Home Screen manifest opens `/` on the current site and uses the same
player code. Antti confirmed Android Home Screen remembering on November 6,
2026; his iPhone 15 Home Screen app lost songs/settings on November 8.
The cause is unverified. Do not assume Safari tabs and the installed app
share storage. A useful device observation opens an existing song, changes
its speed, returns to Your songs, then closes and reopens the same Home
Screen app; record which step first loses the song or speed. No new song
or storage reset is needed.

[WebKit's storage policy] documents best-effort storage, possible eviction
under storage pressure and failed writes when space runs out. Its statement
that Home Screen apps have the same quotas as browser apps does not establish
that they share data. The policy was checked on November 10, 2026; it does
not identify the cause on Antti's iPhone. No account or sync system exists.

[WebKit's storage policy]: https://webkit.org/blog/14403/updates-to-storage-policy/

## Cloud test deployment (Scaleway Serverless Containers)

A read-only copy of the review web app runs in Scaleway's cloud so it can be
viewed from anywhere without the laptop being on:

- URL: https://plokkaus.vempai.men/ — a custom domain (CNAME `plokkaus` in the
  Cloudflare `vempai.men` zone, **proxied**, pointing at the container's own
  Scaleway address). Browsers get Cloudflare's certificate; Cloudflare talks
  to Scaleway over HTTPS, where Scaleway's own certificate for the domain
  still lives. That certificate is valid and renews itself behind Cloudflare
  (last on 2026-11-19), so Cloudflare should check it: SSL mode "Full
  (strict)"; plain "Full" accepts any. The zone's own setting would also
  concern its other sites, so set it for this one: dashboard, `vempai.men` →
  Rules → Overview → Create rule → Configuration Rule, matching hostname
  equals `plokkaus.vempai.men`, setting SSL: Strict, Deploy.
  The container's own address still answers, past Cloudflare's loading page and
  scanner block. It has the same passwords and rules, so it isn't a way
  around those. It isn't written here;
  `, scw container container list region=fr-par --profile drum-transcribe`
  shows it.
- Loading page: the Cloudflare Worker `plokkaus-front`
  (`deploy/cloudflare/`, design in [loading-page-plan.md](loading-page-plan.md))
  answers page loads that the container doesn't answer within 2.5 s with a
  "Starting up…" page that reloads itself once the app is up. Routes:
  `plokkaus.vempai.men/*` → the Worker (`"request_limit_fail_open": true`),
  `plokkaus.vempai.men/api/*` → no Worker, so the once-a-second polls
  don't count against the free plan's 100 000 Worker requests a day. Both
  are made through the Cloudflare API (`POST /zones/<zone>/workers/routes`
  with the main token), not in `wrangler.toml`: wrangler re-creates the
  routes listed there on every deploy, with fail open off (seen
  2026-10-06). Deploy after editing — that file's token can only upload
  Workers (Account → Workers Scripts → Edit). Run this on tinni, which has
  the file. On atom, Cloudflare gave no answer on 2026-12-31, and it isn't
  known if the file is there:
  `cd deploy/cloudflare && set -a && . ../../.secrets.cloudflare-worker.env && set +a && npx wrangler@4 deploy`.
  **Off switch:** set the `plokkaus`
  DNS record back to "DNS only"; the site then works exactly as before,
  without the loading page. Proxying caps request bodies at 100 MB (free plan),
  so bigger uploads fail with 413; the app has the same limit of its own.
- Scanner block: the WAF custom rule "Block scanner probes" (dashboard:
  `vempai.men` → Security → WAF → Custom rules, action Block) answers
  probes for secret files, PHP and WordPress with a 403 from Cloudflare,
  before the Worker, so they never wake the container. Before it, 8 of the
  68 container starts in the week to 2026-10-06 were woken by such probes
  alone. Expression (the free plan has no regex):
  ```
  http.host eq "plokkaus.vempai.men" and (
    (http.request.uri.path contains "/." and not http.request.uri.path contains "/.well-known/")
    or http.request.uri.path contains ".env"
    or http.request.uri.path contains ".php"
    or http.request.uri.path contains "/wp-"
  )
  ```
  Nothing the app serves matches (its names are `[a-z0-9-]+`; all 277
  matches in that week's request log were 404s). `/.well-known/` stays
  open for Scaleway's certificate renewal. Scans that also load `/` still
  wake the container, as do requests to the `*.scw.cloud` endpoint, which
  skip Cloudflare.
- What it is: the same web pages as the local server, serving whatever is in
  the `drum-transcribe-results` bucket (see [gpu-workers.md](gpu-workers.md)).
  Local (in-container) processing does not work — the image has no ML
  dependencies — so every song or version added there is a cloud job: the
  request saves a job record and returns, and the coordinator thread
  (`coordinator.py`) fetches the recording, has the drums and drumless
  tracks made where `SEPARATOR` says (below, "Separation service"), rents
  a Vast.ai instance for the notation if "Also make the drum notation"
  was ticked (now or later), and collects the results (see
  [gpu-workers.md](gpu-workers.md) and
  [gpu-resilience-handoff.md](gpu-resilience-handoff.md)).
  New songs are limited and changing existing results (feedback, meter
  switch, "Try again", deleting) needs a password, via the secret env vars
  `CREATE_PASSWORDS`/`TOKEN_SECRET` (see [webapp.md](webapp.md) →
  Throttling, and Passwords below). Uploads and direct-download links
  work there. YouTube links are refused at once with advice to upload
  the song's sound and a pointer to the phone guide
  (`/guide/youtube-android`): YouTube refused the container's own
  requests as a bot's (2026-10-14), and the route through Dallapé was
  retired on 2026-12-21 ([webapp.md](webapp.md) → Fetching a new
  version); the image has no yt-dlp. Google Drive
  links are refused at once with advice to upload the file (no gdown in
  the image). Links must point
  to public http(s) addresses — on this deployment `check_url` resolves
  the host and refuses private ones ([webapp.md](webapp.md) → Fetching a new
  version), so a visitor can't read the container's own network back out of
  `/files/…`.
  Nobody needs to keep the page open: the container keeps full CPU
  between requests and scales to zero ~17 min after the last one
  (measured 2026-10-01, see gpu-resilience-handoff.md → Test results).
  The coordinator works while the container is up and, after it sleeps,
  carries on at the next visit (the start of every container runs a
  pass). A rented machine meanwhile finishes on its own and deletes
  itself; if that fails, Vast deletes it by the scheduled DELETE the web
  app set up, with no container needed. Job state, the version's log
  and the results are all in buckets, so nothing is lost when the
  container sleeps. Remaining gap: if the container dies between renting
  a machine and setting up its scheduled DELETE (a second or so), only
  the machine's own worker deletes it (at its deadline) until the next
  visit; a machine stuck loading the image never starts its worker and
  bills storage (~1 ¢/h) until someone visits.
- The song list on phones: `PHONE_SONGS` in `deploy/Dockerfile`.
  `mine-first` (the default, Antti's choice of 2026-11-04) shows a
  phone's own songs first and everyone's below; `mine` shows a phone only
  its own songs. Computers always show everyone's. To switch, change that
  `ENV` line and rebuild and redeploy the web image ("How it's built").
- Passwords: anonymous visitors together get `THROTTLE_MAX` (default 3)
  new songs per `THROTTLE_HOURS` (default 24; both optional plain env
  vars). Each invited person gets their own password, with their own
  allowance per the same window; Antti's own entry has none. Entries are
  comma-separated in `CREATE_PASSWORDS`: `salt:scrypt-hex` (no limit) or
  `salt:scrypt-hex:N` (N new songs per window).
  `uv run drum-transcribe hash-password --daily 5` makes a passphrase, its
  entry and its invite link (`https://plokkaus.vempai.men/#invite=…`;
  `--site` for another address); without `--daily` the entry has no
  limit. The part after `#` never reaches the server or its logs; the
  front page hands it to `/api/unlock` once and removes it from the
  address. Adding or changing
  an entry's `:N` keeps that person's browsers unlocked (the cookie
  depends on the salt only); deleting the entry locks them out. The values
  live in the gitignored `.secrets.throttle.env` at the repo root on atom
  (a shell file, so a `#` comment line can say whose entry starts with
  which salt); TOKEN_SECRET must stay fixed there — changing it revokes
  every bypass cookie.
- Secrets: **`scw container container update secret-environment-variables.*`
  REPLACES the container's whole secret map** — always pass all thirteen
  secrets in one update, or startup crashes on the missing S3 keys
  (learned 2026-09-21). The first seven (2026-10-03): `S3_ACCESS_KEY`/
  `S3_SECRET_KEY` (worker key, `.secrets.worker-s3.json`),
  `JOBS_ACCESS_KEY`/`JOBS_SECRET_KEY` (the web app's own key for the
  job-record bucket, `.secrets.jobs-s3.json`), `VAST_API_KEY`
  (`~/.config/vastai/vast_api_key`), `CREATE_PASSWORDS`, `TOKEN_SECRET`;
  since 2026-11-04 also the six separation settings from
  `.secrets.separator.env` (below, "Separation service": `SEPARATOR`,
  `SEPARATOR_URL`, `SEPARATOR_TOKEN`, `SEPARATOR_HEADERS`,
  `REPLICATE_API_TOKEN`, `REPLICATE_VERSION`). Two of those aren't secret,
  but plain env vars have a map of their own that an update would replace
  just the same. A new secret joins the same command as a fourteenth pair.
  The block below uses `secret-environment-variables.KEY=value`: atom's
  scaleway-cli 2.60.0 rejected `.N.key`/`.N.value`, and this block set
  all thirteen on 2026-11-06 (check `, scw container container update
  --help` on another version). The update redeploys the container by
  itself, so push a new web image *before* it; a `redeploy` right after
  it is refused with "transient state error … updating" (2026-11-06).
  `deploy/container-start.sh` writes the worker key into
  `.secrets.worker-s3.json` for the bucket code; the rest is read from
  the environment. The update, from the repo root on atom, all read from
  their files:
  ```bash
  set -a; . ./.secrets.throttle.env; . ./.secrets.separator.env; set +a
  C=9a37c1c8-6bf7-4a65-bee0-44db504fd1d3
  , scw container container update "$C" region=fr-par --profile drum-transcribe \
    secret-environment-variables.S3_ACCESS_KEY="$(, jq -r .access_key .secrets.worker-s3.json)" \
    secret-environment-variables.S3_SECRET_KEY="$(, jq -r .secret_key .secrets.worker-s3.json)" \
    secret-environment-variables.JOBS_ACCESS_KEY="$(, jq -r .access_key .secrets.jobs-s3.json)" \
    secret-environment-variables.JOBS_SECRET_KEY="$(, jq -r .secret_key .secrets.jobs-s3.json)" \
    secret-environment-variables.VAST_API_KEY="$(cat ~/.config/vastai/vast_api_key)" \
    secret-environment-variables.CREATE_PASSWORDS="$CREATE_PASSWORDS" \
    secret-environment-variables.TOKEN_SECRET="$TOKEN_SECRET" \
    secret-environment-variables.SEPARATOR="$SEPARATOR" \
    secret-environment-variables.SEPARATOR_URL="$SEPARATOR_URL" \
    secret-environment-variables.SEPARATOR_TOKEN="$SEPARATOR_TOKEN" \
    secret-environment-variables.REPLICATE_API_TOKEN="$REPLICATE_API_TOKEN" \
    secret-environment-variables.REPLICATE_VERSION="$REPLICATE_VERSION" \
    secret-environment-variables.SEPARATOR_HEADERS="$SEPARATOR_HEADERS" \
    > /dev/null && echo "secrets updated"
  , scw container container get "$C" region=fr-par --profile drum-transcribe -o json \
    | , jq -r '.status, (.secret_environment_variables | keys | "\(length) secrets: \(join(" "))")'
  ```
  The last command shows the names only (the values stay hidden): all
  thirteen, and `updating` until the redeploy it started is `ready`. Only
  when no secret changed does a new web image need the last command under
  "How it's built".
- Data: at every container start, `deploy/sync_bucket.py` downloads the
  bucket into `/app/output` before the server starts, except audio files
  (MP3/FLAC/Opus, ~95 % of the bytes): those become empty stand-ins, and the server
  answers requests for them with a redirect to a 12-hour bucket download
  link, so the audio streams straight from the bucket (boto3; credentials come
  from container env vars `S3_ACCESS_KEY`/`S3_SECRET_KEY` — the worker's
  restricted key, set as secret env vars on the container, never baked into
  the image; `S3_ENDPOINT`/`S3_REGION`/`S3_BUCKET` are plain env vars).
  The page's recording panel reads that audio with `fetch()`, so the bucket
  has a CORS rule (set 2026-09-30 with the `drum-transcribe` profile's key)
  allowing GET/HEAD from `https://plokkaus.vempai.men` and the container
  endpoint only. Without it every player on the cloud site fails to load.
  Check it with boto3 `get_bucket_cors` on `drum-transcribe-results`.
  Rented GPU hosts can put anything in that bucket, so the sync skips any
  object whose name would write outside `/app/output` (gpu-workers.md §3).
  The container scales to zero when idle, so each cold start re-syncs
  (~20 MB without audio; with audio it was 550 MB and ~70 s). The log line
  `container starting` marks when our start script begins — its gap to the
  first request is Scaleway's own start-up time. Measured cold start
  2026-09-25: 23 s in total = Scaleway 2.8 s + start script and sync 18.7 s
  + server start 1.5 s. The same script takes ~6 s on gogo at 0.5 CPU, so
  most of the 18.7 s is the throttled or cold serverless environment. Logs: Scaleway Cockpit,
  queried with the read-only token in `.secrets.cockpit-logs.json`
  (Loki API: `curl -G -H "Authorization: Bearer $SECRET_KEY"
  "$LOGS_URL/loki/api/v1/query_range"
  --data-urlencode 'query={resource_type="serverless_container"}'`).
  That query also returns the project's other container: each line is
  JSON, so keep those whose `resource_instance` contains `-webapp`.
  `LOGS_URL` is the address of the logs data source, in Scaleway's console
  under Cockpit → Data sources.
  New results appear after the next cold start (or a `redeploy`) — no image
  rebuild needed for data.
- How it's built (code changes only): `deploy/Dockerfile` — a slim Python
  image with just the web app code. Built and pushed on atom (fast home
  uplink since 2026-09-24; gogo is no longer needed). It installs the two
  libraries the web app needs (the group `web` in `pyproject.toml`) at the
  exact versions in `uv.lock` and refuses a download whose checksum
  differs. The app runs as an ordinary user (`app`), who can write only its
  own `output/` and key file, not the program. Stage a small
  context — the repo root has no ignore file, so `.` would send the
  caches and `output/` too:
  ```bash
  rm -rf .build-ctx-web && mkdir -p .build-ctx-web/docs
  cp -a pyproject.toml uv.lock src deploy .build-ctx-web/
  cp docs/style-guide.html .build-ctx-web/docs/
  podman build -f .build-ctx-web/deploy/Dockerfile -t rg.fr-par.scw.cloud/drum-transcribe/webapp:test .build-ctx-web
  , scw registry login program=podman --profile drum-transcribe  # login is lost on reboot
  podman push rg.fr-par.scw.cloud/drum-transcribe/webapp:test
  rm -rf .build-ctx-web
  , scw container container redeploy <container-id> --profile drum-transcribe
  ```
  Afterwards `checks/live-site.py` (how-to in its docstring) opens the live
  site in Chromium at computer and phone size and plays every kind of sound
  there. It changes nothing.
- Scaleway resources (profile `drum-transcribe`, region fr-par): registry
  namespace `drum-transcribe`, containers namespace `drum-transcribe`,
  container `webapp` (id 9a37c1c8-6bf7-4a65-bee0-44db504fd1d3, 1 GB RAM,
  500 mvCPU, scales to zero when idle — costs nothing while unused,
  as long as no open page is polling it; see
  [musescore-plugin.md](musescore-plugin.md) on the `/api/seek` poll).
  Buckets `drum-transcribe-results` and `drum-transcribe-jobs` (the job
  records; its bucket policy lists only the IAM application
  `drum-transcribe-webapp` b66ac1ed-… and the owner's user id. Anyone
  else, the worker key included, is locked out; check it with boto3
  `get_bucket_policy` using the main key). IAM applications
  `drum-transcribe-worker` (policy `drum-transcribe-worker-s3`) and
  `drum-transcribe-webapp` (policy `drum-transcribe-webapp-s3`), both
  objects-only on project dallape.

## Separation service (the drums and drumless tracks)

Since 2026-11-04 the cloud site's `SEPARATOR` chooses where the drums and
drumless tracks are made ([gpu-workers.md](gpu-workers.md) §6): `vast`
(the default and the value when unset: the rented GPU, as before),
`scaleway` (our service on Scaleway's ordinary processors), `modal` (the
same service on a Modal T4 graphics card) or `replicate` (Replicate's
hosted Demucs). Our service also finds the song's beats and barlines
(beat_this, a few seconds; its image holds the model), which the phone
player needs for bars, loops and the click; Replicate's doesn't, so with
`replicate` songs without notation have none. The settings live in the gitignored
`.secrets.separator.env` at the repo root on atom and reach the web
container through the secret update above; a value the chosen backend
doesn't use can be `none`:

| variable | value |
|---|---|
| `SEPARATOR` | `vast`, `scaleway`, `modal` or `replicate` |
| `SEPARATOR_URL` | the `scaleway` or `modal` service's address, ending in `/` |
| `SEPARATOR_TOKEN` | a long random string the web app and the service share |
| `SEPARATOR_HEADERS` | the platform's own access check, a JSON object: `{"X-Auth-Token": "…"}` (Scaleway), `{"Modal-Key": "wk-…", "Modal-Secret": "ws-…"}` (Modal) |
| `REPLICATE_API_TOKEN` | Replicate's API token |
| `REPLICATE_VERSION` | the 64-character id of `ryan5453/demucs` v1.0.0 (short id `ff5ad47d`) |

Make the file once, from the repo root on atom:

```bash
cat > .secrets.separator.env <<EOF
SEPARATOR=vast
SEPARATOR_URL=none
SEPARATOR_TOKEN=$(python3 -c 'import secrets; print(secrets.token_hex(32))')
SEPARATOR_HEADERS='{}'
REPLICATE_API_TOKEN=none
REPLICATE_VERSION=none
EOF
```

**Scaleway** (container `separator` in the `drum-transcribe` namespace):
the largest processor size, since the split's speed follows the
processors (tinni: 70 s on 12 logical processors, 87 s on 6, 2026-11-04);
it needs 1.7 GB of memory. The limits page allows 70–6000 mvCPU and
128–12 228 MB per container; if Scaleway refuses the pair below, take the
largest processor size its console offers with at least 4096 MB. The
image is 1.9 GB unpacked (torch, Demucs, beat_this, ffmpeg, their
weights; measured on 2026-12-28), over Scaleway's recommended 1 GB, so a
cold start may take a while: measure it. Its libraries come from the
group `separator` in `pyproject.toml`, at `uv.lock`'s versions and
checksums. The model files come from fixed addresses, and the build stops
if one differs from `deploy/models.sha256`. A model file can make the
software run any program, so a swapped file would be as bad as swapped
code. The running service downloads nothing. One request per instance (`scaling-option.concurrent-requests-threshold=1`;
the service also runs one separation at a time); `timeout=900s` covers a
slow cold start plus the split (the default is 300 s). The container is
private: Scaleway refuses a request without a valid `X-Auth-Token` (403)
before it reaches the container, so strangers can't keep an instance
running. That token is the secret key of an IAM API key whose policy
grants `ContainersPrivateAccess` on the project (Scaleway's per-container
JWT tokens are deprecated, their creation ends during 2026). Such a key
may call every private container of the project. The block below made
the service with atom's scaleway-cli 2.60.0 on 2026-11-06, which wants
the memory size with a unit (`12GB`; a byte count is refused); check
`, scw container container create --help` on another version. Creating
the IAM application and policy needs a key allowed to manage IAM (the
`drum-transcribe` profile's key was, on 2026-11-06).

```bash
set -a; . ./.secrets.separator.env; set +a
rm -rf .build-ctx-sep && mkdir .build-ctx-sep
cp pyproject.toml uv.lock deploy/separator.py deploy/progressive.py deploy/models.sha256 .build-ctx-sep/
podman build --env VERSION="$(git rev-parse HEAD)" -f deploy/Dockerfile.separator -t rg.fr-par.scw.cloud/drum-transcribe/separator:latest .build-ctx-sep
rm -rf .build-ctx-sep
, scw registry login program=podman --profile drum-transcribe  # login is lost on reboot
podman push rg.fr-par.scw.cloud/drum-transcribe/separator:latest
P=(region=fr-par --profile drum-transcribe)
NS=$(, scw container namespace list name=drum-transcribe "${P[@]}" -o json | , jq -r '.[0].id')
PROJECT=$(, scw container namespace get "$NS" "${P[@]}" -o json | , jq -r .project_id)
, scw container container create namespace-id="$NS" name=separator "${P[@]}" \
  image=rg.fr-par.scw.cloud/drum-transcribe/separator:latest privacy=private \
  mvcpu-limit=6000 memory-limit-bytes=12GB min-scale=0 max-scale=3 \
  scaling-option.concurrent-requests-threshold=1 timeout=900s port=8080 \
  secret-environment-variables.SEPARATOR_TOKEN="$SEPARATOR_TOKEN" \
  -o json | , jq -r '"separator container " + .id + " " + .status'
# the web app's way in: an IAM application with only ContainersPrivateAccess
APP=$(, scw iam application create name=drum-transcribe-separator-caller --profile drum-transcribe -o json | , jq -r .id)
, scw iam policy create name=drum-transcribe-separator-caller application-id="$APP" --profile drum-transcribe \
  rules.0.permission-set-names.0=ContainersPrivateAccess rules.0.project-ids.0="$PROJECT"
KEY=$(, scw iam api-key create application-id="$APP" description="the web app calls the separator" \
  --profile drum-transcribe -o json | , jq -r .secret_key)
# into the settings file, without showing the key on the screen
URL=$(, scw container container list name=separator namespace-id="$NS" "${P[@]}" -o json \
  | , jq -r '.[0] | if (.public_endpoint // "") != "" then .public_endpoint else "https://" + .domain_name end | rtrimstr("/")')/
sed -i -e 's|^SEPARATOR=.*|SEPARATOR=scaleway|' -e "s|^SEPARATOR_URL=.*|SEPARATOR_URL=$URL|" \
  -e "s|^SEPARATOR_HEADERS=.*|SEPARATOR_HEADERS='{\"X-Auth-Token\": \"$KEY\"}'|" .secrets.separator.env
grep -E '^SEPARATOR(_URL)?=' .secrets.separator.env
```

Made on 2026-11-06: container `separator`
13a1ffe4-e158-4c1d-9e38-39b9441e389a (its address is `SEPARATOR_URL` in
`.secrets.separator.env`), IAM application `drum-transcribe-separator-caller`
b8efa3e9-5e45-4673-b22c-2e99eb17fb1a with policy
00b580eb-2485-45a1-bf9b-abe277e226bb; the cloud site has used
`SEPARATOR=scaleway` since then. If the container's
status stays `created`, run `, scw container container redeploy <id> "${P[@]}"`.
Once it is ready, `curl -s -o /dev/null -w '%{http_code}\n' -H "X-Auth-Token: $KEY" "$SEPARATOR_URL"`
prints 200 (the first request wakes it; 0.25 s just after it became
ready on 2026-11-06), and without the header 403.
After a change to `separator.py`, build and push again, then redeploy. The
same request then answers the commit it was built from (`VERSION`), so without
`-o /dev/null` it tells whether the new version runs.

**Modal** (app `drum-transcribe-separator`, its token in the Modal secret
of the same name). The endpoint requires Modal's proxy auth: Modal refuses
a request without the `Modal-Key` and `Modal-Secret` headers (401) before a
container starts. Make a proxy token in the Modal dashboard's workspace
settings (or see `uvx modal workspace proxy-tokens --help`); its id starts
with `wk-`, its secret with `ws-`.

```bash
set -a; . ./.secrets.separator.env; set +a
uvx modal setup   # once: links this machine to the Modal account (opens a browser)
uvx modal secret create drum-transcribe-separator SEPARATOR_TOKEN="$SEPARATOR_TOKEN"
uvx --with fastapi modal deploy deploy/modal_separator.py
```

The deploy prints the endpoint,
`https://<workspace>--drum-transcribe-separator-separate.modal.run`; put
it, with a `/` at the end, as `SEPARATOR_URL`, the proxy token as
`SEPARATOR_HEADERS='{"Modal-Key": "wk-…", "Modal-Secret": "ws-…"}'` and
`SEPARATOR=modal` into `.secrets.separator.env`. Without the headers,
`curl -s -o /dev/null -w '%{http_code}\n' -X POST "$SEPARATOR_URL"` prints
401. Deploying again replaces the app.
The cloud site doesn't use this one. Unlike the Scaleway image, its build
doesn't check the model files; add that before using it again.

**Replicate**: make a token at https://replicate.com/account/api-tokens,
put it as `REPLICATE_API_TOKEN` into `.secrets.separator.env`, then look
up the version id:

```bash
set -a; . ./.secrets.separator.env; set +a
curl -s -H "Authorization: Bearer $REPLICATE_API_TOKEN" \
  https://api.replicate.com/v1/models/ryan5453/demucs/versions \
  | , jq -r '.results[] | .id + "  " + .created_at' | head -3
```

The id starting with `ff5ad47d` is v1.0.0, whose inputs `split.py`
sends; put it as `REPLICATE_VERSION` and `SEPARATOR=replicate` into the
file. A newer version may take other inputs: check its "API" tab before
moving to it.

**Switching** backends is an edit of `.secrets.separator.env`, the
secret update above and a redeploy of the web container. Jobs already
waiting finish on the new backend. The version's pipeline log shows each
try and "drums and drumless track ready … N s after submitting"; the job
records keep `created`, `splits[].started` and `stems` for measuring the
2.5-minute goal.

## GPU workers

Heavy processing (especially mdx23c) can run on rented cloud GPUs for
a few cents per song (measured: $0.02–0.03 all-in, see its §5): see
[gpu-workers.md](gpu-workers.md) for the
image, worker script, storage bucket, and Vast.ai workflow.
