Antti wants to hear which slowdown preserves drum attacks and how long it would take and cost for a four-minute recording. This experiment will extract drums from https://youtu.be/GZOkyQx3jIw, use 11:35–11:55 as the common listening excerpt, and publish a temporary comparison inside https://plokkaus.vempai.men.

Owner: this T3 research coordinator thread. Next action: confirm atom access, produce comparable renders, measure runtime and publish the listening page. Heavy processing and deployment run on akaihola@atom; implementation is in agent@tinni's migrated development checkout.

Required comparisons: aubio and librosa onset detection; original-speed onset slices with silence, tail-only stretching and tail loops/crossfades; Rubber Band, SoundTouch and Bungee where available; additional distinct useful algorithms discovered from primary sources. Audit the named applications Shuriken, vitracker, subsample, Decent Sampler, Logic and Renoise rather than silently treating a reproduction as the actual app.

Controls: original mix, extracted drums at 1x, and common-input full-stretch baselines; 20 seconds from source 695 seconds, 0.4x target, 50-second output. Preserve microtiming and stereo. Fetch context around the excerpt to limit separation edge effects. Record model/tool versions, parameters, provenance, onset maps and automatic/manual verification status. Keep source-quality differences separate from slowdown differences.

Report measured clip runtimes separately from extrapolations and historical evidence. For four-minute inputs, show extraction plus slowdown cost/time across local CPU, cloud CPU and GPU environments, including startup, downloads and encoding overhead assumptions. Do not imply untested hardware was benchmarked.

Acceptance: working temporary page with playable labelled audio, reproducible scripts and honest method coverage/limitations, primary-source references and understandable time/cost estimates. User acceptance remains separate from completion. No new continuing rental or recurring scheduler is required.

Research child: source review completed on 2026-11-08; findings are persisted in [the source review](../../trials/drum-slowdown/research.json) and [the experiment record](../drum-slowdown-experiment.md).

## Prepared; atom login is the next action

2026-11-08: Antti can now review committed experiment code and the listening-page design, but no requested-song audio has been produced and nothing is live. Commit 2849a09 prepares 19 slowdown variants plus two references, measured-runtime capture, primary-source coverage and dated cost scenarios. Synthetic tests confirmed exact stereo attack placement for silence and loop policies; Chromium confirmed 5 s → 12.5 s → 5 s switching and no horizontal overflow at 390 px. PinchTab navigation failed twice with a browser-not-ready 503; T3 preview supplied the browser check. These are preparation checks, not verification of the Hancock excerpt or atom's toolchain.

Antti's next action: in agent@tinni tmux session 0, select window drum-slowdown-atom (pane %29), press Enter on the prepared `ssh -tt akaihola@atom`, enter the password only in that pane, and reply `connected` in [the coordinator thread](t3-thread://v1/f92bcff5-0a79-4401-80af-ac7a2ad7eada). No login watcher is registered.

Coordinator's next action after that reply: inspect the connected pane, transfer the committed revision into atom's deployment checkout, run the pinned experiment using atom's existing model environment, fix any actual engine failures, review onsets and audio, run the existing file-sandbox/hostile-name checks, finalize four-minute estimates, upload only experiment results, deploy the trusted page and verify it live. The prepared route is `/experiments/drum-slowdown`; that URL is not yet published. Actual application exports (Shuriken, Logic, Decent Sampler, Renoise, Vitracker and subsample) remain untested and must not be represented as equivalent to custom primitive-based renders.

Keep In Progress. No acceptance request until the requested listening comparison and its limitations are concrete and viewable.
