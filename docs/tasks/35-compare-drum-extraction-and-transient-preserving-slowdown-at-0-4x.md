Antti wants to hear which slowdown preserves drum attacks and how long it would take and cost for a four-minute recording. This experiment will extract drums from https://youtu.be/GZOkyQx3jIw, use 11:35–11:55 as the common listening excerpt, and publish a temporary comparison inside https://plokkaus.vempai.men.

Owner: this T3 research coordinator thread. Next action: confirm atom access, produce comparable renders, measure runtime and publish the listening page. Heavy processing and deployment run on akaihola@atom; implementation is in agent@tinni's migrated development checkout.

Required comparisons: aubio and librosa onset detection; original-speed onset slices with silence, tail-only stretching and tail loops/crossfades; Rubber Band, SoundTouch and Bungee where available; additional distinct useful algorithms discovered from primary sources. Audit the named applications Shuriken, vitracker, subsample, Decent Sampler, Logic and Renoise rather than silently treating a reproduction as the actual app.

Controls: original mix, extracted drums at 1x, and common-input full-stretch baselines; 20 seconds from source 695 seconds, 0.4x target, 50-second output. Preserve microtiming and stereo. Fetch context around the excerpt to limit separation edge effects. Record model/tool versions, parameters, provenance, onset maps and automatic/manual verification status. Keep source-quality differences separate from slowdown differences.

Report measured clip runtimes separately from extrapolations and historical evidence. For four-minute inputs, show extraction plus slowdown cost/time across local CPU, cloud CPU and GPU environments, including startup, downloads and encoding overhead assumptions. Do not imply untested hardware was benchmarked.

Acceptance: working temporary page with playable labelled audio, reproducible scripts and honest method coverage/limitations, primary-source references and understandable time/cost estimates. User acceptance remains separate from completion. No new continuing rental or recurring scheduler is required.

Research child: source review is active and returns automatically to this coordinator thread.