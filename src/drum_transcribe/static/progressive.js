// The original is the clock and fallback while paired AAC tracks grow.
// Each piece continues the same encoding; the decoder never changes files.
export class Progressive {
  static supported(type) { return !!window.MediaSource?.isTypeSupported(type); }

  constructor(player, info) {
    this.p = player;
    this.info = info;
    this.next = 0;
    this.ticks = 0;
    this.retryAt = 0;
    this.music = Object.assign(document.createElement("audio"), { crossOrigin: "anonymous" });
    this.music.preservesPitch = true;
    player.el.append(this.music);
    this.tracks = [this.music, player.drums].map(el => {
      const media = new MediaSource(), url = URL.createObjectURL(media);
      const track = { el, media, url, open: new Promise(resolve => {
        media.addEventListener("sourceopen", () => {
          media.duration = info.duration;
          track.buffer = media.addSourceBuffer(info.type);
          resolve();
        }, { once: true });
      }) };
      el.src = url;
      return track;
    });
    if (player.gains) this.audio();
    this.fill();
  }

  audio() {
    if (this.gain) return;
    this.gain = this.p.ctx.createGain();
    this.p.ctx.createMediaElementSource(this.music).connect(this.gain).connect(this.p.ctx.destination);
    this.level();
  }

  update(info) { if (info?.id === this.info.id) this.info = info; this.fill(); }

  async fill() {
    if (this.filling || this.closed || this.failed || performance.now() < this.retryAt) return;
    this.filling = true;
    try {
      await Promise.all(this.tracks.map(t => t.open));
      while (!this.closed && this.next < this.info.count) {
        const t = this.p.main.currentTime;
        if (this.music.buffered.length && this.music.buffered.end(this.music.buffered.length - 1) > t + 120) break;
        const index = this.next;
        const data = await Promise.all(this.tracks.map(async (_, i) => {
          const name = i ? "drums" : "no_drums";
          const response = await fetch(`${this.info.base}/${name}.${String(index).padStart(4, "0")}.m4a`, {cache: "no-store"});
          if (!response.ok) throw Error(`Track piece answered ${response.status}`);
          return response.arrayBuffer();
        })).catch(error => { error.retryable = true; throw error; });
        await Promise.all(this.tracks.map(async (track, i) => {
          if (this.closed) return;
          const buffer = track.buffer;
          if (t > 60 && buffer.buffered.length && buffer.buffered.start(0) < t - 30)
            await this.change(buffer, () => buffer.remove(0, t - 30));
          await this.change(buffer, () => buffer.appendBuffer(data[i]));
        }));
        this.next++;
      }
      if (this.info.done && this.next === this.info.count)
        for (const track of this.tracks) if (track.media.readyState === "open") track.media.endOfStream();
    } catch (error) {
      // Keep the original audible. Final downloads still arrive normally.
      this.failed = !error.retryable;
      this.retryAt = performance.now() + 2000;
      this.available = false;
      this.level();
      console.warn("Early drumless playback unavailable", error.message);
    } finally { this.filling = false; }
  }

  change(buffer, action) {
    return new Promise((resolve, reject) => {
      const done = () => { buffer.removeEventListener("error", bad); resolve(); };
      const bad = () => { buffer.removeEventListener("updateend", done); reject(Error("Cannot decode a track piece")); };
      buffer.addEventListener("updateend", done, { once: true });
      buffer.addEventListener("error", bad, { once: true });
      try { action(); } catch (error) {
        buffer.removeEventListener("updateend", done);
        buffer.removeEventListener("error", bad);
        reject(error);
      }
    });
  }

  contains(el, time, ahead) {
    if (this.info.done) ahead = Math.min(ahead, Math.max(0, this.info.duration - time - 0.03));
    for (let i = 0; i < el.buffered.length; i++)
      if (el.buffered.start(i) <= time && el.buffered.end(i) >= time + ahead) return true;
    return false;
  }

  readyRange() {
    const [music, drums] = this.tracks.map(t => t.el.buffered);
    for (let i = 0; i < music.length; i++) for (let j = 0; j < drums.length; j++) {
      const from = Math.max(music.start(i), drums.start(j)), to = Math.min(music.end(i), drums.end(j));
      if (to - from >= 2) return [from, to];
    }
    return null;
  }

  tick() {
    if (this.failed || this.closed) return;
    const p = this.p, time = p.main.currentTime;
    if (p.prerolling) return;
    for (const { el } of this.tracks) {
      if (el.playbackRate !== p.s.speed) el.playbackRate = p.s.speed;
      if (this.contains(el, time, 0.3) && !el.seeking && Math.abs(el.currentTime - time) > 0.04) {
        el.currentTime = time;
      }
      if (p.playing && el.paused && this.contains(el, time, 0.3)) el.play().catch(() => {});
    }
    const ready = this.tracks.every(({ el }) => !el.paused && !el.seeking && el.readyState >= 3
      && Math.abs(el.currentTime - time) < 0.05 && this.contains(el, time, this.available ? 0.3 : 2));
    if (ready !== this.available) { this.available = ready; this.level(); }
    if (++this.ticks % 40 === 0) this.fill();
  }

  level(off = this.p.countTo != null, at) {
    const p = this.p;
    if (!p.gains || !this.gain) return;
    const d = p.s.drums, when = at ?? p.ctx.currentTime;
    const levels = this.available ? [0, Math.min(1, d), Math.min(1, 2 - d)] : [1, 0, 0];
    [p.gains[0], p.gains[1], this.gain].forEach((gain, i) => {
      gain.gain.cancelScheduledValues(0);
      gain.gain.setValueAtTime(off ? 0 : levels[i], when);
    });
  }

  close() {
    this.closed = true;
    this.music.pause();
    this.gain?.disconnect();
    for (const { media, url, el } of this.tracks) {
      if (media.readyState === "open") try { media.endOfStream(); } catch { /* pending append */ }
      el.removeAttribute("src");
      URL.revokeObjectURL(url);
    }
    this.music.remove();
  }
}
