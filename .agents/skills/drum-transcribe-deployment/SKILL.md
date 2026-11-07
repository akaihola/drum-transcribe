---
name: drum-transcribe-deployment
description: Deploy or troubleshoot the drum-transcribe cloud app from atom.
---

# Drum-transcribe deployment

Read [cloud operations](../../../docs/operations.md?f) and [GPU workers](../../../docs/gpu-workers.md?f) before deploying. Work on atom under the current SSH instructions: a tmux pane on agent@tinni running `ssh -tt akaihola@atom`, where Antti presses Enter and types the password.

Verified on 2026-11-07: the saved pane in `.claude/deploy-atom/pane-id.txt`
can disappear when its tmux window closes. Check `tmux list-panes -a`
before using it. Restore the login window with `tmux new-window -P -F
'#{pane_id}' -t 0: -n drum-deploy-atom -c /home/agent/prg/drum-transcribe
bash`, save its returned pane ID, and type the SSH command with
`tmux send-keys -t PANE_ID -l 'ssh -tt akaihola@atom'` without sending
Enter. The trailing colon in `-t 0:` selects session 0; `-t 0` targets
window 0 and fails if that window exists. Ask Antti to reply `connected`
after login; recreating the pane does not start a deployment watcher.

Verified on 2026-11-07 during the web release:

- A browser that fetched the next script version before deployment kept
  the old player after the container became ready. The response advertised
  `Cache-Control: max-age=14400`. Re-fetching that exact URL with
  `fetch(url, {cache: "reload"})` returned the deployed bytes; navigating
  again loaded the new module. Compare the served scripts' SHA-256 with
  the release checkout and inspect the rendered player. Avoid fetching
  the next version tag before the container is ready.
- In the phone player's More menu, close the dialog with its **Close**
  button before interacting with the player. The dialog covers the More
  button. T3 preview accepts `role=button[name="Close"]`; its role-selector
  syntax rejects the additional `[exact=true]` attribute.

Verified on 2026-11-06, atom's Scaleway CLI 2.60.0:

- `container container update` takes `secret-environment-variables.KEY=value` (its help says `secret-environment-variables.{key}`); the `.0.key`/`.0.value` form is rejected before any change. The keyed form set all thirteen secrets on the live web container. Check the names, never the values, with `-o json | jq '.secret_environment_variables | keys'` (an object of name → hash).
- A secret update redeploys the container by itself, picking up the web image already pushed under its tag. A `redeploy` sent right after it is refused with "transient state error … updating"; wait for `ready` instead.
- `container create` wants `memory-limit-bytes` with a unit (`12GB`); a byte count is refused.
- atom's `main` had diverged from tinni's (atom-only commits since 95037a2), so deployments build from a detached worktree, `~/prg/drum-transcribe-deploy` (until 2026-11-06 `…-deploy-93fa03b`), moved to tinni's main with `git fetch agent@tinni:prg/drum-transcribe main` and `git -C ~/prg/drum-transcribe-deploy checkout --detach FETCH_HEAD` (atom reaches tinni over SSH). The secret files stay in `~/prg/drum-transcribe`.
- A web-only change needs the web image built from that worktree, pushed as `webapp:test`, then `container redeploy`; wait for `ready`. Bump the phone scripts' `?v=` tag (serve.py, mobile.js) with every change to them: Cloudflare keeps old copies.
- `git log` in the pane opens a pager; export `PAGER=cat GIT_PAGER=cat` in pasted scripts.
- `podman login ghcr.io -u akaihola` needs a classic GitHub token with `write:packages`; a wrong token gives "403 Forbidden".
