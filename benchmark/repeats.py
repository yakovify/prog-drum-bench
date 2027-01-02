"""Combine repeated runs of the same configuration into one table.

A model does not give the same answer every time, so each configuration is run several times.
This script groups the result directories by configuration (model + thinking settings) and
reports, per condition and metric, the mean ± standard deviation across those runs.

    python -m benchmark.repeats      -> writes results/REPEATS.md and results/repeats.json

Scores are calculated from each run's raw answers, so edited score files have no effect.

One run contributes one number per metric (its average over all passages), so the "n" behind
every mean is the number of runs of that configuration.
"""
from __future__ import annotations

import json
import statistics
from collections import defaultdict
from pathlib import Path

from graders.config import GRADER_VERSION
from graders.score import aggregate

from .paths import RESULTS_DIR
from .recorded import BadRun, check_run, item_names, read_json, score_run
from .versions import DEFAULT_VERSION, VERSIONS

METRICS = ("parse_ok_rate", "tempo_acc1", "tempo_acc2", "meter_time_acc", "meter_change_f1", "meter_false_change",
           "grouping_exact", "downbeat_f1", "hits_macro_f1", "v0_score")
N_PASSAGES = 10  # a full run = every passage x every condition of its version
BASELINE_ADAPTERS = {"constant", "hihat_spam", "onset", "oracle"}


def run_track(run: dict) -> str:
    """Classify a run into 'baseline', 'agent_harness', 'human', or 'native_audio'."""
    adapter = run.get("adapter") or {}
    name = adapter.get("adapter")
    if name in BASELINE_ADAPTERS:
        return "baseline"
    track = adapter.get("track")
    if track in ("baseline", "agent_harness", "human", "native_audio"):
        return track
    if name == "file" and str(adapter.get("label") or "").startswith("harness_"):
        return "agent_harness"
    return "native_audio"


def config_label(run: dict) -> str:
    """The name of a run's configuration; runs with the same label are repeats of each other.

    `run` is the content of a run.json file. Example label: "google/gemini-3.8-flash [effort=high]".
    Runs of a non-default benchmark version get it appended ("... @v1"), so versions are never averaged together.
    """
    adapter = run["adapter"]
    name = adapter.get("adapter")
    if name == "file":
        label = adapter.get("label") or run["run_id"]
    elif name not in ("openrouter", "openai", "local"):  # these three: one config per model
        label = name or run["run_id"]
    else:
        label = adapter["model"]
        if adapter.get("reasoning_max_tokens"):
            label += f" [think={adapter['reasoning_max_tokens']}]"
        elif adapter.get("reasoning_effort"):
            label += f" [effort={adapter['reasoning_effort']}]"
    version = run.get("bench_version", DEFAULT_VERSION)
    return label if version == DEFAULT_VERSION else f"{label} @{version}"


def collect(results_dir: Path = RESULTS_DIR) -> dict[str, list[Path]]:
    """Group the run directories in `results_dir` by configuration label.

    Unfinished runs are left out. A run with broken files or symbolic links raises BadRun.
    """
    # defaultdict(list): asking for a label that is not there yet creates an empty list for it.
    groups: dict[str, list[Path]] = defaultdict(list)
    problems = []
    for run_dir in sorted(results_dir.iterdir()):
        if not run_dir.is_symlink() and not (run_dir / "summary.json").exists():
            continue
        run_problems = check_run(run_dir)
        if run_problems:
            problems += [f"{run_dir.name}: {problem}" for problem in run_problems]
            continue
        run = read_json(run_dir / "run.json")
        n_completed = run.get("n_items_completed", run.get("n_items"))
        full_run_items = N_PASSAGES * len(VERSIONS[run.get("bench_version", DEFAULT_VERSION)].conditions)
        if run_track(run) != "baseline" and not n_completed == len(item_names(run_dir)) == full_run_items:
            continue  # partial runs (cost-capped, --limit, --passages) are excluded
        if any((run_dir / "items").glob("*/error.txt")):
            continue  # an adapter call crashed (network, out of credits): not a measurement of the model
        groups[config_label(run)].append(run_dir)
    if problems:
        raise BadRun("these run folders cannot be used:\n- " + "\n- ".join(problems))
    return groups


def _stats(values: list[float]) -> dict:
    """Mean, standard deviation (0 for a single run), min, max and count of one metric's values."""
    return {"mean": statistics.mean(values), "sd": statistics.stdev(values) if len(values) > 1 else 0.0,
            "min": min(values), "max": max(values), "n": len(values)}


def summarize(groups: dict[str, list[Path]]) -> dict:
    """Per configuration: its runs, track, total cost, and the statistics of every metric per condition."""
    summary = {}
    for label, run_dirs in groups.items():
        values: dict[str, dict[str, list[float]]] = {}  # condition -> metric -> one value per run
        cost = 0.0
        track = "native_audio"
        harness_meta = None
        for run_dir in run_dirs:
            averages = aggregate(score_run(run_dir))
            run_meta = read_json(run_dir / "run.json")
            track = run_track(run_meta)
            adapter_meta = run_meta.get("adapter") or {}
            if adapter_meta.get("harness"):
                harness_meta = adapter_meta["harness"]
            cost += float(run_meta.get("total_cost_usd") or 0)
            version = run_meta.get("bench_version", DEFAULT_VERSION)  # same for every run of a label
            for condition in VERSIONS[version].conditions:
                for metric in METRICS:
                    value = averages.get(f"{condition}/all", {}).get(metric)
                    if value is not None:
                        # setdefault(key, x): return the entry for `key`, creating it as x if missing.
                        values.setdefault(condition, {}).setdefault(metric, []).append(value)
        stats = {}
        for condition, per_metric in values.items():
            stats[condition] = {metric: _stats(metric_values) for metric, metric_values in per_metric.items()}
        entry = {"bench_version": version, "track": track, "runs": [run_dir.name for run_dir in run_dirs],
                 "n_runs": len(run_dirs), "cost_usd": round(cost, 4), "stats": stats}
        if harness_meta:
            entry["harness"] = harness_meta
        summary[label] = entry
    return summary


def _render_table(summary: dict, labels: list[str]) -> list[str]:
    def full_mix_score(label: str) -> float:
        return summary[label]["stats"].get("full_mix", {}).get("v0_score", {}).get("mean", 0)

    lines = ["| config | runs | condition | " + " | ".join(METRICS) + " |", "|" + "---|" * (len(METRICS) + 3)]
    for label in sorted(labels, key=lambda label: -full_mix_score(label)):
        group = summary[label]
        for condition in VERSIONS[group["bench_version"]].conditions:
            cells = []
            for metric in METRICS:
                stat = group["stats"].get(condition, {}).get(metric)
                if stat is None:
                    cells.append("—")
                elif group["n_runs"] == 1:
                    cells.append(f"{stat['mean']:.2f}")
                else:
                    cells.append(f"{stat['mean']:.2f} ± {stat['sd']:.2f}")
            short_condition = {"isolated_drums": "iso", "full_mix": "full"}.get(condition, condition)
            lines.append(f"| {label} | {group['n_runs']} | {short_condition} | " + " | ".join(cells) + " |")
    return lines


def to_markdown(summary: dict) -> str:
    """The summary as Markdown tables, keeping the agent-harness track separate from one-shot audio models."""
    native_and_base = [label for label, g in summary.items() if g.get("track") != "agent_harness"]
    harnesses = [label for label, g in summary.items() if g.get("track") == "agent_harness"]

    lines = [f"# Repeated runs (mean ± sd across runs; grader `{GRADER_VERSION}`)", "",
             "meter_change_f1 = change passages only (p06, p10); meter_false_change = steady passages, lower is better; "
             "hits_macro_f1 = mean of kick/snare/cymbal F1.", ""]
    lines += _render_table(summary, native_and_base)

    if harnesses:
        lines += ["", "## Agent-harness track (isolated DSP / tool-assisted)", "",
                  "Isolated coding-agent runs scored via `--model file` (separate track from one-shot native audio perception).",
                  ""]
        lines += _render_table(summary, harnesses)

    return "\n".join(lines) + "\n"


def main() -> None:
    try:
        summary = summarize(collect())
    except BadRun as error:
        raise SystemExit(f"ERROR: {error}")
    (RESULTS_DIR / "repeats.json").write_text(json.dumps(summary, indent=1))
    markdown = to_markdown(summary)
    (RESULTS_DIR / "REPEATS.md").write_text(markdown)
    print(markdown)


if __name__ == "__main__":  # true only when this file is run directly, not when it is imported
    main()
