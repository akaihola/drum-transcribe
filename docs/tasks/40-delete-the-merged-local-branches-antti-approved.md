# Delete the merged local branches Antti approved

Old task branches clutter `agent@tinni:~/prg/drum-transcribe`. Their commits are already in `main`.
This task deletes those local branches and nothing else.

## Approval

Antti approved this deletion on 2026-12-04. Do not ask him again.
Ask only if the fresh check below finds something that still uses a branch.

## Source

The 2026-11-30 portfolio review lists these branches as safe to delete: [agent@tinni:~/my-knowledge/docs/reviews/2026-11-30-portfolio-decisions.md](http://tinni/my-knowledge/docs/reviews/2026-11-30-portfolio-decisions.md?f).
See the block "Caller check of these safe deletions" under "Music tools".
It says: "46 merged branches: clear." The checker counted 68 across five music repositories, not 46.
On 2026-12-04 a count found 21 merged branches that no worktree had checked out.
Treat both numbers as leads. The fresh check decides.

## Scope

Only local merged branches in `drum-transcribe`.
Every other item in that review block is out of scope.

## Fresh check before deleting

Run these in `agent@tinni:~/prg/drum-transcribe` and keep the output for the commit message.

1. `git branch --merged main` lists the candidates. Drop `main`.
2. `git worktree list` shows branches in use. Drop every branch a worktree has checked out.
3. Drop every branch an open task in `TASKS.md` or `docs/tasks/` names.
4. Drop every branch a live T3 thread uses. The pacer's launch records are in `agent@tinni:~/.local/state/kandev-pacer/t3/`.
   The shared tracker rules keep a branch while its T3 thread exists.
5. Never delete `retained/*` branches or any ref another rule protects.

If a check finds a reader, keep that branch and report it.

## Deleting

- Count the local branches before: `git branch | wc -l`.
- Delete each remaining candidate with `git branch -d`. Never use `-D`.
- Count again after. Report both counts and the kept branches with reasons.

The same branches may exist on atom. The mirror timer may re-create `atom/*` refs.
Both are acceptable; do not chase them.

## Done when

Done when `git branch --merged main` lists only `main` and the branches kept for a stated reason,
and the before and after counts are in the commit message that removes this task.
