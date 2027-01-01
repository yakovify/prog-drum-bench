"""Run a model over the dataset, save everything, and score it.

One "run" = one adapter (a model, or a simple baseline) answering every item. An "item" is one
audio file: a passage in one condition. Each run gets its own directory:

    results/<date-time>_<adapter>/
        run.json       what was run: adapter settings, prompt, grader version, cost ...
        prompt.txt     the prompt that was sent
        summary.json   the scores, for programs
        summary.md     the scores, as tables for people
        items/<passage>__<condition>/
            raw_response.txt       exactly what the model answered
            prediction.json        the answer after clean-up (missing if it was unusable)
            normalize_report.json  what the clean-up did, and why it failed if it did
            scores.json            the grades for this item
            meta.json              model version, request details, cost, time
            error.txt              only when the model call crashed

Because the raw answers are saved, `regrade` can score a finished run again with newer graders
without calling (and paying for) the model again.
"""
from __future__ import annotations

import datetime as dt
import json
import platform
import subprocess
import traceback
from pathlib import Path

from graders.config import GRADER_VERSION
from graders.score import HEADLINE, aggregate, grade
from models.base import Adapter, Item

from .generate import sha256_file
from .normalize import normalize
from .paths import DATASET_DIR, MANIFEST_PATH, RESULTS_DIR, ROOT
from .recorded import BadRun, check_run, score_answer, score_run
from .redact import redact
from .safe_read import read_text
from .versions import DEFAULT_VERSION, VERSIONS

TZ = dt.timezone(dt.timedelta(hours=2))  # used for directory names; metadata timestamps are in UTC


class CostCapError(ValueError):
    """A cost limit was asked for, but the adapter does not say what its calls cost."""


def _now_utc() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def _git_commit() -> str | None:
    """The id of the current git commit, or None when git is not available."""
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True,
                              check=True).stdout.strip()
    except Exception:
        return None


def load_items(passages: list[str] | None = None, conditions: list[str] | None = None,
               version: str = DEFAULT_VERSION) -> list[Item]:
    """The items to run, read from the manifest. With no arguments: every passage, every condition of `version`."""
    bench = VERSIONS[version]
    extra = set(conditions or ()) - set(bench.conditions)
    if extra:
        raise ValueError(f"conditions {sorted(extra)} are not part of version {version!r} {bench.conditions}")
    manifest = json.loads(MANIFEST_PATH.read_text())
    items = []
    for entry in manifest["passages"]:
        if passages and entry["passage_id"] not in passages:
            continue
        for condition in conditions or bench.conditions:
            files = entry["conditions"][condition]
            wav = DATASET_DIR / files["wav"]
            if not wav.exists():
                raise FileNotFoundError(f"{wav} missing — run `python -m benchmark.cli build` first")
            wav_sha256 = files.get("wav_sha256") or sha256_file(wav)
            items.append(Item(entry["passage_id"], condition, entry["difficulty"], wav, wav_sha256,
                              entry["duration_s"], bench.prompt))
    return items


def _gt(passage_id: str) -> dict:
    """The ground truth (correct answers) of one passage."""
    return json.loads((DATASET_DIR / "passages" / passage_id / "gt.json").read_text())


def _write_json(path: Path, data) -> None:
    # default=str: anything json cannot store by itself (a Path, a date) is saved as text.
    path.write_text(json.dumps(data, indent=1, default=str))


def _normalize_response(raw: str, error: str | None = None) -> tuple[dict | None, dict]:
    """Clean up a raw answer. An empty answer is reported as failed without trying to read it."""
    if not raw:
        return None, {"parse_ok": False, "errors": [error or "empty response"]}
    return normalize(raw)


def _run_item(adapter: Adapter, item: Item, item_dir: Path, version: str) -> tuple[dict, dict]:
    """Ask the adapter about one item, save all files, grade it. Returns (summary row, meta).

    If the adapter crashes (for example a network error), the item is saved as failed and
    scored as such; the run goes on with the next item.
    """
    item_dir.mkdir(exist_ok=True)
    (item_dir / "prompt.txt").write_text(item.prompt)
    started = _now_utc()
    error = None
    try:
        result = adapter.predict(item)
        raw = result.raw_response
        meta = {"model_id": result.model_id, "model_version": result.model_version,
                "request": result.request, "response_meta": result.response_meta}
    except Exception as exception:
        raw = ""
        meta = {"model_id": adapter.describe().get("model", adapter.name), "model_version": None}
        error = redact(f"{type(exception).__name__}: {exception}")
        (item_dir / "error.txt").write_text(redact(traceback.format_exc()))
    (item_dir / "raw_response.txt").write_text(raw)

    prediction, report = _normalize_response(raw, error)
    (item_dir / "normalize_report.json").write_text(json.dumps(report, indent=1))
    if prediction is not None:
        (item_dir / "prediction.json").write_text(json.dumps(prediction, indent=1))

    meta.update({"passage_id": item.passage_id, "condition": item.condition,
                 "audio": str(item.wav_path.relative_to(ROOT)), "audio_sha256": item.wav_sha256,
                 "bench_version": version, "prompt_id": VERSIONS[version].prompt_id,
                 "prompt_sha256": VERSIONS[version].prompt_sha256, "date_utc": started.isoformat(), "error": error})
    _write_json(item_dir / "meta.json", meta)

    scores = grade(_gt(item.passage_id), prediction)
    _write_json(item_dir / "scores.json", scores)
    status = "ok" if scores["parse_ok"] else f"FAIL ({error or report.get('errors')})"
    # flush=True: show the line immediately, so a long run can be followed live.
    print(f"[{item.passage_id}/{item.condition}] v0_score={scores['headline']['v0_score']:.3f} {status}", flush=True)
    row = {"passage_id": item.passage_id, "condition": item.condition, "difficulty": item.difficulty,
           "scores": scores, "error": error}
    return row, meta


def run(adapter: Adapter, items: list[Item], out_dir: Path | None = None, tag: str | None = None,
        max_cost_usd: float | None = None, version: str = DEFAULT_VERSION) -> Path:
    """Run `adapter` over `items` and write a results directory. Returns that directory.

    version:      the benchmark version `items` were loaded with (see benchmark/versions.py).

    tag:          optional label for the directory name (default: the model name).
    max_cost_usd: stop early once the cost reported by the provider reaches this amount, or when a call
                  ends without a known cost (also a failed one). Raises CostCapError,
                  before any call is made, when the adapter does not report costs: the limit would never be reached.
    """
    if max_cost_usd is not None and not (adapter.free or adapter.reports_cost):
        raise CostCapError(f"the {adapter.name!r} adapter does not report what its calls cost, so a cost limit cannot "
                           "stop it. Use --model openrouter, or drop --max-cost and keep the run small with --limit")
    now = _now_utc()
    label = str(tag or adapter.describe().get("model") or adapter.name)
    suffix = "" if label == adapter.name else f"_{label.replace('/', '-').replace(':', '-')}"  # ':' (Ollama tags) is illegal in Windows paths
    out_dir = out_dir or RESULTS_DIR / f"{now.astimezone(TZ):%Y%m%d-%H%M%S}_{adapter.name}{suffix}"
    (out_dir / "items").mkdir(parents=True, exist_ok=True)
    bench = VERSIONS[version]
    (out_dir / "prompt.txt").write_text(bench.prompt)
    run_meta = {
        "run_id": out_dir.name, "started_utc": now.isoformat(), "adapter": adapter.describe(),
        "is_model": adapter.is_model, "bench_version": version,
        "prompt_id": bench.prompt_id, "prompt_sha256": bench.prompt_sha256,
        "grader_version": GRADER_VERSION, "git_commit": _git_commit(),
        "manifest_sha256": sha256_file(MANIFEST_PATH), "python": platform.python_version(),
        "n_items": len(items),
    }

    rows = []
    model_versions = set()
    total_cost = 0.0
    stopped = None  # stays None unless the cost limit ends the run early
    for item in items:
        if max_cost_usd is not None and total_cost >= max_cost_usd:
            stopped = f"cost cap ${max_cost_usd} reached after {len(rows)} items"
            print(f"STOP: {stopped}", flush=True)
            break
        row, meta = _run_item(adapter, item, out_dir / "items" / f"{item.passage_id}__{item.condition}", version)
        rows.append(row)
        model_versions.add(str(meta["model_version"] or ""))
        cost = (meta.get("response_meta") or {}).get("cost_usd")
        total_cost += float(cost or 0.0)
        if max_cost_usd is not None and not adapter.free and cost is None:  # also after a failed call: it may have been charged
            stopped = f"no cost was reported for item {len(rows)}, so the cost cap ${max_cost_usd} cannot be checked"
            print(f"STOP: {stopped}", flush=True)
            break

    run_meta["finished_utc"] = _now_utc().isoformat()
    run_meta["total_cost_usd"] = round(total_cost, 6)
    run_meta["n_items_completed"] = len(rows)
    run_meta["stopped"] = stopped
    run_meta["model_versions"] = sorted(model_versions)
    _write_json(out_dir / "run.json", run_meta)
    write_summary(out_dir, rows, run_meta)
    return out_dir


def regrade(run_dir: Path) -> Path:
    """Re-score saved raw responses with the current normalizer/graders (no model calls)."""
    problems = check_run(run_dir)
    if problems:
        raise BadRun(f"{run_dir} cannot be graded:\n- " + "\n- ".join(problems))
    run_meta = json.loads((run_dir / "run.json").read_text())
    rows = score_run(run_dir)
    for row in rows:
        item_dir = run_dir / "items" / f"{row['passage_id']}__{row['condition']}"
        _write_json(item_dir / "scores.json", row["scores"])
        prediction, _scores = score_answer(row["passage_id"], read_text(item_dir / "raw_response.txt"))
        if prediction is None:
            (item_dir / "prediction.json").unlink(missing_ok=True)
        else:
            _write_json(item_dir / "prediction.json", prediction)
    run_meta["regraded_with"] = GRADER_VERSION
    write_summary(run_dir, rows, run_meta)
    return run_dir


def _fmt(x) -> str:
    """A score for a table: three decimals, or a dash when there is no value."""
    return "—" if x is None else f"{x:.3f}"


def _table_header(columns: list[str]) -> list[str]:
    """The two lines that start a Markdown table: the column names and the |---|---| separator."""
    return ["| " + " | ".join(columns) + " |", "|" + "---|" * len(columns)]


def write_summary(out_dir: Path, rows: list[dict], run_meta: dict) -> None:
    """Write summary.json and summary.md for a run. `rows` are the per-item rows made above."""
    averages = aggregate(rows)  # {"<condition>/<difficulty or all>": {metric: average}}

    items = []
    for row in rows:
        items.append({"passage_id": row["passage_id"], "condition": row["condition"],
                      "difficulty": row["difficulty"], "parse_ok": row["scores"]["parse_ok"],
                      **row["scores"]["headline"]})  # ** copies every headline score into this dict
    _write_json(out_dir / "summary.json", {"run": run_meta, "aggregate": averages, "items": items})

    sanity_note = "" if run_meta.get("is_model", True) else " · **pipeline sanity adapter, not a model**"
    lines = [f"# {run_meta['run_id']}", "",
             f"adapter: `{json.dumps(run_meta['adapter'])}` · version `{run_meta.get('bench_version', DEFAULT_VERSION)}` · "
             f"prompt `{run_meta['prompt_id']}` · "
             f"grader `{GRADER_VERSION}`{sanity_note}", ""]

    columns = ["n", "parse_ok_rate", *HEADLINE]
    lines += ["## Aggregate", "", *_table_header(["group", *columns])]
    for group, average in averages.items():
        cells = [str(average[column]) if column == "n" else _fmt(average[column]) for column in columns]
        lines.append(f"| {group} | " + " | ".join(cells) + " |")

    lines += ["", "## Items", "", *_table_header(["item", "parse_ok", *HEADLINE])]
    for row in rows:
        headline = row["scores"]["headline"]
        lines.append(f"| {row['passage_id']}/{row['condition']} | {row['scores']['parse_ok']} | " +
                     " | ".join(_fmt(headline[column]) for column in HEADLINE) + " |")
    (out_dir / "summary.md").write_text("\n".join(lines) + "\n")
