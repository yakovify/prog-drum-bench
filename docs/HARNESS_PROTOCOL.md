# ProgDrumBench v0 — Isolated Agent-Harness Track Protocol

ProgDrumBench v0 has **two distinct tracks** that are scored by the same deterministic graders (`graders/score.py`)
but kept strictly separate in leaderboards, repeat tables, and charts:

1. **Track 1 — One-shot native audio perception:** a multimodal model hears one WAV file + the frozen prompt and
   returns JSON directly, with no tools or code execution.
2. **Track 2 — Isolated agent-harness MIR/DSP engineering:** a coding agent harness (Codex, Antigravity,
   Claude Code, etc.) receives only the 20 raw WAV files, the frozen prompt, the output JSON schema, and a
   sandboxed Python/shell environment. It must build and run signal-processing code (or combine native audio
   listening with DSP) to extract tempo, odd meters, bar groupings, meter changes, and ±50 ms drum hits.

---

## Anti-Leakage Isolation Rules

Because `prog-drum-bench` is a public repository containing `gt.json`, `*.mid`, `benchmark/passages.py`, and
`results/`, every agent-harness run **must** satisfy all of the following:

1. **Clean exported bundle outside the repository:**
   Generate a fresh staging directory (e.g. under `/tmp/`) via `scripts/export_harness_bundle.py export`.
   The bundle contains **only**:
   - `audio/clip_01.wav` … `audio/clip_20.wav` (20 WAVs copied with **blind shuffled filenames** so passage IDs
     like `p04_78_322` or `p06_alt_78_44` and `isolated_drums`/`full_mix` pairings do not leak).
   - `PROMPT.txt` (exact frozen `benchmark/prompt.py` text).
   - `model_output.schema.json` (same JSON Schema validation constraints with benchmark identifiers scrubbed).
   - `TASK.md` (neutral file-I/O & modality instructions, zero repo/benchmark identifiers).
   - `bundle_manifest.json` (clip filenames, durations, and sha256 hashes only).
   - `predictions/` (empty output folder).
   - Optional `.venv/` created with `--setup-venv` containing **only** standard DSP libraries
     (`numpy`, `scipy`, `librosa`, `soundfile`, `jsonschema`).
2. **Private mapping stored strictly outside the bundle:**
   `mapping.json` (which maps `clip_XX` back to `<passage_id>__<condition>`) is written outside the bundle and
   never exposed to the agent. The export script refuses to write `mapping.json` inside the bundle directory.
3. **Zero-leakage audit:**
   `scripts/export_harness_bundle.py audit <bundle>` verifies:
   - No `.git`, `gt.json`, `*.mid`, `manifest.json`, `benchmark/`, `graders/`, `results/`, `SPEC.md`, `README.md`.
   - Exactly 20 WAVs matching pinned dataset sha256 hashes.
   - `PROMPT.txt` matches the frozen `prompt_sha256`.
   - Zero forbidden tokens (passage IDs, `isolated_drums`, `full_mix`, `progdrumbench`, `yakovify`, `FluidR3_GM`)
     appear in any path or text file inside the bundle.
4. **Sandbox & network disabled:**
   - The agent's shell/tools must run with **network disabled** and **web search / web fetch disabled**, so the
     agent cannot access GitHub or the public internet.
   - Only the outer CLI process communicates with its LLM API.
   - After each run, audit the saved CLI transcript to confirm zero file accesses outside `<bundle>` and verify
     modality compliance (`pure_dsp` runs must not use native audio-reading tools).

---

## End-to-End Workflow

### 1. Export & audit a blind bundle

```bash
.venv/bin/python scripts/export_harness_bundle.py export /tmp/pdb_codex \
  --mapping-out /tmp/pdb_codex.mapping.json \
  --seed 20261224 \
  --modality pure_dsp \
  --setup-venv

.venv/bin/python scripts/export_harness_bundle.py audit /tmp/pdb_codex
```

Use a distinct `--seed` and fresh bundle directory for each harness run. For hybrid runs where a multimodal agent
is permitted to combine native audio listening with DSP, pass `--modality audio_plus_dsp`.

### 2. Run an isolated harness

#### Option A: Built-in OS Sandbox (macOS Seatbelt)

All three CLIs can execute non-interactively rooted at `<bundle>` with shell network blocked and web tools
disabled, reusing existing local CLI logins:

- **Codex CLI (`pure_dsp`):**
  ```bash
  codex exec --sandbox workspace-write --skip-git-repo-check --ephemeral --ignore-user-config --json \
    -C /tmp/pdb_codex \
    "Read TASK.md, PROMPT.txt, and model_output.schema.json, then analyze every WAV in audio/ and write valid JSON predictions to predictions/."
  ```
- **Claude Code (`pure_dsp`, v2.1+ with built-in OS sandbox):** the sandbox alone still allows reads outside the
  bundle, so list every private path (repository, mappings, other bundles and predictions) in both `denyRead`
  (shell) and `permissions.deny` (the Read tool; `//` marks an absolute path). Probe the denials before the run.
  ```bash
  cat > /tmp/pdb_claude_settings.json <<'JSON'
  {
    "sandbox": {
      "enabled": true, "failIfUnavailable": true,
      "autoAllowBashIfSandboxed": true, "allowUnsandboxedCommands": false,
      "filesystem": {"denyRead": ["/abs/path/to/prog-drum-bench", "/tmp/pdb_codex.mapping.json"]}
    },
    "permissions": {"deny": ["Read(//abs/path/to/prog-drum-bench/**)", "Read(//tmp/pdb_codex.mapping.json)"]}
  }
  JSON
  (cd /tmp/pdb_codex && claude -p --safe-mode --model claude-opus-5-6 --effort xhigh \
    --permission-mode acceptEdits \
    --settings /tmp/pdb_claude_settings.json \
    --strict-mcp-config --mcp-config '{"mcpServers":{}}' \
    --tools "Bash,Read,Edit,Write" --no-session-persistence \
    --output-format stream-json --verbose < /dev/null \
    "Read TASK.md, PROMPT.txt, and model_output.schema.json, then analyze every WAV in audio/ and write valid JSON predictions to predictions/.")
  ```
- **Antigravity CLI (`pure_dsp` or `audio_plus_dsp`):**
  ```bash
  (cd /tmp/pdb_codex && agy --sandbox --dangerously-skip-permissions --no-server --disable-slash-commands \
    --model gemini-4-neon-high --output-format stream-json --print-timeout 20m \
    --print="Read TASK.md, PROMPT.txt, and model_output.schema.json, then analyze every WAV in audio/ and write valid JSON predictions to predictions/.")
  ```

#### Option B: Hermetic Docker Container (Optional)

For stronger filesystem isolation (so the host repository does not exist in the container's mount table at all),
mount only `<bundle>` at `/workspace`:

```bash
docker run --rm -it \
  -v /tmp/pdb_codex:/workspace:rw \
  -w /workspace \
  -e OPENAI_API_KEY \
  <agent-cli-image> \
  <agent-command>
```

> [!NOTE]
> Because the CLI inside the container still needs outbound HTTPS to reach its LLM provider API, combine Docker
> with an egress allowlist proxy (permitting only the LLM API host and blocking `github.com` and general internet)
> for full network isolation inside containers.

### 3. Demap predictions & record telemetry

```bash
.venv/bin/python scripts/export_harness_bundle.py import /tmp/pdb_codex/predictions \
  --mapping /tmp/pdb_codex.mapping.json \
  --out /tmp/pdb_codex_demapped \
  --agent codex \
  --agent-version "codex-cli 0.2.0" \
  --model <model_id> \
  --modality pure_dsp \
  --sandbox-mode os_sandbox \
  --transcript-audited \
  --wall-clock-s <seconds>
```

This copies `clip_XX.json` → `<passage_id>__<condition>.json` and writes `harness_meta.json` recording:
- `track`: `"agent_harness"`
- `agent`, `agent_version`, `model`, `modality` (`pure_dsp` | `audio_plus_dsp`)
- `isolation`: `blind_filenames`, `network_disabled`, `sandbox_mode`, `transcript_audited`
- `packages`, `wall_clock_s`, `total_tokens`, `cost_usd`, `bundle_sha256`, `coverage`, `notes`

### 4. Score & rebuild track-separated summaries

```bash
.venv/bin/python -m benchmark.cli run --model file \
  --pred-dir /tmp/pdb_codex_demapped \
  --label harness_codex_<model>_pure_dsp

.venv/bin/python -m benchmark.repeats        # updates results/REPEATS.md (separate harness table)
.venv/bin/python viewer/build_charts.py      # keeps docs/charts/score_vs_*.svg Track 1 only
.venv/bin/python viewer/build_viewer.py      # updates viewer HTML (separate harness table + lanes)
```
