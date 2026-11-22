# Contributing

This is a small side project, maintained on a best-effort basis. Issues and pull requests are welcome.

## Setup

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt   # Python 3.12+
.venv/bin/python -m pytest
```

Tests must pass before a pull request is merged. CI runs the same command.

## Submit a model run

1. Run the full benchmark (all 20 items, default version):
   `.venv/bin/python -m benchmark.cli run --model openrouter --model-id <provider/model> --max-cost 1.0`
2. Open a pull request that adds the new `results/<run>/` directory, unedited. Say in the description which
   flags you used (reasoning effort, max tokens, temperature).
3. Three runs of the same config are better than one: `python -m benchmark.repeats` then reports mean ± sd.

The run directory holds the prompt, the raw responses, usage and cost. It never holds your API key.

## Change the code

- Rules that keep old results comparable are in [AGENTS.md](AGENTS.md) ("Do not break these").
- A new adapter: see "Add a model adapter" in [AGENTS.md](AGENTS.md).
- A grader change: bump `GRADER_VERSION`, add a line to the SPEC changelog, and say in the pull request how
  existing scores move.

By contributing you agree that your contribution is released under the [MIT license](LICENSE).
