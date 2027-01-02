# AGENTS.md

ProgDrumBench v0: a benchmark of how well audio models hear progressive-metal drumming. Ten MIDI-generated
passages, rendered to WAV in two conditions (20 items), scored by deterministic graders. Humans start at
[README.md](README.md); the full definition is [SPEC.md](SPEC.md).

## Commands

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt   # Python 3.12+
.venv/bin/python -m pytest                                # 147 tests, about 25 s, no network, no API keys
.venv/bin/python -m benchmark.cli doctor                  # what is installed, which keys are set
.venv/bin/python -m benchmark.cli run --model onset       # run a baseline -> results/<timestamp>_onset/
.venv/bin/python -m benchmark.cli run --model oracle --out /tmp/oracle   # sanity check: must score 1.0
.venv/bin/python -m benchmark.cli grade results/<run_dir> # re-score saved answers, no API calls
.venv/bin/python -m benchmark.repeats                     # rebuild results/REPEATS.md (mean ± sd)
python3 scripts/find_new_models.py                        # new models worth a run (needs network, no key)
```

The WAVs are committed, so none of this needs FluidSynth. Real models need `OPENAI_API_KEY` or
`OPENROUTER_API_KEY` in the environment and cost money: always pass `--limit 2` first and `--max-cost`
(`--model openai` refuses `--max-cost`, because OpenAI does not report costs: use `--limit`).

## Where things are

- `benchmark/`: `cli.py` (one `cmd_<name>` per command), `runner.py` (run + score), `normalize.py` (raw text ->
  JSON), `prompt.py`, `versions.py`, `recorded.py` (check a recorded run, score it from its raw answers), `charts.py`, `passages.py` -> `generate.py` -> `render.py` -> `verify.py` (dataset build)
- `graders/`: `score.py` is the entry point; tolerances are in `config.py`
- `models/`: `base.py` (adapter interface), `registry.py` (name -> adapter), one file per adapter
- `dataset/`: `manifest.json` + `passages/<id>/{gt.json, *.mid, *.wav}`
- `results/<run>/`: `run.json`, `summary.json`, `items/<passage>__<condition>/`
- `site/`: the results website. `build_site.py` writes `_site/` (git-ignored); `app.js` draws the page. Rebuild and
  open it in a browser after changing either
- `.agents/skills/find-new-models/SKILL.md`: how to check for new models and report them. Read and follow it when
  asked which models are new or what to benchmark next, even if your skill list does not show it
- `schema/`: JSON Schemas for model output and ground truth

## Add a model adapter

1. Subclass `Adapter` from `models/base.py` and implement `predict(item) -> AdapterResult`. Return the model's
   raw text; the runner parses and scores it. `models/local.py` is the shortest real example.
2. Add the name to `ADAPTERS` and one `if name == ...` branch in `models/registry.py`.
3. Test with `run --model <name> --limit 2`.

No code needed if you already have answers: write one `<passage_id>__<condition>.json` per item (format:
`schema/model_output.schema.json`) and run `run --model file --pred-dir <dir>`. For isolated coding-agent
harness runs (Track 2: blind WAVs + DSP sandbox), see [docs/HARNESS_PROTOCOL.md](docs/HARNESS_PROTOCOL.md)
and `scripts/export_harness_bundle.py`.

## Do not break these

- **The prompt is frozen.** Never edit an entry in `benchmark/versions.py` or the text in `benchmark/prompt.py`
  in place. A new prompt or condition is a new version entry, run with `--bench-version <key>`.
- **The dataset is pinned.** Every file in `dataset/` has its sha256 in `manifest.json`. Do not run `build`,
  `generate` or `render --repin` unless the task is to release a new dataset version.
- **Recorded runs are history.** Never edit or delete files under `results/<run>/`. `grade` may rescore them.
  Published scores are calculated from `raw_response.txt`, never read from the saved score files.
- **Grader changes need a version bump** (`GRADER_VERSION` in `graders/config.py`) and a line in the SPEC §11 changelog.
- **Never print, log or commit API keys.** Keys are read from the environment only; `.env` is git-ignored.
