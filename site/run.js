// The page of one run: run.html?run=<run folder>&passage=4&clip=full_mix. The list of runs is in the page (#data);
// a run's thinking (runs/<run>.json) and a passage's answers (answers/<n>.json) are fetched when needed.
'use strict';
const RUNS = new Map(DATA.models.flatMap(m => m.runs.map((r, i) => [r.id, {id: r.id, model: m, index: i}])));
const CLIPS = ['isolated_drums', 'full_mix'];
const query = new URLSearchParams(location.search);
const state = {
  run: query.get('run'),
  passage: DATA.passages.some(p => String(p.n) === query.get('passage')) ? query.get('passage') : '',
  clip: CLIPS.includes(query.get('clip')) ? query.get('clip') : '',
};
const loaded = new Map();
const load = path => {  // every file is downloaded once; a failed download can be tried again
  if (!loaded.has(path)) loaded.set(path, fetchJson(path).catch(error => { loaded.delete(path); throw error; }));
  return loaded.get(path);
};
const count = v => Math.round(v).toLocaleString('en-US');

// Thinking is text from a model, in a file that anyone can submit: escape it first, then allow **bold** only.
const thinkingHtml = text => text.split(/\n\s*\n/).map(part => `<p>${esc(part.trim()).replace(/\*\*([^*\n]+)\*\*/g, '<strong>$1</strong>')}</p>`).join('');

function thinkingNote(model, kind, clip) {
  if (model.track === 'baseline') return 'This is a simple script, not a model, so there is no thinking to show.';
  if (model.track === 'agent_harness') return 'The agent worked on all the clips in one session. Its work log is not part of the published results, so there is no thinking to show.';
  const maker = kind === 'summary' ? model.maker : 'The provider';
  if (!clip.thinking) {
    if (clip.tokens) return `${maker} returned no thinking text for this clip, although the model spent ${count(clip.tokens)} tokens on thinking.`;
    return clip.tokens === 0 ? 'The model answered this clip without thinking first: the provider counted no thinking tokens.' : 'No thinking text was saved for this clip.';
  }
  const spent = clip.tokens ? ` The model spent ${count(clip.tokens)} tokens on thinking.` : '';
  return {
    summary: `A summary written by ${maker}, which does not share the full thinking.`,
    full: 'The model ran locally, so this is its own text and not a summary.',
    unknown: 'The text the provider returned. It may be a summary of the full thinking.',
  }[kind] + spent + ' This text may not show how the model really got to its answer.';
}

function drawRun({model, index}, run) {
  const clips = Object.values(run.clips), withText = clips.filter(c => c.thinking).length;
  const mean = cond => { const list = DATA.passages.map(p => run.clips[`${p.n}-${cond}`].score); return pct(list.reduce((a, b) => a + b, 0) / list.length, 1); };
  document.title = `${fullName(model)}, run ${index + 1} | ProgDrumBench`;
  $('name').textContent = fullName(model);
  $('about').innerHTML = `Run ${index + 1} of ${model.runs.length} scores <strong>${mean('isolated_drums')}</strong> on drums only and <strong>${mean('full_mix')}</strong> on the full mix.`
    + (model.track === 'native_audio' ? ` Thinking text was saved for ${withText} of ${clips.length} clips.` : '')
    + ` <a href="${esc(RUNS_URL + encodeURIComponent(state.run))}">Raw files on GitHub</a>`;
}

function drawClip({model, index}, run, a) {
  const clip = run.clips[`${state.passage}-${state.clip}`], answer = a.answers[state.clip][model.label][index];
  const passage = DATA.passages.find(p => String(p.n) === state.passage);
  document.querySelectorAll('#clips button').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.value === state.clip)));
  $('passages').innerHTML = DATA.passages.map(p => {
    const c = run.clips[`${p.n}-${state.clip}`];
    return `<button type="button" data-passage="${p.n}" aria-pressed="${String(p.n) === state.passage}" aria-label="Passage ${p.n}, score ${pct(c.score)}${c.thinking ? ', with thinking text' : ''}">${p.n}<small>${pct(c.score)}</small></button>`;
  }).join('');
  $('p-title').textContent = `Passage ${state.passage}: ${a.title}`;
  $('p-desc').textContent = a.description.replace(/\bp0?(\d+)\b/g, 'passage $1');

  $('think-h').textContent = clip.thinking && run.thinking_kind === 'summary' ? 'Thinking, summarized' : 'Thinking';
  $('think-note').textContent = thinkingNote(model, run.thinking_kind, clip);
  $('thinking').hidden = !clip.thinking;
  $('thinking').innerHTML = clip.thinking ? thinkingHtml(clip.thinking) : '';
  $('thinking').scrollTop = 0;

  $('answer-note').textContent = answer.bars ? `Scores ${pct(answer.scores.v0_score)} on this clip.`
    : clip.cut_off ? 'The model reached its token limit before it finished the answer, so the clip scores 0%.'
    : model.track === 'agent_harness' ? 'The agent did not finish this clip in time, so it scores 0%.' : 'The answer could not be read, so the clip scores 0%.';
  const found = answer.hits && answer.hits.flat().filter(h => h[1]).length;
  const rows = {
    tempo_acc1: [`${a.tempo} BPM`, answer.tempo == null ? '–' : `${+(+answer.tempo).toFixed(1)} BPM`],
    meter_time_acc: [[...new Set(a.bars.map(b => b[1]))].join(', '), answer.bars && [...new Set(answer.bars.map(b => b[1]))].slice(0, 6).join(', ')],
    grouping_exact: [groupings(a.bars), answer.bars && groupings(answer.bars)],
    meter_change_f1: [changes(a.bars), answer.bars && changes(answer.bars)],
    hits_macro_f1: [`${a.hits.flat().length} hits`, answer.hits && `${answer.hits.flat().length} hits, ${found} right`],
  };
  $('compared').innerHTML = '<thead><tr><th scope="col" class="l">Part</th><th scope="col" class="l">Truth</th><th scope="col" class="l">Model</th><th scope="col">Score</th></tr></thead><tbody>'
    + PARTS.filter(([key]) => answer.scores[key] != null).map(([key, name]) => `<tr><th scope="row" class="l">${name}</th><td class="l">${esc(rows[key][0])}</td><td class="l">${esc(rows[key][1] || '–')}</td><td class="main">${pct(answer.scores[key])}</td></tr>`).join('') + '</tbody>';
  $('raw').href = `${RUNS_URL}${encodeURIComponent(state.run)}/items/${a.id}__${state.clip}`;
  drawTimeline = () => drawLanes(a, answer, fullName(model), passage.duration);
  drawTimeline();
}
const groupings = bars => [...new Set(bars.filter(b => b[2]).map(b => b[2].join('+')))].slice(0, 6).join(', ') || 'None';
const changes = bars => { const n = sections(bars.map(([t, ts]) => [t, ts])).length - 1; return `${n} ${n === 1 ? 'change' : 'changes'}`; };

function drawPickers(entry) {
  const group = (name, track) => {
    const list = DATA.models.filter(m => m.track === track).sort((a, b) => fullName(a).localeCompare(fullName(b)));
    return `<optgroup label="${name}">${list.map(m => `<option value="${esc(m.label)}"${m === entry?.model ? ' selected' : ''}>${esc(fullName(m))}</option>`).join('')}</optgroup>`;
  };
  $('model').innerHTML = (entry ? '' : '<option value="">Choose a model</option>') + group('Models', 'native_audio') + group('Coding agents', 'agent_harness') + group('Baselines', 'baseline');
  $('run').innerHTML = (entry?.model.runs || []).map((r, i) => `<option value="${esc(r.id)}"${i === entry.index ? ' selected' : ''}>${i + 1} of ${entry.model.runs.length}</option>`).join('');
  $('run').disabled = !entry || entry.model.runs.length < 2;
}

let latest = 0;
async function show(changes = {}) {
  Object.assign(state, changes);
  const turn = ++latest, entry = RUNS.get(state.run);
  drawPickers(entry);
  if (!entry) {
    $('status').textContent = state.run ? 'There is no run with this name. Choose a model to see one.' : 'Choose a model to see one of its runs.';
    return;
  }
  const slow = setTimeout(() => { if (turn === latest) $('status').textContent = 'Loading…'; }, 300);
  try {
    const run = await load(`runs/${encodeURIComponent(state.run)}.json`);
    if (turn !== latest) return;  // the visitor has already picked something else
    if (!state.clip) state.clip = CLIPS.find(c => DATA.passages.some(p => run.clips[`${p.n}-${c}`].thinking)) || CLIPS[0];
    if (!state.passage) state.passage = String((DATA.passages.find(p => run.clips[`${p.n}-${state.clip}`].thinking) || DATA.passages[0]).n);
    const a = await load(`answers/${state.passage}.json`);
    if (turn !== latest) return;
    const focused = document.activeElement?.closest?.('[data-passage]')?.dataset.passage;
    history.replaceState(null, '', runUrl(state.run, state.passage, state.clip) + location.hash);
    $('clip').hidden = false;
    loadClip(state.passage, state.clip);
    drawRun(entry, run);
    drawClip(entry, run, a);
    if (focused) $('passages').querySelector(`[data-passage="${focused}"]`).focus({preventScroll: true});
    $('status').textContent = '';
  } catch {
    if (turn !== latest) return;
    $('clip').hidden = true;  // what is on the page belongs to the previous choice, not to the one in the pickers
    audio.pause();
    $('about').textContent = '';
    $('name').textContent = fullName(entry.model);
    $('status').innerHTML = 'This did not load. Check your connection. <button type="button" id="retry">Try again</button>';
  } finally {
    clearTimeout(slow);
  }
}

$('model').addEventListener('change', e => { const m = DATA.models.find(o => o.label === e.target.value); if (m) show({run: m.runs[0].id}); });
$('run').addEventListener('change', e => show({run: e.target.value}));
$('status').addEventListener('click', e => { if (e.target.id === 'retry') show(); });
$('clips').addEventListener('click', e => { const b = e.target.closest('button'); if (b) show({clip: b.dataset.value}); });
$('passages').addEventListener('click', e => { const b = e.target.closest('[data-passage]'); if (b) show({passage: b.dataset.passage}); });
let width = 0, drawTimeline = () => {};
new ResizeObserver(() => { const now = $('lanes').clientWidth; if (now && now !== width) { width = now; drawTimeline(); } }).observe($('lanes'));
show();
