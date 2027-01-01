"""ProgDrumBench CLI.

  python -m benchmark.cli doctor                       # check tools/soundfont/dataset
  python -m benchmark.cli build                        # generate MIDI+GT, render WAVs, verify
  python -m benchmark.cli generate | render | verify
  python -m benchmark.cli run --model onset            # baselines: constant | onset | oracle
  python -m benchmark.cli run --model openai [--model-id gpt-audio-1.5]   # needs OPENAI_API_KEY
  python -m benchmark.cli run --model openrouter --model-id google/gemini-3.8-flash  # needs OPENROUTER_API_KEY
  python -m benchmark.cli run --model file --pred-dir my_predictions/     # pre-made predictions
  python -m benchmark.cli grade results/<run_dir>      # re-grade saved raw responses
"""
# How this file works: every sub-command (doctor, build, run, ...) has one function `cmd_<name>`.
# It receives `args` (the parsed command-line options) and returns an exit code: 0 means
# success, anything else means failure. `main` at the bottom defines the options and calls
# the right function.
#
# Python note: most imports here sit inside the functions instead of at the top of the file.
# That is on purpose: the audio libraries are slow to load, and `doctor` must still work when
# something is not installed yet.
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path


def cmd_doctor(_args) -> int:
    """Check that everything needed is installed, and print what is missing."""
    from .generate import sha256_file
    from .paths import MANIFEST_PATH, PASSAGES_DIR, SOUNDFONT, SOUNDFONT_SHA256, fluidsynth_cmd
    # FluidSynth and the soundfont are only needed to re-render the audio; the WAVs are committed.
    wavs_present = MANIFEST_PATH.exists() and all(
        (PASSAGES_DIR / passage["passage_id"] / f"{condition}.wav").exists()
        for passage in json.loads(MANIFEST_PATH.read_text())["passages"] for condition in passage["conditions"])
    try:
        binary, env = fluidsynth_cmd()
        version = subprocess.run([binary, "--version"], env=env, capture_output=True, text=True).stdout.splitlines()[0]
        print(f"fluidsynth: {binary} ({version})")
    except Exception as error:
        print(f"fluidsynth: not installed, only needed to re-render audio ({error})")
    if SOUNDFONT.exists():
        sha = sha256_file(SOUNDFONT)
        print(f"soundfont: {SOUNDFONT} sha256 {'OK' if sha == SOUNDFONT_SHA256 else 'DIFFERS: ' + sha}")
    else:
        print(f"soundfont: not installed, only needed to re-render audio ({SOUNDFONT})")
    print(f"dataset: {'manifest and WAVs present' if wavs_present else 'WAVs missing (run build)'}")
    # Only says whether a key is set; the key itself is never printed.
    for key, adapter in (("OPENAI_API_KEY", "openai"), ("OPENROUTER_API_KEY", "openrouter")):
        print(f"{key}: {'set' if os.environ.get(key) else f'not set ({adapter} adapter disabled)'}")
    return 0 if wavs_present else 1


def cmd_generate(_args) -> int:
    """Write the MIDI files, ground truth and manifest."""
    from .generate import generate
    manifest = generate()
    print(f"generated {len(manifest['passages'])} passages")
    return 0


def cmd_render(args) -> int:
    """Turn the MIDI files into WAV audio."""
    from .render import render_all
    try:
        render_all(args.passages, repin=args.repin)
    except RuntimeError as error:
        print(f"FAIL: {error}", file=sys.stderr)
        return 1
    return 0


def cmd_verify(_args) -> int:
    """Check the audio against the ground truth; print one line per file."""
    from .verify import verify_all
    ok, rows = verify_all()
    for row in rows:
        status = "FAIL" if row["problems"] else "OK  "
        alignment = ""
        if "align_hit_rate" in row:  # only measured for isolated drums
            alignment = (f" align={row.get('align_hit_rate')} off={row.get('align_median_offset_ms')}ms"
                         f" first={row.get('first_hit_arrival_ms')}ms")
        print(f"{status} {row['item']:<36} dur={row.get('duration_s')}/{row.get('gt_duration_s')} "
              f"peak={row.get('peak_dbfs')} rms={row.get('rms_dbfs')}{alignment} {'; '.join(row['problems'])}")
    print("verify:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


def cmd_build(args) -> int:
    """generate + render + verify, stopping at the first step that fails."""
    for step in (cmd_generate, cmd_render, cmd_verify):
        exit_code = step(args)
        if exit_code:
            return exit_code
    return 0


def cmd_run(args) -> int:
    """Run one adapter (model or baseline) over the dataset and print its scores."""
    from models.openai_audio import MissingAPIKey
    from models.openrouter import MissingOpenRouterKey
    from models.registry import make_adapter
    from .runner import CostCapError, load_items, run
    try:
        adapter = make_adapter(args.model, model_id=args.model_id, pred_dir=args.pred_dir, label=args.label,
                               meta=args.meta,
                               temperature=None if args.no_temperature else args.temperature,
                               max_tokens=args.max_tokens, reasoning_effort=args.reasoning_effort,
                               reasoning_max_tokens=args.reasoning_max_tokens, base_url=args.base_url)
    except (MissingAPIKey, MissingOpenRouterKey, ValueError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 2
    try:
        items = load_items(args.passages, args.conditions, args.bench_version)
    except ValueError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 2
    if args.limit:
        items = items[: args.limit]
    try:
        out_dir = run(adapter, items, Path(args.out) if args.out else None, args.label, args.max_cost,
                      args.bench_version)
    except CostCapError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 2
    run_meta = json.loads((out_dir / "run.json").read_text())
    print(f"\nresults: {out_dir}  cost: ${run_meta.get('total_cost_usd')}  {run_meta.get('stopped') or ''}\n")
    print((out_dir / "summary.md").read_text().split("## Items")[0])  # only the aggregate table
    return 0


def cmd_grade(args) -> int:
    """Score a finished run again with the current graders (no model calls)."""
    from .recorded import BadRun
    from .runner import regrade
    try:
        out_dir = regrade(Path(args.run_dir))
    except BadRun as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1
    print((out_dir / "summary.md").read_text())
    return 0


def main(argv=None) -> int:
    """Read the command line (or `argv`, which the tests pass in) and run the chosen sub-command."""
    from models.registry import ADAPTERS
    from .generate import CONDITIONS
    from .versions import DEFAULT_VERSION, VERSIONS

    parser = argparse.ArgumentParser(prog="progdrumbench", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="cmd", required=True)
    # set_defaults(command=...) stores which function belongs to the sub-command the user typed.
    commands.add_parser("doctor").set_defaults(command=cmd_doctor)
    commands.add_parser("generate").set_defaults(command=cmd_generate)
    commands.add_parser("verify").set_defaults(command=cmd_verify)
    for name, command in (("render", cmd_render), ("build", cmd_build)):
        render = commands.add_parser(name)
        render.add_argument("--passages", nargs="*")
        render.add_argument("--repin", action="store_true",
                            help="accept WAVs whose sha256 differs from the manifest pin")
        render.set_defaults(command=command)

    run = commands.add_parser("run")
    run.add_argument("--model", required=True, help=" | ".join(ADAPTERS))
    run.add_argument("--model-id", help="provider model id (openai), default $OPENAI_AUDIO_MODEL or gpt-audio-1.5")
    run.add_argument("--temperature", type=float, default=0.0)
    run.add_argument("--no-temperature", action="store_true", help="omit temperature (for models that reject it)")
    run.add_argument("--max-tokens", type=int, help="openrouter: max output tokens (default 16000)")
    run.add_argument("--reasoning-max-tokens", type=int,
                     help="openrouter: thinking-token budget (overrides --reasoning-effort)")
    run.add_argument("--reasoning-effort", help="openrouter: reasoning effort for reasoning models (low|medium|high)")
    run.add_argument("--base-url", help="local: OpenAI-compatible server (default http://localhost:11434/v1 = Ollama; "
                                        "llama-server: http://localhost:8080/v1)")
    run.add_argument("--pred-dir", help="file adapter: directory of <passage>__<condition>.json")
    run.add_argument("--meta", help="file adapter: optional path to harness_meta.json (auto-loaded from --pred-dir if present)")
    run.add_argument("--label", help="run label (used in the results dir name)")
    run.add_argument("--passages", nargs="*")
    run.add_argument("--bench-version", default=DEFAULT_VERSION, choices=list(VERSIONS),
                     help="benchmark version: prompt + conditions (benchmark/versions.py)")
    run.add_argument("--conditions", nargs="*", choices=list(CONDITIONS))
    run.add_argument("--limit", type=int)
    run.add_argument("--max-cost", type=float, help="stop the run once reported cost (USD) reaches this; refused for openai, which reports no cost")
    run.add_argument("--out")
    run.set_defaults(command=cmd_run)

    grade = commands.add_parser("grade")
    grade.add_argument("run_dir")
    grade.set_defaults(command=cmd_grade)

    args = parser.parse_args(argv)
    return args.command(args)


if __name__ == "__main__":  # true only when this file is run directly
    sys.exit(main())
