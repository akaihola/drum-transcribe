# Stop the deletion guard deleting rentals an hour early

Found 2026-10-15 while deploying task [16] (its description, "The
deletion guard fires an hour early", has the evidence).

Every rental gets a guard: a job on Vast's own servers that deletes the
machine in case both the web app and the machine's worker fail to.
`vast.add_guard` started it 1 s past the first full hour after the
rental's deadline. Vast ran such jobs a few seconds past a full hour, up
to an hour before their start. So a rental whose 30-minute window crosses a full hour could be deleted at that
hour, while still loading or working: rental 56118859's guard (start
17:00:01 UTC) deleted it at 16:00:12, 19 minutes before its deadline.
That hits about half of all rentals, each time wasting an attempt and
its loading time.

2026-10-16, during the real-rental checks: three more. Rentals 56272851, 56272984
and 56273095 (claimed 16:53–16:55 UTC, deadlines 17:22–17:25, guards
starting 18:00:01) were deleted by Vast's scheduler at 17:00:08–09 UTC
(IP 13.216.37.47), one of them while its worker ran. Rentals claimed
before half past were never hit.

## First fix, which did not work (2026-12-28)

Still an hourly job, but starting an hour later. The paid check on
2026-12-29 rented machine 68835480 at 21:40 UTC with a deadline of 22:10
and a guard starting at 00:00:01. Vast's log shows that the guard deleted
the machine at 22:00:09. As in October, Vast ignored the start of an hourly
job and ran it at the next full hour. The rental cost about 2 cents.

The log's address had changed (`/api/v0/audit_logs/` answers 410, use
`/api/v1/audit_logs/`), so this was only confirmed on 2026-12-31.

## Second fix (2026-12-31, on branch `task/22-rental-guard`, not merged)

The guard is now a daily job at the hour at which it should delete. For a
deadline of 16:19 UTC it runs just past 17:00. Vast's guide to scheduled
backups describes daily jobs this way.
[gpu-resilience-handoff.md](../gpu-resilience-handoff.md), "Guard timing",
has the record and the price: if Vast's first DELETE fails too, the next
comes a day later (up to $4.32).

The branch also reads the log at its new address. The live site needs that
as well: when Vast gives no clear answer to a rental request, the log
decides whether there is a machine. Until this is deployed such a song
stays at "Checking what became of the previous rental".

Checked offline: `checks/gpu-jobs.py` tries deadlines around midnight, and
guards made late.

The first paid check of it, 2026-12-31 at 19:40 UTC, never got to the timing:
Vast refused the guard, because its start time had fractions of a second. The
check deleted the machine (69245445) at once, for under a cent. Whole seconds
are sent now. On the live site a refused guard would have ended every rental.

A free test the same evening aimed the guard at a machine that no longer
exists. Vast accepted it, but it was gone from Vast's list at 20:58 UTC, before
its hour. The web app's own sweep removes guards of machines that Vast no
longer lists, which may be why. So the timing needs a real machine.

## The real check (costs money: ask Antti first)

One cheap rental for about 1.5 hours at no more than $0.10/h: roughly
$0.15 if all goes well. It costs more if the script can't delete the machine
(killed, atom asleep, Vast not answering): up to $2.40 a day until the guard
or someone does. So keep atom awake. The whole run takes 1.5 to 2.6 hours. On
atom, in a checkout of this branch:

```bash
PYTHONPATH=src python3 checks/guard-rental.py
```

It rents at 40 minutes past the hour, sets the guard, only watches, and
deletes whatever is left. Afterwards `uv run vastai show instances` and
`uv run vastai show scheduled-jobs` must list nothing of it.

- `RESULT: GOOD`, and `nor is its guard` after it: merge the branch, then
  deploy.
- `TOO EARLY` or `TOO LATE`: don't merge. Vast's daily jobs don't keep to
  their hour either.
- `UNCLEAR`, or an error: nothing is proved; read the output first.
