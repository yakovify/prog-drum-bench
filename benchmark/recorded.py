"""Check a recorded run folder and score it again from the model's raw answers.

Run folders are contributed through pull requests, so nothing that was *calculated* in them is trusted:
the tables and the website take their scores from here, not from scores.json, prediction.json or summary.json.

* `check_run`         - what is wrong with the files of a run (links, broken JSON, impossible values)
* `score_run`         - every item of a run, scored from raw_response.txt
* `score_differences` - where the scores saved in the folder differ from the calculated ones (used by the tests)
"""
from __future__ import annotations

import json
import math
from functools import lru_cache
from pathlib import Path

import jsonschema

from graders.score import aggregate, grade

from .normalize import normalize
from .paths import MANIFEST_PATH, PASSAGES_DIR
from .safe_read import read_text
from .versions import DEFAULT_VERSION, VERSIONS

_TEXT = {"type": ["string", "null"]}
_NUMBER = {"type": ["number", "null"], "minimum": 0, "maximum": 1e12}
_COUNT = {"type": ["integer", "null"], "minimum": 0, "maximum": 1e12}


def _object(properties: dict, required: tuple = (), null: bool = True) -> dict:
    return {"type": ["object", "null"] if null else "object", "properties": properties, "required": list(required)}


# Only the fields that the tables and the website use. Other fields may hold anything.
_RUN_FIELDS = jsonschema.Draft202012Validator(_object({
    "run_id": {"type": "string"}, "bench_version": {"type": "string"},
    "n_items": _COUNT, "n_items_completed": _COUNT, "total_cost_usd": _NUMBER,
    "adapter": {
        **_object({
            "adapter": {"type": "string"}, "model": _TEXT, "label": _TEXT, "track": _TEXT,
            "reasoning_effort": _TEXT, "reasoning_max_tokens": _COUNT,
            "harness": _object({"agent": _TEXT, "model": _TEXT, "modality": _TEXT, "wall_clock_s": _NUMBER,
                                "coverage": _object({"present": _COUNT})}),
        }, required=("adapter",), null=False),
        "if": {"properties": {"adapter": {"enum": ["openrouter", "openai", "local"]}}},
        "then": {"properties": {"model": {"type": "string"}}, "required": ["model"]},
    },
}, required=("run_id", "adapter"), null=False))
_META_FIELDS = jsonschema.Draft202012Validator(_object({
    "response_meta": _object({
        "usage": _object({"completion_tokens": _NUMBER,
                          "completion_tokens_details": _object({"reasoning_tokens": _NUMBER})}),
        "latency_s": _NUMBER, "finish_reason": _TEXT, "reasoning": _TEXT,
    }),
}, null=False))


class BadRun(ValueError):
    """A run folder that must not be used. The message lists every problem."""


def read_json(path: Path):
    """Like json.loads, but refuses NaN and Infinity: Python accepts them, browsers do not."""
    def refuse(name: str):
        raise ValueError(f"{name} is not valid JSON")
    return json.loads(read_text(path), parse_constant=refuse)


@lru_cache(maxsize=1)
def _difficulties() -> dict[str, str]:
    return {entry["passage_id"]: entry["difficulty"] for entry in json.loads(MANIFEST_PATH.read_text())["passages"]}


@lru_cache(maxsize=None)
def ground_truth(passage_id: str) -> dict:
    """The correct answers of one passage."""
    return json.loads((PASSAGES_DIR / passage_id / "gt.json").read_text())


@lru_cache(maxsize=None)  # the same answer always gets the same scores, and the site build needs them several times
def score_answer(passage_id: str, raw: str) -> tuple[dict | None, dict]:
    """(cleaned-up prediction or None, scores) for one raw answer. Shared between callers: do not modify."""
    prediction = normalize(raw)[0] if raw else None
    return prediction, grade(ground_truth(passage_id), prediction)


def item_names(run_dir: Path) -> list[str]:
    return sorted(path.name for path in (run_dir / "items").glob("*"))


def _problem(path: Path, run_dir: Path, fields: jsonschema.Draft202012Validator) -> str | None:
    """Why a JSON file of a run cannot be used, or None when it is fine."""
    name = path.relative_to(run_dir)
    try:
        error = next(fields.iter_errors(read_json(path)), None)
    except (OSError, ValueError, RecursionError) as exception:
        return f"{name}: {exception}"
    return f"{name}: {error.json_path}: {error.message}"[:300] if error else None


def check_run(run_dir: Path) -> list[str]:
    """Everything that makes a run folder unusable (empty list = fine). An unfinished run is not a problem."""
    if run_dir.is_symlink():
        return ["the run folder is a symbolic link"]
    links = [f"{path.relative_to(run_dir)} is a symbolic link" for path in sorted(run_dir.rglob("*")) if path.is_symlink()]
    if links:
        return links  # nothing in this folder may be opened
    problem = _problem(run_dir / "run.json", run_dir, _RUN_FIELDS)
    if problem:
        return [problem]

    if not (run_dir / "items").is_dir():
        return ["the items folder is missing"]
    version = read_json(run_dir / "run.json").get("bench_version", DEFAULT_VERSION)
    if version not in VERSIONS:
        return [f"run.json: unknown benchmark version {version!r}"]
    known = {f"{passage_id}__{condition}" for passage_id in _difficulties() for condition in VERSIONS[version].conditions}
    problems = []
    for name in item_names(run_dir):
        item_dir = run_dir / "items" / name
        if name not in known:
            problems.append(f"items/{name} is not an item of this benchmark version")
            continue
        try:
            read_text(item_dir / "raw_response.txt")
        except (OSError, ValueError) as exception:
            problems.append(f"items/{name}/raw_response.txt: {exception}")
        if (item_dir / "meta.json").exists():
            problems.append(_problem(item_dir / "meta.json", run_dir, _META_FIELDS))
    return [problem for problem in problems if problem]


def score_run(run_dir: Path) -> list[dict]:
    """One row per item, as `graders.score.aggregate` expects them, calculated from the raw answers."""
    rows = []
    for name in item_names(run_dir):
        passage_id, condition = name.split("__")
        _prediction, scores = score_answer(passage_id, read_text(run_dir / "items" / name / "raw_response.txt"))
        rows.append({"passage_id": passage_id, "condition": condition, "difficulty": _difficulties()[passage_id],
                     "scores": scores})
    return rows


def _same(saved, calculated) -> bool:
    """Equal, allowing for the last digit of a float."""
    if isinstance(saved, dict) and isinstance(calculated, dict):
        return saved.keys() == calculated.keys() and all(_same(saved[key], calculated[key]) for key in saved)
    if isinstance(saved, list) and isinstance(calculated, list):
        return len(saved) == len(calculated) and all(map(_same, saved, calculated))
    if isinstance(saved, float | int) and isinstance(calculated, float | int):
        return math.isclose(saved, calculated, rel_tol=1e-9, abs_tol=1e-9)
    return saved == calculated


def score_differences(run_dir: Path) -> list[str]:
    """The files of a run whose saved scores are not what the raw answers give."""
    rows = score_run(run_dir)
    expected = {"summary.json": {"aggregate": aggregate(rows), "items": {}}}
    for row in rows:
        name = f"{row['passage_id']}__{row['condition']}"
        expected["summary.json"]["items"][name] = {"difficulty": row["difficulty"], "parse_ok": row["scores"]["parse_ok"],
                                                   **row["scores"]["headline"]}
        expected[f"items/{name}/scores.json"] = row["scores"]
        expected[f"items/{name}/prediction.json"] = score_answer(
            row["passage_id"], read_text(run_dir / "items" / name / "raw_response.txt"))[0]

    differences = []
    for name, calculated in expected.items():
        saved = read_json(run_dir / name) if (run_dir / name).exists() else None
        if name == "summary.json" and saved is not None:
            saved = {"aggregate": saved["aggregate"], "items": {
                f"{item.pop('passage_id')}__{item.pop('condition')}": item for item in saved["items"]}}
        if not _same(saved, json.loads(json.dumps(calculated))):
            differences.append(name)
    return differences
