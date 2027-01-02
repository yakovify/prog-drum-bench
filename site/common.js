// Shared by the front page (app.js) and the page of one run (run.js): helpers, the audio player and the drum-hit timeline.
'use strict';
const DATA = JSON.parse(document.getElementById('data').textContent);
const VERSION = document.body.dataset.version;
const RUNS_URL = 'https://github.com/yakovify/prog-drum-bench/tree/main/results/';
const $ = id => document.getElementById(id);
const esc = s => String(s).replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));

const PARTS = [['tempo_acc1', 'Tempo'], ['meter_time_acc', 'Meter'], ['grouping_exact', 'Grouping'],
               ['meter_change_f1', 'Changes'], ['hits_macro_f1', 'Hits']];
const pct = (v, d = 0) => v == null ? '–' : `${(v * 100).toFixed(d)}%`;
const fullName = m => m.effort ? `${m.name} (${m.effort})` : m.name;
async function fetchJson(path) {
  const response = await fetch(`${path}?v=${VERSION}`);
  if (!response.ok) throw new Error(response.status);
  return response.json();
}
const runUrl = (run, passage, clip) => `run.html?${new URLSearchParams({run, ...(passage && {passage, clip})})}`;

// ---------- meters ----------
// Consecutive bars with the same meter become one section: [start, "7/8", [3,2,2]].
function sections(bars) {
  const out = [];
  for (const bar of [...bars].sort((a, b) => a[0] - b[0])) {
    const last = out.at(-1);
    if (!last || last[1] !== bar[1] || String(last[2]) !== String(bar[2])) out.push(bar);
  }
  return out;
}
const meterText = (bars, limit = 4) => {
  const names = [...new Set(sections(bars).map(([, ts, g]) => ts + (g ? ` (${g.join('+')})` : '')))];
  return names.slice(0, limit).join(', ') + (names.length > limit ? ` and ${names.length - limit} more` : '');
};

// ---------- player and timeline ----------
const audio = $('audio');
let loadedSrc = '', lane = null, pendingSeek = null;

function loadClip(n, condition) {
  const src = `audio/${n}-${condition}.mp3?v=${VERSION}`;
  if (src === loadedSrc) return;
  loadedSrc = src;
  pendingSeek = null;
  audio.pause();
  audio.src = src;  // preload="none": nothing is downloaded until play is pressed
  $('audio-error').hidden = true;
}

// Draws the true hits above the answer's. `a` is the content of answers/<n>.json, `dur` the length of the clip in seconds.
function drawLanes(a, answer, name, dur) {
  const names = ['Kick', 'Snare', 'Cymbal'], rowH = 20, top = 24, gap = 46;
  const y0 = [top, top + 3 * rowH + gap], H = y0[1] + 3 * rowH + 8, box = $('lanes'), keep = box.querySelector('.lane-scroll')?.scrollLeft || 0;
  const nameW = 66, W = Math.max(box.clientWidth - nameW - 2, Math.round(dur * 58)), x = t => 10 + t / dur * (W - 20);
  let s = '';
  const draw = (hits, bars, y, truth) => {
    hits.forEach((_, i) => { s += `<line x1="0" x2="${W}" y1="${y + (i + .5) * rowH}" y2="${y + (i + .5) * rowH}" stroke="var(--grid)"/>`; });
    let lastLabel = -99;
    for (const [t] of bars) if (t <= dur) s += `<line x1="${x(t)}" x2="${x(t)}" y1="${y - 4}" y2="${y + 3 * rowH}" stroke="var(--edge)" stroke-opacity=".6"/>`;
    for (const [t, ts] of sections(bars)) if (t <= dur && x(t) - lastLabel > 38) { s += `<text x="${x(t)}" y="${y - 9}">${esc(ts)}</text>`; lastLabel = x(t); }
    hits.forEach((row, i) => { for (const [t, ok] of row) if (t <= dur) s += ok || truth
      ? `<rect x="${x(t) - 1.75}" y="${y + i * rowH + 2}" width="3.5" height="${rowH - 4}" fill="var(--ink)"/>`
      : `<rect x="${x(t) - 1.75}" y="${y + i * rowH + 3}" width="3.5" height="${rowH - 6}" fill="var(--surface)" stroke="var(--wrong)" stroke-width="1.4"/>`; });
  };
  draw(a.hits, a.bars, y0[0], true);
  if (answer.hits) draw(answer.hits, answer.bars, y0[1], false);
  else s += `<text x="10" y="${y0[1] + 34}">This run gave no readable answer.</text>`;
  let side = '';
  y0.forEach((y, k) => { side += `<text class="who" x="8" y="${y - 9}">${k ? 'Model' : 'Truth'}</text>` + names.map((n, i) => `<text x="8" y="${y + (i + .5) * rowH + 4}">${n}</text>`).join(''); });
  box.innerHTML = `<svg class="lane-names" width="${nameW}" height="${H}" aria-hidden="true">${side}</svg><div class="lane-scroll" tabindex="0" role="region" aria-label="Drum hits over time, the truth above ${esc(name)}">`
    + `<svg width="${W}" height="${H}" role="img" aria-label="${answer.hits ? `${answer.hits.flat().filter(h => h[1]).length} of ${a.hits.flat().length} true hits found, ${answer.hits.flat().filter(h => !h[1]).length} wrong` : 'No readable answer'}">${s}<line class="head-line" y1="0" y2="${H}" stroke="var(--brass)" stroke-width="2"/></svg></div>`;
  const scroller = box.querySelector('.lane-scroll');
  scroller.scrollLeft = keep;
  scroller.addEventListener('click', e => {
    const t = (e.clientX - scroller.firstChild.getBoundingClientRect().left - 10) / (W - 20) * dur;
    seek(Math.max(0, Math.min(dur, t)));
  });
  const late = (answer.hits || []).flat().filter(([t]) => t > dur).length;
  $('late').hidden = !late;
  $('late').textContent = `${late} more ${late === 1 ? 'hit falls' : 'hits fall'} after the clip ends. ${late === 1 ? 'It is not drawn, but counts' : 'They are not drawn, but count'} as wrong.`;
  lane = {line: box.querySelector('.head-line'), scroller, x};
  movePlayhead();
}

function seek(t) {
  if (audio.readyState > 0) audio.currentTime = t;
  else pendingSeek = t;  // applied once this clip has loaded; dropped if another clip is chosen first
  audio.play().catch(() => {});  // a failed download is reported by the "error" listener
}
function movePlayhead() {
  if (!lane) return;
  const px = lane.x(audio.currentTime || 0), {scroller, line} = lane;
  line.setAttribute('x1', px); line.setAttribute('x2', px);
  if (!audio.paused && (px < scroller.scrollLeft || px > scroller.scrollLeft + scroller.clientWidth * .85)) scroller.scrollLeft = px - scroller.clientWidth * .15;
}
function follow() { movePlayhead(); if (!audio.paused) requestAnimationFrame(follow); }
const clearLanes = () => { lane = null; };

audio.addEventListener('loadedmetadata', () => { if (pendingSeek != null) audio.currentTime = pendingSeek; pendingSeek = null; });
audio.addEventListener('play', follow);
audio.addEventListener('seeked', movePlayhead);
audio.addEventListener('error', () => { $('audio-error').hidden = false; });
audio.addEventListener('playing', () => { $('audio-error').hidden = true; });
