# ProgDrumBench v0

Can audio-capable AI models *hear* progressive-metal drumming? Ten original drum passages (4/4 to 15/16, with
meter changes) are generated from MIDI, so the correct answer is known exactly. Each is rendered to WAV in two
conditions (drums only, full mix), a model listens and answers in JSON, and deterministic graders score tempo,
meter, meter changes, grouping and drum-hit transcription.

## [See the live results →](https://yakovify.github.io/prog-drum-bench/)

Compare every model, play the clips and guess the answers yourself. The site is rebuilt from [results/](results/)
on every merge, and so is this chart (drums only):

[![Score against cost for every model, drums only](https://yakovify.github.io/prog-drum-bench/chart.svg)](https://yakovify.github.io/prog-drum-bench/)

There are two tracks, scored separately:

- **One listen:** a model gets one WAV and one prompt, with no shell, Python or beat-tracking tools. This tests
  whether its audio encoder and weights can hear rhythm: tempo, odd meters, bar groupings (3+2+2 or 2+2+3), meter
  changes and drum hits.
- **Coding agents:** an agent such as Codex or Claude Code gets the clips in a sandbox and can write its own
  signal-processing code.

The correct answers are exact and the graders are deterministic, with no AI judge.

## Inspiration

The idea came from [Counting Dance of Eternity](https://www.youtube.com/watch?v=vswDu3IlUbg), a three-minute
clip in which drummer Mike Portnoy counts through Dream Theater's "The Dance of Eternity" from a handwritten
chart of its meter changes, and still loses his place. This benchmark asks whether a model can follow rhythms like
that by ear. Its passages are original and contain no Dream Theater music.

## Quick start

Needs Python 3.12+. The audio is committed, so nothing else has to be installed and no API key is needed.

```bash
git clone https://github.com/yakovify/prog-drum-bench && cd prog-drum-bench
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m pytest                              # offline, about 10 s
.venv/bin/python -m benchmark.cli run --model onset     # signal baseline -> results/<timestamp>_onset/
```

To run a real model (OpenRouter, OpenAI or a local one), score answers you already have, or see every other
command, read the [usage guide](docs/USAGE.md).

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

## Limitations

- **Small:** 10 passages, 20 items. Treat small score differences as noise.
- **Synthetic:** one General MIDI drum kit, machine-exact timing, no ghost notes, no tempo changes. A good
  score here does not prove a model can transcribe a real recording.
- **Fully public:** the audio and the answers are in this repository, with no hidden test split. Models
  trained after November 2026 may have seen them, so treat v0 as a development set.

More in [SPEC.md §10](SPEC.md).

## Documentation

| read this | for |
|---|---|
| [docs/RUN_NOTES.md](docs/RUN_NOTES.md) | how the recorded runs were made and what we saw in them |
| [docs/USAGE.md](docs/USAGE.md) | running models, scoring your own, viewer and website, benchmark versions, re-rendering the audio |
| [docs/CODE_TOUR.md](docs/CODE_TOUR.md) | repository layout, reading order, vocabulary |
| [SPEC.md](SPEC.md) | the full definition: tasks, schemas, scoring rules |
| [dataset/README.md](dataset/README.md) | dataset card |
| [docs/HARNESS_PROTOCOL.md](docs/HARNESS_PROTOCOL.md) | agent-harness protocol |
| [CONTRIBUTING.md](CONTRIBUTING.md) | adding a model run or changing the code |
| [AGENTS.md](AGENTS.md) | instructions for coding agents |

## License and citation

[MIT](LICENSE). It covers everything in this repository: code, dataset (MIDI, audio, ground truth) and
recorded results. The audio is rendered with the MIT-licensed FluidR3_GM soundfont.

To cite, use [CITATION.cff](CITATION.cff) (GitHub shows a "Cite this repository" button).
