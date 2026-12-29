# Contributing

This is a small side project, maintained on a best-effort basis. Issues and pull requests are welcome.
Planned work is tracked in [GitHub Issues](https://github.com/yakovify/prog-drum-bench/issues).
Everyone taking part is expected to follow the [code of conduct](CODE_OF_CONDUCT.md).

## Setup

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt   # Python 3.12+
.venv/bin/python -m pytest
```

Tests must pass before a pull request is merged. CI runs the same command.

## Submit a model run

1. Run the full benchmark (all 20 items, default version):
   `.venv/bin/python -m benchmark.cli run --model openrouter --model-id <provider/model> --max-cost 1.0`
   Try `--limit 2 --out /tmp/smoke` first: it costs little and shows whether the answers parse.
2. Check that the run is complete: `run.json` has `n_items_completed` at 20 and `stopped` at null, and no item
   folder contains an `error.txt`. Do not submit partial runs.
3. Three runs of the same config are better than one, because the tables then report mean ± sd.
   `scripts/repeat_runs.sh` runs several in a row.
4. [Rebuild the tables, charts and viewer](#rebuild-the-tables-charts-and-viewer).
5. Open a pull request with the new `results/<run>/` directories, unedited, in one commit and the rebuilt files
   in another. Say in the description which flags you used (reasoning effort, max tokens, temperature).

The run directory holds the prompt, the raw responses, usage and cost. It never holds your API key.

## Rebuild the tables, charts and viewer

Do this after adding a run. It makes no API calls. The viewer step needs `ffmpeg` on your PATH.

```bash
.venv/bin/python -m benchmark.repeats      # results/REPEATS.md and results/repeats.json
.venv/bin/python viewer/build_charts.py    # docs/charts/score_vs_{cost,tokens,latency}.svg
.venv/bin/python viewer/build_viewer.py    # viewer/progdrumbench_viewer.html
.venv/bin/python -m pytest
```

Then update the results table in [README.md](README.md) by hand from the `full` rows of
[results/REPEATS.md](results/REPEATS.md), and check that the text around it still holds. Agent-harness runs have
their own README table and stay out of the charts.

The viewer file can change even when no run was added, because `ffmpeg` versions encode the audio slightly
differently. Commit it only together with new runs or a viewer change.

## Change the code

- Rules that keep old results comparable are in [AGENTS.md](AGENTS.md) ("Do not break these").
- A new adapter: see "Add a model adapter" in [AGENTS.md](AGENTS.md).
- A grader change: bump `GRADER_VERSION`, add a line to the SPEC changelog, and say in the pull request how
  existing scores move.

By contributing you agree that your contribution is released under the [MIT license](LICENSE).
