# Stop the deletion guard deleting rentals an hour early

Found 2026-10-15 while deploying task [16] (its description, "The
deletion guard fires an hour early", has the evidence).

Every rental gets a guard: a job on Vast's own servers that deletes the
machine in case both the web app and the machine's worker fail to.
`vast.add_guard` starts it 1 s past the first full hour after the
rental's deadline. Vast runs such a job at the first hourly tick (a few
seconds past minute 0) at which its start is less than an hour away. So
a rental whose 30-minute window crosses a full hour is deleted at that
hour, while still loading or working: rental 56118859's guard (start
17:00:01 UTC) deleted it at 16:00:12, 19 minutes before its deadline.
That hits about half of all rentals, each time wasting an attempt and
its loading time.

2026-10-16, during the real-rental checks: three more. Rentals 56272851, 56272984
and 56273095 (claimed 16:53–16:55 UTC, deadlines 17:22–17:25, guards
starting 18:00:01) were deleted by Vast's scheduler at 17:00:08–09 UTC
(IP 13.216.37.47), one of them while its worker ran. Rentals claimed
before half past were never hit.

## Fix (2026-12-28, on branch `task/22-rental-guard`, not merged)

The guard now starts one hour after the full hour at which it should
delete (+3600 s, not +1 s). For a deadline of 16:19 UTC it starts at 18:00
and should delete at 17:00.

The first plan was half past (+1800 s). A tested candidate did that, but
the record speaks against it. The four early deletions rule out one of
the two scheduler rules it was built for (jobs run from the hour
*containing* their start). A third rule, jobs run if they start by the end
of the next clock hour, fits the record as well, and under it half past
still deletes an hour early. One full hour is on time under both rules
left. The table is in
[gpu-resilience-handoff.md](../gpu-resilience-handoff.md), "Guard timing".

What the candidate's work found, still true:

- Vast documents none of this, so no offline check can prove the timing.
- If the scheduler or our reading is off the other way, a guard deletes an
  hour late. That costs at most about $0.18 more, and only when the worker
  and the web app both failed to delete the machine.
- A missed scheduler check, or a DELETE that fails, also adds an hour.
- The IP address of Vast's scheduler (13.216.37.47) is what October's logs
  showed; it may have changed.

Also open: every recorded guard ran at the first full hour after it was
made, so Vast may ignore the start time altogether. Then no start time
helps, and the guard has to be set differently.

Checked offline: `checks/gpu-jobs.py` has every deadline of an hour under
both rules, and fails with +1 s and with +1800 s.

## The real check (costs money: ask Antti first)

One cheap rental for about 1.5 hours, at most $0.10/h: at most about
$0.15. On atom, in a checkout of this branch:

```bash
PYTHONPATH=src python3 checks/guard-rental.py
```

It rents at 40 minutes past the hour, sets the guard, only watches, and
deletes whatever is left. Afterwards `uv run vastai show instances` and
`uv run vastai show scheduled-jobs` must list nothing of it.

- `RESULT: GOOD`: merge the branch, then deploy.
- `TOO EARLY`: don't merge. Vast ignores the start, or looks further ahead.
- `TOO LATE`: don't merge before looking at the cost again.
- `UNCLEAR`, or an error: nothing is proved; read the output first.
