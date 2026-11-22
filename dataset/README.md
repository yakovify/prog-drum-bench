# ProgDrumBench v0 dataset

Ten short drum passages (16 to 20 s each) with exact ground truth, each rendered in two conditions. 20 audio
items in total. License: [MIT](../LICENSE), same as the code.

## Files

```
manifest.json                 every passage, with the sha256 of each file and the render settings
passages/<id>/gt.json         ground truth: tempo, bars (time signature, grouping), drum events
passages/<id>/isolated_drums.{mid,wav}   drums only
passages/<id>/full_mix.{mid,wav}         drums + bass, guitar and pad
```

Formats: [ground_truth.schema.json](../schema/ground_truth.schema.json). Models answer in
[model_output.schema.json](../schema/model_output.schema.json).

## Passages

| id | difficulty | BPM (♩) | meter(s) | bars | length (s) |
|---|---|---|---|---|---|
| `p01_44_basic` | normal | 120 | 4/4 | 8 | 17.5 |
| `p02_68` | normal | 150 | 6/8 | 12 | 15.9 |
| `p03_58` | prog | 160 | 5/8 | 16 | 16.5 |
| `p04_78_322` | prog | 125 | 7/8 (3+2+2) | 10 | 18.3 |
| `p05_78_223` | prog | 125 | 7/8 (2+2+3) | 10 | 18.3 |
| `p06_alt_78_44` | prog | 120 | 7/8 ↔ 4/4 every bar | 10 | 20.25 |
| `p07_98` | prog | 150 | 9/8 | 10 | 19.5 |
| `p08_118` | nightmare | 160 | 11/8 | 9 | 20.06 |
| `p09_1516` | nightmare | 100 | 15/16 | 8 | 19.5 |
| `p10_prog_changes` | nightmare | 150 | 4/4, 7/8, 5/8, 15/16, 9/8 (6 changes) | 12 | 18.7 |

Details per passage: [SPEC.md §4](../SPEC.md).

## Where it comes from

- **Music:** all original. Every passage is written as Python code in
  [benchmark/passages.py](../benchmark/passages.py) (rule-based, no randomness) by the repository author in
  November 2026. No existing song, transcription, tab or third-party MIDI is used.
- **Ground truth:** generated from the same Python objects as the MIDI, so it cannot drift from the audio.
- **Audio:** rendered with FluidSynth 2.4.4 and the `FluidR3_GM.sf2` soundfont (MIT-licensed, sha256
  `74594e8f4250680adf590507a306655a299935343583256f3b722c48a1bc1cb0`). Reverb and chorus off, gain 0.5,
  mono, 44.1 kHz, 16-bit PCM, peak-normalised to -1 dBFS. No other samples, plugins or loops.

## Tasks and metrics

Tempo, time signature, meter changes, grouping and drum-hit transcription, scored by deterministic graders.
See the "How it is measured" section of the [README](../README.md) and [SPEC.md §6](../SPEC.md).

## Known limits

- **Small:** 10 passages. Differences of a few points between models are noise; compare mean ± sd over repeats.
- **Synthetic:** one General MIDI drum kit, machine-exact timing, no ghost notes, no tempo changes, no
  room sound. A good score here does not prove a model can transcribe a real recording.
- **Fully public:** audio and answers are in this repository, with no hidden test split. A model released
  after November 2026 may have seen them in training, so treat v0 as a development set.
- **Versioning:** these files never change. New or held-out passages will ship as a new dataset version next
  to this one.
