# ProgDrumBench v0 — Specification

Status: **draft v0.1** (2026-11-04) · Owner: Yakov Rakhamimov
Versions pinned by this spec: dataset `progdrumbench.gt.v0`, output `progdrumbench.model_output.v0`,
prompt `progdrumbench.prompt.v0.1`, grader `progdrumbench.grader.v0.3` (v0.2: meter-change F1 only on change passages; v0.3: macro hit F1).

## 1. Purpose and non-goals

ProgDrumBench measures how well audio-capable AI models *hear* complex progressive-metal drumming:
tempo, meter, meter changes and individual drum hits. Ground truth comes from original, programmatically
generated MIDI, so it is exact and uncontaminated.

Non-goals for v0: open-ended reasoning/description, LLM-as-judge scoring, famous/copyrighted songs in the
scored set (those may appear later only as unscored "boss fights"), a website or leaderboard, tempo changes,
ghost notes, fine cymbal taxonomies.

## 2. Pipeline

```
passage spec (Python) ─┬─> MIDI (isolated_drums.mid, full_mix.mid) ─> FluidSynth + FluidR3_GM ─> WAV
                       └─> ground truth gt.json  (same source objects => GT cannot drift from audio)
WAV + pinned prompt ─> adapter ─> raw text ─> normalizer (schema-validated JSON) ─> deterministic grader
```

**Language: Python.** Reasons: (1) MIR tooling is
Python-first — `mido` for MIDI, `librosa` for the signal baseline and render QA, and `mir_eval`, against which
the onset matcher is parity-tested; (2) one language for data generation, rendering, grading, adapters and
tests, so there is no cross-language grader drift; (3) the official `openai` Python SDK covers the audio adapter.
The contract between stages is plain JSON (schemas in `schema/`), so a TS adapter can be added later as long as
it writes `raw_response.txt` in the same run layout.

## 3. Tasks (v0)

| Task | Output field | Primary metric |
|---|---|---|
| T1 Tempo / BPM | `tempo_bpm` | Acc1 (±2 %) |
| T2 Time signature | `bars[].time_signature` | time-weighted meter accuracy |
| T3 Meter changes | change points implied by `bars[]` | boundary F1 (±100 ms) |
| T3b Grouping (where authored) | `bars[].grouping` | exact match rate |
| T4 Drum hits | `events[]` | macro-F1 over {kick, snare, cymbal} (±50 ms) |

## 4. Dataset

### 4.1 Passages
Ten original passages, generated deterministically by `benchmark/passages.py` (rule-based patterns, no
randomness). Constant tempo per passage; tempo values divide 60 000 000 so the MIDI tempo is exact.

| id | difficulty | BPM (♩) | meter(s) (grouping) | bars | meter changes | music / file length (s) | events |
|---|---|---|---|---|---|---|---|
| `p01_44_basic` | normal | 120 | 4/4 | 8 | 0 | 16.00 / 17.50 | 104 |
| `p02_68` | normal | 150 | 6/8 (3+3) | 12 | 0 | 14.40 / 15.90 | 96 |
| `p03_58` | prog | 160 | 5/8 (3+2) | 16 | 0 | 15.00 / 16.50 | 112 |
| `p04_78_322` | prog | 125 | 7/8 (3+2+2) | 10 | 0 | 16.80 / 18.30 | 100 |
| `p05_78_223` | prog | 125 | 7/8 (2+2+3) | 10 | 0 | 16.80 / 18.30 | 100 |
| `p06_alt_78_44` | prog | 120 | 7/8 (3+2+2) ↔ 4/4 every bar | 10 | 9 | 18.75 / 20.25 | 115 |
| `p07_98` | prog | 150 | 9/8 (2+2+2+3); hi-hat then ride | 10 | 0 | 18.00 / 19.50 | 130 |
| `p08_118` | nightmare | 160 | 11/8 (3+3+3+2), double-kick, tom fill | 9 | 0 | 18.56 / 20.06 | 156 |
| `p09_1516` | nightmare | 100 | 15/16 (4+4+4+3), tom fill | 8 | 0 | 18.00 / 19.50 | 98 |
| `p10_prog_changes` | nightmare | 150 | 4/4 → 7/8 (2+2+3) → 5/8 → 15/16 → 9/8 → 7/8 (3+2+2) → 4/4 | 12 | 6 | 17.20 / 18.70 | 134 |

`p04`/`p05` share tempo, kit and length and differ *only* in grouping — a direct grouping-perception probe.

### 4.2 Difficulty buckets
- **Normal** — common simple/compound meter (4/4, 6/8), steady groove, no changes.
- **Prog** — one odd meter with authored grouping, or a regular alternation between two meters.
- **Nightmare** — sixteenth-note denominators, long odd groupings (11/8, 15/16), double-kick 16ths, tom
  fills, and/or irregular meter changes.

### 4.3 Musical conventions
- Kit (GM channel 10): kick 36, snare 38, closed hi-hat 42, crash 49, ride 51, toms 41/43/45/48/50.
- Odd meters: hits on each group start alternate kick/snare; hi-hat/ride on every 8th (for /16 meters, every
  other 16th from each group start); accented group starts. 4/4: rock beat (kick 1, 3, &3; snare 2, 4).
- Velocities ≥ 72 (no ghost notes). Crash on section downbeats replaces the hi-hat at that instant.
- A 1.5 s tail follows the last bar; GT events all lie in `[0, music_end_s)`.

### 4.4 Audio conditions
- `isolated_drums` — drums only.
- `full_mix` — drums + original accompaniment: finger bass (GM 33) on group starts, distortion-guitar power
  fifths (GM 30), warm pad (GM 89); roots cycle E–G–A–D every two bars. Same GT as isolated.

### 4.5 Rendering
FluidSynth 2.4.4, `FluidR3_GM.sf2` (sha256 `74594e8f…1cb0`, MIT-licensed), reverb and chorus off, gain 0.5,
44.1 kHz. Post-processing: mono downmix, pad/trim to exactly `duration_s`, peak-normalise to −1 dBFS,
16-bit PCM WAV. Renders are bit-for-bit reproducible on this toolchain; WAV sha256s are recorded in
`dataset/manifest.json`. The WAVs are committed; `build` regenerates them. `render` refuses to overwrite an
existing pin with a different hash unless `--repin` is given: different audio means earlier results are not
comparable.

`verify` checks every WAV: exact duration, peak/RMS (non-silent), and for isolated drums GT↔audio
alignment (≥ 80 % of GT onsets have a detected onset within ±30 ms, median detector offset ≤ 15 ms, first
hit's waveform starts ≤ 5 ms after its GT time — measured 2.8 ms).

### 4.6 Licensing / leakage
All MIDI is original. FluidR3_GM is MIT. Everything in v0 (MIDI, WAVs, GT, results) is public under the MIT
license, with no canary string and no held-out split, so models trained after the release may have seen it:
treat v0 as a development set. New or held-out passages ship as a new dataset version.

## 5. Input/output contract

### 5.1 Model input
One WAV file (per item = passage × condition) plus the pinned prompt `benchmark/prompt.py` (sha256 stored in
every result). No few-shot examples, no chain-of-thought request, one request per item.

### 5.2 Normalized model output — `schema/model_output.schema.json`
```json
{"tempo_bpm":137,
 "bars":[{"start":0.0,"time_signature":"7/8","grouping":[3,2,2]}],
 "events":[{"time":0.0,"instrument":"kick"},{"time":0.438,"instrument":"snare"}]}
```
- `tempo_bpm` (number > 0, required): **quarter-note** BPM, regardless of meter denominator.
- `bars` (≥ 1 entry, required): each entry is a bar start (seconds from file start) whose `time_signature`
  (`N/D`, D ∈ {1,2,4,8,16,32}) and optional `grouping` (list of ints in 1/D units summing to N, or null) stay
  in force for all following bars until the next entry. Listing every bar or only change points is
  equivalent. Before the first entry, the meter is "unknown" (scored wrong).
- `events` (required, may be empty): `{time ≥ 0, instrument ∈ kick|snare|hihat|cymbal|tom}`. Simultaneous
  hits are separate events.
- No other keys (optional `schema_version` const allowed).

### 5.3 Normalizer (form-lenient, content-strict)
Deterministic transformation from raw text: parse whole text as JSON → else first fenced block → else the
outermost `{…}`. Key aliases (`bpm`/`tempo`, `start_s`, `meter`, `onset`, `drum`…), numeric strings, and
instrument synonyms (`bass drum`→kick, `hi-hat`→hihat, `crash`/`ride`/`china`/`splash`→cymbal, `floor tom`→tom…;
see `benchmark/normalize.py`) are accepted. Grouping strings like `"3+2+2"` are parsed; a grouping that does
not sum to the numerator is set to null with a warning. `NaN` and `Infinity` are not numbers. Events with unknown
instruments or an unusable time are dropped and counted.
Result must validate against the schema, otherwise the item is a **parse failure**: every task scores 0
(grouping 0 where scored) and `parse_ok=false`. No repair round-trip to the model in v0.

### 5.4 Ground truth — `schema/ground_truth.schema.json`
Same `tempo_bpm`/`bars`/`events` shape (every bar listed; events carry `gm_note`, `velocity`), plus
`passage_id`, `difficulty`, `duration_s`, `music_end_s`, `tempo_note: "quarter"`.

## 6. Scoring (deterministic; constants in `graders/config.py`)

### 6.1 Tempo
- `abs_err`, `rel_err` = |pred − gt| / gt.
- **Acc1** (primary): rel_err ≤ 2 %.
- **Acc2** (octave-tolerant): pred within 2 % of gt × f for f ∈ {1/3, 1/2, 2/3, 1, 3/2, 2, 3}; the matching
  factor is reported (`metrical_factor`). This catches eighth-note counting in /8 meters (×2) and
  dotted-quarter counting in 6/8 (×2/3) without rewarding them in the primary score.

### 6.2 Meter
- **meter_time_acc** (primary T2): fraction of the music region `[0, music_end_s)`, sampled every 10 ms,
  where the predicted active time signature equals GT *exactly* (string equality; 14/16 ≠ 7/8, 3/4 ≠ 6/8).
- `bar_length_acc` (diagnostic): same but equal-as-fractions (7/8 ≡ 14/16, 6/8 ≡ 3/4).
- **meter_seq_exact**: 1 if the collapsed sequence of time signatures equals GT (single-meter passages: right
  meter and no spurious changes).
- **meter_change_f1** (primary T3): change points = bar starts whose time signature differs from the previous
  entry (grouping-only changes excluded). One-to-one matching within **±100 ms**. **Since grader v0.2 it is
  scored only on passages whose GT contains meter changes (v0: p06_alt_78_44, p10_prog_changes)** and is `null`
  (excluded from means) elsewhere. Rationale: under v0.1 a constant "4/4 throughout" answer scored 1.0 on the 8
  steady passages, inflating every system to ≈0.8. Reported as "meter_change_f1 (change passages only)".
- `meter_false_change` (diagnostic, steady passages only): 1 if the prediction contains any time-signature
  change on a passage whose GT has none, else 0; `null` on change passages.
- **downbeat_f1** (bar alignment, diagnostic): predicted bar lines are expanded from each entry using its time
  signature and the *predicted* tempo, repeated until the next entry; matched to GT bar starts within ±70 ms.
  This is the only metric that penalises a correct meter at the wrong phase.
- **grouping_exact** (primary T3b): only over GT bars with authored grouping (all non-4/4 bars). For each such
  bar, the prediction active at the bar's midpoint is compared; exact list equality (3+2+2 ≠ 2+2+3, i.e. no
  rotation credit). `grouping_edit_distance` = Levenshtein distance / max length (missing grouping = 1.0).
  4/4-only passages have no grouping score (`null`, excluded from means).

### 6.3 Drum hits
- Classes (primary): **kick**, **snare**, **cymbal** where *cymbal = hi-hat ∪ crash ∪ ride ∪ china ∪ splash*
  (one combined "cymbal/hi-hat" class; MIREX-style coarse mapping). `tom` is accepted but ignored on both sides
  (neither TP nor FP). Diagnostic `strict_4class` scores hi-hat and cymbal separately.
- Within a class, events closer than 30 ms are merged into the earliest (both sides) — e.g. crash + hi-hat at
  the same instant is one cymbal-class onset; flams/duplicates are not double-counted.
- Matching: maximum one-to-one bipartite matching with |Δt| ≤ **50 ms** (mir_eval-equivalent; parity-tested).
- Per class precision/recall/F1; **hits_macro_f1** (primary T4, since grader v0.3) = unweighted mean of the 3
  class F1s. `hits_micro_f1` (diagnostic; primary in v0.1–v0.2) pools TP/FP/FN across classes. Because the
  cymbal class has the most onsets (hi-hat 8ths/16ths), micro F1 rewarded audio-blind hi-hat spam (0.51, above
  every model); macro scores it 0.19. Timing (mean |Δt|, median signed offset of matches) is also reported.
  No global offset compensation.
- Convention: nothing to find and nothing predicted ⇒ P = R = F1 = 1.

### 6.4 Composite
`v0_score` = mean(tempo_acc1, meter_time_acc, hits_macro_f1 [, meter_change_f1 if scored] [, grouping_exact if scored]).
Grader v0.2: meter_change_f1 enters only on change passages (see 6.2). v0.3: hits_macro_f1 replaces hits_micro_f1.
Numbers from different grader versions are not comparable; `grade <run_dir>` rescores.
Provisional and unweighted; always report per-task numbers alongside.

### 6.5 Aggregation
Means over items, reported per `condition × difficulty`, per condition, and overall; `parse_ok_rate` per
group. Items = 10 passages × 2 conditions = 20 per run.

## 7. Adapter interface
`models/base.py`: `Adapter.predict(Item) -> AdapterResult(raw_response, model_id, model_version, request,
response_meta)`. Adapters return raw text only; the runner normalizes and grades identically for all.
Provided: `openai` (Chat Completions + `input_audio` WAV, `modalities=["text"]`, `store=false`,
temperature 0, default `gpt-audio-1.5`; needs `OPENAI_API_KEY`), `openrouter` (any audio-input model via
OpenRouter; `--max-cost` cap; needs `OPENROUTER_API_KEY`), `constant` (audio-blind floor), `hihat_spam`
(audio-blind floor: a hi-hat every 100 ms, guards the hit metric against density gaming), `onset`
(librosa band-wise onset + beat-tracker baseline, always 4/4), `file` (pre-made predictions, used for the
human baseline), `oracle` (returns GT; pipeline sanity check only, never reported as a model).

## 8. Reproducibility rules
Every run directory `results/<timestamp>_<adapter>_<label>/` stores:
- `run.json`: adapter config (model id, temperature…), prompt id + sha256, grader version, git commit,
  manifest sha256, UTC start/finish, all resolved model versions.
- per item `items/<passage>__<condition>/`: `prompt.txt`, `raw_response.txt` (verbatim), `meta.json`
  (requested model id, provider-reported model snapshot, response id, system fingerprint, usage, latency,
  request params without the audio payload, audio sha256, UTC date, error if any), `normalize_report.json`,
  `prediction.json`, `scores.json`.
- `summary.json` / `summary.md`.
`grade <run_dir>` re-scores saved raw responses without calling the model. Any change to prompt, normalizer,
grader constants, passages or render settings bumps the corresponding version string. The prompt and the set of
conditions together form a benchmark version (`benchmark/versions.py`, recorded as `bench_version`); a new
prompt or condition is a new entry, and runs of different versions are never aggregated together. For stochastic models,
run ≥ 3 repeats and report mean ± std (`python -m benchmark.repeats` -> `results/REPEATS.md`).

## 9. Human baseline protocol
1. Participants: ≥ 3 musicians (at least one drummer); record years of experience and whether they play prog.
2. Blind: participants get only the WAVs (renamed to random ids, conditions shuffled), never MIDI/GT/titles.
3. Allowed: unlimited replays, headphones, tap-tempo/metronome app, pen and paper. Not allowed: DAW
   waveform/spectral view, slowing audio, onset-detection tools (a separate "tool-assisted" tier may allow them,
   reported separately).
4. Answer sheet per clip: tempo (quarter-note BPM), time signature(s) with the bar where each change happens,
   grouping, and the drum part written on a bar/beat grid (free-hand ±50 ms timing is impractical for humans).
   The grid transcription is converted to seconds using the participant's *own* tempo/meter answers and the
   first-downbeat time, then saved as `<passage>__<condition>.json` in the model-output schema.
5. Time cap 10 min per clip; record time spent. Scored with `run --model file --pred-dir human/<name>`, exactly
   like a model. Report per person and the median person.

### 9.1 Isolated agent-harness track (Track 2)
Coding agents (Codex, Antigravity, Claude Code) may be evaluated as a separate MIR/DSP engineering track in
strict blind isolation (shuffled neutral WAV filenames, scrubbed schema, no repo/network access), scored with
`--model file` and reported separately from one-shot native audio models. See
[docs/HARNESS_PROTOCOL.md](docs/HARNESS_PROTOCOL.md) and `scripts/export_harness_bundle.py`.

## 10. Known limitations / deferred
Single synthetic GM kit (timbre is easy and clean vs. real recordings); no tempo changes, swing, ghost notes or
humanised timing; grouping is a compositional choice the drums express through accents and kick/snare
placement — musicians may legitimately hear other groupings; the onset baseline has no meter inference;
the direct `openai` adapter has not been run (OpenAI models were run through `openrouter`); rendering needs the
Linux toolchain from `scripts/install_deps.sh`. Next: humanised timing, a second kit, boss-fight items (unscored).

## 11. Changelog
- v0.1 (2026-11-04): initial spec, 10 passages, two conditions, graders, OpenAI + baseline adapters.
- grader v0.2: meter_change_f1 only on change passages; meter_false_change diagnostic. OpenRouter adapter, cost caps,
  repeat aggregation, static viewer.
- grader v0.3 (2026-11-10): headline hits metric is macro F1 (micro kept as diagnostic); `hihat_spam` floor baseline;
  `render` refuses to silently re-pin WAV hashes (`--repin`).
- 2026-11-21: public release under the MIT license; dataset, ground truth and results are public (§4.6).
- 2027-01-01: tables and website calculate scores from the raw answers; the normalizer no longer accepts `NaN` and
  `Infinity` (no recorded score changes); `--max-cost` is refused for adapters that report no cost; static viewer removed.
