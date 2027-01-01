# Code tour

Where things are and the order to read them in. [Back to the README](../README.md)

## Repository layout

```
SPEC.md         the specification: tasks, schemas, scoring, human baseline, reproducibility
benchmark/      dataset build, prompt, runner and command line
graders/        the scoring code; tolerances are in config.py
models/         one adapter per model or baseline
dataset/        manifest.json + passages/<id>/{gt.json, *.mid, *.wav}
results/        one folder per recorded run
schema/         JSON Schemas for the model output and the ground truth
site/           builds the results website
tests/          pytest suite
docs/           usage guide, run notes, code tour, harness protocol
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
| 8 | `benchmark/recorded.py` | checks a recorded run and scores it again from the raw answers |
| 9 | `benchmark/repeats.py` | combines repeated runs into mean ± sd tables |
| 10 | `site/build_site.py` | builds the results website; the README chart comes from `benchmark/charts.py` |

Words used everywhere: a **passage** is one piece of music; a **condition** is how it is rendered
(`isolated_drums` or `full_mix`); an **item** is one audio file (passage + condition); an **adapter** is the
code that asks one model (or baseline) for an answer; **GT** (ground truth) is the correct answer.
