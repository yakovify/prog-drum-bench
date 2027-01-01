"""Tests for recorded runs: the saved scores are honest, and broken or linked files are refused."""
from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from benchmark import harness, repeats
from benchmark.normalize import normalize
from benchmark.paths import RESULTS_DIR
from benchmark.recorded import BadRun, check_run, score_differences
from benchmark.runner import CostCapError, load_items, regrade, run
from benchmark.safe_read import UnsafeFile
from models.base import Adapter, AdapterResult
from models.registry import make_adapter

from .conftest import ROOT

RUNS = sorted(path.parent for path in RESULTS_DIR.glob("*/run.json"))
SOURCE = RESULTS_DIR / "20261212-203930_openrouter_openai-gpt-6.3-astra"
ITEM = "items/p01_44_basic__full_mix"


@pytest.mark.parametrize("run_dir", RUNS, ids=lambda path: path.name)
def test_saved_scores_are_what_the_raw_answers_give(run_dir):
    assert check_run(run_dir) == []
    assert score_differences(run_dir) == [], "these files do not match raw_response.txt"


def test_results_contain_no_symbolic_links():
    assert [str(path) for path in RESULTS_DIR.rglob("*") if path.is_symlink()] == []


def test_tables_are_up_to_date():
    """results/REPEATS.md and repeats.json hold the calculated scores, with or without runs that are not in git yet."""
    groups = repeats.collect()
    options = [groups]
    git = subprocess.run(["git", "ls-files", "results/*/run.json"], cwd=ROOT, capture_output=True, text=True)
    if git.returncode == 0:
        tracked = {line.split("/")[1] for line in git.stdout.splitlines()}
        kept = {label: [path for path in paths if path.name in tracked] for label, paths in groups.items()}
        options.append({label: paths for label, paths in kept.items() if paths})
    summaries = [repeats.summarize(option) for option in options]
    hint = "run `python -m benchmark.repeats`"
    assert (RESULTS_DIR / "REPEATS.md").read_text() in [repeats.to_markdown(summary) for summary in summaries], hint
    saved = json.loads((RESULTS_DIR / "repeats.json").read_text())
    assert any(_close(saved, json.loads(json.dumps(summary))) for summary in summaries), hint


def _close(a, b) -> bool:
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_close(a[key], b[key]) for key in a)
    return a == pytest.approx(b) if isinstance(a, float) and isinstance(b, float | int) else a == b


@pytest.fixture
def run_copy(tmp_path):
    return shutil.copytree(SOURCE, tmp_path / "results" / "run")


@pytest.mark.parametrize("name", ["summary.json", f"{ITEM}/scores.json"])
def test_an_edited_score_is_found(run_copy, name):
    assert score_differences(run_copy) == []
    data = json.loads((run_copy / name).read_text())
    (data["aggregate"]["full_mix/all"] if name == "summary.json" else data["headline"])["v0_score"] = 0.99
    (run_copy / name).write_text(json.dumps(data))
    assert score_differences(run_copy) == [name]


def test_grade_repairs_every_calculated_file(run_copy):
    first, second = sorted((run_copy / "items").iterdir())[:2]
    (first / "prediction.json").write_text("{}")
    (second / "raw_response.txt").write_text("no answer")
    assert len(score_differences(run_copy)) == 4  # two predictions, one item's scores, the summary
    regrade(run_copy)
    assert score_differences(run_copy) == [] and not (second / "prediction.json").exists()


def _edit(path, **changes):
    path.write_text(json.dumps({**json.loads(path.read_text()), **changes}))


@pytest.mark.parametrize("damage, message", [
    (lambda run: _edit(run / "run.json", total_cost_usd=float("nan")), "NaN is not valid JSON"),
    (lambda run: _edit(run / "run.json", total_cost_usd="free"), "total_cost_usd"),
    (lambda run: _edit(run / "run.json", adapter={"adapter": "openrouter"}), "'model' is a required property"),
    (lambda run: _edit(run / "run.json", bench_version="v99"), "unknown benchmark version"),
    (lambda run: (run / "run.json").write_text("{"), "run.json"),
    (lambda run: _edit(run / ITEM / "meta.json", response_meta={"latency_s": -1}), "latency_s"),
    (lambda run: (run / ITEM / "raw_response.txt").unlink(), "raw_response.txt"),
    (lambda run: shutil.rmtree(run / "items"), "items folder is missing"),
    (lambda run: (run / "items" / "p99__full_mix").mkdir(), "not an item"),
])
def test_broken_runs_are_refused(run_copy, damage, message):
    damage(run_copy)
    with pytest.raises(BadRun, match=message):
        repeats.collect(run_copy.parent)
    with pytest.raises(BadRun, match=message):
        regrade(run_copy)


def test_linked_files_and_folders_in_results_are_refused(run_copy, tmp_path):
    secret = tmp_path / "secret"
    secret.write_text("KEY")
    raw = run_copy / ITEM / "raw_response.txt"
    raw.unlink()
    raw.symlink_to(secret)
    with pytest.raises(BadRun, match="symbolic link"):
        repeats.collect(run_copy.parent)
    shutil.rmtree(run_copy)
    run_copy.symlink_to(SOURCE)
    with pytest.raises(BadRun, match="symbolic link"):
        repeats.collect(run_copy.parent)


def test_a_run_that_claims_more_items_than_it_has_is_left_out(run_copy):
    shutil.rmtree(run_copy / ITEM)
    assert repeats.collect(run_copy.parent) == {}


def test_linked_answers_are_not_imported(tmp_path):
    (tmp_path / "secret").write_text("KEY")
    answers, out = tmp_path / "predictions", tmp_path / "out"
    answers.mkdir()
    (tmp_path / "mapping.json").write_text(json.dumps({"clips": [
        {"clip": f"clip_0{i}", "passage_id": "p01_44_basic", "condition": condition}
        for i, condition in enumerate(("full_mix", "isolated_drums"))]}))
    (answers / "clip_00.json").write_text("{}")
    (answers / "clip_01.json").symlink_to(tmp_path / "secret")
    with pytest.raises(UnsafeFile):
        harness.import_predictions(answers, tmp_path / "mapping.json", out)
    assert not out.exists()

    (tmp_path / "linked").symlink_to(answers)
    (answers / "clip_01.json").unlink()
    with pytest.raises(UnsafeFile):
        harness.import_predictions(tmp_path / "linked", tmp_path / "mapping.json", out)
    assert harness.import_predictions(answers, tmp_path / "mapping.json", out)["coverage"]["present"] == 1


def test_file_adapter_refuses_linked_answers(tmp_path):
    (tmp_path / "secret").write_text("KEY")
    (tmp_path / "answers").mkdir()
    (tmp_path / "answers" / "p01_44_basic__full_mix.json").symlink_to(tmp_path / "secret")
    with pytest.raises(UnsafeFile):
        make_adapter("file", pred_dir=tmp_path / "answers")
    (tmp_path / "answers" / "p01_44_basic__full_mix.json").unlink()
    make_adapter("file", pred_dir=tmp_path / "answers")
    (tmp_path / "linked").symlink_to(tmp_path / "answers")
    with pytest.raises(UnsafeFile):
        make_adapter("file", pred_dir=tmp_path / "linked")


def test_cost_limit_is_refused_when_costs_are_unknown(tmp_path, monkeypatch, capsys):
    from benchmark.cli import main
    from models.openai_audio import OpenAIAudioAdapter
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    monkeypatch.setattr(OpenAIAudioAdapter, "predict", lambda *_: pytest.fail("a paid call was made"))
    out = tmp_path / "out"
    assert main(["run", "--model", "openai", "--limit", "1", "--max-cost", "1", "--out", str(out)]) == 2
    assert "does not report" in capsys.readouterr().err and not out.exists()
    with pytest.raises(CostCapError):  # a new adapter is refused until it says that it reports costs
        run(Adapter(), [], out, max_cost_usd=1.0)
    run(make_adapter("constant"), [], out, max_cost_usd=1.0)


@pytest.mark.parametrize("cost, n_answered", [(None, 1), (0.0, 2), ("crash", 1)])
def test_a_limited_run_stops_when_the_cost_of_a_call_is_unknown(tmp_path, cost, n_answered):
    class Paid(Adapter):
        reports_cost = True

        def predict(self, item):
            if cost == "crash":
                raise RuntimeError("the reply was charged but could not be read")
            return AdapterResult("{}", "paid", None, response_meta={"cost_usd": cost})

    out = run(Paid(), load_items(["p01_44_basic"]), tmp_path / "out", max_cost_usd=1.0)
    saved = json.loads((out / "run.json").read_text())
    assert saved["n_items_completed"] == n_answered and bool(saved["stopped"]) == (n_answered == 1)


@pytest.mark.parametrize("number", ["NaN", "Infinity", "1e999", '"nan"', "1" + "0" * 400])
def test_numbers_that_are_not_finite_are_refused(number):
    bars = '[{"start": 0, "time_signature": "4/4"}]'
    assert normalize(f'{{"tempo_bpm": {number}, "bars": {bars}, "events": []}}')[0] is None
    prediction, report = normalize(
        f'{{"tempo_bpm": 120, "bars": {bars}, "events": [{{"time": {number}, "instrument": "kick"}}]}}')
    assert prediction["events"] == [] and report["dropped_events"] == 1
