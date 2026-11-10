// The phone's practice player (task 27): the drumless track with the
// drums mixed back in by a slider, slow-down that keeps the pitch, a loop
// snapped to bars, and a click and count-in from the beat grid.
//
// Two plain <audio> elements, the drumless track (the original until that
// is made) and the drums, each through a Web Audio gain: iPhones ignore an
// element's own volume. The browser keeps the pitch when it slows them
// down. Clicks are scheduled on the audio clock, anchored to the music's
// own position. Measured in Chromium and WebKit: docs/phone-ease-of-use-study.md,
// "Trial: slow-down with the drums mixed back in".
//
// The browser remembers each song's place and settings (localStorage
// "practice:<song>/<version>"); the front page lists them as Your songs,
// and its ▶ opens the song with #play to carry on at once.
import { BeatGrid } from "./recording-grid.js";
import { Progressive } from "./progressive.js?v=20261108-ready-part";

const SLOWEST = 0.5, FASTEST = 1.25, AHEAD = 0.2;  // s of clicks scheduled ahead
// Safari's Ogg timeline can differ between stems (WebKit 293310), and
// WebM can bypass Web Audio gains entirely (WebKit 276813). Use AAC.
const appleAudio = navigator.vendor?.startsWith("Apple") ||
  /iP(hone|ad|od)/.test(navigator.platform) ||
  (/Mac/.test(navigator.platform) && navigator.maxTouchPoints > 1);
const clock = t => `${Math.floor(t / 60)}:${String(Math.floor(t % 60)).padStart(2, "0")}`;

const HTML = `<audio crossorigin="anonymous" preload="metadata"></audio>
<audio crossorigin="anonymous" preload="metadata"></audio>
<div class="pp-wait" hidden><p><b></b> <span></span></p><div class="pp-bar"><i></i><i></i></div>
  <ol><li>Song fetched</li><li>Taking out the drums</li><li>Ready to play</li></ol>
  <p class="pp-note">Meanwhile ▶ plays the original, and switches to the drumless
  track by itself. You can also leave: the song waits for you on the front page,
  and when it is ready this page chimes and its tab says “Ready”.</p></div>
<div class="pp-source" hidden><p role="status"></p>
  <button type="button" data-act="ready" hidden>Play ready part</button></div>
<div class="pp-ruler" aria-label="Position: tap or drag; drag the loop's edges to change it">
  <div class="pp-nums"></div><div class="pp-band" hidden></div><div class="pp-head"></div></div>
<p class="pp-where"><span></span><span></span></p>
<label class="pp-row"><b>Drums</b><input type="range" min="0" max="2" step="0.05" value="0"><output></output></label>
<div class="pp-row"><b>Speed</b><button type="button" data-act="slower" aria-label="Slower">−</button>
  <output></output><button type="button" data-act="faster" aria-label="Faster">+</button></div>
<div class="pp-toggles"><button type="button" data-act="loop" aria-pressed="false">Loop<small></small></button>
  <button type="button" data-act="click" aria-pressed="false">Click<small>follows the song</small></button>
  <button type="button" data-act="accent" aria-pressed="false">Accent<small>beat one</small></button>
  <button type="button" data-act="countIn" aria-pressed="false">Count-in<small>1 bar</small></button></div>
<div class="pp-transport"><button type="button" data-act="back">−1<small>bar</small></button>
  <button type="button" class="pp-play" data-act="toggle"></button>
  <button type="button" data-act="again">⟲<small>again</small></button></div>`;

export class Practice {
  constructor(section, before) {
    section.practice = this;
    this.s = { speed: 1, drums: 0, loop: null, click: false, accent: false, countIn: false };  // [from, to) bars
    this.key = `practice:${PROJECT}/${section.dataset.song}`;
    const saved = JSON.parse(localStorage[this.key] || "null");
    if (saved) Object.assign(this.s, saved.s);
    this.resumeAt = saved?.t || 0;
    this.el = Object.assign(document.createElement("div"), { className: "pp", innerHTML: HTML });
    before.before(this.el);
    [this.main, this.drums] = this.el.querySelectorAll("audio");
    // the version on show was opened on this phone: one of Your songs now
    if (section.closest(".tabpanel.active")) this.remember();
    this.beeps = [];
    this.ticks = 0;
    this.startedAt = this.resumeAt;
    this.el.addEventListener("click", e => this.act(e.target.closest("[data-act]")?.dataset.act));
    this.el.querySelector("input").oninput = e => this.set({ drums: +e.target.value });
    this.main.onended = () => {
      const loop = this.loopTimes();
      if (loop && this.playing) return this.run(loop[0], this.s.countIn);
      this.pause();
      this.move(0);
    };
    addEventListener("pagehide", () => {
      if (this.seen && section.closest(".tabpanel.active")) this.remember();
    });
    this.main.onloadedmetadata = () => this.paint();
    this.ruler();
    document.addEventListener("visibilitychange", () => {
      if (document.visibilityState === "visible" && this.playing) this.lock();  // dropped while hidden
    });
  }

  // ---- what the server says: tracks, beat grid, the wait -------------------
  update(v) {
    const was = this.v;
    this.v = v;
    if (this.partial && v.drumless && (!this.playing || this.partial.failed)) {
      this.partial.close();
      this.partial = null;
    }
    if (this.partial && v.stream && this.partial.info.id !== v.stream.id) {
      this.partial.close();
      this.partial = null;
    }
    if (!v.drumless && v.stream && !this.partial && Progressive.supported(v.stream.type))
      this.partial = new Progressive(this, v.stream);
    if (this.partial) {
      this.track(this.main, v.source);
      this.partial.update(v.stream);
    } else {
      this.track(this.main, v.drumless || v.source);
      this.track(this.drums, v.drumless && v.drums);
    }
    if (v.tracked && this.gridFor !== v.progress.sig) {  // new results may bring a new grid
      this.gridFor = v.progress.sig;
      fetch(v.beats).then(r => r.json()).then(b => { this.grid = new BeatGrid(b); this.paint(); })
        .catch(() => { this.gridFor = null; });  // being written: next refresh
    }
    if (was && !was.drumless && v.drumless) this.ready();
    this.wait(v);
    this.level();
    this.paint();
  }

  track(el, url) {  // a new file keeps the place and keeps playing
    if (url && appleAudio) {
      const compatible = new URL(url, location.href);
      compatible.searchParams.set("playback", "m4a");
      url = compatible.href;
    }
    if ((el.dataset.url ?? "") === (url || "")) return;
    el.dataset.url = url || "";
    if (!url) return el.removeAttribute("src");
    this.resumeAt = this.main.currentTime || this.resumeAt;
    el.src = url;
    el.preservesPitch = true;
    el.playbackRate = this.s.speed;
    el.addEventListener("loadedmetadata", () => {
      if (el.dataset.url !== url) return;
      // Either file may load first: a paused handover uses the saved position.
      el.currentTime = this.playing && this.main.currentTime ? this.main.currentTime : this.resumeAt;
      el.playbackRate = this.s.speed;
      if (this.playing && !this.prerolling && !this.syncing) el.play().catch(() => {});
      if (el === this.main && location.hash === "#play") this.carryOn();
    }, { once: true });
  }

  wait(v) {
    const card = this.el.querySelector(".pp-wait"), tasks = v.progress?.tasks || {};
    card.hidden = !!v.drumless || !!v.error;
    if (card.hidden) return;
    const step = v.source ? 1 : 0, t = tasks[step ? "drums" : "src"] || {};
    card.querySelectorAll("li").forEach((li, i) => li.className = i < step ? "done" : i === step ? "now" : "");
    card.querySelector("b").textContent = ["Fetching the song", "Taking out the drums"][step];
    card.querySelector("span").textContent = t.eta != null ? `· ${minutes(t.eta)} left`
      : t.state === "queued" ? "· waiting its turn" : t.state === "stopped" ? "· interrupted" : "";
    if (v.stream) card.querySelector("span").textContent =
      `· drumless track made to ${clock(v.stream.made)} of ${clock(v.stream.duration)}`;
    const [got, split] = card.querySelectorAll(".pp-bar i"), pct = t.pct || 0;
    got.style.width = `${step ? 10 : pct / 10}%`;  // fetching: the bar's first tenth
    split.style.width = `${step ? pct * 0.9 : 0}%`;  // taking out the drums: the rest
  }

  ready() {  // the drumless track arrived during this visit
    document.title = `Ready · ${document.title}`;
    if (this.ctx) [0, 0.15].forEach((d, i) => this.beep(this.ctx.currentTime + d, i ? 2 : 1, 0.25));
  }

  remember() {
    this.seen = true;
    localStorage[this.key] = JSON.stringify({ s: this.s, at: Date.now(),
                                              t: this.main.currentTime || this.resumeAt });
  }

  // From Your songs' ▶: play at once where the browser allows it without a
  // tap here (Chrome for a site on the home screen); else ▶ waits, lit.
  carryOn() {
    history.replaceState(null, "", location.pathname);
    const ctx = new AudioContext();
    if (ctx.state === "running") {
      this.ctx = ctx;
      this.play();
    } else {
      ctx.close();
      this.el.querySelector(".pp-play").classList.add("waiting");
    }
  }

  // ---- sound ------------------------------------------------------------
  async audio() {
    if (!this.gains) {
      // iPhone: Web Audio is silenced by the ring switch unless this says "playback"
      if (navigator.audioSession) navigator.audioSession.type = "playback";
      const ctx = this.ctx ??= new AudioContext();
      this.gains = [this.main, this.drums].map(el => {
        const g = ctx.createGain();
        ctx.createMediaElementSource(el).connect(g).connect(ctx.destination);
        return g;
      });
      this.level();
    }
    await this.ctx.resume();
    this.partial?.audio();
  }

  // The music's gains: silent through a count-in, else the mix. The drums
  // slider runs 0-2: up to 1 the drums come in (1 is the original), past 1
  // the drumless track fades out, leaving the drums alone at 2.
  level(at) {
    if (!this.gains) return;
    const off = this.countTo != null && at === undefined, d = this.s.drums;
    this.gains.forEach((g, i) => {
      g.gain.cancelScheduledValues(0);
      g.gain.setValueAtTime(off ? 0 : Math.min(1, i ? d : 2 - d), at ?? this.ctx.currentTime);
    });
    this.partial?.level(off, at);
  }

  beep(at, pos, level = 0.5) {  // the recording panel's click: high on "one"
    const tone = this.ctx.createOscillator(), gain = this.ctx.createGain();
    tone.frequency.value = pos === 1 ? 1760 : 1320;
    gain.gain.setValueAtTime(level, at);
    gain.gain.exponentialRampToValueAtTime(0.001, at + 0.05);
    tone.connect(gain).connect(this.ctx.destination);
    tone.onended = () => this.beeps.includes(tone) && this.beeps.splice(this.beeps.indexOf(tone), 1);
    tone.start(at);
    tone.stop(at + 0.05);
    this.beeps.push(tone);
  }

  outputTime() {  // the audio frame reaching the device, not the render-ahead clock
    const ctx = this.ctx, stamp = ctx.getOutputTimestamp?.();
    if (stamp?.performanceTime > 0 && stamp.contextTime > 0)
      return Math.min(ctx.currentTime, stamp.contextTime + (performance.now() - stamp.performanceTime) / 1000);
    return Math.max(0, ctx.currentTime - (ctx.outputLatency || 0));
  }

  mediaClock() {
    // iPad tests put the native position at audible output; Chromium is ahead.
    // Keep this mapping separate from scheduling future clicks.
    return appleAudio ? this.outputTime() : this.ctx.currentTime;
  }

  // ---- transport ----------------------------------------------------------
  async play(from = this.main.readyState ? this.main.currentTime : this.resumeAt) {
    if (!this.main.src) return;
    this.playing = true;
    document.title = document.title.replace(/^Ready · /, "");
    if (from >= this.main.duration - 0.05) from = 0;
    const loop = this.loopTimes();
    if (loop && (from < loop[0] || from >= loop[1] - 0.05)) from = loop[0];
    this.startedAt = from;
    await this.audio();
    for (const section of document.querySelectorAll("section[data-song]")) {
      if (section.practice !== this) section.practice?.pause();
      if (section.recording?.playing || section.recording?.pendingBacking)
        await section.recording.requestPause();
    }
    if (!this.playing) return;  // paused meanwhile
    this.run(from, this.s.countIn);
    this.lock();
    if ("mediaSession" in navigator) {
      navigator.mediaSession.metadata = new MediaMetadata({ title: document.getElementById("title").textContent,
                                                            artist: "drum-transcribe" });
      navigator.mediaSession.setActionHandler("play", () => this.play());
      navigator.mediaSession.setActionHandler("pause", () => this.pause());
      navigator.mediaSession.playbackState = "playing";
    }
  }

  // Start at song time `from`, a bar of clicks first when counting in: the
  // music plays that bar silently (or, before 0:00, waits for it).
  run(from, countIn) {
    const g = this.grid;
    this.stopBeeps();
    this.countTo = null;
    let at = from;
    if (countIn && g) {
      at = g.barStart(g.barAt(from + 0.01).bar - 1);
      this.countTo = from;
    }
    this.level();
    // counting in, the silent music starts a little early: its clock must
    // be running before the first click is due
    this.seek(Math.max(0, at - (this.countTo == null ? 0 : 0.3)), at);
    this.prerolling = at < 0;
    if (this.prerolling) {  // before 0:00 the music waits (it may be playing: a loop's next pass)
      this.main.pause();
      this.drums.pause();
      this.partial?.music.pause();
    } else this.start();
    this.timer ??= setInterval(() => this.tick(), 25);
  }

  seek(t, clicksFrom = t) {
    this.stopBeeps();
    this.resumeAt = t;
    for (const el of [this.main, this.drums]) if (el.src) el.currentTime = t;
    if (this.partial) this.partial.music.currentTime = t;
    this.seekedTo = t;
    this.seekedMs = performance.now();
    this.clockMediaTime = null;
    this.driftSince = null;
    this.clickedTo = clicksFrom;
    this.anchor = this.ctx ? this.ctx.currentTime + 0.1 - clicksFrom / this.s.speed : 0;
  }

  start() {
    for (const el of [this.main, this.drums, ...(this.partial ? [this.partial.music] : [])]) if (el.src) {
      el.preservesPitch = true;
      if (el.playbackRate !== this.s.speed) el.playbackRate = this.s.speed;
      el.preload = "auto";
      el.play().catch(() => {});
    }
  }

  pause() {
    this.playing = this.prerolling = this.syncing = false;
    clearInterval(this.timer);
    this.timer = null;
    this.main.pause();
    this.drums.pause();
    this.partial?.music.pause();
    this.stopBeeps();
    if (this.countTo != null) {  // stopped while counting in: back to where it would start
      this.seek(this.countTo);
      this.countTo = null;
    }
    this.level();
    this.wake?.release().catch(() => {});
    this.wake = null;
    if (this.seen) this.remember();
    if ("mediaSession" in navigator) navigator.mediaSession.playbackState = "paused";
    this.paint();
    if (this.partial && this.v.drumless) {
      this.partial.close();
      this.partial = null;
      this.update(this.v);
    }
  }

  stopBeeps() {
    for (const b of this.beeps.splice(0)) b.stop();
  }

  tick() {
    const s = this.s, g = this.grid, m = this.main, ctx = this.ctx;
    if (!this.partial && !this.prerolling && this.syncTracks()) return;
    if (this.prerolling) {  // before 0:00 the audio clock alone keeps time
      if ((ctx.currentTime - this.anchor) * s.speed >= -0.02) {
        this.prerolling = false;
        this.start();
      }
    } else if (!m.paused && m.currentTime > this.seekedTo + 0.02) {
      // Older WebKit repeats cached positions between 250 ms GPU updates.
      // Re-anchoring on an unchanged value makes the clock creep backwards.
      if (m.currentTime !== this.clockMediaTime) {
        const a = this.mediaClock() - m.currentTime / s.speed;
        if (this.clockMediaTime == null || Math.abs(a - this.anchor) > 0.03) this.anchor = a;
        this.clockMediaTime = m.currentTime;
      }
    } else return;  // the music is starting: its clock can't be read yet
    const now = ((this.prerolling ? ctx.currentTime : this.mediaClock()) - this.anchor) * s.speed;
    const render = (ctx.currentTime - this.anchor) * s.speed, ahead = render + AHEAD * s.speed;
    if (g) for (const b of g.clicks(Math.max(this.clickedTo, render - 0.01), ahead))
      if (s.click || (this.countTo != null && b.t < this.countTo - 0.01))
        this.beep(this.anchor + b.t / s.speed, s.accent ? b.pos : 0);
    this.clickedTo = Math.max(this.clickedTo, ahead);
    if (this.countTo != null && ahead >= this.countTo) {
      const at = this.anchor + this.countTo / s.speed;
      this.countTo = null;
      this.level(Math.max(at, ctx.currentTime));
    }
    const loop = this.loopTimes();
    if (loop && now >= loop[1]) return this.run(loop[0], s.countIn);
    this.partial?.tick();
    if (++this.ticks % 4 === 0) this.paint();
    if (this.ticks % 80 === 0) this.remember();  // every 2 s
  }

  syncTracks() {
    const m = this.main, d = this.drums;
    if (!d.src) return false;
    const ready = [m, d].every(el => !el.seeking && el.readyState >= 3);
    const drift = d.currentTime - m.currentTime, now = performance.now();
    if (this.syncing) {
      if (ready) {
        if (this.realign) {
          this.realign = false;
          this.seek(m.currentTime);  // one shared target; wait for both seeks
        }
        else {
          this.syncing = false;
          this.seekedMs = now;
          this.clockMediaTime = null;
          this.clickedTo = m.currentTime;
          this.start();
          this.paint();
        }
      }
      return true;
    }
    if (Math.abs(drift) <= 0.1 || Math.sign(drift) !== this.driftDirection)
      this.driftSince = null;
    this.driftDirection = Math.sign(drift);
    if (Math.abs(drift) > 0.1) this.driftSince ??= now;
    // A single coarse position sample must not interrupt otherwise good audio.
    const outOfSync = now - this.seekedMs > 1500 && this.driftSince != null && now - this.driftSince > 600;
    if (!ready || d.paused || outOfSync) {
      // Hold the music still while the drums catch up. Chasing a moving
      // target by seeking every tick can leave only occasional hits audible.
      this.syncing = true;
      this.realign = true;
      m.pause();
      d.pause();
      this.stopBeeps();
      this.paint();
      return true;
    }
    return false;
  }

  lock() {  // keep the screen on while playing
    if (this.wake && !this.wake.released) return;
    navigator.wakeLock?.request("screen").then(w => { this.wake = w; }).catch(() => {});
  }

  // ---- controls -------------------------------------------------------------
  toggle() { return this.playing ? this.pause() : this.play(); }

  move(t) {  // to song time t: playing goes on from there, without a count-in
    t = Math.max(0, Math.min(t, (this.main.duration || 0) - 0.05));
    if (this.playing && !this.prerolling) {
      this.countTo = null;
      this.level();
      this.seek(t);
    } else {
      if (this.playing) this.pause();
      this.seek(t);
    }
    this.startedAt = t;
    this.remember();
    this.paint();
  }

  playBar(bar) {  // a tap on the score
    if (this.grid) this.play(this.grid.barStart(bar));
  }

  bars(dir) {  // a bar back or forward; 5 s without a beat grid
    const g = this.grid, t = this.main.currentTime;
    if (!g) return this.move(t + 5 * dir);
    const { bar } = g.barAt(t + 0.05);
    this.move(bar + dir < 1 ? 0 : g.barStart(bar + dir));
  }

  set(change) {
    const old = this.s.speed;
    Object.assign(this.s, change);
    for (const el of [this.main, this.drums, ...(this.partial ? [this.partial.music] : [])])
      if (el.playbackRate !== this.s.speed) el.playbackRate = this.s.speed;
    if (this.playing && this.ctx && old !== this.s.speed) {
      const now = this.prerolling ? this.ctx.currentTime : this.mediaClock();
      const t = (now - this.anchor) * old;
      this.anchor = now - t / this.s.speed;
      this.stopBeeps();
      this.clickedTo = t;
      this.clockMediaTime = null;
    }
    if ("drums" in change && this.countTo == null) this.level();
    this.remember();
    this.paint();
  }

  act(what) {
    const s = this.s, g = this.grid;
    if (what === "toggle") this.toggle();
    if (what === "ready") {
      const range = this.partial?.readyRange(), loop = this.loopTimes();
      if (range) {
        if (loop && (loop[0] < range[0] || loop[1] > range[1])) this.set({loop: null});
        this.play(range[0]);
      }
    }
    if (what === "slower" || what === "faster")
      this.set({ speed: Math.round(Math.min(FASTEST, Math.max(SLOWEST,
        s.speed + (what === "faster" ? 0.05 : -0.05))) * 100) / 100 });
    if (["click", "accent", "countIn"].includes(what)) this.set({ [what]: !s[what] });
    if (what === "loop" && g) {  // the 4 bars around the playhead
      const { bar } = g.barAt(this.main.currentTime + 0.05), from = Math.max(1, bar - (bar - 1) % 4);
      this.set({ loop: s.loop ? null : [from, from + 4] });
    }
    if (what === "back") this.bars(-1);
    if (what === "again") this.move(this.loopTimes()?.[0] ?? this.startedAt);
  }

  loopTimes() {
    const l = this.s.loop, g = this.grid;
    return l && g ? [g.barStart(l[0]), g.barStart(l[1])] : null;
  }

  // ---- the bar ruler: tap or drag to move, drag the loop's edges ----------
  ruler() {
    const ruler = this.el.querySelector(".pp-ruler");
    ruler.onpointerdown = e => {
      const r = ruler.getBoundingClientRect(), d = this.main.duration, g = this.grid;
      if (!d) return;
      const at = x => Math.max(0, Math.min(d, (x - r.left) / r.width * d));
      const loop = this.loopTimes(),
        edge = loop ? [0, 1].find(i => Math.abs(e.clientX - r.left - loop[i] / d * r.width) < 22) : undefined;
      const go = ev => {
        const t = at(ev.clientX);
        if (edge === undefined) {
          if (!g) return this.move(t);
          return this.move(t < g.barStart(1) / 2 ? 0 : g.barStart(nearest(g, t)));
        }
        const l = [...this.s.loop], bar = nearest(g, t);
        l[edge] = edge ? Math.max(bar, l[0] + 1) : Math.min(bar, l[1] - 1);
        this.set({ loop: l });
      };
      ruler.setPointerCapture(e.pointerId);
      go(e);
      ruler.onpointermove = go;
      ruler.onpointerup = ruler.onpointercancel = () => { ruler.onpointermove = null; };
    };
  }

  paint() {
    const el = this.el, s = this.s, g = this.grid, m = this.main, d = m.duration;
    const t = this.playing && !m.paused && !this.syncing && this.clockMediaTime != null
      ? Math.max(0, (this.outputTime() - this.anchor) * s.speed) : m.currentTime;
    const [where, time] = el.querySelectorAll(".pp-where span"), pos = g?.barAt(t);
    where.innerHTML = pos && pos.bar >= 1 ? `Bar <b>${pos.bar}</b> · beat ${Number(pos.beat) | 0}` : "";
    time.textContent = this.playing && !m.readyState ? "Preparing audio…"
      : this.syncing ? "Buffering…" : Number.isFinite(d) ? `${clock(t)} / ${clock(d)}` : "";
    const pct = x => `${Math.min(100, x / d * 100)}%`;
    if (Number.isFinite(d)) {
      el.querySelector(".pp-head").style.left = pct(t);
      const key = `${d}|${!!g}|${el.offsetWidth}`;
      if (this.numsFor !== key) {  // about one label per 40 px
        this.numsFor = key;
        const last = g ? g.barAt(d).bar : Math.floor(d / 30), fit = Math.max(1, el.offsetWidth / 40);
        const step = [1, 2, 4, 8, 16, 32, 64, 128].find(n => last / n <= fit) || 256;
        let nums = "";
        for (let n = g ? 1 : 0; n <= last; n += step)
          nums += `<span style="left:${pct(g ? g.barStart(n) : n * 30)}">${g ? n : clock(n * 30)}</span>`;
        el.querySelector(".pp-nums").innerHTML = nums;
      }
    }
    const loop = this.loopTimes(), band = el.querySelector(".pp-band");
    band.hidden = !loop || !Number.isFinite(d);
    if (!band.hidden) Object.assign(band.style, { left: pct(loop[0]), width: pct(loop[1] - loop[0]) });
    const drums = el.querySelector("input"), out = el.querySelector("label output");
    const separated = this.partial ? !!this.partial.available : !!this.v?.drumless;
    drums.disabled = !separated;
    drums.value = s.drums;
    const notice = el.querySelector(".pp-source"), ready = notice.querySelector("button");
    notice.hidden = !this.v?.stream || (!this.partial && !!this.v?.drumless);
    if (!notice.hidden) {
      const range = this.partial?.readyRange(), outside = range && (t < range[0] || t > range[1] - 2);
      const message = !this.partial ? "This browser plays the full drumless track when processing finishes."
        : this.partial.failed ? "Early audio could not load. The original plays until the full track is ready."
        : separated ? (this.playing ? "Playing separated audio." : "Separated audio is ready here.")
        : outside ? `Original at this position. Drumless ready from ${clock(range[0])} to ${clock(range[1])}.`
        : range && !this.playing ? "Drumless audio is ready here. Press Play."
        : this.playing ? "Loading separated audio. Playing the original meanwhile." : "Loading separated audio.";
      if (notice.querySelector("p").textContent !== message) notice.querySelector("p").textContent = message;
      ready.hidden = !outside || separated || !!this.partial?.failed;
    }
    const mix = Math.round(s.drums * 100);
    out.textContent = !separated ? "not yet" : !mix ? "off" : mix < 100 ? `${mix} %`
      : mix === 100 ? "original" : mix < 200 ? `music ${200 - mix} %` : "drums only";
    el.querySelector(".pp-row:not(label) output").textContent = `${Math.round(s.speed * 100)} %`;
    for (const k of ["loop", "click", "accent", "countIn"]) {
      const b = el.querySelector(`[data-act="${k}"]`);
      b.disabled = !g;
      b.setAttribute("aria-pressed", k === "loop" ? !!s.loop : s[k]);
    }
    el.querySelector('[data-act="loop"] small').textContent = !g ? "needs the beats"
      : s.loop ? `bars ${s.loop[0]}–${s.loop[1] - 1}` : "4 bars";
    el.querySelector('[data-act="back"] small').textContent = g ? "bar" : "5 s";
    const play = el.querySelector(".pp-play");
    play.disabled = !m.src;
    if (this.playing) play.classList.remove("waiting");
    play.setAttribute("aria-label", this.playing ? "Pause" : "Play");
    play.textContent = this.playing ? "❚❚" : "▶";
  }
}

function nearest(g, t) {  // the bar whose start is nearest to t
  const { bar } = g.barAt(t);
  return t - g.barStart(bar) < g.barStart(bar + 1) - t ? Math.max(1, bar) : bar + 1;
}
