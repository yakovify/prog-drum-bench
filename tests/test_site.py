"""Tests for the results website build. Audio is skipped except for one clip, to keep the suite fast."""
from __future__ import annotations

import importlib.util
import json
import re
import shutil

import pytest
import soundfile as sf

from benchmark.paths import DATASET_DIR, RESULTS_DIR
from benchmark.recorded import check_run
from benchmark.repeats import collect
from benchmark.charts import collect_chart_data, readable_name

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
                      if len(list((run_dir / "items").glob("*/raw_response.txt"))) == 20}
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
    """The share of marked hits in the answers must reproduce the hits score of each run."""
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
        for passage in [p["passage_id"] for p in json.loads((DATASET_DIR / "manifest.json").read_text())["passages"]]:
            for condition in ("full_mix", "isolated_drums"):
                if len(list(tmp_path.glob(f"{name}/items/*"))) < n_items:
                    (tmp_path / name / "items" / f"{passage}__{condition}").mkdir(parents=True)
                    (tmp_path / name / "items" / f"{passage}__{condition}" / "raw_response.txt").touch()
        (tmp_path / name / "run.json").write_text(json.dumps(run))
        (tmp_path / name / "summary.json").write_text("{}")

    add_run("full", 20)
    add_run("smoke", 2)
    assert [run_dir.name for run_dir in collect(tmp_path)["m"]] == ["full"]


def test_site_leaves_out_partial_baseline_runs(tmp_path):
    for name, items in {"full": ["a", "b"], "partial": ["a"]}.items():
        for item in items:
            (tmp_path / name / "items" / item).mkdir(parents=True)
            (tmp_path / name / "items" / item / "raw_response.txt").touch()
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


def _build_one_run(tmp_path, monkeypatch, change):
    """Build a site from one recorded run, after `change(run_dir)` has tampered with the copy."""
    results = tmp_path / "results"
    run_dir = results / "20270101-000000_a"
    shutil.copytree(RESULTS_DIR / "20261212-203930_openrouter_openai-gpt-6.3-astra", run_dir)
    change(run_dir)
    monkeypatch.setattr(build_site, "RESULTS_DIR", results)
    monkeypatch.setattr(build_site, "collect_chart_data", lambda: collect_chart_data(results))
    build_site.build(tmp_path / "out", audio=False)
    return tmp_path / "out"


def test_edited_score_files_do_not_change_the_site(tmp_path, monkeypatch):
    def cheat(run_dir):
        for path in [run_dir / "summary.json", *run_dir.glob("items/*/scores.json")]:
            path.write_text(re.sub(r'"(v0_score|hits_macro_f1)": [\d.]+', r'"\1": 0.99', path.read_text()))
        for path in run_dir.glob("items/*/prediction.json"):
            path.write_text('{"tempo_bpm": 1, "bars": [{"start": 0, "time_signature": "4/4", "grouping": "x"}], "events": []}')

    honest = _build_one_run(tmp_path / "honest", monkeypatch, lambda run_dir: None)
    cheated = _build_one_run(tmp_path / "cheated", monkeypatch, cheat)
    assert _page_data(cheated) == _page_data(honest)
    for path in ("chart.svg", *(f"answers/{n}.json" for n in range(1, 11))):
        assert (cheated / path).read_text() == (honest / path).read_text()


def test_a_model_name_that_looks_like_a_placeholder_is_left_alone(tmp_path, monkeypatch):
    def rename(run_dir):
        run = json.loads((run_dir / "run.json").read_text())
        run["adapter"]["model"] = "x/{{RUN_NOTES}}"
        (run_dir / "run.json").write_text(json.dumps(run))

    out = _build_one_run(tmp_path, monkeypatch, rename)
    assert _page_data(out)["models"][0]["label"] == "x/{{RUN_NOTES}}"


def test_every_run_has_its_thinking_and_scores(site):
    page = (site / "run.html").read_text(encoding="utf-8")
    assert "{{" not in page
    for name in re.findall(r'(?:href|src)="([^":#?]+\.[a-z0-9]+)(?:\?[^"]*)?"', page):
        assert (site / name).is_file(), f"{name} is linked but was not built"
    answers = json.loads((site / "answers" / "4.json").read_text(encoding="utf-8"))["answers"]
    passage_id = json.loads((DATASET_DIR / "manifest.json").read_text())["passages"][3]["passage_id"]
    for model in _page_data(site)["models"]:
        for index, run in enumerate(model["runs"]):
            clips = json.loads((site / "runs" / f"{run['id']}.json").read_text(encoding="utf-8"))["clips"]
            assert len(clips) == 20
            for condition in ("full_mix", "isolated_drums"):
                clip = clips[f"4-{condition}"]
                assert clip["score"] == answers[condition][model["label"]][index]["scores"]["v0_score"]
                meta = json.loads((RESULTS_DIR / run["id"] / "items" / f"{passage_id}__{condition}" / "meta.json").read_text())
                assert clip["thinking"] == ((meta["response_meta"].get("reasoning") or "").strip() or None)


@pytest.mark.parametrize("adapter, kind", [
    ({"adapter": "openrouter", "model": "google/gemini-5"}, "summary"), ({"adapter": "openai", "model": "gpt-7"}, "summary"),
    ({"adapter": "openrouter", "model": "google/gemma-5"}, "unknown"), ({"adapter": "local", "model": "gemma4:e4b"}, "full"),
    ({"adapter": "file"}, "unknown")])
def test_thinking_is_called_a_summary_only_when_the_provider_says_so(adapter, kind):
    assert build_site._thinking_kind(adapter) == kind


def _set_thinking(value):
    def change(run_dir):
        path = run_dir / "items" / "p01_44_basic__full_mix" / "meta.json"
        meta = json.loads(path.read_text())
        meta["response_meta"]["reasoning"] = value
        path.write_text(json.dumps(meta))
    return change


def test_half_a_character_in_the_thinking_does_not_stop_the_build(tmp_path, monkeypatch):
    out = _build_one_run(tmp_path, monkeypatch, _set_thinking("tempo \ud83e"))
    run = json.loads((out / "runs" / "20270101-000000_a.json").read_text(encoding="utf-8"))
    assert run["clips"]["1-full_mix"]["thinking"] == "tempo ?"


def test_thinking_that_is_not_text_is_refused(tmp_path):
    shutil.copytree(RESULTS_DIR / "20261212-203930_openrouter_openai-gpt-6.3-astra", tmp_path / "run")
    _set_thinking({"html": "<b>"})(tmp_path / "run")
    assert "reasoning" in check_run(tmp_path / "run")[0]
