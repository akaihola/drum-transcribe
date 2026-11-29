# Issue tracking for drum-transcribe

Rules for TASKS.md usage are at the bottom of the file. The format and workflow come
from Filemill's TASKS.md.

Current task status lives here. [The roadmap](docs/roadmap.md) and handoff documents
provide background; their historical plans do not set task status.

## Unverified proposals

- [7] Verify recording
  <!-- hai:{"id":"simple-b4eb55961f8ad9a7","updatedAt":"2026-10-03T17:40:57.897Z"} -->

- [6] Measure recording alignment
  <!-- hai:{"id":"simple-12ed7b4195ff20ff","updatedAt":"2026-10-03T17:40:41.277Z"} -->

- [1] Decide scope of feedback-driven correction
  <!-- hai:{"id":"simple-1847537fd7ed7448","updatedAt":"2026-10-03T17:38:43.030Z"} -->

- [2] PDF export
  <!-- hai:{"id":"simple-db8f0589550798ee","updatedAt":"2026-10-03T17:38:59.302Z"} -->

- [3] Check need for firewall rule
  <!-- hai:{"id":"simple-c856aacf0be13947","updatedAt":"2026-10-03T17:39:20.353Z"} -->

## Ordered backlog

- [22] Stop the deletion guard deleting rentals an hour early
  <!-- hai:{"id":"simple-fc10f727-9e53-42af-af3b-e84d77d2ef85","createdAt":"2026-10-15T20:35:43.177Z","updatedAt":"2026-10-15T20:35:43.177Z"} -->

## Scheduled

- [8] Cloud GPU checks on real rentals
  <!-- hai:{"id":"simple-6497f32cbc441249","updatedAt":"2026-10-14T21:18:30.018Z"} -->

## In Progress

- [~] [*] Apply vault 475 completion rules and retire finished records
      <!-- hai:{"id":"simple-0e990b29-4e50-401a-b2e0-c6c906604602","createdAt":"2026-11-29T19:07:00.166Z","updatedAt":"2026-11-29T19:07:00.166Z"} -->

- [~] [37] Keep iPad practice tracks in sync and restore the opening
      <!-- hai:{"id":"simple-e879ec27-30d0-43f4-afb6-62b716c2104a","createdAt":"2026-11-08T17:16:07.330Z","updatedAt":"2026-11-08T21:03:15.831Z"} -->

- [~] [36] Play processed tracks on older macOS browsers
      <!-- hai:{"id":"simple-e210c992-256f-45a6-b58a-76655d0b9d26","createdAt":"2026-11-08T16:49:44.844Z","updatedAt":"2026-11-08T17:28:15.809Z"} -->

## Completed / Accepted

- [x] [39] Make the practice click accent optional and off by default
      <!-- hai:{"id":"simple-989109ec-0098-4013-aba3-1765b20db8ba","createdAt":"2026-11-08T19:58:05.404Z","updatedAt":"2026-11-09T17:13:53.192Z"} -->

- [x] [35] Compare drum extraction and transient-preserving slowdown at 0.4x
      <!-- hai:{"id":"simple-b574f3e6-8d2d-46d1-958c-4c11860b899a","createdAt":"2026-11-08T10:31:56.277Z","updatedAt":"2026-11-08T13:37:59.570Z"} -->

- [x] [5] Block network scanners
  <!-- hai:{"id":"simple-d9594726c5ac8fca","updatedAt":"2026-10-07T04:05:06.729Z"} -->

- [x] [10] Use compact tree and sideways player layouts
  - Depends on: [4]
  <!-- hai:{"updatedAt":"2026-10-04T21:50:32.789Z"} -->

- [x] [4] Compress player nodes UI
  <!-- hai:{"id":"simple-0082f116ae303884","updatedAt":"2026-10-03T17:39:46.164Z"} -->

- [x] [*] Show backing download percentage in the Loading button's circular indicator.
  <!-- hai:{"id":"simple-8f353ed6b83489a9","updatedAt":"2026-10-03T17:41:33.474Z"} -->

- [x] [*] Make backing selection respond immediately and show audio loading progress.
  <!-- hai:{"id":"simple-4179ed2eade00883","updatedAt":"2026-10-03T17:41:46.978Z"} -->

- [x] [9] Robust GPU jobs
  <!-- hai:{"id":"simple-d8c0e35b43a17e77","updatedAt":"2026-10-03T17:42:31.492Z"} -->

- [x] [*] Adopt Filemill's TASKS.md convention, link it from AGENTS.md and the roadmap,
      and seed it with this project's outstanding work.
  <!-- hai:{"id":"simple-14d12577ba3cdc94","updatedAt":"2026-10-03T17:42:36.974Z"} -->

[*]: TASKS.md

---

[1]: docs/tasks/1-decide-scope-of-feedback-driven-correction.md

<!-- hai:reserved-numbers:1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,39 -->

[2]: docs/tasks/2-pdf-export.md

[3]: docs/tasks/3-check-need-for-firewall-rule.md

[4]: docs/tasks/4-compress-player-nodes-ui.md

[5]: docs/tasks/5-block-network-scanners.md

[6]: docs/tasks/6-measure-recording-alignment.md

[7]: docs/tasks/7-verify-recording.md

[8]: docs/tasks/8-cloud-gpu-checks-on-real-rentals.md

[9]: docs/tasks/9-robust-gpu-jobs.md

[10]: docs/tasks/10-responsive-player-layouts.md

[22]: docs/tasks/22-stop-the-deletion-guard-deleting-rentals-an-hour-early.md

[35]: docs/tasks/35-compare-drum-extraction-and-transient-preserving-slowdown-at-0-4x.md

[36]: docs/tasks/36-play-processed-tracks-on-older-macos-browsers.md

[37]: docs/tasks/37-keep-ipad-practice-tracks-in-sync-and-restore-the-opening.md

[39]: docs/tasks/39-make-the-practice-click-accent-optional-and-off-by-default.md

## Rules

Here are the rules for TASKS.md usage:

### TASKS.md maintenance sessions

- In `## Completed / Accepted`, `- [ ] [N] summary` or `- [ ] [*] summary` means
  completed work awaiting user acceptance. `- [x] [N] summary` or `- [x] [*] summary`
  means the user has accepted it. Only user acceptance changes `[ ]` to `[x]`;
  completion, tests and deployment do not.
- Move newly completed issues into `## Completed / Accepted` with `[ ]`.
- During the next maintenance run, remove only `[x]` issues from this section, plus
  their unused description files and reference-style links. Keep `[ ]` issues and any
  files or links still referenced by another issue.
- Each issue must retain either
  - a numbered reference-style link such as `[1]` to a description file, or
  - `[*]` to indicate no description file is needed for a simple task.
- `[~]` marks an issue that is actively in progress. Keep its `[N]` or `[*]` identifier,
  for example `- [~] [*] summary`. When the issue is complete, move it to
  `## Completed / Accepted` with `[ ]`, pending user acceptance.
- Link references are listed between `## Completed / Accepted` and `## Rules`.
- Keep summaries concise. Move detailed requirements, rationale, examples and acceptance
  criteria into `docs/tasks/N-issue-description.md`; preserve simple tasks inline. Reuse
  an existing description for the same issue.
- For a new description, use the first unused number, checking both this file and
  description filenames in Git history. Do not reuse numbers of accepted issues.
- The section records work status; the checkbox in `## Completed / Accepted` records
  user acceptance. Completed descriptions retain historical requirements, paths and
  validation results; they are not current implementation instructions. Date later
  corrections and distinguish regressions from earlier work.
- Any completed tasks which haven't yet been moved from `## In Progress` to
  `## Completed / Accepted` should be moved there.
- Any in progress tasks which haven't yet been moved from `## Ordered backlog` or
  `## Scheduled` to `## In Progress` should be moved there.
- Ensure there are no duplicate sections, and that they are in the correct order:
  `## Unverified proposals` -> `## Ordered backlog` -> `## Scheduled` ->
  `## In Progress` -> `## Completed / Accepted` -> `## Rules`.

### Modifying issues

- Ensure dependencies between issues are correctly updated.
- State dependencies using
  - indented `- Depends on: [N]` bullets in TASKS.md, and
  - YAML frontmatter in description files.
- Ensure backlog order respects dependencies.
- When you move an issue, preserve its identifier, text and line wrapping. Change only
  the status checkbox when completion or user acceptance requires it. This keeps moves
  identifiable in Git and reduces avoidable conflicts.

### Workflow for new issue completion

`## Ordered backlog` and `## Scheduled` are the pacer's launch queue.
An agent or person doing the work itself must create or move the issue straight
to `## In Progress` on `main`, commit that change, then create the worktree branch
from there. `## Scheduled` is only for issues the heartbeat hands to the pacer.

Below, `<filename>@<branch>` means you must operate on the file in the specified branch.

1. Choose an issue and schedule work.

- Pick a backlog issue from `TASKS.md@main`. Pick the first issue that has no dependency
  on any uncompleted issue.
- Move it under `## Scheduled` in `TASKS.md@main` and remove it from
  `## Ordered backlog` and commit `main`.

2. Work on the issue.

- Move the issue under `## In Progress` in `TASKS.md@<worktree-branch>`, ensure no copy
  is left in `## Ordered backlog` or `## Scheduled`.
- Create or update, review and refine a plan in
  `docs/tasks/<N-issue-description>.md@<worktree-branch>`, if more description is needed
  than nicely fits in a bullet point. If you created a plan document, link to it using a
  new `[N]` reference-style link.
- If needed, reword the issue in `TASKS.md@<worktree-branch>` to be more accurate.
- Commit the description file, if any, and `TASKS.md@<worktree-branch>`.
- Implement the plan, and lint, test, review and refine the implementation in the
  worktree feature branch.

3. Merge and deploy.

- Rebase the worktree feature branch on `main` and resolve any conflicts.
- Merge the rebased branch on `main`.
- Keep the worktree and branch after merging. Remove them only when the user
  explicitly requests it.
- Move the issue from `## In Progress` to `## Completed / Accepted` in `TASKS.md@main`
  with `[ ]`, pending user acceptance, and commit.
- Do any deployment steps if defined in the general development workflow.
