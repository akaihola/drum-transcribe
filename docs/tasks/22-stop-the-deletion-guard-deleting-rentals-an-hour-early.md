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

## Second fix (2026-12-31)

The guard is now a daily job at the hour at which it should delete. For a
deadline of 16:19 UTC it runs just past 17:00. Vast's guide to scheduled
backups describes daily jobs this way.
[gpu-resilience-handoff.md](../gpu-resilience-handoff.md), "Guard timing",
has the record and the price: if Vast's first DELETE fails too, the next
comes a day later (up to $4.32).

The fix also reads the log at its new address. The live site needed that
as well: when Vast gives no clear answer to a rental request, the log
decides whether there is a machine. With the old address such a song
stayed at "Checking what became of the previous rental".

Checked offline: `checks/gpu-jobs.py` tries deadlines around midnight, and
guards made late.

The first paid check of it, 2026-12-31 at 19:40 UTC, never got to the timing:
Vast refused the guard, because its start time had fractions of a second. The
check deleted the machine (69245445) at once, for under a cent. Whole seconds
are sent now. On the live site a refused guard would have ended every rental.

A free test the same evening aimed the guard at a machine that no longer
exists. Vast accepted it, but it was gone from Vast's list at 20:58 UTC, before
its hour. The web app's own sweep removes guards of machines that Vast no
longer lists, which may be why. So the timing needed a real machine.

## Confirmed on a real rental (2026-12-31)

`checks/guard-rental.py` rented machine 69263106 at 21:40 UTC with a
deadline of 22:10. Its daily guard let 22:00 pass and deleted the machine at
23:00:08, as Vast's log shows. The check then found no machine and no guard
left. The 80 minutes cost about 6 cents.

## In use since 2027-01-01

Antti approved the merge and started the deployment. The website runs
`3a3f756`; its pages open and every kind of sound plays. The first real
rental with the new guard comes with the next song whose notation is made.
Next: Antti accepts the task.
