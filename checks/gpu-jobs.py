"""Mocked checks of the cloud GPU job state machine: coordinator.py,
jobs.py, split.py and the web app's job requests (serve.py), against fake
buckets that do S3's conditional writes, a fake Vast.ai with injectable
failures, and fake separation services and Replicate API on localhost.

    uv run --with boto3 python checks/gpu-jobs.py

Each check asserts on rentals, guards and records, not just that a job
finishes. What only real rentals can show (Vast's timings, the worker on a
host) is in gpu-resilience-handoff.md, "Verifying the implementation".
"""

import contextlib
import hashlib
import http.client
import importlib.util
import io
import json
import os
import socket
import subprocess
import tempfile
import threading
import time
import types
from datetime import UTC, datetime
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock
from urllib.parse import parse_qsl, urlparse

from botocore.exceptions import ClientError  # ty: ignore[unresolved-import]

os.environ.update(VAST_API_KEY="v", JOBS_ACCESS_KEY="j", JOBS_SECRET_KEY="j",
                  S3_ACCESS_KEY="w", S3_SECRET_KEY="w", SEPARATOR_TOKEN="t",
                  REPLICATE_API_TOKEN="r", REPLICATE_VERSION="ff5ad47d")
os.environ.pop("CREATE_PASSWORDS", None)

from drum_transcribe import (
    coordinator,
    gate,
    ingest,
    jobs,
    progress,
    serve,
    split,
    vast,
)

add_guard = vast.add_guard  # the real one; the checks' fake Vast replaces it
audit_log = vast.audit_log
SONG = "song"
T0 = 1_800_000_000.0


def patch(module, **attrs):
    """Swap module attributes for fakes (the code under test calls them
    through the module)."""
    for name, value in attrs.items():
        setattr(module, name, value)


class S3:
    """Both buckets in one dict, with Scaleway's 412 for a failed
    If-Match / If-None-Match."""

    def __init__(self):
        self.objs: dict[tuple[str, str], bytes] = {}
        self.fail_puts: dict[str, int] = {}  # bucket -> puts that fail next
        self.modified: dict[tuple[str, str], datetime] = {}  # set by a check; else just now

    @staticmethod
    def etag(body: bytes) -> str:
        return f'"{hashlib.md5(body).hexdigest()}"'

    def put_object(self, Bucket, Key, Body, IfMatch=None, IfNoneMatch=None, **_):
        if self.fail_puts.get(Bucket):
            self.fail_puts[Bucket] -= 1
            raise ClientError({"Error": {"Code": "InternalError"}}, "PutObject")
        cur = self.objs.get((Bucket, Key))
        if (IfNoneMatch == "*" and cur is not None) or (
                IfMatch and (cur is None or self.etag(cur) != IfMatch)):
            raise ClientError({"Error": {"Code": "PreconditionFailed"}}, "PutObject")
        self.objs[Bucket, Key] = bytes(Body)
        return {"ETag": self.etag(bytes(Body))}

    def get_object(self, Bucket, Key):
        if (Bucket, Key) not in self.objs:
            raise ClientError({"Error": {"Code": "NoSuchKey"}}, "GetObject")
        body = self.objs[Bucket, Key]
        return {"Body": io.BytesIO(body), "ETag": self.etag(body)}

    def list_objects_v2(self, Bucket, Prefix=""):
        found = [{"Key": k, "ETag": self.etag(b),
                  "LastModified": self.modified.get((bk, k), datetime.now(UTC))}
                 for (bk, k), b in sorted(self.objs.items())
                 if bk == Bucket and k.startswith(Prefix)]
        return {"Contents": found} if found else {}

    def get_paginator(self, _):
        return types.SimpleNamespace(paginate=lambda **kw: [self.list_objects_v2(**kw)])

    def delete_object(self, Bucket, Key):
        self.objs.pop((Bucket, Key), None)

    def copy_object(self, Bucket, Key, CopySource):
        self.objs[Bucket, Key] = self.objs[CopySource["Bucket"], CopySource["Key"]]

    def upload_file(self, path, Bucket, Key):
        self.objs[Bucket, Key] = Path(path).read_bytes()

    def download_file(self, Bucket, Key, path):
        if (Bucket, Key) not in self.objs:
            raise ClientError({"Error": {"Code": "404"}}, "HeadObject")
        Path(path).write_bytes(self.objs[Bucket, Key])

    @staticmethod
    def generate_presigned_url(op, Params, ExpiresIn):
        return f"https://s3.test/{Params['Bucket']}/{Params['Key']}?op={op}&expires={ExpiresIn}"

    def keys(self, bucket, prefix=""):
        return [k for b, k in self.objs if b == bucket and k.startswith(prefix)]


class Vast:
    """The account: instances, scheduled DELETEs, audit log, offers."""

    def __init__(self, clock):
        self.clock, self.rows, self.guard_jobs, self.log = clock, {}, {}, []
        self.created, self.destroyed, self.queries = [], [], []
        self.ids, self.gids = iter(range(1000, 2000)), iter(range(1, 1000))
        self.create_mode = self.guard_mode = self.destroy_mode = None
        self.offer_list = [{"id": 70 + i, "machine_id": 500 + i, "host_id": 9,
                            "public_ipaddr": f"10.0.0.{i}", "min_bid": .1, "dph_base": .1,
                            "dph_total": .115, "inet_down": 900, "inet_down_cost": 0,
                            "inet_up_cost": 0, "geolocation": "XX"} for i in range(8)]

    def instances(self):
        return [dict(r) for r in self.rows.values()]

    def guards(self):
        return [dict(g) for g in self.guard_jobs.values()]

    def offers(self, q):
        self.queries.append(q)
        out = self.offer_list
        for field in ("machine_id", "public_ipaddr"):
            if field in q:
                out = [o for o in out if o[field] not in q[field]["notin"]]
        return [dict(o) for o in out]

    def create(self, offer_id, payload):
        if self.create_mode == "refuse":
            raise vast.Rejected("HTTP 410 no_such_ask")
        offer = next(o for o in self.offer_list if o["id"] == offer_id)
        iid = next(self.ids)
        self.rows[iid] = {"id": iid, "label": payload["label"], "actual_status": None,
                          "intended_status": "running", "status_msg": None,
                          **{k: offer[k] for k in ("machine_id", "host_id", "public_ipaddr")}}
        self.created.append((iid, payload))
        self.log.append({"api_route": "api.ask_PUT", "created_at": self.clock.now,
                         "args": {"contract_id": iid}})
        if self.create_mode == "lost":
            raise vast.Uncertain("timed out")
        return iid

    def destroy(self, iid):
        if self.destroy_mode == "fail":
            raise vast.Uncertain("timed out")
        self.destroyed.append(iid)
        self.rows.pop(iid, None)

    def add_guard(self, iid, at):
        if self.guard_mode == "refuse":
            raise vast.Rejected("HTTP 400")
        if self.guard_mode != "lost-none":
            gid = next(self.gids)
            self.guard_jobs[gid] = {"id": gid, "api_endpoint": f"/api/v0/instances/{iid}/",
                                    "request_method": "DELETE", "start_time": at}
        if self.guard_mode in ("lost", "lost-none"):
            raise vast.Uncertain("timed out")
        return gid

    def remove_guard(self, gid):
        self.guard_jobs.pop(gid, None)

    def audit_log(self, since):
        return list(self.log)

    def fire_guards(self):
        """Vast's scheduler: due DELETEs run, whoever else is gone."""
        for g in self.guard_jobs.values():
            if g["start_time"] <= self.clock.now:
                self.rows.pop(vast.guard_target(g), None)

    def run(self, iid, status="running"):
        self.rows[iid]["actual_status"] = status


class World:
    def __init__(self, separator="vast"):
        self.clock = types.SimpleNamespace(now=T0)
        patch(coordinator, SEPARATOR=separator)
        self.s3, self.vast = S3(), Vast(self.clock)
        self.root = Path(tempfile.mkdtemp())
        self.storage(self.s3)
        jobs._cache.clear()
        jobs._known.clear()
        self.account(self.vast)
        patch(coordinator, wake=lambda: None, time=types.SimpleNamespace(
            time=lambda: self.clock.now, strftime=time.strftime, gmtime=time.gmtime))
        for state in (coordinator._absent, coordinator._preparing, coordinator._prep_failed,
                      coordinator._seen, coordinator._pushed, coordinator._splitting,
                      coordinator._split_failed, coordinator._split_ok):
            state.clear()
        patch(ingest, prepare=self.prepare)
        self.bad_inputs = set()

    def storage(self, s3):
        self.s3 = s3
        patch(jobs, _s3=lambda: s3)
        patch(gate, results_bucket=lambda: (s3, "results"))

    def account(self, fake):
        self.vast = fake
        patch(vast, **{name: getattr(fake, name) for name in (
            "instances", "guards", "offers", "create", "destroy", "add_guard",
            "remove_guard", "audit_log")})

    def prepare(self, vdir, rec):
        """Stands in for fetching: publishes the source, or fails."""
        if rec["url"] in self.bad_inputs:
            raise RuntimeError("video unavailable")
        self.s3.objs["results", f"sources/{rec['job']}/source.mp3"] = b"audio"

    def submit(self, version="v1", url="https://example.com/a.mp3", notation=True):
        jobs.save(jobs.new(SONG, version, url=url, notation=notation), None)

    def rec(self, version="v1") -> dict:
        rec, _ = jobs.load(SONG, version)
        assert rec is not None
        return rec

    def tick(self, minutes=1.0, passes=1):
        for _ in range(passes):
            self.clock.now += minutes * 60
            self.soon = coordinator.reconcile(self.root)
            for t in [*coordinator._preparing.values(), *coordinator._splitting.values()]:
                t.join()

    def stems_up(self, version="v1"):
        """The two tracks and the raw beat grid arrive (a worker's or a
        service's upload)."""
        for k in coordinator.STEMS:
            self.s3.objs["results", f"{SONG}/{version}/{k}"] = b"ogg"
        self.s3.objs["results", f"{SONG}/{version}/beats_raw.json"] = GRID

    def worker_done(self, variants, gen=1, version="v1", claim=None):
        """What a worker leaves in the results bucket."""
        prefix = f"{SONG}/{version}/"
        self.stems_up(version)
        self.s3.objs["results", prefix + "source.mp3"] = b"audio"
        for v in variants:
            self.s3.objs["results", f"{prefix}{v}/events.json"] = json.dumps(
                {"meter": 4, "events": []}).encode()
            self.s3.objs["results", f"{prefix}{v}/sonification.ogg"] = b"ogg"
            self.s3.objs["results", f"{prefix}{v}/done"] = f"{gen}\n".encode()
        if claim:
            self.s3.objs["results", f"{prefix}workers/{claim}.log"] = b"all variants uploaded\n"

    def live(self):
        return [r for r in self.vast.rows.values()]


def attempt(rec, i=-1):
    return rec["attempts"][i]


# ---- checks ---------------------------------------------------------------

def check_one_rental_per_job():
    w = World()
    w.submit()
    try:
        w.submit()
        raise AssertionError("a second record for one version was accepted")
    except jobs.Conflict:
        pass
    w.tick(passes=4)
    assert len(w.vast.created) == 1, w.vast.created
    rec = w.rec()
    assert rec["source"] == f"sources/{rec['job']}/source.mp3"
    assert ("results", f"{SONG}/v1/source.mp3") in w.s3.objs  # the page plays it from there
    assert len(w.vast.guard_jobs) == 1  # guarded right after creation
    # two coordinators (an overlapping deployment) with the same old record:
    w2 = World()
    w2.submit()
    a, b = jobs.records(), jobs.records()
    coordinator._Job(coordinator._Pass(w2.root, a), *a[0]).step()
    try:
        coordinator._Job(coordinator._Pass(w2.root, b), *b[0]).step()
        raise AssertionError("a stale coordinator went ahead")
    except jobs.Conflict:
        pass
    assert len(w2.vast.created) == 1


def check_hosts_hold_links_not_the_key():
    """A host may fetch its recording and earlier results, and upload its
    own version's files under the expected names, until soon after its
    deadline; nothing else: no key, no other job, no created marker."""
    w = World()
    w.submit("v1")
    w.submit("v2")
    w.tick()
    assert len(w.vast.created) == 2
    for _, payload in w.vast.created:
        env = payload["env"]
        assert os.environ["S3_SECRET_KEY"] not in env.values() and "S3_ACCESS_KEY" not in env
        rec = w.rec(env["VERSION"])
        a, prefix = attempt(rec), f"{SONG}/{env['VERSION']}/"
        lines = [line.split() for line in w.s3.objs[
            "results", f"sources/{rec['job']}/{a['claim']}.links"].decode().splitlines()]
        allowed = {*coordinator.STEMS, *coordinator.SHARED, f"workers/{a['claim']}.log",
                   *(f"{v}/{f}" for v in rec["variants"] for f in coordinator.RESULTS)}
        for method, path, link in lines:
            u = urlparse(link)
            q = dict(parse_qsl(u.query))
            key = u.path.removeprefix("/results/")
            assert q["op"] == f"{method.lower()}_object", link
            assert int(q["expires"]) <= coordinator.ATTEMPT + 600
            if method == "PUT":
                assert key == prefix + path and path in allowed, link
            else:
                assert key in (prefix + path, f"sources/{rec['job']}/{path}"), link
        granted = {(method, path) for method, path, _ in lines}
        assert ("GET", "source.mp3") in granted and ("PUT", "adtof/done") in granted
        assert not any(path.endswith("created") for _, path in granted)


def check_failed_write_rents_nothing():
    w = World()
    w.submit()
    w.vast.offer_list, offers = [], w.vast.offer_list
    w.tick(passes=2)  # recording published, nothing on offer
    assert "no suitable" in w.rec()["status"].lower() or "price" in w.rec()["status"].lower()
    w.vast.offer_list = offers
    for bucket in ("results", jobs.BUCKET):  # the host's links, then the claim
        w.s3.fail_puts = {bucket: 1}
        w.tick()
        assert not w.vast.created and not w.rec()["attempts"], bucket
    w.tick()
    assert len(w.vast.created) == 1


def fail_current(w):
    """The running rental dies: Vast reports it exited."""
    iid = attempt(w.rec())["instance"]
    w.vast.run(iid, "exited")
    w.tick(passes=2)


def check_five_rentals_then_failed_and_caps_survive_restart():
    w = World()
    w.submit()
    w.tick()
    for _ in range(5):
        fail_current(w)
    rec = w.rec()
    assert len(w.vast.created) == 5, len(w.vast.created)
    assert rec["state"] == "failed", rec["state"]
    # every rental at the fixed price: never outbid
    assert all(payload["price"] is None for _, payload in w.vast.created)
    assert all(q["type"] == "on-demand" for q in w.vast.queries)
    assert not w.live() and not w.vast.guard_jobs
    w2 = World()  # restart: nothing in memory, same storage
    w2.storage(w.s3)
    w2.account(w.vast)
    w2.root = w.root
    w2.tick(passes=3)
    assert len(w.vast.created) == 5


def check_daily_cap():
    w = World()
    other = jobs.new(SONG, "busy")
    other["state"] = "done"
    other["attempts"] = [{"claim": str(i), "label": f"x/{i}", "generation": 1,
                          "create": "created", "claimed": T0, "closed": T0,
                          "instance": i} for i in range(30)]
    jobs.save(other, None)
    w.submit()
    w.tick(passes=2)
    assert not w.vast.created
    assert "daily" in w.rec()["status"].lower()
    w.tick(minutes=24 * 60)  # the next UTC day
    assert len(w.vast.created) == 1


def check_lost_create_found_by_label():
    w = World()
    w.submit()
    w.vast.create_mode = "lost"
    w.tick()
    assert len(w.vast.created) == 1 and attempt(w.rec())["instance"] is None
    w.vast.create_mode = None
    w.tick(passes=3)
    rec = w.rec()
    assert len(w.vast.created) == 1, "created again while the first was unknown"
    assert attempt(rec)["instance"] == w.vast.created[0][0]
    assert len(w.vast.guard_jobs) == 1


def check_lost_create_already_gone_resolved_by_audit_log():
    w = World()
    w.submit()
    w.vast.create_mode = "lost"
    w.tick()
    w.vast.create_mode = None
    w.vast.rows.clear()  # it died before anyone saw it
    w.tick(passes=5)  # < 10 min: never create while the outcome is unknown
    assert len(w.vast.created) == 1
    assert "checking" in w.rec()["status"].lower()
    w.tick(minutes=6, passes=3)  # the audit log names it; Vast doesn't list it
    rec = w.rec()
    assert rec["attempts"][0]["closed"] and rec["attempts"][0]["instance"] == 1000
    assert len(w.vast.created) == 2


def check_claim_without_create_waits_for_audit_log():
    """A crash between saving the claim and calling Vast."""
    w = World()
    w.submit()
    rec, etag = w.rec(), jobs.load(SONG, "v1")[1]
    rec["attempts"].append({"claim": "c0", "label": "drum-transcribe/x/c0", "generation": 1,
                            "try": 1, "type": "bid", "claimed": T0, "deadline": T0 + 2400,
                            "create": "claimed", "instance": None})
    jobs.save(rec, etag)
    w.tick(passes=8)
    assert not w.vast.created, "rented while a claim was unresolved"
    w.tick(minutes=5, passes=2)
    rec = w.rec()
    assert rec["attempts"][0]["outcome"].startswith("no rental was created")
    assert len(w.vast.created) == 1
    assert rec["attempts"][1]["try"] == 2  # the unresolved claim counted


def check_audit_log_is_read_back_to_the_claim():
    """A claim closed on half a log would leave its rental unknown."""
    def page(*times, **more):
        return {"audit_logs": [{"created_at": t} for t in times], **more}

    for pages, since, found in (
            ([page(9, 8, next_token="a"), page(7, 6, next_token="b"), page(5)], 7, 4),
            ([page(9, 8, next_token="a"), page(7)], 1, 3),  # the whole log is newer
            ([page()], 1, 0)):
        with mock.patch.object(vast, "call", side_effect=pages) as call:
            assert len(audit_log(since)) == found, (pages, since)
        assert "after_token" in call.call_args.kwargs["query"] or len(pages) == 1
    for odd in ({}, {"audit_logs": None}):
        with mock.patch.object(vast, "call", side_effect=[page(9, next_token="a"), odd]):
            try:
                audit_log(1)
            except vast.Uncertain:
                continue
            raise AssertionError(f"took {odd} for a log")


def check_guard_answers_lost():
    for mode, guards in (("lost", 1), ("lost-none", 1)):
        w = World()
        w.submit()
        w.vast.guard_mode = mode
        w.tick()
        w.vast.guard_mode = None
        w.tick(passes=3)
        assert len(w.vast.guard_jobs) == guards, (mode, w.vast.guard_jobs)
        assert len(w.vast.created) == 1


def check_guard_waits_for_the_deadline():
    """The daily job add_guard asks for, run as Vast documents daily jobs: at
    its hour (UTC), a few seconds past. checks/guard-rental.py asks Vast."""
    hour = 3600
    midnight = int(datetime(2026, 10, 16, tzinfo=UTC).timestamp())
    # every deadline in two hours around midnight; guards made right after renting,
    # after a lost answer, just before the deadline and after it
    for deadline in (*range(midnight - hour, midnight + hour + 1, 60), midnight + .5):
        for made in (coordinator.ATTEMPT, 1200, 30, -90, -hour):
            made = deadline - made
            clock = types.SimpleNamespace(time=lambda made=made: made)
            with (mock.patch.object(vast, "time", clock),
                  mock.patch.object(vast, "call", return_value={"scheduled_job_id": 7}) as call):
                assert add_guard(1, deadline) == 7
            job = call.call_args.args[2]
            assert job["frequency"] == "DAILY" and job["day_of_the_week"] is None
            assert all(type(job[k]) is int for k in ("start_time", "end_time", "hour_of_the_day"))
            for late in (2, 8, 29):  # seconds past the full hour; 8 to 29 seen
                runs = [t for t in range(int(made // hour) * hour + late, int(made) + 72 * hour, hour)
                        if t > made and job["start_time"] <= t <= job["end_time"]
                        and time.gmtime(t).tm_hour == job["hour_of_the_day"]]
                assert len(runs) == 2, (deadline - midnight, made - deadline, runs)
                wait = runs[0] - max(deadline, made)
                assert 0 <= wait <= coordinator.GUARD_DELAY + 60 + late, (
                    deadline - midnight, made - deadline, wait)


def check_guard_refused_destroys():
    w = World()
    w.submit()
    w.vast.guard_mode = "refuse"
    w.tick()
    assert w.vast.destroyed == [1000]
    assert len(w.vast.created) == 1  # no replacement until it is confirmed gone
    w.vast.guard_mode = None
    w.tick(passes=2)
    rec = w.rec()
    assert rec["attempts"][0]["outcome"].startswith("could not schedule")
    assert len(w.vast.created) == 2


def check_done_job_cleanup_keeps_guard_until_gone():
    w = World()
    w.submit()
    w.tick()
    rec = w.rec()
    iid, claim = attempt(rec)["instance"], attempt(rec)["claim"]
    w.vast.run(iid)
    w.tick()
    w.vast.destroy_mode = "fail"  # the worker's DELETE and ours both fail
    w.worker_done(rec["variants"], claim=claim)
    w.tick()
    rec = w.rec()
    assert rec["state"] == "done" and attempt(rec)["ending"] == "finished"
    assert (w.root / SONG / "v1" / "adtof" / "events.json").exists()
    w.tick(passes=3)
    assert iid in w.vast.rows and len(w.vast.guard_jobs) == 1, "guard removed too early"
    assert jobs.unsettled(w.rec())
    w.clock.now = attempt(rec)["deadline"]
    w.vast.fire_guards()  # Vast's scheduled DELETE ends it
    w.tick()
    rec = w.rec()
    assert not jobs.unsettled(rec) and not w.vast.guard_jobs
    assert len(w.vast.created) == 1


def check_startup_deadline_and_blocklists():
    w = World()
    w.submit()
    w.tick()
    first = attempt(w.rec())
    w.tick(minutes=16)  # still loading the image
    assert w.vast.destroyed == [first["instance"]]
    w.tick()
    rec = w.rec()
    assert rec["attempts"][0]["outcome"] == "the image did not load in time"
    assert first["machine_id"] in w.vast.queries[-1]["machine_id"]["notin"]
    # a host whose worker found the bucket too slow, then deleted itself
    second = attempt(rec)
    w.vast.run(second["instance"])
    w.tick()
    w.s3.objs["results", f"{SONG}/v1/workers/{second['claim']}.log"] = (
        b"== fetching the recording ==\nbucket too slow from this host\n")
    w.tick()
    w.vast.rows.pop(second["instance"])
    w.tick(passes=2)
    rec = w.rec()
    assert rec["attempts"][1]["outcome"] == "slow bucket link", rec["attempts"][1]
    assert second["public_ipaddr"] in w.vast.queries[-1]["public_ipaddr"]["notin"]


def check_bad_input_fails_once():
    w = World()
    w.bad_inputs.add("https://example.com/gone")
    w.submit(url="https://example.com/gone")
    w.tick(passes=4)
    rec = w.rec()
    assert rec["state"] == "failed" and "recording" in rec["status"]
    assert len(w.vast.created) <= 1 and not w.live()


def check_stray_instances_swept():
    w = World()
    w.vast.rows[1] = {"id": 1, "label": "drum-transcribe/gone/x", "actual_status": "running"}
    w.vast.rows[2] = {"id": 2, "label": "my manual test", "actual_status": "running"}
    w.vast.guard_jobs[5] = {"id": 5, "api_endpoint": "/api/v0/instances/77/",
                            "request_method": "DELETE", "start_time": T0}
    w.tick(passes=2)
    assert w.vast.destroyed == [1] and 2 in w.vast.rows
    assert not w.vast.guard_jobs


def check_progress_reads_the_record():
    w = World()
    w.submit()
    w.tick()
    vdir = w.root / SONG / "v1"
    rec = w.rec()
    p = progress.version_progress(vdir, False, rec)
    assert p["job"] == "running" and "gpu" in p["tasks"], p
    rec["state"] = "failed"
    assert progress.version_progress(vdir, False, rec)["job"] == "failed"


# ---- the drums and drumless tracks first ---------------------------------

GRID = json.dumps({"times": [i / 2 for i in range(32)],
                   "positions": [i % 4 + 1 for i in range(32)]}).encode()


def puts_granted(w, rec):
    a = attempt(rec)
    text = w.s3.objs["results", f"sources/{rec['job']}/{a['claim']}.links"].decode()
    return {line.split()[1] for line in text.splitlines() if line.startswith("PUT ")}


def check_stems_before_notation():
    """A rented GPU's tracks are copied as soon as they land, long before
    any variant; while they may land any moment, passes come often."""
    w = World()
    w.submit()
    w.tick()
    rec = w.rec()
    assert w.vast.created[0][1]["env"]["VARIANTS"] == "adtof mdx23c fused"
    assert set(coordinator.STEMS) <= puts_granted(w, rec)
    w.vast.run(attempt(rec)["instance"])
    w.tick()
    assert w.soon, "no quick look while the tracks may land any moment"
    w.stems_up()
    w.tick(minutes=10 / 60)
    rec, vdir = w.rec(), w.root / SONG / "v1"
    assert rec["stems"] and rec["state"] == "open" and not rec["done"] and not w.soon
    assert progress.playback_stem(vdir, "no_drums") and progress.playback_stem(vdir, "drums")
    tasks = progress.version_progress(vdir, False, rec)["tasks"]
    assert "drums" not in tasks and "drumless" not in tasks and "adtof" in tasks, tasks
    assert "drums and drumless track ready" in (vdir / "pipeline.log").read_text()
    w.worker_done(rec["variants"])
    w.tick()
    assert w.rec()["state"] == "done" and len(w.vast.created) == 1


class FakeService(BaseHTTPRequestHandler):
    """deploy/separator.py's contract behind a private Scaleway container
    (403 without its X-Auth-Token): records each call, "uploads" both
    tracks into the fake bucket through their links, or fails as told; with
    ``lose``, says done but uploads nothing; with ``redirect``, answers like
    Modal past 150 s (303, then the result, also only with the header)."""

    def do_POST(self):
        srv = self.server
        if self.headers.get("X-Auth-Token") != "k":
            return self.answer(403, {"error": "forbidden"})
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        srv.calls.append((self.headers["Authorization"], body))
        if srv.fail:
            srv.fail -= 1
            return self.answer(500, {"error": "out of memory (see http://10.0.0.5/debug)"})
        for name in ("drums", "no_drums", "beats") if not srv.lose else ():
            srv.world.s3.objs["results", urlparse(body[name]).path.removeprefix("/results/")] = (
                GRID if name == "beats" else b"ogg")
        if srv.redirect:
            self.send_response(303)
            self.send_header("Location", "/result?call=1")
            self.end_headers()
            return
        self.answer(200, {"seconds": 70})

    def do_GET(self):  # Modal's result link
        if self.headers.get("X-Auth-Token") != "k":
            return self.answer(403, {"error": "forbidden"})
        self.answer(200, {"seconds": 70})

    def answer(self, status, payload):
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_):
        pass


@contextlib.contextmanager
def service(w, fail=0, redirect=False, lose=False):
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), FakeService)
    httpd.world, httpd.calls, httpd.fail, httpd.redirect, httpd.lose = w, [], fail, redirect, lose
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    os.environ["SEPARATOR_URL"] = f"http://127.0.0.1:{httpd.server_address[1]}/"
    os.environ["SEPARATOR_HEADERS"] = '{"X-Auth-Token": "k"}'
    try:
        yield httpd.calls
    finally:
        httpd.shutdown()


def check_partial_audio_and_grid_before_finished_tracks():
    from drum_transcribe import streaming

    w = World("scaleway")
    w.submit(notation=False)
    rec, etag = jobs.load(SONG, "v1")
    rec["source"] = "sources/test/source.mp3"
    rec["splits"] = [{"generation": rec["generation"], "stream": "deadbeefcafe"}]
    etag = jobs.save(rec, etag)
    prefix = f"{SONG}/v1/"
    metadata = {"id": "deadbeefcafe", "type": streaming.MIME, "count": 1,
                "made": 5.85, "duration": 30, "done": False}
    w.s3.objs["results", prefix + "beats_raw.json"] = GRID
    w.s3.objs["results", prefix + "stream.json"] = json.dumps(metadata).encode()
    for name in ("drums", "no_drums"):
        w.s3.objs["results", prefix + f"stream/deadbeefcafe/{name}.0000.m4a"] = b"piece"
    w.s3.objs["results", prefix + "stream/deadbeefcafe/page.html"] = b"unsafe"
    job = coordinator._Job(coordinator._Pass(w.root, [(rec, etag)]), rec, etag)
    job.collect()
    assert (job.vdir / "beats.json").is_file()
    assert (job.vdir / "stream/deadbeefcafe/no_drums.0000.m4a").is_file()
    assert not (job.vdir / "stream/deadbeefcafe/page.html").exists()
    assert not rec["stems"] and rec["state"] == "open" and not w.vast.created
    assert streaming.progress(job.vdir, rec)["made"] == 5.85
    for key, value in (("id", "../../outside"), ("count", True), ("count", 513),
                       ("made", float("nan")), ("type", "text/html")):
        bad = metadata | {key: value}
        (job.vdir / "stream.json").write_text(json.dumps(bad))
        assert streaming.progress(job.vdir, rec) is None, bad
    (job.vdir / "stream.json").write_text(json.dumps(metadata | {"id": "000000000000"}))
    assert streaming.progress(job.vdir, rec) is None, "an earlier attempt's pieces escaped"


def check_notation_off_rents_nothing_for_notation():
    # the rented GPU separating: one rental, allowed only the two tracks
    w = World()
    w.submit(notation=False)
    w.tick()
    rec, vdir = w.rec(), w.root / SONG / "v1"
    a = attempt(rec)
    assert w.vast.created[0][1]["env"]["VARIANTS"] == ""
    assert puts_granted(w, rec) == {*coordinator.STEMS, *coordinator.SHARED,
                                    f"workers/{a['claim']}.log"}
    order = [line.split()[1] for line in w.s3.objs[
        "results", f"sources/{rec['job']}/{a['claim']}.links"].decode().splitlines()]
    assert order.index("beats_raw.json") < order.index(coordinator.STEMS[0])  # uploaded first
    tasks = progress.version_progress(vdir, False, rec)["tasks"]
    assert not set(tasks) & set(ingest.VARIANTS), tasks  # no bars for notation
    w.vast.run(a["instance"])
    w.stems_up()
    w.tick(passes=3)
    rec = w.rec()
    assert rec["state"] == "done" and len(w.vast.created) == 1 and not w.live()
    assert not progress.version_progress(vdir, False, rec)["tasks"]
    assert serve.scan_output(w.root)["projects"][0]["versions"][0]["tracked"]
    # a separation service: no rental at all
    w = World("scaleway")
    with service(w) as calls:
        w.submit(notation=False)
        w.tick(passes=3)
    rec = w.rec()
    assert len(calls) == 1 and not w.vast.created and rec["state"] == "done", rec
    auth, body = calls[0]
    assert auth == "Bearer t" and set(body) == {"source", "drums", "no_drums", "beats", "stream"}
    stream = body["stream"]
    assert stream["id"] == rec["splits"][-1]["stream"]
    assert f"/{SONG}/v1/stream.json?op=put_object" in stream["manifest"]
    assert 0 < len(stream["drums"]) == len(stream["no_drums"]) <= 512
    for name in ("drums", "no_drums"):
        for index, url in enumerate(stream[name]):
            assert f"/{SONG}/v1/stream/{stream['id']}/{name}.{index:04d}.m4a?op=put_object" in url
    assert f"/{SONG}/v1/beats_raw.json?op=put_object" in body["beats"]
    # the service sends the raw grid; the site straightens its barlines
    assert json.loads((w.root / SONG / "v1" / "beats.json").read_text())["positions"][:5] == [1, 2, 3, 4, 1]
    assert body["source"].startswith(f"https://s3.test/results/{rec['source']}?op=get_object")
    assert f"/{SONG}/v1/{coordinator.STEMS[1]}?op=put_object" in body["no_drums"]
    assert serve.scan_output(w.root)["projects"][0]["versions"][0]["notation"] is False


def check_notation_ticked_later_runs_once():
    w = World("scaleway")
    port = server(w)
    with service(w) as calls:
        w.submit(notation=False)
        w.tick(passes=3)
        assert w.rec()["state"] == "done" and not w.vast.created
        for _ in range(2):  # a double click
            status, d = post(port, "/api/notation", {"project": SONG, "version": "v1"})
            assert status == 200, d
        rec = w.rec()
        assert rec["notation"] and rec["state"] == "open"
        w.tick()
        assert len(w.vast.created) == 1 and len(calls) == 1  # the tracks aren't made again
        rec = w.rec()
        assert w.vast.created[0][1]["env"]["VARIANTS"] == "adtof mdx23c fused"
        assert not set(coordinator.STEMS) & puts_granted(w, rec)  # its tracks stay
        a = attempt(rec)
        w.vast.run(a["instance"])
        w.worker_done(rec["variants"], claim=a["claim"])
        w.tick(passes=3)
        assert w.rec()["state"] == "done" and not jobs.unsettled(w.rec())
        status, _ = post(port, "/api/notation", {"project": SONG, "version": "v1"})
        w.tick(passes=2)
        assert status == 200 and len(w.vast.created) == 1
    # ticked while a rented GPU makes only the tracks: one more rental after it
    w = World()
    port = server(w)
    w.submit(notation=False)
    w.tick()
    first = attempt(w.rec())
    assert post(port, "/api/notation", {"project": SONG, "version": "v1"})[0] == 200
    w.vast.run(first["instance"])
    w.stems_up()
    w.tick()
    assert len(w.vast.created) == 1 and w.rec()["state"] == "open"  # it may finish
    w.s3.objs["results", f"{SONG}/v1/workers/{first['claim']}.log"] = b"all variants uploaded\n"
    w.vast.rows.pop(first["instance"])  # the worker deleted itself
    w.tick(passes=3)
    assert len(w.vast.created) == 2
    assert w.vast.created[1][1]["env"]["VARIANTS"] == "adtof mdx23c fused"


def check_modal_redirect_followed():
    w = World("modal")
    with service(w, redirect=True) as calls:
        w.submit(notation=False)
        w.tick(passes=3)
    assert len(calls) == 1 and w.rec()["state"] == "done"


def check_split_retries_then_readable_failure():
    w = World("scaleway")
    with service(w, fail=2) as calls:
        w.submit(notation=False)
        w.tick(passes=6)
    rec, log = w.rec(), (w.root / SONG / "v1" / "pipeline.log").read_text()
    assert len(calls) == 3 and rec["state"] == "done" and len(rec["splits"]) == 3
    assert log.count("the separation failed: ") == 2 and "out of memory" in log
    assert "scaleway made the tracks in" in log and "s after submitting" in log
    w = World("scaleway")
    with service(w, fail=99) as calls:
        w.submit(notation=False)
        w.tick(passes=6)
    rec = w.rec()
    assert len(calls) == coordinator.SPLIT_TRIES and rec["state"] == "failed"
    assert rec["status"].startswith("could not make the drumless track on scaleway"), rec
    assert "out of memory" in rec["status"] and not w.vast.created
    shown = rec["status"] + (w.root / SONG / "v1" / "pipeline.log").read_text()
    assert "127.0.0.1" not in shown and "http" not in shown, shown  # public: no addresses
    # restarts during the calls: the record still counts them; Try again
    # starts a new round
    w = World("scaleway")
    port = server(w)
    w.submit(notation=False)
    rec, etag = jobs.load(SONG, "v1")
    rec["splits"] = [{"generation": 1, "backend": "scaleway", "started": T0}] * 3
    jobs.save(rec, etag)
    with service(w) as calls:
        w.tick(passes=3)
        assert not calls and "restarted" in w.rec()["status"], w.rec()
        assert post(port, "/api/retry", {"project": SONG, "version": "v1"})[0] == 200
        w.tick(passes=2)
    assert len(calls) == 1 and w.rec()["state"] == "done"


class FakeReplicate(BaseHTTPRequestHandler):
    """Replicate's API for ryan5453/demucs: a prediction that is starting,
    then processing, then done (or failed, or in a shape we can't use); its
    output files, on a host of their own (no token wanted there); the
    bucket's upload links; and a redirect to another host."""

    def do_POST(self):
        srv = self.server
        srv.created.append((self.headers["Authorization"], self.headers.get("Prefer"),
                            json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
        self.answer({"status": "starting", "urls": {"get": f"{srv.url}/v1/predictions/p1"}})

    def do_GET(self):
        srv = self.server
        if self.path == "/hop":
            self.send_response(302)
            self.send_header("Location", f"http://localhost:{srv.server_address[1]}/echo")
            self.end_headers()
            return
        if self.path == "/echo":
            return self.answer({"auth": self.headers.get("Authorization")})
        if self.path.startswith("/out/"):
            assert self.headers.get("Authorization") is None, "token sent to an output file"
            body = srv.flac.read_bytes()
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        assert self.headers["Authorization"] == "Bearer r", "unauthenticated poll"
        srv.polls += 1
        if srv.polls < 2:
            return self.answer({"status": "processing",
                                "urls": {"get": f"{srv.url}{self.path}"}})
        if srv.outcome == "failed":
            return self.answer({"status": "failed", "error": "CUDA out of memory"})
        names = ("drums", "no_drums") if srv.outcome == "succeeded" else ("vocals", "other")
        self.answer({"status": "succeeded", "output": {
            n: f"{srv.url}/out/{n}.flac" for n in names}})

    def do_PUT(self):
        self.server.puts[self.path] = self.rfile.read(int(self.headers["Content-Length"]))
        self.answer({})

    def answer(self, payload):
        body = json.dumps(payload).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_):
        pass


def check_replicate_call_path():
    """Our side of Replicate: the pinned version and the project's options,
    polling with the token, output files fetched without it, Opus made with
    ffmpeg, both uploads; a failed prediction, a wrong shape (the job fails
    at once: no more paid predictions), and no token past a redirect."""
    for url, ours in (("https://api.replicate.com/v1/x", True),
                      ("https://replicate.delivery/a/drums.flac", True),
                      ("https://pbxt.replicate.delivery/a", True),
                      ("http://api.replicate.com/v1/x", False),
                      ("https://replicate.delivery.example.com/a", False)):
        assert split._replicates(url) is ours, url
    tmp = Path(tempfile.mkdtemp())
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), FakeReplicate)
    httpd.url = f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.flac, httpd.created, httpd.polls, httpd.puts = tmp / "out.flac", [], 0, {}
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=f=440:d=1",
                    "-ac", "2", "-ar", "44100", str(httpd.flac)], check=True)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    real = split._replicates
    patch(split, REPLICATE=f"{httpd.url}/v1/predictions",  # its API here; its files elsewhere
          _replicates=lambda u: u.startswith(f"{httpd.url}/v1/"),
          time=types.SimpleNamespace(monotonic=time.monotonic, sleep=lambda _: None))
    try:
        for outcome in ("succeeded", "failed", "shape"):
            httpd.outcome, httpd.polls = outcome, 0
            try:
                split.run("replicate", "https://s3.test/source.mp3",  # no beat grid there
                          {n: f"{httpd.url}/put/{n}.ogg" for n in ("drums", "no_drums", "beats")})
                assert outcome == "succeeded", f"{outcome} passed"
            except split.Unusable as e:
                assert outcome == "shape" and "vocals" in str(e), e
            except RuntimeError as e:
                assert outcome == "failed" and "CUDA out of memory" in str(e), e
        assert split._call(f"{httpd.url}/hop", "r") == {"auth": None}, "token followed a redirect"
        # through the coordinator: a wrong shape fails the job after one prediction
        w = World("replicate")
        w.submit(notation=False)
        httpd.outcome, httpd.polls, httpd.created = "shape", 0, []
        w.tick(passes=4)
        rec = w.rec()
        assert len(httpd.created) == 1 and rec["state"] == "failed", rec
        assert "no drums and no_drums tracks" in rec["status"], rec["status"]
    finally:
        httpd.shutdown()
        patch(split, time=time, _replicates=real)
    auth, prefer, body = httpd.created[0]
    assert auth == "Bearer r" and prefer == "wait=60"
    assert body["version"] == "ff5ad47d" and body["input"]["isolate_stem"] == "drums"
    assert body["input"]["format"] == "flac"
    assert set(httpd.puts) == {"/put/drums.ogg", "/put/no_drums.ogg"}
    assert all(b[:4] == b"OggS" and b"OpusHead" in b[:64] for b in httpd.puts.values())


def check_finished_call_waits_for_its_tracks():
    """A call that said done isn't repeated while the bucket listing lags;
    if its tracks never show up, the next try comes after SPLIT_WAIT."""
    w = World("scaleway")
    with service(w) as calls:
        w.submit(notation=False)
        w.tick(passes=2)  # the recording, then the call
        late = {k: w.s3.objs.pop(("results", f"{SONG}/v1/{k}")) for k in coordinator.STEMS}
        w.tick(passes=3)  # the listing doesn't show them yet
        assert len(calls) == 1, "a second paid call while the first one's tracks were on their way"
        for k, body in late.items():
            w.s3.objs["results", f"{SONG}/v1/{k}"] = body
        w.tick()
    assert w.rec()["state"] == "done" and len(w.rec()["splits"]) == 1
    w = World("scaleway")
    with service(w, lose=True) as calls:
        w.submit(notation=False)
        w.tick(passes=3)
        assert len(calls) == 1
        w.tick(minutes=coordinator.SPLIT_WAIT / 60 + 1)
    assert len(calls) == 2 and "never appeared" in (w.root / SONG / "v1" / "pipeline.log").read_text()


def check_notation_on_a_failed_job_starts_a_new_round():
    w = World("scaleway")
    port = server(w)
    with service(w, fail=99):
        w.submit(notation=False)
        w.tick(passes=6)
    assert w.rec()["state"] == "failed"
    with service(w) as calls:
        assert post(port, "/api/notation", {"project": SONG, "version": "v1"})[0] == 200
        rec = w.rec()
        assert rec["notation"] and rec["state"] == "open" and rec["generation"] == 2
        w.tick(passes=2)  # the tracks, then a rental for the notation
    assert len(calls) == 1 and len(w.vast.created) == 1
    assert w.vast.created[0][1]["env"]["VARIANTS"] == "adtof mdx23c fused"
    # failed while its rental is still being wound up: a clear refusal
    w = World()
    port = server(w)
    w.submit(notation=False)
    w.tick()
    rec, etag = jobs.load(SONG, "v1")
    rec["state"], rec["status"] = "failed", "the host broke"
    jobs.save(rec, etag)
    status, d = post(port, "/api/notation", {"project": SONG, "version": "v1"})
    assert status == 400 and "shut down" in d["error"] and not w.rec()["notation"], d


def check_tracks_rental_leaves_the_notation_its_tries():
    w = World()
    port = server(w)
    w.submit(notation=False)
    w.tick()
    a = attempt(w.rec())
    w.vast.run(a["instance"])
    w.stems_up()
    w.s3.objs["results", f"{SONG}/v1/workers/{a['claim']}.log"] = b"all variants uploaded\n"
    w.vast.rows.pop(a["instance"])
    w.tick(passes=3)
    assert post(port, "/api/notation", {"project": SONG, "version": "v1"})[0] == 200
    w.tick()
    for _ in range(coordinator.TRIES):
        fail_current(w)
    rec = w.rec()
    assert len(w.vast.created) == 1 + coordinator.TRIES, len(w.vast.created)
    assert rec["state"] == "failed" and "5 cloud GPUs" in rec["status"]


def check_older_tracks_are_not_adopted():
    """Tracks from before the job (a deleted version of the same name)."""
    w = World()
    w.submit(notation=False)
    rec, vdir = w.rec(), w.root / SONG / "v1"
    w.stems_up()
    for k in coordinator.STEMS:
        w.s3.modified["results", f"{SONG}/v1/{k}"] = datetime.fromtimestamp(rec["created"] - 60, UTC)
    w.tick(passes=2)
    assert not w.rec()["stems"] and not progress.playback_stem(vdir, "drums")
    w.s3.modified.clear()  # uploaded again, for this job
    w.tick()
    assert w.rec()["stems"] and progress.playback_stem(vdir, "drums")


def check_separator_refuses_strangers_cheaply():
    """deploy/separator.py: no token, no service; a stranger's request is
    refused before its body is read, and health checks are answered while
    a client stalls."""
    spec = importlib.util.spec_from_file_location(
        "separator", Path(__file__).parents[1] / "deploy" / "separator.py")
    sep = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sep)
    os.environ["SEPARATOR_TOKEN"] = ""
    assert not sep.authorized("Bearer ") and sep.handle("Bearer ", b"{}")[0] == 401
    os.environ["SEPARATOR_TOKEN"] = "t"
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), sep.Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    addr = httpd.server_address

    def first_line(head: bytes) -> bytes:
        with socket.create_connection(addr, timeout=3) as c:
            c.sendall(head)
            return c.recv(200).split(b"\r\n")[0]

    try:
        assert b" 401 " in first_line(b"POST / HTTP/1.1\r\nHost: x\r\n"
                                      b"Content-Length: 1000000\r\n\r\n")  # body never sent
        assert b" 413 " in first_line(b"POST / HTTP/1.1\r\nHost: x\r\nAuthorization: Bearer t\r\n"
                                      b"Content-Length: 1000000\r\n\r\n")
        with socket.create_connection(addr) as stalled:
            stalled.sendall(b"POST / HTTP/1.1\r\nHost: x\r\nAuthorization: Bearer t\r\n"
                            b"Content-Length: 50\r\n\r\n")  # and never the body
            assert b" 200 " in first_line(b"GET / HTTP/1.1\r\nHost: x\r\n\r\n")
            stalled.sendall(b"x" * 50)  # not JSON: answered 500, no separation
            assert b" 500 " in stalled.recv(200)
        assert sep.Handler.timeout and sep.MAX_BODY <= 512 * 1024
    finally:
        httpd.shutdown()

# ---- the web app's requests ----------------------------------------------

def server(w):
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), partial(serve.AppHandler, root=w.root))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd.server_address[1]


def post(port, path, body):
    c = http.client.HTTPConnection("127.0.0.1", port)
    c.request("POST", path, json.dumps(body), {"Content-Type": "application/json"})
    r = c.getresponse()
    return r.status, json.loads(r.read() or b"{}")


def check_requests():
    w = World()
    port = server(w)
    status, _ = post(port, "/api/create", {"project": SONG, "version": "v1",
                                           "url": "https://example.com/a.mp3", "notation": True})
    assert status == 200 and w.rec()["url"] == "https://example.com/a.mp3"
    status, d = post(port, "/api/create", {"project": SONG, "version": "v1",
                                           "url": "https://example.com/b.mp3"})
    assert status == 400, d
    for path, body in (("/api/rawbars", {"raw": True}), ("/api/delete", {}),
                       ("/api/retry", {})):
        status, d = post(port, path, {"project": SONG, "version": "v1", **body})
        assert status == 400, (path, d)
    w.tick()
    rec = w.rec()
    iid = attempt(rec)["instance"]
    w.vast.run(iid)
    w.worker_done(rec["variants"])
    w.tick()
    status, _ = post(port, "/api/rawbars", {"project": SONG, "version": "v1", "raw": True})
    assert status == 400, "meter changed with a rental unsettled"
    w.tick(passes=2)  # the finished rental is destroyed and confirmed gone
    status, d = post(port, "/api/rawbars", {"project": SONG, "version": "v1", "raw": True})
    assert status == 200, d
    rec = w.rec()
    assert rec["generation"] == 2 and rec["raw_bars"] and rec["state"] == "open"
    w.tick(passes=2)  # generation-1 markers must not finish generation 2
    rec = w.rec()
    assert rec["state"] == "open" and rec["done"] == []
    payload = w.vast.created[-1][1]
    assert payload["env"]["GENERATION"] == "2" and payload["env"]["RAW_BARS"] == "1"
    w.worker_done(rec["variants"], gen=2)
    w.tick(passes=3)
    assert w.rec()["state"] == "done" and not jobs.unsettled(w.rec())
    status, d = post(port, "/api/delete", {"project": SONG, "version": "v1"})
    assert status == 200, d
    assert jobs.load(SONG, "v1") == (None, None) and not (w.root / SONG / "v1").exists()

    # uploads: only a complete body becomes a job, and its original is stored first
    with socket.create_connection(("127.0.0.1", port)) as s:
        s.sendall(b"PUT /api/upload?project=song&version=cut&filename=a.mp3&gpu=1 HTTP/1.1\r\n"
                  b"Host: x\r\nContent-Length: 1000\r\n\r\n" + b"x" * 400)
        s.shutdown(socket.SHUT_WR)
        reply = s.recv(4096).decode()
    assert " 400 " in reply.split("\r\n")[0], reply
    assert jobs.load(SONG, "cut") == (None, None) and not (w.root / SONG / "cut").exists()
    c = http.client.HTTPConnection("127.0.0.1", port)
    c.request("PUT", "/api/upload?project=song&version=up&filename=a.mp3", b"x" * 1000)
    assert c.getresponse().status == 200
    rec = w.rec("up")  # the cloud site makes every job a cloud job
    assert w.s3.objs["results", rec["upload"]] == b"x" * 1000 and not rec["notation"]


def main():
    checks = [(n, f) for n, f in globals().items() if n.startswith("check_")]
    for name, f in checks:
        f()
        print(f"ok  {name}", flush=True)
    print(f"all {len(checks)} checks passed")


if __name__ == "__main__":
    main()
