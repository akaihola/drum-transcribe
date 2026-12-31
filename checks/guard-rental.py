"""Does Vast's scheduled DELETE wait for the deadline? Rents one real, cheap
machine to find out (gpu-resilience-handoff.md, "Guard timing"). COSTS MONEY:
about 1.5 hours at no more than $0.10/h, so roughly $0.15 if all goes well.
It costs more if this script can't delete the machine: killed, atom asleep, or
Vast not answering. Then only the guard is left, and if its first DELETE fails
its last one comes a day later ($2.40). It keeps trying until Vast answers.

Run it on atom, which holds the key (~/.config/vastai/vast_api_key):

    PYTHONPATH=src python3 checks/guard-rental.py

It waits until 40 minutes past the hour, rents the cheapest machine and gives
it the web app's own guard (vast.add_guard) with a deadline 30 minutes later.
Then it only watches: the machine must survive the first full hour, and Vast
must delete it at the second. At the end it deletes whatever is left, also
after Ctrl-C, and keeps looking for 10 minutes before it says so.
"""

import json
import os
import re
import time
from pathlib import Path

from drum_transcribe import vast

MAX_HOURLY = 0.10  # $/h with the disk
LABEL = f"guard-timing/{int(time.time())}"  # the web app sweeps only its own labels
QUERY = {"type": "on-demand", "verified": {"eq": True}, "external": {"eq": False},
         "rentable": {"eq": True}, "rented": {"eq": False}, "num_gpus": {"eq": 1},
         "allocated_storage": 10, "order": [["dph_total", "asc"]]}


def say(text: str) -> None:
    print(clock(time.time()) + " UTC " + text, flush=True)


def clock(t: float) -> str:
    return time.strftime("%H:%M:%S", time.gmtime(t))


def listed(machine: int | None) -> list[int] | None:
    """Our machine as Vast lists it, or None if Vast gave no clear answer."""
    try:
        return [row["id"] for row in vast.instances()
                if row["id"] == machine or row.get("label") == LABEL]
    except (vast.Uncertain, vast.Rejected) as e:
        say(f"no answer from Vast ({e})")
        return None


def watch(machine: int, until: float) -> tuple[float, bool]:
    """Wait for the machine to go; when Vast last listed it, and whether
    Vast then answered without it."""
    seen = spoke = time.time()
    while time.time() < until:
        time.sleep(30)
        if time.time() > spoke + 600:
            spoke = time.time()
            say(f"still watching; Vast last listed it at {clock(seen)}")
        ids = listed(machine)
        if ids:
            seen = time.time()
        elif ids == [] and time.time() > seen + 120:
            return seen, True
    return seen, False


def result(machine: int, claimed: float, deadline: float, second_hour: float,
           seen: float, gone: bool) -> str:
    """What Vast's own log says about who deleted the machine, and when."""
    deletes = [e for e in vast.audit_log(claimed)
               if e.get("api_route") == "api.instance_DELETE" and e["created_at"] >= claimed
               and re.search(rf"\b{machine}\b", json.dumps(e.get("args")))]
    for e in deletes:
        say(f"Vast's log: DELETE at {clock(e['created_at'])} by {e.get('key_type')}")
    ours = [e["created_at"] for e in deletes if e.get("key_type") == "scheduled_job"]
    if ours and min(ours) < deadline:
        return "TOO EARLY, Vast's scheduler deleted it before the deadline"
    if len(ours) < len(deletes):
        return "UNCLEAR, a DELETE came from elsewhere than Vast's scheduler"
    if ours and not gone:
        return "UNCLEAR, Vast's scheduler tried, but the machine was not seen to go"
    if ours and min(ours) < second_hour + 300 and seen > second_hour - 300:
        return "GOOD, Vast's scheduler deleted it at the second full hour"
    if not ours and seen > second_hour + 200:
        return "TOO LATE, still there after the second full hour"
    return "UNCLEAR, Vast's lists and log do not show what happened"


def clean_up(machine: int | None) -> None:
    """Delete the machine until Vast has not listed it for 10 minutes (a
    rental without a clear answer may still appear), then its guard."""
    machines = {machine} if machine else set()
    say("deleting what is left, then making sure for 10 minutes")
    seen = time.time()
    while True:
        ids = listed(machine)
        if ids == [] and time.time() >= seen + 600:
            break
        if ids != []:
            seen = time.time()
        machines.update(ids or [])
        for iid in machines:
            try:
                vast.destroy(iid)
            except (vast.Uncertain, vast.Rejected):
                pass  # already gone, or tried again below while still listed
        time.sleep(20)
    say("no machine of this check is left at Vast")
    for guard in vast.guards():
        if vast.guard_target(guard) in machines:
            vast.remove_guard(guard["id"])
    say("nor is its guard")


def main() -> None:
    os.environ["VAST_API_KEY"] = (
        Path.home() / ".config/vastai/vast_api_key").read_text().strip()
    wait = (40 * 60 - time.time()) % 3600
    say(f"renting in {wait / 60:.0f} minutes; keep this computer awake")
    time.sleep(wait)
    vast.audit_log(time.time())  # without it there would be no result: fail before renting
    offers = [o for o in vast.offers(QUERY) if o["dph_total"] <= MAX_HOURLY][:5]
    claimed = time.time()
    if not 40 <= claimed % 3600 / 60 < 45:
        raise SystemExit("nothing rented: woke up too late, start again")
    deadline = claimed + 30 * 60
    second_hour = (claimed // 3600 + 2) * 3600
    machine = None
    try:
        for offer in offers:  # Vast refuses some; one refused was not rented
            try:
                machine = vast.create(offer["id"], {
                    "client_id": "me", "image": "python:3.12-slim", "disk": 10,
                    "label": LABEL, "env": {}, "onstart": "", "runtype": "ssh",
                    "price": None, "cancel_unavail": True})
                break
            except vast.Rejected as e:
                say(f"offer refused ({e})")
        if machine is None:
            say(f"nothing rented: no machine to be had for ${MAX_HOURLY:.2f}/h or less")
            return
        say(f"rented machine {machine} at ${offer['dph_total']:.3f}/h")
        vast.add_guard(machine, deadline)
        say(f"guard set; deadline {clock(deadline)}, so Vast should delete it just "
            f"after {clock(second_hour)}")
        seen, gone = watch(machine, second_hour + 300)
        say(f"Vast last listed it at {clock(seen)}")
        say("RESULT: " + result(machine, claimed, deadline, second_hour, seen, gone))
    except (vast.Uncertain, vast.Rejected) as e:
        say(f"FAILED: {e}")  # now: cleaning up takes a while
        raise
    finally:
        clean_up(machine)


if __name__ == "__main__":
    main()
