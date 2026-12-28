#!/usr/bin/env bash
# Upload only validated comparison artifacts, then deploy the trusted application page.
set -euo pipefail
[[ $(hostname -s) == atom ]] || { echo 'Run publication on akaihola@atom.' >&2; exit 1; }
experiment_checkout=$(cd "$(dirname "$0")/../.." && pwd)
cd "$HOME/prg/drum-transcribe"
export PYTHONPATH="$experiment_checkout/src${PYTHONPATH:+:$PYTHONPATH}"
uv run --no-sync --with boto3 env LD_LIBRARY_PATH="${NIX_LD_LIBRARY_PATH:-}" python - <<'PY'
import hashlib
import json
from pathlib import Path
from drum_transcribe.gate import results_bucket
root = Path('output/gzokyqx3jiw/slowdown-20261108')
manifest = json.loads((root / 'manifest.json').read_text())
validation = json.loads((root / 'validation.json').read_text())
assert len(manifest['renders']) == len(validation['results']) == 21
assert {r['id'] for r in manifest['renders']} == {r['id'] for r in validation['results']}
files = [root / 'validation.json']
for row in manifest['renders']:
    assert row['status'] == 'rendered'
    assert hashlib.sha256((root / row['audio']).read_bytes()).hexdigest() == row['audio_sha256']
    files.extend([root / row['audio'], root / row['wav']])
files.append(root / 'manifest.json')  # Publish the index after its audio.
s3, bucket = results_bucket()
for path in files:
    key = '_experiments/' + path.relative_to('output').as_posix()
    s3.upload_file(str(path), bucket, key, ExtraArgs={"ContentType":
        {".json": "application/json", ".m4a": "audio/mp4", ".wav": "audio/wav"}[path.suffix]})
    assert s3.head_object(Bucket=bucket, Key=key)['ContentLength'] == path.stat().st_size
print(f'Uploaded and checked sizes of {len(files)} experiment files.', flush=True)
PY
context=$(mktemp -d .build-ctx-slowdown.XXXXXX)
trap 'rm -rf -- "$context"' EXIT
cp -a "$experiment_checkout"/{pyproject.toml,uv.lock,src,deploy} "$context/"
mkdir "$context/docs"
cp "$experiment_checkout/docs/style-guide.html" "$context/docs/"
podman build -q -f "$context/deploy/Dockerfile" -t rg.fr-par.scw.cloud/drum-transcribe/webapp:test "$context"
, scw registry login program=podman --profile drum-transcribe > /dev/null
podman push -q rg.fr-par.scw.cloud/drum-transcribe/webapp:test
podman image inspect rg.fr-par.scw.cloud/drum-transcribe/webapp:test --format '{{.Id}} {{.Digest}}'
, scw container container redeploy 9a37c1c8-6bf7-4a65-bee0-44db504fd1d3 region=fr-par --profile drum-transcribe -o json | , jq -r '.status'
