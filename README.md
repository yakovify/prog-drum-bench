# ProgDrumBench v0

Can audio-capable AI models *hear* progressive-metal drumming? Ten original drum passages (4/4 to 15/16, with
meter changes) are generated from MIDI, so the correct answer is known exactly. Each is rendered to WAV in two
conditions (drums only, full mix), a model listens and answers in JSON, and deterministic graders score tempo,
meter, meter changes, grouping and drum-hit transcription.

**[Explore the results and listen to the clips](https://yakovify.github.io/prog-drum-bench/)**

Full definition: [SPEC.md](SPEC.md) · dataset card: [dataset/README.md](dataset/README.md) · agent-harness
protocol: [docs/HARNESS_PROTOCOL.md](docs/HARNESS_PROTOCOL.md) · for coding agents: [AGENTS.md](AGENTS.md)

## Why this benchmark matters

- **Native perceptual hearing, not test-time reasoning or DSP coding:** In the main one-shot track, each
  model gets one WAV and one prompt — no shell, no Python, no `librosa` or beat-tracking tools. The question
  is strictly whether the model's *audio encoder and weights* can actually hear rhythm, tempo (±2%), odd meters
  (5/8–15/16), bar groupings (`3+2+2` vs `2+2+3`), meter changes, and ±50 ms drum hits. Coding agents that
  can use those tools are scored in a separate
  [agent-harness track](#agent-harness-track-isolated-dsp--tool-assisted).
- **Exposes a perceptual ceiling that thinking tokens do not fix:** Unlike coding and math benchmarks where
  ramping reasoning effort lifts scores sharply, sweeping `gemini-helium` from `minimal` → `low` → `medium`
  → `high` did not improve accuracy (`.22 → .16 → .17 → .16`), and `gemini-4-carbon` scored highest at
  `minimal` (`.30`). Extra chain-of-thought cannot recover temporal detail dropped by coarse audio
  tokenization.
- **Unsaturated and deterministic:** In the one-shot track, no frontier AI model yet beats a simple
  classical `onset` detector (`.39`), and most sit at or below the audio-blind `constant` floor (`.19`).
  Exact MIDI ground truth and deterministic graders leave wide headroom (`.30` → `1.00`) to register real
  advances in audio-native architectures.

## Results (grader v0.3, full mix)

![ProgDrumBench v0 score vs average cost per full run](docs/charts/score_vs_cost.svg)

<details>
<summary>More charts: Score vs Output Tokens &amp; Score vs Latency</summary>

![ProgDrumBench v0 score vs average output tokens per item](docs/charts/score_vs_tokens.svg)

![ProgDrumBench v0 score vs average latency per item](docs/charts/score_vs_latency.svg)

</details>

| config | runs | tempo_acc1 | meter_time_acc | grouping_exact | meter_change_f1 | hits_macro_f1 | v0_score |
|---|---|---|---|---|---|---|---|
| onset (signal baseline) | 1 | .70 | .16 | 0 | 0 | .67 | .39 |
| gemini-4-carbon [effort=minimal] | 1 | .20 | .41 | .33 | 0 | .27 | .30 |
| gemini-4-carbon [effort=low] | 3 | .23 | .32 | .23 | .03 | .34 | .29 |
| gemini-4-argon | 3 | .13 | .30 | .20 | .11 | .27 | .23 |
| gemini-helium [effort=minimal] | 1 | .30 | .18 | 0 | 0 | .33 | .22 |
| constant (audio-blind) | 1 | .20 | .18 | 0 | 0 | .33 | .19 |
| gemini-4-hydrogen [effort=low] | 3 | .17 | .21 | .04 | 0 | .31 | .19 |
| gemini-4-neon [effort=low] | 3 | .13 | .21 | .05 | 0 | .34 | .19 |
| gemini-2.5-pro [think=1024] | 3 | .03 | .31 | .21 | 0 | .24 | .18 |
| gemini-helium [effort=medium] | 1 | .10 | .15 | 0 | 0 | .36 | .17 |
| gemini-helium [effort=high] | 1 | .10 | .15 | 0 | 0 | .32 | .16 |
| gemini-helium [effort=low] | 3 | .10 | .18 | 0 | 0 | .30 | .16 |
| hihat_spam (audio-blind) | 1 | .20 | .18 | 0 | 0 | .19 | .15 |
| gpt-6.3-astra | 3 | .10 | .18 | .07 | .11 | .23 | .15 |
| gemini-3.8-flash | 1 | .10 | .18 | 0 | 0 | .22 | .13 |
| gpt-audio | 3 | .20 | .18 | 0 | 0 | .08 | .12 |
| gemini-3.1-pro-preview [effort=low] | 2 | .05 | .13 | 0 | 0 | .18 | .10 |
| gemini-3.8-flash [effort=low] | 3 | 0 | .18 | 0 | 0 | .21 | .10 |
| gemma4:e4b (local, Ollama) | 1 | 0 | .18 | .14 | 0 | .10 | .09 |

How to read it: every score is between 0 and 1, higher is better, averaged over the full-mix items and over
the runs. The table is sorted by `v0_score`.

- `runs`: how many times the config ran the whole benchmark.
- `tempo_acc1`: share of passages where the tempo is within 2 % of the truth.
- `meter_time_acc`: share of the passage's duration with the right time signature.
- `grouping_exact`: share of bars with the exact subdivision (7/8 as 3+2+2 or as 2+2+3), on passages that
  define one.
- `meter_change_f1`: how well it finds where the time signature changes (within 0.1 s), on the two passages
  that have changes. Missed changes and invented ones both cost.
- `hits_macro_f1`: how well it transcribes the drum hits (right drum within 0.05 s), averaged over kick,
  snare and cymbal.
- `v0_score`: the headline number, the mean of the columns that apply to each passage.

Three rows are reference points, not AI models. `constant` and `hihat_spam` never listen to the audio and
give the same answer every time, so their scores are the floor. `onset` is a classic signal-processing script.

No model beats a simple onset detector. Only gemini-4-carbon, gemini-4-argon, and single-run
gemini-helium [effort=minimal] clear the audio-blind `constant` floor (.19) on full mix (on isolated drums
gemini-4-carbon [effort=minimal] reaches .26, while carbon [effort=low] and argon sit at .20). Increasing
reasoning effort on gemini-helium (`minimal` → `low` → `medium` → `high`) did not improve accuracy — at
`high` it spent all 32,000 tokens reasoning on three meter-change items and returned empty answers. Model
event lists are mostly evenly spaced grids, not transcriptions.

Every run is in [results/](results/); mean ± sd across repeats for both conditions is in
[results/REPEATS.md](results/REPEATS.md). Run settings are listed under [Result details](#result-details).

## Agent-harness track (isolated DSP / tool-assisted)

A separate second track evaluates **coding-agent harnesses** (Codex, Antigravity, Claude Code) on blind
MIR/DSP engineering rather than one-shot perceptual listening. Each agent receives only an exported,
zero-leakage bundle outside the repository (`audio/clip_01.wav`–`clip_20.wav` with shuffled neutral filenames,
the frozen prompt, a scrubbed output JSON schema, an empty `predictions/` folder, and a DSP-only `.venv`)
inside an OS sandbox with network and web search disabled, capped at 20 minutes wall-clock, then demapped
and scored via `--model file`. Full protocol and audit script:
[docs/HARNESS_PROTOCOL.md](docs/HARNESS_PROTOCOL.md) and
[scripts/export_harness_bundle.py](scripts/export_harness_bundle.py).

| harness (model) | modality | runs | wall clock | completed | full mix `v0_score` | isolated `v0_score` | full `hits_macro_f1` |
|---|---|---|---|---|---|---|---|
| Claude Code (`claude-opus-5-6`) | `pure_dsp` | 2 | 5m 41s – 8m 23s | 20/20 | **1.00** (1.000) | **1.00** (1.000) | 1.00 (1.000) |
| Antigravity (`gemini-4-neon-medium`) | `pure_dsp` | 1 | 14m 0s | 20/20 | **1.00** (.999) | **1.00** (1.000) | 1.00 (.996) |
| Codex (`gpt-6-astra`) | `pure_dsp` | 1 | 6m 21s | 20/20 | **1.00** (.997) | **1.00** (.997) | .99 (.988) |
| Antigravity (`gemini-4-neon-high`) | `audio_plus_dsp` | 1 | 20m 0s (cap) | 9/20 | .30 | .55 | .30 |

*Not comparable to the one-shot native audio table above (`0.09–0.30`); harness runs are kept separate in
[results/REPEATS.md](results/REPEATS.md), the Pareto SVG charts, and the viewer leaderboard.*

**Key observations from the initial isolated runs:**
- **Pure DSP saturates synthetic v0:** Codex (`gpt-6-astra`, 6m 21s), Claude Code (`claude-opus-5-6`, 2 runs:
  5m 41s and 8m 23s) and Antigravity (`gemini-4-neon-medium`, 14m 0s) all average **0.997–1.000** in both
  conditions, including
  `full_mix` prog/nightmare passages, `3+2+2` vs `2+2+3`, and meter changes (`p06`, `p10`). Codex and Antigravity
  wrote independent per-clip DSP pipelines (multi-band filtering / HPSS + grid phase-coherence or
  autocorrelation + Viterbi dynamic-programming bar-template decoders). Because v0 uses one synthetic GM drum
  kit with machine-exact quantization and clean high-frequency drum transients, strong coding agents can reverse-engineer near-exact transcription
  pipelines even when distorted synth guitars are present. *(Note: all 20 blind clips sit in one workspace,
  so agents could inspect feature statistics across the blind corpus while designing their general detector,
  even though inference ran independently per clip with zero cross-clip copying.)*
- **Wall-clock strategy and reasoning effort matter:** Under the same 20-minute cap, Antigravity
  (`gemini-4-neon-high`, `audio_plus_dsp`) natively listened to `.wav` files via `read_file` and spawned
  clip-by-clip subagents — scoring `1.000` on 8 of the 9 clips it finished (`p02_68` isolated scored `0.500`),
  but timing out at 9/20 (unfinished clips score `0`). Similarly, a `gemini-4-neon-high` `pure_dsp` attempt
  spent its full 20 minutes over-iterating on script tuning before writing `predictions/` (`0/20`), mirroring
  the Track 1 finding that higher reasoning effort can hurt under fixed budgets.
- **Claude Code's pipeline was not fully automatic (either run):** in the first, it fitted a 16th-note grid and learned drum templates per
  clip in code, but read the bar meters off the printed hit patterns and typed them in by hand. It also noticed
  that the clips come in pairs; its transcript shows no transcription copied between clips.
- **Run conditions differed slightly:** Claude Code's sandbox was probed before its first run (reads of the repository
  and other agents' predictions were blocked). The Codex and Antigravity sandboxes were not probed; for those
  runs, isolation rests on the transcript audit, which found no reads of the repository or ground truth. Claude
  Code's first launch prompt also lacked a one-sentence modality reminder the others got; `TASK.md` states the same rule.
- **Implication for v1:** While v0 remains very hard for one-shot native audio models, saturating Track 2
  confirms that harder MIR benchmarks need humanised timing, multiple drum kits, ghost notes, tempo changes,
  or real recordings (as noted in [SPEC.md §10](SPEC.md)).

## Quick start

Needs Python 3.12+. The audio is committed, so nothing else has to be installed and no API key is needed.

```bash
git clone https://github.com/yakovify/prog-drum-bench && cd prog-drum-bench
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m pytest                              # 60 tests, about 10 s
.venv/bin/python -m benchmark.cli run --model onset     # signal baseline -> results/<timestamp>_onset/
```

The run prints a score table and writes `summary.md`, `summary.json` and one folder per item (prompt, raw
answer, parsed answer, scores) into its results folder.

Other built-in baselines: `constant` (always answers 120 BPM, 4/4 rock beat), `hihat_spam` (a hi-hat every
100 ms) and `oracle` (returns the correct answer, must score 1.0).

## Run a real model

These calls cost money. Start with `--limit 2` (two items) and set a `--max-cost` cap in USD.

**OpenRouter** (any model that accepts audio input):

```bash
export OPENROUTER_API_KEY=...           # or copy .env.example to .env and load it
.venv/bin/python -m benchmark.cli run --model openrouter --model-id google/gemini-3.8-flash --limit 2 --max-cost 0.5
.venv/bin/python -m benchmark.cli run --model openrouter --model-id google/gemini-4-argon --max-cost 1.0
# optional: --max-tokens N (default 16000), --reasoning-effort low|medium|high, --reasoning-max-tokens N
```

**OpenAI** directly:

```bash
export OPENAI_API_KEY=...
.venv/bin/python -m benchmark.cli run --model openai --model-id gpt-audio-1.5 --limit 2
# if the model rejects temperature: add --no-temperature
```

**Local model** (Ollama or llama-server, free, no key):

```bash
ollama pull gemma4:e4b
OLLAMA_CONTEXT_LENGTH=8192 ollama serve    # a 20 s WAV + prompt need more than the default context
.venv/bin/python -m benchmark.cli run --model local --model-id gemma4:e4b --limit 2
# llama.cpp instead: llama-server -hf <audio model> --port 8080, then add --base-url http://localhost:8080/v1
```

Keys are read from the environment when a request is sent and are never written to results. Without a key
the command exits with code 2 and a clear message. Each item stores the prompt, the raw response, the model
string the provider returned, and usage and cost.

## How it is measured

The model gets one WAV and one fixed prompt ([benchmark/prompt.py](benchmark/prompt.py)), and must answer
with JSON:

```json
{"tempo_bpm": 137,
 "bars": [{"start": 0.0, "time_signature": "7/8", "grouping": [3, 2, 2]}],
 "events": [{"time": 0.0, "instrument": "kick"}, {"time": 0.438, "instrument": "snare"}]}
```

| task | what is scored | metric (0 to 1) |
|---|---|---|
| Tempo | `tempo_bpm` (quarter-note BPM) | `tempo_acc1`: 1 if within ±2 % of the truth |
| Time signature | `bars[].time_signature` | `meter_time_acc`: share of the passage's duration with the right meter |
| Meter changes | where the meter changes | `meter_change_f1`: F1 of change points within ±100 ms (only on the two passages that have changes) |
| Grouping | `bars[].grouping`, e.g. 3+2+2 | `grouping_exact`: share of bars with the exact grouping (only where the passage defines one) |
| Drum hits | `events[]` | `hits_macro_f1`: F1 of hits within ±50 ms, averaged over kick, snare and cymbal (hi-hat counts as cymbal, toms are ignored) |

`v0_score` is the plain mean of the metrics that apply to the item. A run's score is the mean over its items,
reported per condition and per difficulty (`normal`, `prog`, `nightmare`). An answer that cannot be parsed
scores 0 on everything.

The benchmark has 20 items, so a few points of difference between models is noise. Run a model three times and
compare mean ± sd (`python -m benchmark.repeats` rebuilds [results/REPEATS.md](results/REPEATS.md)). Exact
rules and tolerances: [SPEC.md §6](SPEC.md) and [graders/config.py](graders/config.py).

## Score your own model

**Without writing code:** produce one JSON file per item, named `<passage_id>__<condition>.json` (for example
`p01_44_basic__full_mix.json`), in the format above
([schema/model_output.schema.json](schema/model_output.schema.json)). The audio files are
`dataset/passages/<passage_id>/<condition>.wav`. Then:

```bash
.venv/bin/python -m benchmark.cli run --model file --pred-dir my_predictions/ --label my-model
```

The same command scores a human listener.

**With an adapter:** subclass `Adapter` in [models/base.py](models/base.py), return the model's raw text, and
register the name in [models/registry.py](models/registry.py). [models/local.py](models/local.py) is the
shortest real example; the steps are in [AGENTS.md](AGENTS.md).

To add your run to this repository, see [CONTRIBUTING.md](CONTRIBUTING.md).

## Other commands

```bash
.venv/bin/python -m benchmark.cli doctor                    # what is installed, which keys are set
.venv/bin/python -m benchmark.cli run --model onset --passages p04_78_322 p05_78_223 --conditions full_mix
.venv/bin/python -m benchmark.cli grade results/<run_dir>   # re-score saved raw responses, no API calls
.venv/bin/python -m benchmark.repeats                       # results/REPEATS.md + repeats.json (mean ± sd)
.venv/bin/python viewer/build_charts.py                     # docs/charts/score_vs_*.svg
.venv/bin/python viewer/build_viewer.py                     # viewer/progdrumbench_viewer.html (needs ffmpeg)
.venv/bin/python site/build_site.py                      # _site/, the results website
```

**Viewer:** [viewer/progdrumbench_viewer.html](viewer/progdrumbench_viewer.html) is one static HTML file; open
it directly, no server. It includes interactive Cost / Tokens / Latency charts (Full mix &amp; Isolated drums),
a ranked leaderboard, plays each passage, has a "guess first" mode that hides the
answers until you type your own, and then compares the truth with each model's answer (tempo, meter and
grouping by section, kick/snare/cymbal hit lanes).

**Website:** [yakovify.github.io/prog-drum-bench](https://yakovify.github.io/prog-drum-bench/) is built from
`results/`, `dataset/` and the SPEC changelog by `site/build_site.py`, and redeployed on every merge to `main`
([.github/workflows/site.yml](.github/workflows/site.yml)). To see it locally, build it and run
`.venv/bin/python -m http.server -d _site`.

**Benchmark versions:** a version ([benchmark/versions.py](benchmark/versions.py)) pins the prompt and the
conditions a run uses; `v0` is the default. To try a new prompt or condition, add a new entry (never edit an
existing one) and run with `--bench-version <key>`. Each run records its version, and `benchmark.repeats`
lists other versions as separate rows, so different versions are never averaged together.

## Repository layout

```
SPEC.md         the specification: tasks, schemas, scoring, human baseline, reproducibility
benchmark/      dataset build, prompt, runner and command line
graders/        the scoring code; tolerances are in config.py
models/         one adapter per model or baseline
dataset/        manifest.json + passages/<id>/{gt.json, *.mid, *.wav}
results/        one folder per recorded run
schema/         JSON Schemas for the model output and the ground truth
viewer/         builds the single-file HTML viewer
site/           builds the results website
tests/          pytest suite
```

Every file starts with a plain-language explanation of what it does. The work happens in this order, and
reading the files in the same order is the easiest way in:

| step | file | what it does |
|---|---|---|
| 1 | `benchmark/passages.py` | the ten passages, written by hand as bars and drum hits |
| 2 | `benchmark/generate.py` | turns them into MIDI files + the correct answers (`gt.json`) + `manifest.json` |
| 3 | `benchmark/render.py` | turns the MIDI files into WAV audio with FluidSynth |
| 4 | `benchmark/verify.py` | checks that the audio matches the correct answers |
| 5 | `benchmark/runner.py` | plays every audio file to a model, saves its answer, scores it |
| 6 | `benchmark/normalize.py` | cleans up a model's raw text answer into the expected JSON |
| 7 | `graders/score.py` | scores one answer; uses `tempo.py`, `meter.py`, `hits.py`, `matching.py` |
| 8 | `benchmark/repeats.py` | combines repeated runs into mean ± sd tables |
| 9 | `viewer/build_viewer.py` | packs everything into one HTML page |

Words used everywhere: a **passage** is one piece of music; a **condition** is how it is rendered
(`isolated_drums` or `full_mix`); an **item** is one audio file (passage + condition); an **adapter** is the
code that asks one model (or baseline) for an answer; **GT** (ground truth) is the correct answer.

## Re-rendering the audio (optional)

You only need this to build a new dataset version. The committed WAVs are pinned by sha256 in
`dataset/manifest.json`, and `render` refuses to replace them with different audio unless you pass `--repin`,
because earlier results were recorded against them.

The render is bit-for-bit reproducible on Debian 13 amd64 with FluidSynth 2.4.4 and the `FluidR3_GM.sf2`
soundfont:

```bash
scripts/install_deps.sh                    # .venv + .tools/ (FluidSynth, soundfont), no root needed
.venv/bin/python -m benchmark.cli build    # generate MIDI + GT, render 20 WAVs, verify (must print PASS)
```

On macOS, run those two commands inside a `linux/amd64` Debian 13 Docker container.

## Result details

Configs: `[effort=...]` rows pass `--reasoning-effort <level>` (gemini-helium `medium`/`high` also pass
`--max-tokens 32000` so reasoning does not truncate JSON output); gemini-2.5-pro uses
`--reasoning-max-tokens 1024` (it ignores `effort`); the others use defaults. All through OpenRouter at
temperature 0, except gemma4:e4b (Ollama). At `medium`, `high`, or default reasoning, gemini-4-carbon spends
all output tokens reasoning (or exceeds the 300 s request timeout) and ignores `--reasoning-max-tokens`.

Grader history (scores from different grader versions are not comparable; `grade <run_dir>` rescores saved
responses):
- v0.3: the headline hits metric is **macro** F1 over kick/snare/cymbal. Under micro F1 the cymbal class (hi-hat
  8ths/16ths) dominated the pool, so `hihat_spam` scored 0.51, above every model; it now scores 0.19.
- v0.2: meter-change F1 is scored only on the two change passages (p06, p10).

The `git_commit` field in runs recorded before the public release points to commits in the private
development history, which is not part of this repository.

## Limitations

- **Small:** 10 passages, 20 items. Treat small score differences as noise.
- **Synthetic:** one General MIDI drum kit, machine-exact timing, no ghost notes, no tempo changes. A good
  score here does not prove a model can transcribe a real recording.
- **Fully public:** the audio and the answers are in this repository, with no hidden test split. Models
  trained after November 2026 may have seen them, so treat v0 as a development set.

More in [SPEC.md §10](SPEC.md).

## License and citation

[MIT](LICENSE). It covers everything in this repository: code, dataset (MIDI, audio, ground truth) and
recorded results. The audio is rendered with the MIT-licensed FluidR3_GM soundfont.

To cite, use [CITATION.cff](CITATION.cff) (GitHub shows a "Cite this repository" button).
