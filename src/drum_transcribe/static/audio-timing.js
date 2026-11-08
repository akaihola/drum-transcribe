// Measures actual rendered samples from the production transport, not a model
// of Safari's clocks. The generated AAC fixture contains seven known pulses.
import { Practice } from './practice.js?v=20261108-clocks';
import { BeatGrid } from './recording-grid.js';
const $ = id => document.getElementById(id), times = [.8, 1.6, 2.7, 3.8, 5, 6.3, 7.6];
const section = $('test-player'), p = new Practice(section, section.firstElementChild);
p.remember = () => {};  // A diagnostic must not change Your songs or saved settings.
p.grid = new BeatGrid({times, positions: times.map((_, i) => i % 4 + 1)}, 0);
p.v = {drumless: true};
p.s = {speed: 1, drums: 2, click: true, accent: false, countIn: false, loop: null};
window.timingPlayer = p;
let fixture;
const delay = ms => new Promise(r => setTimeout(r, ms));
const rounded = n => Number.isFinite(n) ? Math.round(n * 1000) / 1000 : null;
const median = a => [...a].sort((a, b) => a - b)[Math.floor(a.length / 2)];

try {
  const response = await fetch('/static/timing-pulses.m4a?v=20261108-diagnostic');
  if (!response.ok) throw new Error(`Test sound: HTTP ${response.status}`);
  // Fetch the tiny fixture completely, so Safari needs no network range seek.
  fixture = URL.createObjectURL(new Blob([await response.arrayBuffer()], {type: 'audio/mp4'}));
  await Promise.all([p.main, p.drums].map(el => new Promise((resolve, reject) => {
    el.preload = 'auto';
    el.addEventListener('canplay', resolve, {once: true});
    el.addEventListener('error', () => reject(new Error(`Test sound: media error ${el.error?.code}`)), {once: true});
    el.src = fixture;
  })));
  $('run').disabled = false;
  $('status').textContent = 'Ready. Use the same sound output as when the click was late.';
} catch (error) {
  $('status').textContent = `Could not prepare the check: ${error.message}. Reload this page to retry.`;
}

function reportPhase(phase) {
  const [media, clicks] = phase.onsets;
  const complete = media.length === times.length && clicks.length === times.length;
  const offsets = complete ? media.map((t, i) => (clicks[i] - t) * 1000) : [];
  const steps = phase.clocks.slice(1).map((c, i) => (c.media - phase.clocks[i].media) * 1000).filter(n => n > .001);
  return {phase: phase.name, complete, pulseCount: media.length, clickCount: clicks.length,
    clickMinusBeatMs: offsets.map(rounded), medianMs: rounded(median(offsets)),
    mediaStepsMs: {min: rounded(Math.min(...steps)), max: rounded(Math.max(...steps))},
    onsetSeconds: phase.onsets.map(a => a.map(rounded)), clocks: phase.clocks.filter((_, i) => i % 8 === 0)};
}

$('run').onclick = async () => {
  $('run').disabled = true; $('result').hidden = true; $('progress').value = 0;
  hiddenDuringCheck = false; $('copy').textContent = 'Copy result';
  const report = {check: 'audio-timing-1', at: new Date().toISOString(), userAgent: navigator.userAgent,
    platform: navigator.platform, vendor: navigator.vendor, phases: []};
  let sp, merger, poll, phase, frame = 0, oldBeep;
  const phases = [];
  try {
    await p.audio();
    report.sampleRate = p.ctx.sampleRate;
    report.baseLatency = p.ctx.baseLatency; report.outputLatency = p.ctx.outputLatency;
    report.outputTimestampAvailable = typeof p.ctx.getOutputTimestamp === 'function';
    merger = p.ctx.createChannelMerger(2); sp = p.ctx.createScriptProcessor(1024, 2, 1);
    p.gains[1].connect(merger, 0, 0);
    oldBeep = p.beep;
    p.beep = function(...args) {
      oldBeep.apply(this, args);
      this.beeps.at(-1).connect(merger, 0, 1);
    };
    merger.connect(sp); sp.connect(p.ctx.destination);
    const last = [-Infinity, -Infinity];
    sp.onaudioprocess = e => {
      const length = e.inputBuffer.length;
      for (let channel = 0; channel < 2; channel++) {
        const data = e.inputBuffer.getChannelData(channel);
        for (let i = 0; i < length; i++) if (Math.abs(data[i]) > .08) {
          const t = (frame + i) / p.ctx.sampleRate;
          if (phase && t - last[channel] > .2) phase.onsets[channel].push(t);
          last[channel] = t;
        }
      }
      frame += length;
    };
    const start = performance.now();
    poll = setInterval(() => {
      $('progress').value = Math.min(18, (performance.now() - start) / 1000);
      if (phase) phase.clocks.push({wall: rounded(performance.now() / 1000), media: rounded(p.main.currentTime),
        context: rounded(p.ctx.currentTime), output: rounded(p.outputTime()), anchor: rounded(p.anchor),
        paused: p.main.paused, syncing: !!p.syncing, timestamp: p.ctx.getOutputTimestamp?.()});
    }, 100);
    for (const name of ['start', 'after rewind']) {
      phase = {name, onsets: [[], []], clocks: []}; phases.push(phase);
      $('status').textContent = name === 'start' ? 'Measuring the first playback…' : 'Rewound. Measuring again…';
      if (name === 'start') await p.play(0); else p.move(0);
      await delay(9000);
    }
    report.phases = phases.map(reportPhase);
  } catch (error) {
    report.error = error.message;
  } finally {
    clearInterval(poll); p.pause();
    if (oldBeep) p.beep = oldBeep;
    if (merger) { p.gains[1].disconnect(merger); merger.disconnect(); }
    if (sp) sp.disconnect();
    report.hiddenDuringCheck = hiddenDuringCheck;
    window.timingReport = report;
    const complete = !report.error && !report.hiddenDuringCheck && report.phases.length === 2 && report.phases.every(r => r.complete);
    $('status').textContent = complete
      ? `Measured. Click minus beat: ${report.phases.map(r => `${r.medianMs} ms (${r.phase})`).join('; ')}. Positive means late.`
      : 'The check could not measure every pulse reliably. Copy the result so I can inspect what happened.';
    $('report').value = JSON.stringify(report, null, 2);
    $('result').hidden = false; $('run').disabled = false;
    $('run').textContent = 'Run again';
  }
};
let hiddenDuringCheck = false;
document.addEventListener('visibilitychange', () => { if (document.hidden && p.playing) hiddenDuringCheck = true; });
$('copy').onclick = async () => {
  try {
    await navigator.clipboard.writeText($('report').value);
    $('copy').textContent = 'Copied — paste into our conversation';
  } catch {
    $('details').open = true; $('report').focus(); $('report').select();
    $('status').textContent = 'Copy the selected result, then paste it into our playback conversation.';
  }
};
addEventListener('pagehide', () => { if (fixture) URL.revokeObjectURL(fixture); });
