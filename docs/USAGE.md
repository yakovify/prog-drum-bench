# Usage guide

Running baselines and real models, scoring your own answers, and every other command. Install first with the
[quick start](../README.md#quick-start).

## Baselines and run output

The quick start ends with a run of the `onset` baseline. A run prints a score table and writes `summary.md`,
`summary.json` and one folder per item (prompt, raw answer, parsed answer, scores) into its results folder.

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

## Score your own model

**Without writing code:** produce one JSON file per item, named `<passage_id>__<condition>.json` (for example
`p01_44_basic__full_mix.json`), in the
[answer format](../README.md#how-it-is-measured) from the README ([schema/model_output.schema.json](../schema/model_output.schema.json)). The audio files are
`dataset/passages/<passage_id>/<condition>.wav`. Then:

```bash
.venv/bin/python -m benchmark.cli run --model file --pred-dir my_predictions/ --label my-model
```

The same command scores a human listener.

**With an adapter:** subclass `Adapter` in [models/base.py](../models/base.py), return the model's raw text, and
register the name in [models/registry.py](../models/registry.py). [models/local.py](../models/local.py) is the
shortest real example; the steps are in [AGENTS.md](../AGENTS.md).

To add your run to this repository, see [CONTRIBUTING.md](../CONTRIBUTING.md).

## Find new models to run

```bash
python3 scripts/find_new_models.py            # untested models from the last 30 days; --all for any age
```

It lists audio models on OpenRouter, and open-weight ones trending on Hugging Face, that have no complete run in
`results/`. It needs no packages and no key, and it starts no runs. The Hugging Face part is not complete, even with
`--all`: it covers the 100 models trending now for each task and skips those with fewer than 50 likes.

The [find-new-models skill](../.agents/skills/find-new-models/SKILL.md) adds the judgement: it checks the
candidates, looks for models the script cannot see and recommends what to run first. Ask your coding agent to "run
the find-new-models skill". Agents that read `.agents/skills/`, such as Codex, load it by themselves; Claude Code
does not, but finds it through [AGENTS.md](../AGENTS.md). To get a weekly report, schedule the prompt "Run the
find-new-models skill for the last 8 days" in an environment that can reach `openrouter.ai` and `huggingface.co`.

## Other commands

```bash
.venv/bin/python -m benchmark.cli doctor                    # what is installed, which keys are set
.venv/bin/python -m benchmark.cli run --model onset --passages p04_78_322 p05_78_223 --conditions full_mix
.venv/bin/python -m benchmark.cli grade results/<run_dir>   # re-score saved raw responses, no API calls
.venv/bin/python -m benchmark.repeats                       # results/REPEATS.md + repeats.json (mean ± sd)
.venv/bin/python viewer/build_viewer.py                     # viewer/progdrumbench_viewer.html (needs ffmpeg)
.venv/bin/python site/build_site.py                         # _site/, the results website and the README chart
```

**Viewer:** [viewer/progdrumbench_viewer.html](../viewer/progdrumbench_viewer.html) is one static HTML file; open
it directly, no server. It includes interactive Cost / Tokens / Latency charts (Full mix &amp; Isolated drums),
a ranked leaderboard, plays each passage, has a "guess first" mode that hides the
answers until you type your own, and then compares the truth with each model's answer (tempo, meter and
grouping by section, kick/snare/cymbal hit lanes).

**Website:** [yakovify.github.io/prog-drum-bench](https://yakovify.github.io/prog-drum-bench/) is built from
`results/`, `dataset/`, the SPEC changelog and [RUN_NOTES.md](RUN_NOTES.md) by `site/build_site.py`, and redeployed on every merge to `main`
([.github/workflows/site.yml](../.github/workflows/site.yml)). To see it locally, build it and run
`.venv/bin/python -m http.server -d _site`. The build also writes `chart.svg`, the chart in the README.

**Benchmark versions:** a version ([benchmark/versions.py](../benchmark/versions.py)) pins the prompt and the
conditions a run uses; `v0` is the default. To try a new prompt or condition, add a new entry (never edit an
existing one) and run with `--bench-version <key>`. Each run records its version, and `benchmark.repeats`
lists other versions as separate rows, so different versions are never averaged together.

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
