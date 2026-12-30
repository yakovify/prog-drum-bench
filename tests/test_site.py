"""Tests for the results website build. Audio is skipped except for one clip, to keep the suite fast."""
from __future__ import annotations

import importlib.util
import json
import re
import shutil

import pytest
import soundfile as sf

from benchmark.paths import DATASET_DIR, RESULTS_DIR
from benchmark.repeats import collect
from viewer.build_charts import collect_chart_data, readable_name

from .conftest import ROOT

# site/ is a folder of web files, not a Python package (and `site` is a standard library module).
_spec = importlib.util.spec_from_file_location("build_site", ROOT / "site" / "build_site.py")
build_site = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(build_site)


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    out = tmp_path_factory.mktemp("site") / "out"
    build_site.build(out, audio=False)
    return out


def _page_data(site):
    page = (site / "index.html").read_text(encoding="utf-8")
    return json.loads(re.search(r'<script type="application/json" id="data">(.*?)</script>', page, re.S)[1])


def test_page_lists_every_recorded_run(site):
    listed = {run["id"] for model in _page_data(site)["models"] for run in model["runs"]}
    # A partial baseline run someone made locally (--limit 2) is not on the page, so it is not expected here either.
    assert listed == {run_dir.name for run_dirs in collect().values() for run_dir in run_dirs
                      if len(list((run_dir / "items").glob("*/scores.json"))) == 20}
    assert all((RESULTS_DIR / run_id).is_dir() for run_id in listed)


def test_page_is_complete_and_does_not_give_away_answers(site):
    page = (site / "index.html").read_text(encoding="utf-8")
    assert "{{" not in page, "a placeholder was not filled in"
    assert "public release under the MIT license" in page, "the SPEC changelog is missing"
    for entry in json.loads((DATASET_DIR / "manifest.json").read_text())["passages"]:
        assert entry["passage_id"] not in page
    for name in re.findall(r'(?:href|src)="([^":#?]+\.[a-z0-9]+)(?:\?[^"]*)?"', page):
        assert (site / name).is_file(), f"{name} is linked but was not built"


def test_hit_marks_agree_with_the_grader(site):
    """The share of marked hits in the answers must reproduce the hits score saved with each run."""
    answers = json.loads((site / "answers" / "4.json").read_text(encoding="utf-8"))
    for run_answers in answers["answers"]["full_mix"].values():
        for answer in run_answers:
            if "hits" not in answer:
                continue
            f1 = [2 * sum(ok for _, ok in row) / (len(row) + len(truth))
                  for row, truth in zip(answer["hits"], answers["hits"], strict=True)]
            assert sum(f1) / 3 == pytest.approx(answer["scores"]["hits_macro_f1"], abs=1e-3)


def test_audio_is_small_and_keeps_its_length(tmp_path):
    wav = DATASET_DIR / "passages" / "p01_44_basic" / "full_mix.wav"
    build_site.write_mp3(wav, tmp_path / "a.mp3")
    assert (tmp_path / "a.mp3").stat().st_size < 200_000
    assert sf.info(tmp_path / "a.mp3").duration == pytest.approx(sf.info(wav).duration, abs=0.1)


def test_build_refuses_to_replace_an_unrelated_folder(tmp_path):
    (tmp_path / "keep.txt").write_text("mine")
    (tmp_path / "answers").mkdir()
    with pytest.raises(SystemExit):
        build_site.build(tmp_path, audio=False)
    assert (tmp_path / "keep.txt").exists()


def test_partial_runs_are_left_out(tmp_path):
    """A `run --model local --limit 2` smoke test must not end up in the averages or break the site build."""
    def add_run(name: str, n_items: int) -> None:
        run = {"run_id": name, "adapter": {"adapter": "local", "model": "m"}, "n_items": n_items,
               "n_items_completed": n_items}
        (tmp_path / name / "items").mkdir(parents=True)
        (tmp_path / name / "run.json").write_text(json.dumps(run))
        (tmp_path / name / "summary.json").write_text("{}")

    add_run("full", 20)
    add_run("smoke", 2)
    assert [run_dir.name for run_dir in collect(tmp_path)["m"]] == ["full"]


def test_site_leaves_out_partial_baseline_runs(tmp_path):
    for name, items in {"full": ["a", "b"], "partial": ["a"]}.items():
        for item in items:
            (tmp_path / name / "items" / item).mkdir(parents=True)
            (tmp_path / name / "items" / item / "scores.json").touch()
    full, partial = tmp_path / "full", tmp_path / "partial"
    assert build_site.complete_runs({"onset": [full, partial], "x": [partial]}, ["a", "b"]) == {"onset": [full]}


def test_results_log_skips_runs_without_a_date():
    model = {"track": "native_audio", "name": "M", "effort": None}
    models = [{**model, "runs": [{"id": "nightly_m"}]}, {**model, "runs": [{"id": "nightly_m"}, {"id": "20261104-1_m"}]}]
    assert build_site.results_log(models) == [{"date": "2026-11-04", "added": ["M"]}]


def _copy_run(source: str, target, **adapter) -> None:
    """A copy of a recorded run under another model name, with its cost removed if the adapter is "openai"."""
    shutil.copytree(RESULTS_DIR / source, target)
    for name in ("run.json", "summary.json"):
        data = json.loads((target / name).read_text())
        run = data if name == "run.json" else data["run"]
        run["adapter"].update(adapter)
        run["run_id"] = target.name
        if adapter["adapter"] == "openai":
            run["total_cost_usd"] = 0.0
        (target / name).write_text(json.dumps(data))


def test_a_merged_run_of_an_unknown_model_needs_no_other_change(tmp_path, monkeypatch, capsys):
    """Adding only a results folder must be enough: the site reads no generated file and no list of known models."""
    source = "20261212-203930_openrouter_openai-gpt-6.3-astra"
    results = tmp_path / "results"
    _copy_run(source, results / "20270101-000000_a", adapter="openrouter", model="x-ai/new-audio-5-6")
    _copy_run(source, results / "20270102-000000_b", adapter="openai", model="gpt-new")
    _copy_run(source, results / "20270103-000000_c", adapter="openai", model="gpt-other")
    _copy_run(source, results / "20270104-000000_d", adapter="openrouter", model="x-ai/unfinished")
    run_path = results / "20270104-000000_d" / "run.json"
    run_path.write_text(json.dumps({**json.loads(run_path.read_text()), "n_items_completed": 2}))
    monkeypatch.setattr(build_site, "RESULTS_DIR", results)
    monkeypatch.setattr(build_site, "collect_chart_data", lambda: collect_chart_data(results))
    build_site.build(tmp_path / "out", audio=False)

    models = {model["label"]: model for model in _page_data(tmp_path / "out")["models"]}
    assert set(models) == {"x-ai/new-audio-5-6", "gpt-new", "gpt-other"}
    routed, direct = models["x-ai/new-audio-5-6"], models["gpt-new"]
    assert (routed["name"], routed["maker"]) == ("New Audio 5.6", "xAI")
    assert routed["cost"] > 0 and routed["scores"]["isolated_drums"]["v0_score"][0] > 0
    assert (direct["name"], direct["maker"], direct["cost"]) == ("GPT-New", "OpenAI", None)
    assert "left out: 20270104-000000_d" in capsys.readouterr().out


@pytest.mark.parametrize("slug, name", [("gemini-5-flash", "Gemini 5 Flash"), ("gpt-7-audio", "GPT-7 Audio"),
                                        ("claude-audio-5-6", "Claude Audio 5.6"), ("qwen2.5-omni:7b", "Qwen2.5 Omni 7b"),
                                        ("m-2027-01-02", "M 2027 01 02")])
def test_readable_name(slug, name):
    assert readable_name(slug) == name
