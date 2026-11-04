"""Creation throttling for the public cloud deployment.

Active only when the CREATE_PASSWORDS env var is set (the laptop server
stays unlimited). New versions are counted per sliding window from tiny
`created` marker files in the version directories — the timestamp lives in
the file *content* because the bucket re-sync at every cold start rewrites
mtimes. Anonymous visitors share one allowance. Past it, POST /api/unlock
with a configured password sets a bypass cookie: HMAC(TOKEN_SECRET, salt of
the matched password entry), so deleting a person's entry from
CREATE_PASSWORDS also revokes every token they ever minted, and rotating
TOKEN_SECRET revokes all tokens at once. A person's entry may carry their
own allowance; one without (the owner's) has no limit.

Env vars: CREATE_PASSWORDS ("salt:scrypt-hex[:daily],..." — one entry per
person, from `drum-transcribe hash-password`), TOKEN_SECRET (any long random
string), THROTTLE_MAX (anonymous allowance, default 3), THROTTLE_HOURS
(the window, default 24).
"""

from __future__ import annotations

import functools
import hashlib
import hmac
import json
import os
import secrets
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

SCRYPT = {"n": 2**14, "r": 8, "p": 1}
COOKIE = "create_token"
_UPLOADS = ThreadPoolExecutor(max_workers=1)


def enabled() -> bool:
    return bool(os.environ.get("CREATE_PASSWORDS"))


def _entries() -> list[list[str]]:
    """[salt, scrypt hex] or [salt, scrypt hex, daily allowance] per person."""
    return [e.split(":") for e in os.environ["CREATE_PASSWORDS"].split(",") if e]


def hash_password(password: str, salt: str | None = None) -> str:
    salt = salt or secrets.token_hex(8)
    digest = hashlib.scrypt(password.encode(), salt=salt.encode(), **SCRYPT)
    return f"{salt}:{digest.hex()}"


def generate_passphrase() -> str:
    """Four pronounceable words, ~72 bits — brute-forcing /api/unlock is moot."""
    syllables = [c + v for c in "bdfgklmnprstv" for v in "aeiou"]
    return "-".join("".join(secrets.choice(syllables) for _ in range(3))
                    for _ in range(4))


def verify_password(password: str) -> str | None:
    """Salt of the matching CREATE_PASSWORDS entry, or None."""
    for salt, digest, *_ in _entries():
        if hmac.compare_digest(hash_password(password, salt), f"{salt}:{digest}"):
            return salt
    return None


def token_for(salt: str) -> str:
    return hmac.new(os.environ["TOKEN_SECRET"].encode(), salt.encode(),
                    hashlib.sha256).hexdigest()


def holder(token: str | None) -> list[str] | None:
    """The CREATE_PASSWORDS entry whose bypass cookie ``token`` is, if any."""
    return next((e for e in _entries()
                 if token and hmac.compare_digest(token, token_for(e[0]))), None)


def allowance(root: Path, token: str | None) -> tuple[str, int | None, list[float]]:
    """Who creates — "anon", or an id of the password holder — their limit
    per window (None: no limit), and when they created within the window."""
    entry = holder(token)
    if entry is None:
        who, limit = "anon", int(os.environ.get("THROTTLE_MAX", "3"))
    else:  # markers are public (/files/…): the salt stays out of them
        who = hashlib.sha256(entry[0].encode()).hexdigest()[:12]
        if len(entry) < 3:
            return who, None, []
        limit = int(entry[2])
    stamps = []
    for marker in root.glob("*/*/created"):
        try:
            stamp, kind = marker.read_text().split()
            if kind == who and float(stamp) > time.time() - _window():
                stamps.append(float(stamp))
        except ValueError:
            pass
    return who, limit, sorted(stamps)


def _window() -> float:
    return float(os.environ.get("THROTTLE_HOURS", "24")) * 3600


def creator(root: Path, token: str | None) -> tuple[str, float | None]:
    """Who creates and, if they have used up their allowance, when the next
    new version is theirs."""
    who, limit, stamps = allowance(root, token)
    if limit is None or len(stamps) < limit:
        return who, None
    return who, (stamps[-limit] if limit else time.time()) + _window()


def write_marker(version_dir: Path, who: str) -> None:
    version_dir.mkdir(parents=True, exist_ok=True)
    marker = version_dir / "created"
    marker.write_text(f"{int(time.time())} {who}\n")
    keep(marker, version_dir.parent.parent)


def keep(path: Path, root: Path) -> None:
    """In the cloud, mirror a small file under ``root`` to the bucket — upload
    it, or delete its copy if the file is gone — so cold starts keep the change.

    One queue, in call order: of two quick saves, the later one lands last.
    """
    if enabled():
        _UPLOADS.submit(_mirror, path, path.relative_to(root).as_posix())


def forget(prefix: str) -> None:
    """In the cloud, delete everything under ``prefix`` (a version, or a
    job's inputs) from the bucket too — else the next cold start's sync
    brings it back."""
    if not enabled():
        return
    s3, bucket = results_bucket()
    for page in s3.get_paginator("list_objects_v2").paginate(Bucket=bucket,
                                                              Prefix=prefix):
        for obj in page.get("Contents", []):
            s3.delete_object(Bucket=bucket, Key=obj["Key"])


def upload(path: Path, key: str) -> None:
    """Copy a file to the bucket now, and wait for it (unlike ``keep``)."""
    s3, bucket = results_bucket()
    s3.upload_file(str(path), bucket, key)


@functools.cache
def results_bucket():
    """(boto3 client, bucket name) from the container's worker credentials."""
    import boto3  # ty: ignore[unresolved-import]

    c = json.loads(Path(".secrets.worker-s3.json").read_text())
    return boto3.client("s3", endpoint_url=c["endpoint"], region_name=c["region"],
                        aws_access_key_id=c["access_key"],
                        aws_secret_access_key=c["secret_key"]), c["bucket"]


def presigned(key: str, save_as: str | None = None) -> str:
    """Temporary download link for a bucket object (audio left out of the
    sync); with ``save_as``, the browser saves it under that name."""
    s3, bucket = results_bucket()
    params = {"Bucket": bucket, "Key": key}
    if save_as:
        params["ResponseContentDisposition"] = f'attachment; filename="{save_as}"'
    return s3.generate_presigned_url("get_object", Params=params, ExpiresIn=12 * 3600)


def _mirror(path: Path, key: str) -> None:
    try:
        s3, bucket = results_bucket()
        if path.exists():
            s3.upload_file(str(path), bucket, key)
        else:
            s3.delete_object(Bucket=bucket, Key=key)
    except Exception as e:  # noqa: BLE001
        print(f"{key} bucket update failed (lost at next cold start): {e!r}",
              flush=True)
