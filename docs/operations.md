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

## Cloud test deployment (Scaleway Serverless Containers)

A read-only copy of the review web app runs in Scaleway's cloud so it can be
viewed from anywhere without the laptop being on:

- URL: https://plokkaus.vempai.men/ — a custom domain (CNAME `plokkaus` in the
  Cloudflare `vempai.men` zone, **proxied**, pointing at the container endpoint
  https://NAMESPACE-webapp.functions.fnc.fr-par.scw.cloud, which
  also still works). Browsers get Cloudflare's certificate; Cloudflare talks
  to Scaleway over HTTPS (zone SSL mode "Full"), where Scaleway's own
  certificate for the domain still lives.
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
  Workers (Account → Workers Scripts → Edit):
  `cd deploy/cloudflare && set -a && . ../../.secrets.cloudflare-worker.env && set +a && npx wrangler@4 deploy`.
  **Off switch:** set the `plokkaus`
  DNS record back to "DNS only"; the site then works exactly as before,
  without the loading page. Proxying caps request bodies at 100 MB (free plan),
  so bigger uploads fail with 413; Scaleway alone accepted 120 MB.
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
  dependencies — but adding songs/versions **with the "process on a rented
  cloud GPU" checkbox works** (the checkbox appears only here, ticked by
  default): the request saves a job record and returns, and the
  coordinator thread (`coordinator.py`) fetches the recording, rents a
  Vast.ai instance and collects the results (see
  [gpu-workers.md](gpu-workers.md) and
  [gpu-resilience-handoff.md](gpu-resilience-handoff.md)).
  New songs are limited and changing existing results (feedback, meter
  switch, "Try again", deleting) needs a password, via the secret env vars
  `CREATE_PASSWORDS`/`TOKEN_SECRET` (see [webapp.md](webapp.md) →
  Throttling, and Passwords below). Uploads, direct-download links and
  YouTube links work there. YouTube's sound comes through Dallapé
  (`DALLAPE_URL`, set in `deploy/Dockerfile`; [webapp.md](webapp.md) →
  Fetching a new version), because YouTube refused the container's own
  requests as a bot's (2026-10-14); the image has no yt-dlp. Google Drive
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
- Passwords: anonymous visitors together get `THROTTLE_MAX` (default 3)
  new songs per `THROTTLE_HOURS` (default 24; both optional plain env
  vars). Each invited person gets their own password, with their own
  allowance per the same window; Antti's own entry has none. Entries are
  comma-separated in `CREATE_PASSWORDS`: `salt:scrypt-hex` (no limit) or
  `salt:scrypt-hex:N` (N new songs per window).
  `uv run drum-transcribe hash-password --daily 5` makes a passphrase and
  its entry; without `--daily` the entry has no limit. Adding or changing
  an entry's `:N` keeps that person's browsers unlocked (the cookie
  depends on the salt only); deleting the entry locks them out. The values
  live in the gitignored `.secrets.throttle.env` at the repo root on atom
  (a shell file, so a `#` comment line can say whose entry starts with
  which salt); TOKEN_SECRET must stay fixed there — changing it revokes
  every bypass cookie.
- Secrets: **`scw container container update secret-environment-variables.*`
  REPLACES the container's whole secret map** — always pass all seven
  secrets in one update, or startup crashes on the missing S3 keys
  (learned 2026-09-21). The seven (2026-10-03): `S3_ACCESS_KEY`/
  `S3_SECRET_KEY` (worker key, `.secrets.worker-s3.json`),
  `JOBS_ACCESS_KEY`/`JOBS_SECRET_KEY` (the web app's own key for the
  job-record bucket, `.secrets.jobs-s3.json`), `VAST_API_KEY`
  (`~/.config/vastai/vast_api_key`), `CREATE_PASSWORDS`, `TOKEN_SECRET`.
  A new secret joins the same command as an eighth pair.
  `deploy/container-start.sh` writes the worker key into
  `.secrets.worker-s3.json` for the bucket code; the rest is read from
  the environment. The update, from the repo root on atom, all read from
  their files:
  ```bash
  set -a; . ./.secrets.throttle.env; set +a
  C=9a37c1c8-6bf7-4a65-bee0-44db504fd1d3
  , scw container container update "$C" region=fr-par --profile drum-transcribe \
    secret-environment-variables.0.key=S3_ACCESS_KEY \
    secret-environment-variables.0.value="$(, jq -r .access_key .secrets.worker-s3.json)" \
    secret-environment-variables.1.key=S3_SECRET_KEY \
    secret-environment-variables.1.value="$(, jq -r .secret_key .secrets.worker-s3.json)" \
    secret-environment-variables.2.key=JOBS_ACCESS_KEY \
    secret-environment-variables.2.value="$(, jq -r .access_key .secrets.jobs-s3.json)" \
    secret-environment-variables.3.key=JOBS_SECRET_KEY \
    secret-environment-variables.3.value="$(, jq -r .secret_key .secrets.jobs-s3.json)" \
    secret-environment-variables.4.key=VAST_API_KEY \
    secret-environment-variables.4.value="$(cat ~/.config/vastai/vast_api_key)" \
    secret-environment-variables.5.key=CREATE_PASSWORDS \
    secret-environment-variables.5.value="$CREATE_PASSWORDS" \
    secret-environment-variables.6.key=TOKEN_SECRET \
    secret-environment-variables.6.value="$TOKEN_SECRET" \
    > /dev/null && echo "secrets updated"
  ```
  Then redeploy the container (the last command under "How it's built").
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
  https://COCKPIT-ID.logs.cockpit.fr-par.scw.cloud/loki/api/v1/query_range
  --data-urlencode 'query={resource_type="serverless_container"}'`).
  That query also returns the project's other container: each line is
  JSON, so keep those whose `resource_instance` starts with
  `NAMESPACE-webapp`.
  New results appear after the next cold start (or a `redeploy`) — no image
  rebuild needed for data.
- How it's built (code changes only): `deploy/Dockerfile` — a slim Python
  image with just the web app code. Built and pushed on atom (fast home
  uplink since 2026-09-24; gogo is no longer needed). Stage a small
  context — the repo root has no ignore file, so `.` would send the
  caches and `output/` too:
  ```bash
  rm -rf .build-ctx-web && mkdir .build-ctx-web && cp -a pyproject.toml src deploy .build-ctx-web/
  podman build -f .build-ctx-web/deploy/Dockerfile -t rg.fr-par.scw.cloud/drum-transcribe/webapp:test .build-ctx-web
  , scw registry login program=podman --profile drum-transcribe  # login is lost on reboot
  podman push rg.fr-par.scw.cloud/drum-transcribe/webapp:test
  rm -rf .build-ctx-web
  , scw container container redeploy <container-id> --profile drum-transcribe
  ```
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

## GPU workers

Heavy processing (especially mdx23c) can run on rented cloud GPUs for
a few cents per song (measured: $0.02–0.03 all-in, see its §5): see
[gpu-workers.md](gpu-workers.md) for the
image, worker script, storage bucket, and Vast.ai workflow.
