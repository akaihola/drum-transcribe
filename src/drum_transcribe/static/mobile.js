// Phone layout (phones only; serve.py's head script loads it). A song opens
// as a practice player on its drumless track (practice.js). Score joins the
// bottom tab bar when the song has notation; ⋯ holds the downloads, the
// notation, recording yourself and the technical log. The page's own
// players stay in the hidden .flow, so live refresh and the score work as
// on a computer.
import { Practice } from "./practice.js?v=20261110-library";

const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];
const html = document.documentElement;
const svg = (body, w = 24) => `<svg class="mi" viewBox="0 0 ${w} 24" aria-hidden="true">${body}</svg>`;
const IC = {
  band: svg(`<path d="M9 18V5.5l11-2.5v13"/><circle cx="6" cy="18" r="3"/><circle cx="17" cy="16" r="3"/>`),
  drum: svg(`<path d="M3.5 2.5 11 9M20.5 2.5 13 9"/><ellipse cx="12" cy="12" rx="8.5" ry="3"/>
    <path d="M3.5 12v5.5c0 1.8 3.8 3.2 8.5 3.2s8.5-1.4 8.5-3.2V12"/>`),
  score: svg(`<path d="M2 7h20M2 11.5h20M2 16h20" stroke-width="1.1"/>
    <ellipse class="f" cx="9" cy="17.5" rx="3.3" ry="2.4" transform="rotate(-22 9 17.5)"/><path d="M12 17V3l5 2.5" stroke-width="2"/>`),
  down: svg(`<path d="M12 3.5v11m-4.5-4.5 4.5 4.5 4.5-4.5M4.5 19.5h15"/>`),
  rec: svg(`<circle cx="12" cy="12" r="8.5"/><circle class="f" cx="12" cy="12" r="4"/>`),
  back: svg(`<path d="M15 5 8 12l7 7"/>`),
  log: svg(`<path d="M6 3h8l4 4v14H6zM14 3v4h4M9 12h6M9 16h6"/>`),
  open: svg(`<path d="M14 4h6v6M20 4l-9 9M18 14v5H5V6h5"/>`),
  more: svg(`<circle class="f" cx="5" cy="12" r="2"/><circle class="f" cx="12" cy="12" r="2"/><circle class="f" cx="19" cy="12" r="2"/>`),
  help: svg(`<circle cx="12" cy="12" r="9"/><path d="M9.5 9.5a2.5 2.5 0 1 1 3.5 2.3c-.6.3-1 .9-1 1.6V14"/><circle class="f" cx="12" cy="17" r="1"/>`),
  files: svg(`<path d="M4 6h6l2 2h8v11H4z"/>`),
  play: svg(`<path class="f" d="M8 5.5v13l10.5-6.5z"/>`),
  pause: svg(`<path class="f" d="M7 5h3.5v14H7zM13.5 5H17v14h-3.5z"/>`),
  talk: svg(`<path d="M4 5h16v11H10l-4 3.5V16H4z"/><path d="M8 9.5h8M8 12.5h5"/>`),
};
const TABS = [["listen", "Practice", IC.band], ["score", "Score", IC.score],
              ["files", "Files", IC.files], ["record", "Record", IC.rec]];
const ZOOM = [30, 35, 40, 45, 52, 60, 70, 80];  // SCORE_SCALE steps

const clock = t => Number.isFinite(t) ? `${Math.floor(t / 60)}:${String(Math.floor(t % 60)).padStart(2, "0")}` : "–:––";
const activePanel = () => $('.vtabs > .tabpanel.active');
const activeSection = () => $("section[data-song]", activePanel() || document.createElement("i"));
const practice = () => activeSection()?.practice;

// ---- chrome: header with ⋯, tab bar, mini player, sheet -------------------
const head = document.createElement("header");
head.className = "mhead";
head.innerHTML = `<div class="mbar"></div><label class="vpick"><span>Version</span>
  <select aria-label="Version"></select></label>`;
const back = $('body > p > a[href="/"]');
back.parentElement.remove();
back.className = "mback";
back.setAttribute("aria-label", "Your songs");
back.innerHTML = IC.back;
const more = Object.assign(document.createElement("button"), { type: "button", className: "mmore",
  innerHTML: IC.more, onclick: () => menu() });
more.setAttribute("aria-label", "More: downloads, notation, recording, help");
$(".mbar", head).append(back, $("#title"), more);
$("#app").before(head);
const pick = $("select", head);
pick.onchange = () => {
  $(`.vtabs > .tabbar button[data-target="${pick.value}"]`).click();
  // one version at a time: whatever plays elsewhere stops with its tab
  $$(".vtabs > .tabpanel:not(.active) section[data-song]").forEach(s => s.practice?.pause());
  sync();
};

const bar = document.createElement("nav");
bar.className = "mtabs";
bar.innerHTML = TABS.map(([k, label, ic]) =>
  `<button type="button" data-tab="${k}"><span class="tic">${ic}</span>${label}</button>`).join("");
bar.onclick = e => go(e.target.closest("[data-tab]")?.dataset.tab);
const scrolls = {};  // tab -> scroll position, so hopping Score <-> Practice keeps your place
function go(tab) {
  if (!tab || tab === html.dataset.mtab) return;
  scrolls[html.dataset.mtab] = scrollY;
  setTab(tab);
  scrollTo(0, scrolls[tab] || 0);
}

const mini = document.createElement("div");
mini.className = "mplay";
mini.hidden = true;
mini.innerHTML = `<button type="button" class="mp-name"><span class="tic">${IC.band}</span><b></b></button>
  <span class="mp-time"></span><input type="range" min="0" step="0.1" aria-label="Position">
  <button type="button" class="mp-btn"></button>`;
const [miniName, miniTime, miniRange, miniBtn] = [$(".mp-name", mini), $(".mp-time", mini),
  $("input", mini), $(".mp-btn", mini)];
miniName.onclick = () => go("listen");
miniBtn.onclick = () => practice()?.toggle();
miniRange.oninput = () => practice()?.move(+miniRange.value);

const sheet = document.createElement("dialog");
sheet.className = "msheet";
document.body.append(bar, mini, sheet);
// bottom sheets: a tap on the dimmed page above closes them
for (const d of [sheet, $("#help")])
  d.addEventListener("click", e => { if (e.clientY < d.getBoundingClientRect().top) d.close(); });
$("#help").prepend(Object.assign(document.createElement("div"), { className: "grab" }));

// ---- ⋯: everything that isn't practising ----------------------------------
function menu() {
  const section = activeSection(), v = section?.version;
  const row = (attrs, icon, title, sub = "") => `<a class="frow" ${attrs}><span class="flogo">${icon}</span>
    <span class="fname"><b>${title}</b>${sub && `<small>${sub}</small>`}</span></a>`;
  // ?download= makes the file save on a phone instead of playing (serve.py)
  const save = (url, what) => `href="${url}?download=${PROJECT}-${v.name}-${what}.${url.split(".").pop()}"`;
  sheet.innerHTML = `<div class="grab"></div><h3></h3>` + (v ? [
    v.drumless && row(save(v.drumless, "without-drums"), IC.down, "Download drumless track",
                      "To play along anywhere"),
    v.drums && row(save(v.drums, "drums"), IC.drum, "Download drums only"),
    v.notation ? row('href="#" data-go="score"', IC.score, "Show notation", "Drum sheet music")
      : row('href="#" data-do="notation"', IC.score, "Make notation",
            "Drum sheet music; takes several minutes, and the Score tab shows its progress"),
    section.recording?.supported && row('href="#" data-go="record"', IC.rec, "Record yourself",
      "Play along and record your drums in this browser. Not yet tried on a phone"),
    row('href="#" data-go="files"', IC.files, "All files", "Every download, and deleting this version"),
    v.log && row(`href="${v.log}" target="_blank"`, IC.log, "Technical log", "Every processing step"),
  ].filter(Boolean).join("") : "") + row('href="#" data-do="help"', IC.help, "Help") +
    `<button type="button" class="sh-close" onclick="this.closest('dialog').close()">Close</button>`;
  $("h3", sheet).textContent = $("#title").textContent;
  sheet.showModal();
}
sheet.addEventListener("click", e => {
  const a = e.target.closest("a");
  if (!a || !a.matches("[data-go], [data-do]")) return;
  e.preventDefault();
  sheet.close();
  if (a.dataset.go) go(a.dataset.go);
  if (a.dataset.do === "help") $("#help").showModal();
  if (a.dataset.do === "notation") makeNotation(activeSection().dataset.song, {});
});

document.addEventListener("click", e => {
  const z = e.target.closest("[data-zoom]");
  if (z) zoom(+z.dataset.zoom);
});

// A tap on a bar of the score plays the practice player from there.
window.seekToBar = (section, n) => section.practice?.playBar(n);

// Space plays and pauses, the arrows move a bar: Bluetooth page-turner
// pedals send these keys. Not on the Record tab, which has its own keys.
addEventListener("keydown", e => {
  const p = practice(), key = { " ": 0, ArrowLeft: -1, ArrowRight: 1 }[e.key];
  if (!p || key === undefined || html.dataset.mtab === "record" || e.altKey || e.ctrlKey || e.metaKey
      || e.target.closest?.("input:not([type=range]), select, textarea, dialog, #fbmenu")) return;
  e.preventDefault();  // also a tapped button keeping the focus: the pedal plays, not that button
  e.stopImmediatePropagation();  // the recording panel's own Space
  if (e.target.matches?.("button")) e.target.blur();
  if (key) p.bars(key); else p.toggle();
}, true);

// ---- files ----------------------------------------------------------------
function filesHtml(section) {
  const v = section.dataset.song;
  const row = (href, logo, name, file, attrs = "download", note = "") =>
    `<a class="frow" href="${href}" ${attrs}><span class="flogo">${logo}</span>
     <span class="fname"><b>${name}</b><small>${file}</small>${note}</span>${
       attrs === "download" ? IC.down : IC.open}</a>`;
  const group = (title, rows, empty) => `<h3>${title}</h3>
    ${rows ? `<div class="fgroup">${rows}</div>` : `<p class="fempty">${empty}</p>`}`;
  const drumless = $('[data-piece="drumless"] a.download', section);
  let out = group("Without drums", drumless &&
    row(drumless.getAttribute("href"), IC.band, "Without drums", drumless.getAttribute("download")),
    "Appears when the drums have been taken out.");
  for (const name of VARIANTS) {
    if (!$(`[data-piece="${name}"]`, section)) continue;  // no notation asked for
    const docs = $$(`[data-piece="${name}"] a.doc`, section);
    const rows = DOWNLOADS.map(([file, label]) => {
      const a = docs.find(d => d.getAttribute("href").endsWith(`/${file}`));
      return a ? row(a.getAttribute("href"), a.innerHTML, label, file, "download",
        a.classList.contains("warn") ? `<small class="warn">MuseScore found problems; some bars may look wrong</small>` : "") : "";
    }).join("");
    out += group(`Notation: ${name}`, rows, `Appears when ${name} finishes.`);
  }
  const log = $(`#gearmenu a[href$="/${v}/pipeline.log"]`);
  return out + group("Technical log", log &&
    row(log.getAttribute("href"), IC.log, "Pipeline log", "pipeline.log", 'target="_blank"'),
    // a page the browser kept from before December 2026 has no "locked"
    typeof locked !== "undefined" && locked ? "Needs a password: open your invite link in this browser first."
      : "No log for this version.");
}

// ---- score ----------------------------------------------------------------
function zoom(step) {
  const i = ZOOM.findIndex(s => s >= SCORE_SCALE);
  SCORE_SCALE = ZOOM[Math.max(0, Math.min(ZOOM.length - 1, (i < 0 ? ZOOM.length : i) + step))];
  localStorage.scoreScale = SCORE_SCALE;
  const stabs = $(".stabs", activePanel());
  // keep the same part of the score in view as it grows or shrinks
  const top = stabs.getBoundingClientRect().top + scrollY, frac = (scrollY - top) / stabs.offsetHeight;
  renderScores(activePanel()).then(() => {
    if (frac > 0) scrollTo(0, top + frac * stabs.offsetHeight);
  });
}

// ---- per-version decoration, idempotent: re-run on every "rendered" -------
function decorate(panel) {
  const section = $("section[data-song]", panel);
  if (!section) return;  // the "add a version" panel
  $(".flow", section).inert = true;  // hidden controls must not receive Tab focus
  if (!section.practice) new Practice(section, section.recording?.ui || $(".flow", section));
  section.practice.update(section.version);
  let files = $(".mfiles", panel);
  if (!files) {
    files = Object.assign(document.createElement("div"), { className: "mfiles" });
    $(".delver", panel).before(files);
  }
  const fh = filesHtml(section);
  if (files.dataset.html !== fh) files.innerHTML = files.dataset.html = fh;
  const scoreHead = $(".scorehead", section);
  if ($(".score[data-url]", section) && !$(".mzoom", scoreHead)) {
    $(".comment-toggle", scoreHead)?.insertAdjacentHTML("afterbegin", IC.talk);
    scoreHead.insertAdjacentHTML("beforeend", `<div class="mzoom">
      <button type="button" data-zoom="-1" aria-label="Smaller notes">−</button>
      <button type="button" data-zoom="1" aria-label="Bigger notes">+</button></div>`);
  }
  // the meter is set once per piece: it scrolls away instead of sticking
  const meter = $(".scorehead > .meter", section);
  if (meter) scoreHead.after(meter);
  // Undo is a ⋯ menu entry here, keeping the transport to one line
  const undo = $('.rec-bar > [data-action="undo"]', section);
  if (undo) {
    undo.className = "";
    undo.innerHTML = "<b>Undo last passage</b><span>Brings back what your last recording replaced</span>";
    $(".rec-menu", section).prepend(undo);
  }
}

// Practice always; Score when there is notation; Files and Record only
// while open (they are reached through ⋯). One tab: no tab bar at all.
function setTab(tab) {
  const section = activeSection();
  const shown = { listen: true, score: !!section?.version?.notation,
                  files: tab === "files", record: tab === "record" && !!section?.recording?.supported };
  if (!shown[tab]) tab = "listen";
  if (tab === "record") section.practice?.pause();  // the recording panel has its own transport
  html.dataset.mtab = tab;
  for (const b of $$("[data-tab]", bar)) {
    b.hidden = !shown[b.dataset.tab];
    b.toggleAttribute("aria-current", b.dataset.tab === tab);
  }
  html.classList.toggle("one-tab", Object.values(shown).filter(Boolean).length < 2);
  paint();
}

// Version picker, tab and add-form state after a build, refresh or switch.
// The picker shows only when the song has more than one version.
function sync() {
  const btns = $$(".vtabs > .tabbar button[data-target]");
  const opts = btns.map(b => `<option value="${b.dataset.target}">${
    b.classList.contains("add") ? "+ Add a version…" : b.textContent}</option>`).join("");
  if (pick.dataset.html !== opts) pick.innerHTML = pick.dataset.html = opts;
  pick.value = btns.find(b => b.classList.contains("active"))?.dataset.target;
  $(".vpick", head).hidden = btns.length < 3;
  html.classList.toggle("madd", pick.value === "v--__add");
  setTab(html.dataset.mtab || "listen");
}

document.addEventListener("rendered", () => {
  $$(".vtabs > .tabpanel").forEach(decorate);
  sync();
});

// ---- the mini player: the practice player's track, on the other tabs ----
function paint() {
  const p = practice(), m = p?.main;
  const on = !!m?.src && !["listen", "record"].includes(html.dataset.mtab);
  mini.hidden = !on;
  html.classList.toggle("mp-on", on);
  if (!on) return;
  $("b", miniName).textContent = p.v?.drumless ? "Without drums" : "The original";
  miniTime.textContent = `${clock(m.currentTime)} / ${clock(m.duration)}`;
  if (document.activeElement !== miniRange) {
    miniRange.max = Number.isFinite(m.duration) ? m.duration : 0;
    miniRange.value = m.currentTime;
  }
  const label = p.playing ? "Pause" : "Play";
  if (miniBtn.getAttribute("aria-label") !== label) {
    miniBtn.setAttribute("aria-label", label);
    miniBtn.innerHTML = p.playing ? IC.pause : IC.play;
  }
}
setInterval(() => document.visibilityState === "visible" && paint(), 250);

// A comment sheet can cover the symbol just tapped: scroll it up above the sheet.
let tapY = 0;
const still = matchMedia("(prefers-reduced-motion: reduce)");
document.addEventListener("pointerdown", e => { tapY = e.clientY; }, true);
new MutationObserver(() => {
  const menu = $("body > #fbmenu:not([data-placed])");
  if (!menu) return;
  menu.dataset.placed = "";
  const over = tapY - menu.getBoundingClientRect().top + 48;
  if (over > 0) scrollBy({ top: over, behavior: still.matches ? "auto" : "smooth" });
}).observe(document.body, { childList: true });
