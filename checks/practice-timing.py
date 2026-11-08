"""Audio and clock regressions in Chromium, including simulated WebKit clocks.

These checks do not establish physical iPad behavior. Run on atom with the
same pinned Playwright environment as phone-flow.py.
"""
import base64
import importlib

import numpy as np
from playwright.sync_api import sync_playwright

phone = importlib.import_module("phone-flow")
APPLE = """
Object.defineProperty(navigator, 'vendor', {get: () => 'Apple Computer, Inc.'});
Object.defineProperty(navigator, 'platform', {get: () => 'MacIntel'});
Object.defineProperty(navigator, 'maxTouchPoints', {get: () => 5});
"""


def player(browser, apple=False):
    context = browser.new_context(**phone.PHONE)
    if apple:
        context.add_init_script(APPLE)
    page = context.new_page()
    page.goto(phone.app + "/p/timing-song")
    page.wait_for_function("""() => {
      window.p = document.querySelector('section[data-song]')?.practice;
      return p?.grid && p.main.readyState >= 3 && p.drums.readyState >= 3;
    }""")
    page.evaluate("p.set({drums: 1, click: false}); p.play(2)")
    page.wait_for_function("p.main.currentTime > 2.5 && !p.syncing")
    return context, page


def coarse_positions(browser):
    context, page = player(browser, apple=True)
    page.evaluate("""() => {
      const time = Object.getOwnPropertyDescriptor(HTMLMediaElement.prototype, 'currentTime');
      // Independently published 250 ms snapshots, staggered by 125 ms.
      [p.main, p.drums].forEach((el, i) => Object.defineProperty(el, 'currentTime', {
        configurable: true,
        get() { const t = time.get.call(this);
          return this.paused || this.seeking ? t : Math.floor((t - i * .125) / .25) * .25 + i * .125; },
        set(t) { time.set.call(this, t); }
      }));
      window.recoveries = 0;
      const sync = p.syncTracks.bind(p);
      p.syncTracks = () => { const was = p.syncing, result = sync();
        if (!was && p.syncing) recoveries++; return result; };
    }""")
    for rewind in (False, True):
        if rewind:
            page.evaluate("p.move(2)")
            page.wait_for_function("!p.main.seeking && !p.drums.seeking && !p.syncing && p.main.currentTime > 2.5")
        page.evaluate("window.recoveries = 0")
        rate, data = page.evaluate(phone.RECORD, 6)
        x = np.frombuffer(base64.b64decode(data), np.float32)[rate // 2:]
        window = rate // 100
        rms = np.sqrt(np.mean(x[:len(x) // window * window].reshape(-1, window) ** 2, axis=1))
        recoveries = page.evaluate("recoveries")
        assert recoveries == 0, (rewind, recoveries)
        assert rms.min() > .1, (rewind, float(rms.min()))
        print(f"ok  staggered 250 ms positions {'after rewind' if rewind else 'during playback'}: "
              f"no recovery pauses, minimum 10 ms audio RMS {rms.min():.3f}")
    # A real, persistent mismatch must still recover after ignoring short samples.
    page.evaluate("p.drums.currentTime = p.main.currentTime - .7")
    page.wait_for_function("recoveries > 0 && !p.syncing && !p.main.paused && !p.drums.paused")
    page.evaluate("delete p.main.currentTime; delete p.drums.currentTime")
    drift = page.evaluate("p.main.currentTime - p.drums.currentTime")
    assert abs(drift) < .06, drift
    print("ok  a persistent mismatch still realigns both tracks")
    context.close()


CAPTURE = """async () => {
  const merger = p.ctx.createChannelMerger(2), sp = p.ctx.createScriptProcessor(1024, 2, 1);
  p.gains[1].connect(merger, 0, 0);
  const beep = p.beep;
  p.beep = function(...args) { beep.apply(this, args); this.beeps.at(-1).connect(merger, 0, 1); };
  merger.connect(sp); sp.connect(p.ctx.destination);
  const chunks = [[], []];
  sp.onaudioprocess = e => chunks.forEach((c, i) => c.push(new Float32Array(e.inputBuffer.getChannelData(i))));
  p.set({click: true});
  await new Promise(r => setTimeout(r, 6000));
  p.beep = beep; p.gains[1].disconnect(merger); merger.disconnect(); sp.disconnect();
  return [p.ctx.sampleRate, chunks.map(cs => {
    const all = new Float32Array(cs.reduce((n, c) => n + c.length, 0));
    cs.reduce((o, c) => (all.set(c, o), o + c.length), 0);
    const bytes = new Uint8Array(all.buffer); let text = '';
    for (let i = 0; i < bytes.length; i += 0x8000) text += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
    return btoa(text);
  })];
}"""


def click_and_display(browser, apple):
    context, page = player(browser, apple)
    page.evaluate("""apple => {
      // Simulate 180 ms of output-device latency. Chromium's native clock
      // describes rendered samples; the iPad report describes audible ones.
      p.ctx.getOutputTimestamp = () => ({contextTime: p.ctx.currentTime - .18, performanceTime: performance.now()});
      window.nativeTime = Object.getOwnPropertyDescriptor(HTMLMediaElement.prototype, 'currentTime');
      if (apple) for (const el of [p.main, p.drums]) Object.defineProperty(el, 'currentTime', {
        configurable: true,
        get() { const t = nativeTime.get.call(this); return this.paused || this.seeking ? t : Math.max(0, t - .18); },
        set(t) { nativeTime.set.call(this, t); }
      });
    }""", apple)
    rate, channels = page.evaluate(CAPTURE)
    onsets = []
    for data in channels:
        x = np.frombuffer(base64.b64decode(data), np.float32)
        window = rate // 200
        rms = np.sqrt(np.mean(x[:len(x) // window * window].reshape(-1, window) ** 2, axis=1))
        active = np.flatnonzero(rms > .1)
        starts = active[np.r_[True, np.diff(active) > 10]] * window / rate
        onsets.append(starts[(starts > .6) & (starts < 5.5)])
    drums, clicks = onsets
    assert len(drums) >= 8 and len(clicks) >= 8, (drums, clicks)
    errors = [min(abs(clicks - t)) for t in drums]
    assert max(errors) < .045, (apple, errors)
    # Measure the visible label against the audible position, away from
    # boundaries where a 25 ms scheduler tick / 100 ms repaint is permitted.
    result = page.evaluate("""async () => {
      let checked = 0, wrong = [];
      for (let i = 0; i < 60; i++) {
        const audible = nativeTime.get.call(p.main) - .18, fraction = audible % .5;
        if (fraction > .08 && fraction < .42) {
          p.paint(); const pos = p.grid.barAt(audible);
          const expected = `Bar ${pos.bar} · beat ${Number(pos.beat) | 0}`;
          const actual = p.el.querySelector('.pp-where span').textContent;
          checked++; if (actual !== expected) wrong.push({audible, actual, expected});
        }
        await new Promise(r => setTimeout(r, 50));
      }
      return {checked, wrong};
    }""")
    assert result['checked'] >= 20 and not result['wrong'], result
    print(f"ok  {'simulated iPad audible' if apple else 'Chromium render'} clock: "
          f"click/drum onset error <= {max(errors) * 1000:.1f} ms; "
          f"{result['checked']} beat labels follow the output clock")
    context.close()


phone.song("timing-song", seconds=45)
with sync_playwright() as pw:
    browser = pw.chromium.launch(args=["--autoplay-policy=no-user-gesture-required"])
    coarse_positions(browser)
    for apple in (False, True):
        click_and_display(browser, apple)
    browser.close()
print("all practice-timing checks passed (simulated clocks, not an iPad)")
