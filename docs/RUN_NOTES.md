# Run notes

What the scores alone do not show: how the recorded runs were made and what we saw in them. The scores are on the
[results website](https://yakovify.github.io/prog-drum-bench/), which also shows these notes. The raw files are in
[results/](../results/).

## Models with one listen

- **More reasoning did not help on the full mix:** raising the effort on Gemini Helium from `minimal` through `low`
  and `medium` to `high` did not improve its score, and Gemini 4 Carbon did best at `minimal`. Extra
  chain-of-thought cannot recover temporal detail dropped by coarse audio tokenization.
- **Empty answers:** at `high`, Gemini Helium spent all 32,000 tokens reasoning on three meter-change items and
  returned nothing. At `medium`, `high` or default reasoning, Gemini 4 Carbon spends all output tokens reasoning (or
  exceeds the 300 s request timeout) and ignores `--reasoning-max-tokens`.
- **Grids, not transcriptions:** the drum hits that models list are mostly evenly spaced.
- **Muse Ember 1.1 answers as if it heard nothing:** over its eight runs, 140 of 160 answers start with 120 BPM and 4/4,
  and its reasoning summaries mention missing audio. Every 7/8 answer has the 3+2+2 grouping of the example in the
  prompt, and its best score (`max`, full mix) got a lift from one that landed on the 3+2+2 passage. Some audio does
  arrive: in a small side test at `low` it repeated a spoken sentence in 6 of 6 tries as MP3 but 1 of 6 as WAV, the
  format used here, and counted seven beeps in 3 of 3 tries as MP3 but 0 of 3 as WAV (three beeps worked in both). Four drum clips sent as MP3
  still got 120 BPM and 4/4. Read its scores as a fixed guess, not as hearing.
- **Refusals:** GPT-Audio Mini gave no usable answer on 40 of 60 items, mostly "I'm sorry, but I can't listen to or
  analyze audio". The other 20 all start with 120 BPM and 4/4.
- **Settings:** a level next to a model's name was passed as `--reasoning-effort`. Gemini Helium, Gemini 3.6
  Flash, Gemini 3.7 Flash and Muse Ember 1.1 at `medium` and above also used `--max-tokens 32000`, so that reasoning
  does not truncate the JSON. Gemini 2.5 Pro ignores the
  effort level and used `--reasoning-max-tokens 1024`. The others used defaults. All ran through OpenRouter at
  temperature 0, except Gemma 4 E4B (Ollama).

## Coding agents

- **Setup:** each agent gets only an exported bundle outside the repository: 20 clips with shuffled neutral names
  (`audio/clip_01.wav` to `clip_20.wav`), the frozen prompt, a scrubbed output schema, an empty `predictions/` folder
  and a Python environment with signal-processing packages. It works in an OS sandbox with network and web search
  off, for at most 20 minutes. The [protocol](HARNESS_PROTOCOL.md) and the
  [export script](../scripts/export_harness_bundle.py) have the details.
- **Code alone nearly solves v0:** the agents that finished in time got close to every tempo, meter, grouping, meter
  change and hit right, on the full mix too. Codex and Antigravity wrote independent per-clip pipelines: multi-band
  filtering or HPSS, then grid phase-coherence, or autocorrelation with a Viterbi bar-template decoder. v0 has one
  synthetic drum kit, machine-exact timing and clean high-frequency transients, so strong agents can work back to a
  near-exact transcription even under distorted synth guitars.
- **All clips are visible at once:** the 20 blind clips sit in one workspace, so an agent could study statistics
  across them while designing its detector. Inference still ran per clip, with no answers copied between clips.
- **Time strategy matters:** Antigravity (`gemini-4-neon-high`, code and listening) listened to the files through
  `read_file` and started a subagent per clip. It got 8 of the 9 clips it finished fully right (one drums-only
  clip got half marks), then ran out of time; unfinished clips score 0. A code-only attempt with the same model spent
  its 20 minutes tuning scripts and wrote no predictions.
- **Claude Code was not fully automatic in either run:** in the first, it fitted a 16th-note grid and learned drum
  templates per clip in code, but read the bar meters off the printed hit patterns and typed them in by hand. It
  also noticed that the clips come in pairs; its transcript shows no transcription copied between clips.
- **Conditions differed slightly:** Claude Code's sandbox was probed before its first run, and reads of the repository
  and of other agents' predictions were blocked. The Codex and Antigravity sandboxes were not probed; for those runs,
  isolation rests on the transcript audit, which found no reads of the repository or ground truth. Claude Code's
  first launch prompt also lacked a one-sentence modality reminder that the others got; `TASK.md` states the same rule.
- **What v1 needs:** humanised timing, several drum kits, ghost notes, tempo changes or real recordings, as noted in
  [SPEC §10](../SPEC.md).

## Comparing old runs

- **Grader versions:** scores from different grader versions are not comparable; `grade <run_dir>` rescores saved
  responses. In v0.3 the headline hits metric became macro F1 over kick, snare and cymbal. Under micro F1, hi-hat
  8ths and 16ths dominated the pool, so `hihat_spam` scored above every model. Since v0.2, meter-change F1 is scored
  only on the two passages with changes.
- **Commits:** the `git_commit` field in runs recorded before the public release points to commits in the private
  development history, which is not part of this repository.
