"""Does Vast's scheduled DELETE wait for the deadline? Rents one real, cheap
machine to find out (gpu-resilience-handoff.md, "Guard timing"). COSTS MONEY:
about 1.5 hours at no more than $0.10/h, so at most about $0.15.

Run it on atom, which holds the key (~/.config/vastai/vast_api_key):

    PYTHONPATH=src python3 checks/guard-rental.py

It waits until 40 minutes past the hour, rents the cheapest machine and gives
it the web app's own guard (vast.add_guard) with a deadline 30 minutes later.
Then it only watches: the machine must survive the first full hour, and Vast
must delete it at the second. At the end it deletes whatever is left, also
after Ctrl-C.
"""

import json
import os
import time
from pathlib import Path

from drum_transcribe import vast

MAX_HOURLY = 0.10  # $/h with the disk
LABEL = f"guard-timing/{int(time.time())}"  # the web app sweeps only its own labels
QUERY = {"type": "on-demand", "verified": {"eq": True}, "external": {"eq": False},
         "rentable": {"eq": True}, "rented": {"eq": False}, "num_gpus": {"eq": 1},
         "allocated_storage": 10, "order": [["dph_total", "asc"]]}


def say(text: str) -> None:
    print(time.strftime("%H:%M:%S UTC ", time.gmtime()) + text, flush=True)


def listed() -> list[int] | None:
    """Our machine as Vast lists it, or None if Vast gave no clear answer."""
    try:
        return [row["id"] for row in vast.instances() if row.get("label") == LABEL]
    except (vast.Uncertain, vast.Rejected) as e:
        say(f"no answer from Vast ({e})")
        return None


def watch(until: float) -> bool:
    """Wait for the machine to go: gone means missing from two lists in a row."""
    missing = 0
    while missing < 2 and time.time() < until:
        time.sleep(30)
        ids = listed()
        if ids is not None:
            missing = 0 if ids else missing + 1
    return missing == 2


def clean_up(machines: set[int], quiet: float) -> None:
    """Delete the machine until Vast has not listed it for ``quiet`` seconds,
    then its guard."""
    last_seen = time.time()
    while time.time() < last_seen + quiet:
        ids = listed()
        if ids is None or ids:
            last_seen = time.time()
        for iid in ids or []:
            machines.add(iid)
            say(f"deleting machine {iid}")
            try:
                vast.destroy(iid)
            except (vast.Uncertain, vast.Rejected) as e:
                say(f"not deleted yet ({e})")
        time.sleep(20)
    for guard in vast.guards():
        if vast.guard_target(guard) in machines:
            vast.remove_guard(guard["id"])
    say("nothing of this check is left at Vast")


def main() -> None:
    os.environ["VAST_API_KEY"] = (
        Path.home() / ".config/vastai/vast_api_key").read_text().strip()
    wait = (40 * 60 - time.time()) % 3600
    say(f"renting in {wait / 60:.0f} minutes")
    time.sleep(wait)
    offer = vast.offers(QUERY)[0]
    if offer["dph_total"] > MAX_HOURLY:
        raise SystemExit(f"nothing rented: the cheapest costs ${offer['dph_total']:.3f}/h")
    claimed = time.time()
    deadline = claimed + 30 * 60
    second_hour = (claimed // 3600 + 2) * 3600
    machines, quiet = set(), 600  # a create without a clear answer may still land
    try:
        iid = vast.create(offer["id"], {
            "client_id": "me", "image": "python:3.12-slim", "disk": 10, "label": LABEL,
            "env": {}, "onstart": "", "runtype": "ssh", "price": None,
            "cancel_unavail": True})
        machines, quiet = {iid}, 60
        say(f"rented machine {iid} at ${offer['dph_total']:.3f}/h")
        vast.add_guard(iid, deadline)
        say(f"guard set; deadline {time.strftime('%H:%M:%S', time.gmtime(deadline))}")
        gone = watch(second_hour + 300)
        say("the machine is gone" if gone else "the machine is still there")
        deletes = [e for e in vast.audit_log()
                   if e.get("api_route") == "api.instance_DELETE" and e["created_at"] >= claimed
                   and str(iid) in json.dumps(e.get("args"))]
        for e in deletes:
            say("Vast's log: deleted at "
                + time.strftime("%H:%M:%S", time.gmtime(e["created_at"]))
                + f" by {[v for k, v in e.items() if 'ip' in k.split('_')]}")
        if not gone:
            say("RESULT: TOO LATE, the guard did not delete it at the second full hour")
        elif not deletes:
            say("RESULT: UNCLEAR, Vast's log does not show who deleted it")
        elif min(e["created_at"] for e in deletes) < deadline:
            say("RESULT: TOO EARLY, before the deadline")
        else:
            say("RESULT: GOOD, deleted only after the deadline")
    finally:
        clean_up(machines, quiet)


if __name__ == "__main__":
    main()
