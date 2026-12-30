// The results website. Scores are in the page (#data); a passage's answers and audio are fetched when needed.
// `state` is everything a shared link keeps. Every change goes through `set`, which redraws and updates the URL.
'use strict';
const DATA = JSON.parse(document.getElementById('data').textContent);
const VERSION = document.body.dataset.version;
const RUNS_URL = 'https://github.com/yakovify/prog-drum-bench/tree/main/results/';
const $ = id => document.getElementById(id);
const esc = s => String(s).replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));

const native = DATA.models.filter(m => m.track === 'native_audio');
const baselines = DATA.models.filter(m => m.track === 'baseline');
const agents = DATA.models.filter(m => m.track === 'agent_harness');
const makers = [...new Set(native.map(m => m.maker))].sort();
const EFFORT = ['none', 'minimal', 'low', 'medium', null, 'high', 'xhigh', 'max'];

const AXES = {
  cost: {title: 'Cost per full run, cheaper to the right', fmt: v => `$${v.toFixed(2)}`},
  tokens: {title: 'Output tokens per clip, fewer to the right', fmt: v => Math.round(v).toLocaleString('en-US')},
  latency: {title: 'Seconds per clip, faster to the right', fmt: v => `${v.toFixed(v < 10 ? 1 : 0)} s`},
};
const PARTS = [['tempo_acc1', 'Tempo'], ['meter_time_acc', 'Meter'], ['grouping_exact', 'Grouping'],
               ['meter_change_f1', 'Changes'], ['hits_macro_f1', 'Hits']];
const pct = (v, d = 0) => v == null ? '–' : `${(v * 100).toFixed(d)}%`;
const score = (m, metric = 'v0_score', cond = state.condition) => (m.scores[cond][metric] || [null])[0];
const color = m => `var(--${{Google: 'google', OpenAI: 'openai'}[m.maker] || 'other'})`;
const fullName = m => m.effort ? `${m.name} (${m.effort})` : m.name;

// ---------- state and URL ----------
// `condition` is the audio the scores are for; `clip` is the audio played and compared under "Listen and guess".
const isCondition = v => v === 'full_mix' || v === 'isolated_drums';
const DEFAULTS = {condition: 'isolated_drums', clip: 'isolated_drums', axis: 'cost', sort: '-score', maker: '', baselines: '1', q: '', model: '', passage: '1', run: '1'};
const VALID = {
  condition: isCondition, clip: isCondition, axis: v => Object.hasOwn(AXES, v), baselines: v => v === '0' || v === '1',
  maker: v => v === '' || makers.includes(v), model: v => v === '' || DATA.models.some(m => m.label === v),
  passage: v => DATA.passages.some(p => String(p.n) === v), run: v => /^[1-9]\d?$/.test(v),
  sort: v => Object.hasOwn(SORTS, v.replace(/^-/, '')), q: () => true,
};
const SORTS = {
  model: fullName, score: m => score(m), cost: m => m.cost, tokens: m => m.tokens, latency: m => m.latency,
  ...Object.fromEntries(PARTS.map(([k, n]) => [n.toLowerCase(), m => score(m, k)])), runs: m => m.runs.length,
};
const state = {...DEFAULTS};
for (const [k, v] of new URLSearchParams(location.search)) if (Object.hasOwn(DEFAULTS, k) && VALID[k](v)) state[k] = v;

function set(changes) {
  Object.assign(state, changes);
  const params = new URLSearchParams();
  for (const k in DEFAULTS) if (state[k] !== DEFAULTS[k]) params.set(k, state[k]);
  const query = params.toString();
  history.replaceState(null, '', location.pathname + (query ? `?${query}` : '') + location.hash);
  if ('passage' in changes || 'clip' in changes) loadPassage();
  draw();
}

// ---------- chart ----------
function ticks(max, count) {
  const raw = max / count, mag = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].find(s => s * mag >= raw) * mag;
  return Array.from({length: Math.ceil(max / step - 1e-9) + 1}, (_, i) => i * step);
}
const overlap = (a, b) => Math.max(0, Math.min(a[2], b[2]) - Math.max(a[0], b[0])) * Math.max(0, Math.min(a[3], b[3]) - Math.max(a[1], b[1]));

function drawChart() {
  const box = $('chart'), W = box.clientWidth, small = W < 560, H = small ? 400 : 480;
  const L = 46, R = 18, T = 38, B = 50;
  const points = native.filter(m => m[state.axis] != null && score(m) != null);
  const refs = ['onset', 'constant'].map(l => baselines.find(m => m.label === l)).filter(Boolean);
  const xt = ticks(Math.max(...points.map(m => m[state.axis])), small ? 3 : 6), xMax = xt.at(-1);
  const top = Math.max(...points.map(m => score(m) + m.scores[state.condition].v0_score[1]), ...refs.map(m => score(m)));
  const yt = ticks(top, 5), yMax = yt.at(-1);
  const x = v => W - R - v / xMax * (W - L - R), y = v => H - B - v / yMax * (H - T - B);

  let s = `<text x="${L}" y="20" class="name">Score, ${state.condition === 'full_mix' ? 'full mix' : 'drums only'}</text>`;
  for (const v of yt) s += `<line x1="${L}" x2="${W - R}" y1="${y(v)}" y2="${y(v)}" stroke="var(--grid)"/><text x="${L - 8}" y="${y(v) + 4}" text-anchor="end">${pct(v)}</text>`;
  xt.forEach((v, i) => { s += `<text x="${x(v)}" y="${H - B + 20}" text-anchor="${i ? 'middle' : 'end'}">${AXES[state.axis].fmt(v)}</text>`; });
  s += `<text x="${L + (W - L - R) / 2}" y="${H - 10}" text-anchor="middle">${AXES[state.axis].title}</text>`;

  const taken = [];
  for (const m of refs) {
    const text = `${m.label === 'onset' ? 'Simple onset detector' : 'Answers without listening'} ${pct(score(m), 1)}`, ry = y(score(m));
    s += `<line x1="${L}" x2="${W - R}" y1="${ry}" y2="${ry}" stroke="var(--edge)" stroke-dasharray="5 4"/><text class="halo" x="${L + 6}" y="${ry - 6}">${text}</text>`;
    taken.push([L + 6, ry - 18, L + 6 + text.length * 6.3, ry]);
  }

  const families = new Map();
  for (const m of points) families.set(m.family, [...(families.get(m.family) || []), m]);
  const picked = points.find(m => m.label === state.model);
  const dim = m => picked && m.family !== picked.family ? ' dim' : '';
  let lines = '', dots = '', labels = '';
  const wanted = [];
  for (const members of families.values()) {
    members.sort((a, b) => EFFORT.indexOf(a.effort) - EFFORT.indexOf(b.effort));
    if (members.length > 1) lines += `<polyline class="${dim(members[0])}" fill="none" stroke="${color(members[0])}" stroke-width="1.5" stroke-opacity=".6" points="${members.map(m => `${x(m[state.axis])},${y(score(m))}`).join(' ')}"/>`;
    wanted.push(members.includes(picked) ? picked : members.reduce((a, b) => score(b) > score(a) ? b : a));
  }
  for (const m of points) {
    const px = x(m[state.axis]), py = y(score(m)), sd = m.scores[state.condition].v0_score[1], r = m === picked ? 7 : 5;
    dots += `<g class="pt${dim(m)}" tabindex="0" role="button" aria-pressed="${m === picked}" data-model="${esc(m.label)}" aria-label="${esc(fullName(m))}: ${pct(score(m), 1)}, ${AXES[state.axis].fmt(m[state.axis])}">`
      + (m.runs.length > 1 ? `<line x1="${px}" x2="${px}" y1="${y(score(m) + sd)}" y2="${y(Math.max(0, score(m) - sd))}" stroke="${color(m)}" stroke-opacity=".45" stroke-width="1.5"/>` : '')
      + `<circle cx="${px}" cy="${py}" r="14" fill="transparent"/><circle class="ring" cx="${px}" cy="${py}" r="${r}" fill="${color(m)}" stroke="var(--surface)" stroke-width="2"/></g>`;
    taken.push([px - 7, py - 7, px + 7, py + 7]);
  }
  // Name the best point of each family, best first. A name that finds no free spot is left to the tooltip and table.
  wanted.sort((a, b) => (b === picked) - (a === picked) || score(b) - score(a));
  for (const m of wanted) {
    const px = x(m[state.axis]), py = y(score(m)), w = m.name.length * 6.9 + 2;
    for (const [dx, dy, anchor] of [[10, 4, 'start'], [-10, 4, 'end'], [0, -12, 'middle'], [0, 20, 'middle'], [9, -9, 'start'], [-9, -9, 'end'], [9, 17, 'start'], [-9, 17, 'end']]) {
      const left = px + dx - (anchor === 'end' ? w : anchor === 'middle' ? w / 2 : 0), b = [left, py + dy - 11, left + w, py + dy + 3];
      if (b[0] < L || b[2] > W - 4 || b[1] < T - 8 || b[3] > H - B || taken.some(t => overlap(t, b) > 2)) continue;
      labels += `<text class="name halo${dim(m)}" x="${px + dx}" y="${py + dy}" text-anchor="${anchor}">${esc(m.name)}</text>`;
      taken.push(b);
      break;
    }
  }
  const focused = document.activeElement?.closest?.('.pt')?.dataset.model;
  box.innerHTML = `<svg viewBox="0 0 ${W} ${H}" height="${H}" role="group" aria-label="Score against ${state.axis}. The table below has the same numbers.">${s}${lines}${dots}${labels}</svg><div class="tip" hidden></div>`;
  box.querySelectorAll('.pt').forEach(g => {
    const m = DATA.models.find(o => o.label === g.dataset.model);
    const show = () => showTip(m, x(m[state.axis]), y(score(m)), W);
    const hide = () => { box.querySelector('.tip').hidden = true; };
    const pick = () => set({model: state.model === m.label ? '' : m.label, run: '1'});
    g.addEventListener('mouseenter', show); g.addEventListener('focus', show);
    g.addEventListener('mouseleave', hide); g.addEventListener('blur', hide);
    g.addEventListener('click', () => { g.focus(); pick(); });
    g.addEventListener('keydown', e => {
      if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); pick(); }
      if (e.key === 'Escape') hide();
    });
    if (m.label === focused) g.focus({preventScroll: true});
  });
}

function showTip(m, px, py, W) {
  const tip = $('chart').querySelector('.tip'), [mean, sd] = m.scores[state.condition].v0_score, n = m.runs.length;
  const row = (k, v) => `<div><span>${k}</span><span>${v}</span></div>`;
  tip.innerHTML = `<b>${esc(fullName(m))}</b>` + row('Score', pct(mean, 1) + (n > 1 ? ` ± ${(sd * 100).toFixed(1)}` : ''))
    + ['cost', 'tokens', 'latency'].map(a => row({cost: 'Cost per run', tokens: 'Tokens per clip', latency: 'Time per clip'}[a], m[a] == null ? '–' : AXES[a].fmt(m[a]))).join('') + row('Runs', n);
  tip.hidden = false;
  tip.style.left = `${Math.max(4, Math.min(W - tip.offsetWidth - 4, px - tip.offsetWidth / 2))}px`;
  tip.style.top = `${py > tip.offsetHeight + 20 ? py - tip.offsetHeight - 16 : py + 18}px`;
}

// ---------- tables ----------
const nameCell = m => `<th scope="row" class="l"><button type="button" data-model="${esc(m.label)}" aria-pressed="${state.model === m.label}">`
  + (m.maker ? `<span class="dot" style="background:${color(m)}"></span>` : '') + `<span>${esc(m.name)}${m.effort ? `<small>${esc(m.effort)}</small>` : ''}${m.track === 'baseline' ? '<small>baseline</small>' : ''}</span></button></th>`;
const scoreCell = m => { const [v, sd] = m.scores[state.condition].v0_score; return `<td class="main">${pct(v, 1)}${m.runs.length > 1 ? ` <span class="sd">± ${(sd * 100).toFixed(1)}</span>` : ''}</td>`; };
const partCells = m => PARTS.map(([k]) => `<td>${pct(score(m, k))}</td>`).join('');
const runCell = m => `<td class="l">${m.runs.map((r, i) => `<a href="${RUNS_URL}${encodeURIComponent(r.id)}" aria-label="${esc(fullName(m))}, run ${i + 1}, raw files on GitHub">${i + 1}</a>`).join('')}</td>`;
const rowClass = m => `${m.track === 'baseline' ? 'base' : ''}${state.model === m.label ? ' on' : ''}`;

function sorted(models) {
  const key = state.sort.replace(/^-/, ''), sign = state.sort[0] === '-' ? -1 : 1, get = SORTS[key];
  return [...models].sort((a, b) => {
    const u = get(a), v = get(b);
    if (u == null || v == null) return (u == null) - (v == null);
    return sign * (typeof u === 'string' ? u.localeCompare(v) : u - v);
  });
}

function drawBoard() {
  const words = state.q.toLowerCase().split(/\s+/).filter(Boolean);
  const pool = [...native, ...(state.baselines === '1' && !state.maker ? baselines : [])];
  const rows = sorted(pool.filter(m => (!state.maker || m.maker === state.maker) && words.every(w => `${m.label} ${fullName(m)}`.toLowerCase().includes(w))));
  const [key, desc] = [state.sort.replace(/^-/, ''), state.sort[0] === '-'];
  const head = [['model', 'Model'], ['score', 'Score'], ['cost', 'Cost per run'], ['tokens', 'Tokens'], ['latency', 'Latency'], ...PARTS.map(([, n]) => [n.toLowerCase(), n]), ['runs', 'Runs']];
  // Ranks follow the score among all models, so sorting or filtering never changes a model's rank.
  const ranks = new Map([...native].sort((a, b) => score(b) - score(a)).map((m, i) => [m.label, i + 1]));
  const focused = document.activeElement?.closest?.('#board [data-sort], #board [data-model]');
  const again = focused && (focused.dataset.sort ? `[data-sort="${focused.dataset.sort}"]` : `[data-model="${CSS.escape(focused.dataset.model)}"]`);
  $('board').innerHTML = `<thead><tr>${head.map(([k, n], i) => `<th scope="col" class="${i && k !== 'runs' ? '' : 'l'}"${k === key ? ` aria-sort="${desc ? 'descending' : 'ascending'}"` : ''}><button type="button" data-sort="${k}">${n}${k === key ? (desc ? ' ↓' : ' ↑') : ''}</button></th>${i ? '' : '<th scope="col">Rank</th>'}`).join('')}</tr></thead><tbody>`
    + rows.map(m => `<tr class="${rowClass(m)}">${nameCell(m)}<td>${ranks.get(m.label) || '–'}</td>${scoreCell(m)}`
      + ['cost', 'tokens', 'latency'].map(a => `<td>${m[a] == null ? '–' : AXES[a].fmt(m[a])}</td>`).join('') + partCells(m) + runCell(m) + '</tr>').join('') + '</tbody>';
  $('board-note').textContent = rows.length ? '' : 'No model matches these filters.';
  if (again) $('board').querySelector(again)?.focus({preventScroll: true});
}

function drawAgents() {
  $('agents').hidden = !agents.length;
  const mins = s => `${Math.floor(s / 60)}m ${String(Math.round(s % 60)).padStart(2, '0')}s`;
  $('agent-board').innerHTML = `<thead><tr><th scope="col" class="l">Agent</th><th scope="col" class="l">Allowed to</th><th scope="col">Time taken</th><th scope="col">Clips finished</th><th scope="col">Score</th>${PARTS.map(([, n]) => `<th scope="col">${n}</th>`).join('')}<th scope="col" class="l">Runs</th></tr></thead><tbody>`
    + [...agents].sort((a, b) => score(b) - score(a)).map(m => {
      const t = m.runs.map(r => r.wall_s).filter(v => v != null).sort((a, b) => a - b), done = m.runs.map(r => r.done);
      const time = !t.length ? '–' : t.length > 1 ? `${mins(t[0])} to ${mins(t.at(-1))}` : mins(t[0]);
      return `<tr class="${rowClass(m)}">${nameCell(m)}<td class="l">${m.modality === 'pure_dsp' ? 'code only' : 'code and listening'}</td><td>${time}</td><td>${Math.min(...done)} of 20</td>${scoreCell(m)}${partCells(m)}${runCell(m)}</tr>`;
    }).join('') + '</tbody>';
}

function drawFinding() {
  const best = native.reduce((a, b) => score(b) > score(a) ? b : a), onset = baselines.find(m => m.label === 'onset');
  const above = native.filter(m => score(m) > score(onset)).length;
  $('finding').innerHTML = `The best model so far, ${esc(fullName(best))}, scores <strong>${pct(score(best), 0)}</strong> on ${state.condition === 'full_mix' ? 'the full mix' : 'drums alone'}. `
    + (above ? `A simple onset-detection script scores ${pct(score(onset), 0)}.` : `A simple onset-detection script scores <strong>${pct(score(onset), 0)}</strong>, and no model beats it yet.`);
}

// ---------- passage explorer ----------
const audio = $('audio'), revealed = new Set(), answers = new Map(), guesses = new Map();
let loadedSrc = '', lane = null, pendingSeek = null;
const passage = () => DATA.passages.find(p => String(p.n) === state.passage);

function loadPassage() {
  const src = `audio/${state.passage}-${state.clip}.mp3?v=${VERSION}`;
  if (src === loadedSrc) return;
  loadedSrc = src;
  pendingSeek = null;
  audio.pause();
  audio.src = src;  // preload="none": nothing is downloaded until play is pressed
  $('audio-error').hidden = true;
}

async function reveal(n) {
  guesses.set(n, {bpm: parseFloat($('g-bpm').value.replace(',', '.')), ts: $('g-ts').value.replace(/\s/g, ''), gr: $('g-gr').value.replace(/\s/g, '')});
  $('answer-status').textContent = 'Loading the answer…';
  try {
    if (!answers.has(n)) {
      const response = await fetch(`answers/${n}.json?v=${VERSION}`);
      if (!response.ok) throw new Error(response.status);
      answers.set(n, await response.json());
    }
    revealed.add(n);
  } catch {
    if (state.passage === n && !revealed.has(n)) $('answer-status').textContent = 'The answer did not load. Check your connection and try again.';
    return;
  }
  if (state.passage !== n) return;  // the visitor has moved on; the answer is kept for when they return
  $('answer-status').textContent = '';
  drawPassage();
  $('p-title').focus({preventScroll: true});
}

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

function drawPassage() {
  const n = state.passage, open = revealed.has(n), a = answers.get(n);
  $('passages').innerHTML = DATA.passages.map(p => `<button type="button" data-passage="${p.n}" aria-pressed="${String(p.n) === n}" aria-label="Passage ${p.n}, ${p.difficulty}">${p.n}<small>${p.difficulty}</small></button>`).join('');
  $('p-title').textContent = open ? `Passage ${n}: ${a.title}` : `Passage ${n}`;
  $('p-desc').textContent = open ? a.description.replace(/\bp0?(\d+)\b/g, 'passage $1') : `${Math.round(passage().duration)} seconds, ${passage().difficulty} difficulty`;
  $('guess').hidden = open;
  $('answer').hidden = !open;
  if (!open) { lane = null; return; }

  const {bpm, ts, gr} = guesses.get(n);
  const said = (text, ok) => `<dd>${text ? `You said ${esc(text)}: ${ok ? 'right' : '<span class="bad">not this time</span>'}` : ''}</dd>`;
  const meters = [...new Set(a.bars.map(b => b[1]))], groups = [...new Set(a.bars.filter(b => b[2]).map(b => b[2].join('+')))];
  $('verdict').innerHTML = `<div><dt>Tempo</dt><dd class="truth">${a.tempo} BPM</dd>${said(isFinite(bpm) ? `${bpm}` : '', Math.abs(bpm - a.tempo) <= 0.02 * a.tempo)}</div>`
    + `<div><dt>${meters.length > 1 ? 'Time signatures, in order of appearance' : 'Time signature'}</dt><dd class="truth">${meters.join(', ')}</dd>${said(ts, meters.includes(ts))}</div>`
    + `<div><dt>Grouping</dt><dd class="truth">${groups.join(', ') || 'None defined'}</dd>${groups.length ? said(gr, groups.includes(gr)) : ''}</div>`;

  const clipScore = o => score(o, 'v0_score', state.clip);
  const best = native.reduce((x, y) => clipScore(y) > clipScore(x) ? y : x);
  const m = DATA.models.find(o => o.label === state.model) || best;
  const runs = a.answers[state.clip][m.label], r = Math.min(+state.run, runs.length) - 1;
  const option = o => `<option value="${esc(o.label)}"${o === m ? ' selected' : ''}>${esc(fullName(o))}</option>`;
  const byScore = list => [...list].sort((x, y) => clipScore(y) - clipScore(x)).map(option).join('');
  $('compare').innerHTML = `<optgroup label="Models">${byScore(native)}</optgroup><optgroup label="Baselines">${byScore(baselines)}</optgroup><optgroup label="Coding agents">${byScore(agents)}</optgroup>`;
  $('run').innerHTML = runs.map((_, i) => `<option value="${i + 1}"${i === r ? ' selected' : ''}>${i + 1} of ${runs.length}</option>`).join('');
  $('run').disabled = runs.length < 2;
  drawLanes(a, runs[r], m);

  // One answer per model: the run chosen above for the selected model, run 1 for the others.
  const shown = list => list.map(o => [o, a.answers[state.clip][o.label][o === m ? r : 0]]).sort((x, y) => y[1].scores.v0_score - x[1].scores.v0_score);
  const row = ([o, one]) => {
    const missing = o.track === 'agent_harness' ? 'Not finished in time' : 'No readable answer';
    const said = one.bars ? `<td>${one.tempo == null ? '–' : esc(+(+one.tempo).toFixed(1))}</td><td>${pct(one.scores.hits_macro_f1)}</td><td class="l">${esc(meterText(one.bars)) || '–'}</td>` : `<td>–</td><td>0%</td><td class="l bad">${missing}</td>`;
    return `<tr class="${o === m ? 'on' : ''}">${nameCell(o).replace('aria-pressed="false"', `aria-pressed="${o === m}"`)}<td class="main">${pct(one.scores.v0_score)}</td>${said}</tr>`;
  };
  $('answers').innerHTML = `<thead><tr><th scope="col" class="l">Model</th><th scope="col">Score</th><th scope="col">Tempo</th><th scope="col">Hits</th><th scope="col" class="l">Meter</th></tr></thead><tbody>`
    + `<tr><th scope="row" class="l"><b>The truth</b></th><td></td><td>${a.tempo}</td><td></td><td class="l">${esc(meterText(a.bars, 9))}</td></tr>`
    + shown([...native, ...baselines]).map(row).join('') + '</tbody>'
    + (agents.length ? `<tbody><tr><th scope="rowgroup" class="l group">Coding agents</th><td colspan="4"></td></tr>${shown(agents).map(row).join('')}</tbody>` : '');
}

function drawLanes(a, answer, m) {
  const dur = passage().duration, names = ['Kick', 'Snare', 'Cymbal'], rowH = 20, top = 24, gap = 46;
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
  box.innerHTML = `<svg class="lane-names" width="${nameW}" height="${H}" aria-hidden="true">${side}</svg><div class="lane-scroll" tabindex="0" role="region" aria-label="Drum hits over time, the truth above ${esc(fullName(m))}">`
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

// ---------- wiring ----------
function draw() {
  document.querySelectorAll('[data-control] button').forEach(b => b.setAttribute('aria-pressed', String(state[b.parentNode.dataset.control] === b.dataset.value)));
  document.querySelectorAll('.scored').forEach(p => { p.textContent = state.condition === 'full_mix' ? 'Scores on the full mix: drums with the other instruments.' : 'Scores on the drums-only clips.'; });
  drawFinding(); drawChart(); drawBoard(); drawAgents(); drawPassage();
}
document.querySelectorAll('[data-control]').forEach(g => g.addEventListener('click', e => {
  const b = e.target.closest('button');
  if (b) set({[g.dataset.control]: b.dataset.value});
}));
for (const id of ['board', 'agent-board', 'answers']) $(id).addEventListener('click', e => {
  const sort = e.target.closest('[data-sort]')?.dataset.sort, model = e.target.closest('[data-model]')?.dataset.model;
  if (sort) {
    const first = ['model', 'cost', 'tokens', 'latency'].includes(sort) ? sort : `-${sort}`;
    set({sort: state.sort === first ? (first[0] === '-' ? sort : `-${sort}`) : first});
  }
  if (model) {
    set({model: state.model === model && id !== 'answers' ? '' : model, run: '1'});
    $(id).querySelector(`[data-model="${CSS.escape(model)}"]`)?.focus({preventScroll: true});
  }
});
$('passages').addEventListener('click', e => {
  const n = e.target.closest('[data-passage]')?.dataset.passage;
  if (!n || n === state.passage) return;
  for (const id of ['g-bpm', 'g-ts', 'g-gr']) $(id).value = '';
  $('answer-status').textContent = '';
  set({passage: n});
  $('passages').querySelector(`[data-passage="${n}"]`).focus({preventScroll: true});
});
$('guess').addEventListener('submit', e => { e.preventDefault(); reveal(state.passage); });
$('compare').addEventListener('change', e => set({model: e.target.value, run: '1'}));
$('run').addEventListener('change', e => set({run: e.target.value}));
$('q').addEventListener('input', e => set({q: e.target.value}));
$('maker').addEventListener('change', e => set({maker: e.target.value}));
$('baselines').addEventListener('change', e => set({baselines: e.target.checked ? '1' : '0'}));
audio.addEventListener('loadedmetadata', () => { if (pendingSeek != null) audio.currentTime = pendingSeek; pendingSeek = null; });
audio.addEventListener('play', follow);
audio.addEventListener('seeked', movePlayhead);
audio.addEventListener('error', () => { $('audio-error').hidden = false; });
audio.addEventListener('playing', () => { $('audio-error').hidden = true; });

$('maker').innerHTML = '<option value="">All</option>' + makers.map(m => `<option>${esc(m)}</option>`).join('');
$('maker').value = state.maker; $('q').value = state.q; $('baselines').checked = state.baselines === '1';
// Makers without a color of their own share one, so they share a legend entry too.
const legend = new Map();
for (const maker of makers) legend.set(color({maker}), [...(legend.get(color({maker})) || []), maker]);
$('legend').innerHTML = [...legend].map(([c, names]) => `<span><span class="dot" style="background:${c}"></span>${esc(names.join(', '))}</span>`).join('') + '<span><span class="dash"></span>Baselines</span>';
let width = 0;
new ResizeObserver(() => { if ($('chart').clientWidth !== width) { width = $('chart').clientWidth; drawChart(); if (revealed.has(state.passage)) drawPassage(); } }).observe($('chart'));
loadPassage();
draw();
